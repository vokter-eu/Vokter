"""Personal-memory API (Phase 1) — the transparency window.

GET    /api/memory         — everything Vokter knows about you (newest first)
POST   /api/memory         — add a fact  {content}
PATCH  /api/memory/{id}    — correct a fact  {content}
DELETE /api/memory/{id}    — forget one fact
DELETE /api/memory         — "forget everything about me" (real delete + VACUUM)
POST   /api/memory/suggest — Phase 2b: PROPOSE facts noticed in chat (never stores)

Loopback-only, like the rest of the local API. The user sees and controls ALL of
it — nothing is hidden.
"""
import asyncio
import re
import unicodedata
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

import entities
import memory
import memory_export
from chat import is_local_human_session
from db import get_db
from safety import HUMAN, enforce_http
from secret_redaction import redact_secrets

router = APIRouter()

_CONTEXT_TURNS = 4   # recent user turns given to the extractor to resolve references


class MemoryIn(BaseModel):
    content: str
    source: str = "told"          # 'told' (typed by the user) | 'learned' (2c chip)
    confidence: float = 1.0       # <1 marks a learned fact for review-window scrutiny


class SuggestIn(BaseModel):
    message: str
    conversation_id: str | None = None


def _norm(s: str) -> str:
    """The dedup key — a DETERMINISTIC, RULE-BASED normal form, not a similarity score.

    Normalizes FORM, never MEANING: lowercase, strip accents (NFKD + drop combining marks),
    collapse internal whitespace, and strip trailing sentence punctuation — so "Es vegetariano."
    and "es vegetariano" are ONE fact (the frequent real duplicate), while two genuinely different
    assertions stay distinct. Case and accent folding are a BOUNDED, enumerable collision class
    (e.g. es `papá`/`papa`, same shape as en `Polish`/`polish`); whitespace/punctuation stripping
    is a pure under-merge reducer.

    Do NOT "sharpen" this into an embedding/semantic-similarity threshold. That is an UNBOUNDED
    merge (any two facts the model judges close collapse), and it would silently break the forget
    guarantee: over-merging two different facts into one row's provenance makes "forget conversation
    Y" miss a fact it should delete (over-merge → under-forget → a silent privacy leak, with no test
    going red). See SPEC_memory_entities_provenance_v1 §1 "bounded vs unbounded". No stemming either
    — it is the one cross-lemma over-merge vector in this family."""
    s = unicodedata.normalize("NFKD", s.strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\s+", " ", s)                       # collapse internal whitespace runs → one space
    return re.sub(r"[\s.!?…,;:·]+$", "", s)          # strip trailing whitespace + sentence punctuation


def _recent_user_context(conv_id: str, message: str) -> list[str]:
    """Up to the last _CONTEXT_TURNS user turns BEFORE the current message, oldest
    first. The frontend calls /suggest after /api/ask has already saved this turn,
    so the newest stored user turn IS `message` — drop it and return the ones
    before. (If it isn't saved yet, nothing is dropped — the extractor just sees a
    little more context, which is harmless: it only ever PROPOSES.)"""
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT content FROM conversations"
            " WHERE conv_id=? AND role='user' AND human_owned=1"   # C2a: only the human's own turns
            " ORDER BY seq DESC LIMIT ?",
            (conv_id, _CONTEXT_TURNS + 1),
        ).fetchall()
    turns = [r[0] for r in reversed(rows)]      # oldest → newest
    if turns and turns[-1] == message:
        turns = turns[:-1]                       # drop the current message itself
    return turns[-_CONTEXT_TURNS:]


def _require_human(mark: str | None) -> None:
    """H2 (security hardening): reading or writing personal memory is the LOCAL HUMAN only —
    the same P2 gate as chat injection and /suggest. Closes the hole where any same-user local
    process could read the whole memory over loopback with no token. Deny-by-default."""
    if not is_local_human_session(mark):
        raise HTTPException(403, "personal memory is available only to the local human session")


@router.get("/api/memory")
def memory_list(x_vokter_human_session: str | None = Header(default=None)):
    _require_human(x_vokter_human_session)
    # budget summary is computed server-side (same pool + estimator as the cap) so the UI meter
    # can't drift from real enforcement — see memory.budget_status / enforce_core_budget.
    return {"memory": memory.list_all(), "budget": memory.budget_status()}


@router.post("/api/memory")
async def memory_add(item: MemoryIn, x_vokter_human_session: str | None = Header(default=None)):
    _require_human(x_vokter_human_session)
    content = item.content.strip()
    if not content:
        raise HTTPException(400, "empty memory")
    # INPUT-EDGE secret redaction (same chokepoint as chat): a typed/approved fact must not carry
    # a raw credential into the memory table. See app/secret_redaction.py.
    content, _ = redact_secrets(content, memory.trigger_lang(content))
    # Whitelist source so a caller can only ever set a known provenance; anything
    # else falls back to 'told'. Storing here is ALWAYS an explicit user action —
    # the 2c chip's [Remember]/[Edit], or the review window's typed add.
    source = item.source if item.source in ("told", "learned") else "told"
    # Provenance (SPEC §1): a direct UI/typed add is origin='user' — the user added it themselves,
    # zero conversation mentions, rendered as "You added this on <date>." (never a fabricated source).
    row = memory.add(content, source=source, confidence=item.confidence, origin="user")
    asyncio.create_task(memory.embed_pending())   # A1: embed the new fact in the background
    return row


# ─── Restore-point routes — LITERAL paths, registered BEFORE the parameterized /{mem_id} routes ───
# FastAPI matches routes in registration order: a literal `/api/memory/restore-points` MUST precede
# `/api/memory/{mem_id}` or the param route eats "restore-points" as {mem_id} (a route SHADOW — it made
# DELETE .../restore-points return 422 int-parse, breaking the primary retention control). Keep these ABOVE.
# tests/route_shadow_test.py pins this: it fails on ROUTING (a literal behind a param sibling), not functions.
@router.get("/api/memory/restore-points")
def restore_points_list(x_vokter_human_session: str | None = Header(default=None)):
    """The Settings → Memory restore-point list (SPEC §1). Human-gated (a peer/agent never lists deleted
    material about the user — the C2a oracle). D4-fail-closed: a read error RAISES (500), never an empty
    list, so a failure is never mistaken for 'no restore points'."""
    _require_human(x_vokter_human_session)
    try:
        points = memory_export.list_points()
    except OSError:
        raise HTTPException(500, "could not read restore points")
    return {"restore_points": [
        {"id": p["dir"], "created_ts": p["created_ts"], "label": p["label"],
         "n_facts": p["n_facts"]} for p in points]}


class RestorePointRef(BaseModel):
    id: str            # the restore point's directory, as returned by the list


@router.post("/api/memory/restore-points/restore")
async def restore_points_restore(ref: RestorePointRef,
                                  x_vokter_human_session: str | None = Header(default=None)):
    """Re-insert a restore point's facts (SPEC §1). Human-gated. Idempotent (memory_export.restore skips
    facts already present), so a double-restore is a no-op. The point itself is NOT deleted by a restore."""
    _require_human(x_vokter_human_session)
    if memory_export.read_meta(ref.id) is None:
        raise HTTPException(404, "restore point not found")
    with closing(get_db()) as db:
        restored = memory_export.restore(ref.id, db)
        db.commit()
    with closing(get_db()) as db:          # re-derive entities from the restored facts (deterministic)
        entities.reindex(db)
    asyncio.create_task(memory.embed_pending())
    return {"ok": True, "restored": restored}


@router.delete("/api/memory/restore-points")
def restore_points_delete(ref: RestorePointRef,
                          x_vokter_human_session: str | None = Header(default=None)):
    """Hand-delete one restore point (SPEC §1 — the primary retention control). Human-gated."""
    _require_human(x_vokter_human_session)
    if not memory_export.delete_point(ref.id):
        raise HTTPException(404, "restore point not found")
    return {"ok": True}


@router.patch("/api/memory/{mem_id}")
async def memory_edit(mem_id: int, item: MemoryIn, x_vokter_human_session: str | None = Header(default=None)):
    _require_human(x_vokter_human_session)
    content = item.content.strip()
    if not content:
        raise HTTPException(400, "empty memory")
    content, _ = redact_secrets(content, memory.trigger_lang(content))   # input-edge redaction
    if not memory.edit(mem_id, content):
        raise HTTPException(404, "no such memory")
    asyncio.create_task(memory.embed_pending())   # A1: re-embed the corrected fact
    return {"ok": True, "id": mem_id, "content": content}


@router.post("/api/memory/{mem_id}/pin")
def memory_pin(mem_id: int, x_vokter_human_session: str | None = Header(default=None)):
    """Pin a fact as always-on (core=1) and EXEMPT from the budget — the user's escape hatch
    to keep something injected regardless of age. Human-only, like the rest of memory CRUD."""
    _require_human(x_vokter_human_session)
    if not memory.pin(mem_id):
        raise HTTPException(404, "no such memory")
    return {"ok": True, "id": mem_id, "pinned": True}


@router.post("/api/memory/{mem_id}/unpin")
def memory_unpin(mem_id: int, x_vokter_human_session: str | None = Header(default=None)):
    """Un-pin: the fact re-competes in the always-on budget (reverts to its classified core
    status, then the budget is re-enforced)."""
    _require_human(x_vokter_human_session)
    if not memory.unpin(mem_id):
        raise HTTPException(404, "no such memory")
    return {"ok": True, "id": mem_id, "pinned": False}


@router.delete("/api/memory/{mem_id}")
def memory_delete(mem_id: int, confirm: bool = False,
                  x_vokter_human_session: str | None = Header(default=None)):
    _require_human(x_vokter_human_session)          # token first, then the safety confirm gate
    enforce_http("memory.delete", mem_id, context=HUMAN, confirmed=confirm)
    if not memory.delete(mem_id):
        raise HTTPException(404, "no such memory")
    return {"ok": True, "id": mem_id}


@router.delete("/api/memory")
def memory_forget_all(confirm: bool = False,
                      x_vokter_human_session: str | None = Header(default=None)):
    _require_human(x_vokter_human_session)
    enforce_http("memory.purge", None, context=HUMAN, confirmed=confirm)
    removed = memory.forget_all()
    # A full wipe is a full wipe (SPEC §1): also purge restore points, or "forget everything" would leave
    # encrypted exports of the facts it claimed to erase — a backdoor defeating the strongest delete.
    purged = memory_export.purge_all()
    return {"ok": True, "forgotten": removed, "restore_points_purged": purged}


@router.post("/api/memory/suggest")
async def memory_suggest(item: SuggestIn,
                         x_vokter_human_session: str | None = Header(default=None)):
    """Phase 2b — PROPOSE durable facts noticed in the user's latest message. This
    NEVER stores: it returns candidates for the frontend to show as a confirm chip;
    only an explicit Guardar (POST /api/memory) writes anything. So "never remember
    without the user's OK" stays true by construction — this path has no write.

    Additive to the chat: the frontend calls it AFTER rendering the /api/ask answer,
    so /api/ask is untouched and no latency is added to the visible reply.

    Dedupe (a): drop anything already in memory. Dedupe (b) — facts the user already
    dismissed — lives in the frontend session only; it is deliberately NOT persisted
    here (persisting a dismissal would put a row in the memory table and break the
    invariant). Known limit: dismissals do not survive a restart, so a rejected fact
    can be re-proposed in a later session. Acceptable for now; if it nags in 2c, the
    fix is a SEPARATE dismissed-suggestions table (never touches `memory`)."""
    # C2a: this reads the human's own conversation turns to propose personal facts, so it is a
    # human-only surface — deny-by-default for any non-human caller (peer/MCP), like /api/ask's
    # memory injection. Without the human mark, propose nothing and never touch the thread.
    if not is_local_human_session(x_vokter_human_session):
        return {"suggestions": []}
    message = item.message.strip()
    if not message:
        return {"suggestions": []}
    message, _ = redact_secrets(message, memory.trigger_lang(message))   # input-edge redaction
    context = (_recent_user_context(item.conversation_id, message)
               if item.conversation_id else [])
    proposed = await memory.extract_candidate(message, context=context)
    # Map normalised content -> fact id, so a dedup hit can RECORD the restatement as a 1:N mention
    # instead of dropping it silently (SPEC §1): a fact said again in THIS conversation gains a
    # provenance row for this turn, so a later "forget facts learned only here" counts honestly.
    # Invisible metadata — no new fact, no re-confirm, the proposal behaviour is unchanged.
    existing = {_norm(m["content"]): m["id"] for m in memory.list_all()}
    src_seq = (memory.originating_user_seq(item.conversation_id, message)
               if item.conversation_id else None)
    suggestions = []
    for f in proposed:
        mid = existing.get(_norm(f))
        if mid is None:
            suggestions.append(f)                     # genuinely new → propose it
        elif item.conversation_id and src_seq is not None:
            # Dedup hit. record_mention attaches ONLY to an already-'conversation' fact (decision a),
            # so a 'user'/'unknown' fact keeps its origin and zero mentions. Human-gated above.
            memory.record_mention(mid, item.conversation_id, src_seq)
    return {"suggestions": suggestions}


# --- Phase A: the person-entity layer as a user-visible, CORRECTABLE view ----------------
# All human-only (same P2 gate as the rest of memory), loopback, deny-by-default.

class MergeIn(BaseModel):
    from_id: int          # the duplicate node to fold away
    into_id: int          # the node to keep


@router.get("/api/memory/entities")
def entities_list(x_vokter_human_session: str | None = Header(default=None)):
    """People Vokter has linked across your facts — each with its aliases and connected
    facts (suppressed ones flagged). The transparency + correction surface for Phase A."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        return {"entities": entities.list_entities(db)}


@router.post("/api/memory/entities/{entity_id}/unlink/{mem_id}")
def entity_unlink(entity_id: int, mem_id: int,
                  x_vokter_human_session: str | None = Header(default=None)):
    """'This fact isn't about this person' — suppress one link. Sticks across reindex; the
    fact and all its other links are untouched."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        if not entities.unlink_fact(db, entity_id, mem_id):
            raise HTTPException(404, "no such link")
    return {"ok": True, "entity_id": entity_id, "memory_id": mem_id, "suppressed": True}


@router.post("/api/memory/entities/merge")
def entity_merge(item: MergeIn, x_vokter_human_session: str | None = Header(default=None)):
    """Two surface forms of the SAME person → one node (e.g. 'Em' into 'Emma'). Splitting a
    wrongly-merged node is Phase C (needs per-fact disambiguation); unlink is the workaround."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        if not entities.merge_entities(db, item.from_id, item.into_id):
            raise HTTPException(400, "bad merge (unknown id or self-merge)")
    return {"ok": True, "merged_into": item.into_id}
