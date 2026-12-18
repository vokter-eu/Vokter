"""Phase 1 — personal memory (explicit, `told`).

Facts the user asks Vokter to remember, stored in the SAME encrypted DB (sqlcipher,
keychain-backed key). Never leaves the device; fully user-visible/editable/deletable.

Phase 1 scope: EXPLICIT saves only ("remember that ...") and the review window.
No chat injection yet (that is 1b), no learning-from-conversation (that is Phase 2),
no similarity retrieval (Phase 1 includes ALL facts, so no embeddings are computed).
"""
import json
import re
import time
from contextlib import closing

import numpy as np

from config import (CORE_BUDGET_TOKENS, KW_ONLY_MIN_COVERAGE, MEMORY_MIN_SCORE,
                    MEMORY_REL_MARGIN, MEMORY_TOP_K)
import entities
from db import get_db
from embedding import pack_embedding, unpack_embedding
from engine import get_engine, ChatRequest
from fts import query_coverage, to_match_query
from rag import embed, rrf

# Explicit, predictable triggers — NOT fuzzy NLP. The user always knows when a
# save happens (Vokter confirms), and can see/delete it in the review window.
_ES_PREFIXES = (
    "recuérdame que ", "recuerdame que ", "recuérdame: ", "recuerdame: ",
    "recuerda que ", "apunta que ", "no olvides que ",
)
_EN_PREFIXES = (
    "remember that ", "remember: ", "note that ", "keep in mind that ",
)
_PREFIXES = _ES_PREFIXES + _EN_PREFIXES


def parse_remember(text: str) -> str | None:
    """If `text` is an explicit 'remember ...' command, return the fact (verbatim,
    original case), else None. Trailing punctuation is trimmed."""
    stripped = text.strip()
    low = stripped.lower()
    for p in _PREFIXES:
        if low.startswith(p):
            fact = stripped[len(p):].strip().rstrip(".!").strip()
            return fact or None
    return None


def trigger_lang(text: str) -> str:
    """'es' or 'en' — so Vokter confirms in the language you asked in."""
    low = text.strip().lower()
    return "es" if any(low.startswith(p) for p in _ES_PREFIXES) else "en"


# --- Direction A / A1: "core" (identity) facts — the ones ALWAYS injected -------------
# A deliberately NARROW class of durable identity signals: own name, health/allergies, and
# family/relationships. Everything else (favourite colour, team, one-off likes) is core=0 and
# reaches the prompt ONLY when relevant — retiring the old dump-all.
#
# Require IDENTITY-SHAPED phrasing, not just a family/health word appearing anywhere. The old
# matcher flagged a bare stem in any sentence, so "my brother recommended this restaurant",
# "the wife of the CEO", "a family recipe" all became always-on forever (measured: ~37% of the
# core block was this noise). We now demand first-person / possessive framing:
#   * name   — self-naming only ("my name is", "me llamo"), NOT "the band's name is".
#   * health — first-person condition (see _is_health), NOT "diabetic-friendly recipe".
#   * family — a possessive ("my/mi + relation") or "I have <relation>", so "my daughter Emma"
#              qualifies but "my brother recommended…" still does (a possessive about an ACTION
#              is a residual false positive — cheap, and the budget demotes it if never relevant).
# A false negative stays cheap: the fact is still core=0-retrieved when relevant. Bilingual
# (en+es) to match the extractor, which writes in the user's language.
_NAME_RE = re.compile(
    r"\b(?:my name is|i(?:'m| am) called|me llamo|mi nombre es|nos llamamos)\b",
    re.IGNORECASE | re.UNICODE)
_FAMILY_POSS_RE = re.compile(
    r"\b(?:my|our)\s+(?:husband|wife|spouse|daughter|daughters|son|sons|brother|sister|"
    r"mother|father|mom|mum|dad|parent|parents|sibling|siblings|grandmother|grandfather|"
    r"grandma|grandpa|fianc\w+|girlfriend|boyfriend|partner|kid|kids|child|children|"
    r"niece|nephew)\b"
    r"|\b(?:mi|mis|nuestr[oa]s?)\s+(?:esposa|esposo|marido|mujer|hija|hijo|hijos|hijas|"
    r"hermano|hermana|hermanos|hermanas|madre|padre|mamá|papá|abuel[oa]s?|pareja|novia|"
    r"novio|sobrin[oa]s?|niet[oa]s?|prim[oa]s?|tí[oa]s?|prometid[oa])\b",
    re.IGNORECASE | re.UNICODE)
_FAMILY_HAVE_RE = re.compile(
    r"\bi have (?:a |an |one |two |three |four |\d+ )?(?:son|sons|daughter|daughters|"
    r"child|children|kid|kids|brother|brothers|sister|sisters|siblings)\b"
    r"|\btengo (?:un |una |dos |tres |cuatro |\d+ )?(?:hij[oa]s?|herman[oa]s?)\b",
    re.IGNORECASE | re.UNICODE)
_MARRIAGE_RE = re.compile(
    r"\b(?:i(?:'m| am)|we(?:'re| are)) (?:married|engaged|getting married)\b"
    r"|\bnos casamos\b|\bestoy (?:casad|prometid)",
    re.IGNORECASE | re.UNICODE)


def _is_core(content: str) -> bool:
    """True when a fact is an identity fact (name / health / family) → always injected.
    Identity-shaped phrasing required (see the classifiers above); health via _is_health."""
    return bool(
        _is_health(content)
        or _NAME_RE.search(content)
        or _FAMILY_POSS_RE.search(content)
        or _FAMILY_HAVE_RE.search(content)
        or _MARRIAGE_RE.search(content)
    )


# --- Core-budget cap: health is the ONE always-on category EXEMPT from the budget --------
# Health/allergy facts are safety-critical and must NEVER be demoted, so they are the only
# always-on facts the token budget can't touch. That makes this the UNCAPPED path, so its
# PRECISION matters more than its recall: an over-included health fact sits in the prompt
# forever, uncleanable. Hence first-person, condition-shaped phrasing only — "I'm allergic
# to X" / "tengo diabetes", NOT a bare "allerg"/"diabet" appearing anywhere ("diabetic-
# friendly recipe" must NOT qualify). A genuine health fact this misses is cheap: it is
# still `core` via _is_core and still retrieved on relevance — it just isn't budget-exempt.
_HEALTH_RE = re.compile(
    r"\bi(?:'m| am) (?:allergic|asthmatic|diabetic|coeliac|celiac|epileptic|hypertensive|"
    r"lactose[- ]intolerant|intolerant to)(?!-?friendly)\b"
    r"|\bi have (?:asthma|diabetes|coeliac|celiac|epilepsy|hypertension|high blood pressure|"
    r"an? (?:allergy|intolerance)|allergies)\b"
    r"|\bsoy (?:alérgic|asmátic|diabétic|celíac|hipertens|epilépt|intoleran)"
    r"|\btengo (?:asma|diabetes|epilepsia|hipertensión|una? alergia|alergias|"
    r"celiaqu|intolerancia)",
    re.IGNORECASE | re.UNICODE,
)


def _is_health(content: str) -> bool:
    """True for a first-person health/allergy fact — the budget-EXEMPT, never-demoted class."""
    return bool(_HEALTH_RE.search(content))


def _est_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) — matches the budget-sizing measurement. Only
    used to bound the always-on block; approximate is fine (the budget has ample headroom)."""
    return max(1, len(text) // 4)


def enforce_core_budget() -> list[dict]:
    """Bound the ALWAYS-ON block: if the non-health, non-pinned core pool exceeds
    CORE_BUDGET_TOKENS, demote the OLDEST identity facts (created_at) to core=0 until it fits.
    Demotion is core=1 → core=0: the fact is NOT deleted and stays retrievable via Direction A
    when a message is relevant — it just stops being unconditionally injected. Health/allergy
    and user-pinned facts are EXEMPT (never counted, never demoted). Idempotent. Returns the
    facts demoted THIS call (for the UI's transparent 'moved from always-on' note)."""
    demoted: list[dict] = []
    with closing(get_db()) as db:
        # newest first → keep the most recent within budget, demote the oldest overflow
        rows = db.execute(
            "SELECT id, content FROM memory "
            "WHERE core=1 AND health=0 AND pinned=0 "
            "ORDER BY created_at DESC, id DESC"
        ).fetchall()
        used = 0
        for mid, content in rows:
            t = _est_tokens(content)
            if used + t <= CORE_BUDGET_TOKENS:
                used += t
            else:
                db.execute("UPDATE memory SET core=0 WHERE id=?", (mid,))
                demoted.append({"id": mid, "content": content})
        if demoted:
            db.commit()
    return demoted


def budget_status() -> dict:
    """The always-on budget as the UI shows it: {limit, used}. `used` is summed server-side
    over the SAME pool the cap enforces (core=1, non-health, non-pinned) with the SAME
    _est_tokens, so the meter can never drift from real enforcement. Health/pinned are exempt,
    so they are not counted here (they don't consume the budget)."""
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT content FROM memory WHERE core=1 AND health=0 AND pinned=0"
        ).fetchall()
    return {"limit": CORE_BUDGET_TOKENS, "used": sum(_est_tokens(r[0]) for r in rows)}


def pin(mem_id: int) -> bool:
    """User pins a fact as always-on. Sets pinned=1 AND core=1, so it is unconditionally
    injected and EXEMPT from the budget — the escape hatch for anything the user wants kept
    always-on regardless of age. Returns False if the id doesn't exist."""
    with closing(get_db()) as db:
        cur = db.execute("UPDATE memory SET pinned=1, core=1 WHERE id=?", (mem_id,))
        db.commit()
        return cur.rowcount > 0


def unpin(mem_id: int) -> bool:
    """Un-pin: the fact re-competes in the budget. core reverts to its classified value
    (identity/health → still core, else demoted to relevance-only), then the budget is
    re-enforced. Returns False if the id doesn't exist."""
    with closing(get_db()) as db:
        row = db.execute("SELECT content, health FROM memory WHERE id=?", (mem_id,)).fetchone()
        if not row:
            return False
        content, health = row
        core = 1 if (_is_core(content) or health) else 0
        db.execute("UPDATE memory SET pinned=0, core=? WHERE id=?", (core, mem_id))
        db.commit()
    enforce_core_budget()
    return True


# Shared wording for the memory system-prompt block, so the always-on dump (system_block,
# kept for the eval BEFORE baseline) and the query-aware relevant_block render identically.
#
# The trailing "how to use this list" rules are a MODEL-AGNOSTIC anti-confabulation guard, not a
# patch for one model. Measured cause: when this block is present, a weak chat model (e.g. the
# ultralight tier) can be PRIMED by it — on a question NONE of the facts answers, it stops
# declining ("I don't know") and instead invents a confident personal detail (a fabricated car,
# university, phone number), or over-surfaces an unrelated real fact it was NOT asked for. With
# an empty block the same model declines correctly, so the block itself is the trigger. Retrieval
# cannot cleanly stop injecting here (the no-answer distractors share bge-m3's score band with the
# hardest true positives — an absolute/relative floor can't separate them), so the durable fix is
# these generation-layer rules. They are a general PRINCIPLE — use only what's relevant, never
# invent, don't over-share — so a stronger future model inherits the same guarantee. Every model
# swap must re-verify this behaviourally (see docs/MODEL_MAINTENANCE.md §2 + the no-answer cases in
# tests/memory_precision_eval.py). Wording stays "use only when relevant" (not "always use these"),
# because a forceful phrasing makes a small model blurt the whole list into a plain greeting.
def _render_block(lines: str) -> str:
    return (
        "\n\nThings the user has told you about themselves (personal, private to this chat), "
        "for you to draw on ONLY when they help answer what the user actually asked:\n"
        f"{lines}\n"
        "How to use this list: use only the item(s) that directly answer the user's message, and "
        "do not bring up the others. If none of them is relevant to what the user asked, answer "
        "normally and do not refer to this list at all. If the user asks for a personal detail "
        "that is NOT written above, tell them plainly that you don't have that information — never "
        "invent or guess it. Do not substitute a DIFFERENT kind of detail as if it were the answer: "
        "if they ask for one thing (say, a phone number) and the list only holds another (say, a "
        "library or account number, or an address), that is NOT the answer — say you don't have the "
        "specific thing they asked for, and do not read out the other detail. These are things the "
        "USER TOLD YOU, not documents — never attribute them to a named document, file, or source; "
        "only cite a document when its text is actually given to you in the message."
    )


# Phase A — the render for an EXPLICIT "what do I know about X" query. This is a SEPARATE
# block from _render_block ON PURPOSE: _render_block's "use only the item(s) that directly
# answer… do not bring up the others" is load-bearing ANTI-CONFABULATION wording on the
# default conversational path (a weak model primed by the memory list otherwise over-shares
# or invents) and must stay unchanged. But that same "use only the relevant subset" rule
# FIGHTS the entity-query goal: here the user explicitly asked for EVERYTHING about a person,
# so a model that lists only a subset (measured: qwen2.5:3b dropped a fact) is wrong. So this
# block FLIPS to "list ALL of these" — while keeping the other half of the guard intact: do
# NOT invent anything not listed (the confabulation ban is preserved, only the omission rule
# is reversed). Reached ONLY via the strictly-gated entity branch in relevant_block.
def _render_entity_block(name: str, lines: str, connections: list[str] | None = None) -> str:
    # Phase B: a typed-connection summary (child-of/parent-of/attends/lives-in/works-at),
    # when present, is shown FIRST as a concise structured header — the "Emma is your
    # daughter, attends Oakwood" the entity query is meant to surface. It is DERIVED from the
    # same facts below (grounded), so it adds structure, not new claims; the invent-nothing
    # rule still binds. Empty → omitted, and the block reads exactly as before.
    conn_block = ""
    if connections:
        conn_block = ("Known connections:\n"
                      + "\n".join(f"- {c}" for c in connections) + "\n\n")
    return (
        f"\n\nThe user asked what you know about {name}. Below is EVERYTHING you have been "
        f"told about them (personal, private to this chat). List ALL of these facts in your "
        f"answer — do not omit any of them:\n"
        f"{conn_block}{lines}\n"
        f"Use ONLY the facts written above: do not invent, guess, or add any detail about "
        f"{name} that is not in this list, and if something isn't here, say you don't have it "
        f"rather than making it up. These are things the USER TOLD YOU, not documents — never "
        f"attribute them to a named document, file, or source."
    )


def add(content: str, source: str = "told", confidence: float = 1.0, *,
        origin: str = "unknown", src_conv_id: str | None = None,
        src_seq: int | None = None) -> dict:
    """Store a fact. Returns the created row. `content` is stored VERBATIM so the
    user sees exactly what was saved. `confidence` < 1 marks a Phase-2 'learned'
    fact for scrutiny in the review window — it is a display marker, NEVER a gate
    on injection (a stored fact was confirmed by the user, so it counts fully).

    Provenance (SPEC §1): `origin` is a total enum — conversation | user | unknown |
    source-deleted. The INVARIANT `origin='conversation' ⟺ ≥1 memory_provenance row`
    is held here: an `origin='conversation'` add MUST carry a real (src_conv_id, src_seq)
    — the seq of the originating USER turn — and writes the fact + its first mention in
    ONE transaction. There is no placeholder seq: a path that can't name a real turn is
    not a 'conversation' fact (it stays 'unknown'), rather than a 'conversation' fact with
    a fabricated source. `user` (UI add) and `unknown` carry zero mention rows."""
    content = content.strip()
    now = time.time()
    health = 1 if _is_health(content) else 0
    core = 1 if (_is_core(content) or health) else 0   # health is always core (always-on)
    if origin == "conversation" and (src_conv_id is None or src_seq is None):
        # Guard the biconditional at the source: never label a fact 'conversation' without a real
        # mention to back it. A caller that lacks the turn should pass origin='unknown'.
        raise ValueError("origin='conversation' requires src_conv_id and src_seq (SPEC §1 invariant)")
    with closing(get_db()) as db:
        cur = db.execute(
            "INSERT INTO memory(content, source, created_at, core, health, confidence, origin) "
            "VALUES(?,?,?,?,?,?,?)",
            (content, source, now, core, health, confidence, origin),
        )
        new_id = cur.lastrowid
        if origin == "conversation":
            # Same transaction as the fact — the invariant can never be observed broken. This is the
            # ORIGINATING mention (is_origin=1): the turn that created the fact, written by this rule at
            # creation, never by the model-fed dedup. The forget path keys "learned only here" off this
            # row alone (SPEC §1), so a noisy dedup key can never make forget under-delete.
            db.execute(
                "INSERT OR IGNORE INTO memory_provenance(memory_id, src_conv_id, src_seq, is_origin) "
                "VALUES(?,?,?,1)",
                (new_id, src_conv_id, src_seq),
            )
        db.commit()
    # A new core fact may push the always-on pool over budget → demote the oldest (never this
    # newest one, never health/pinned). Cheap + idempotent.
    demoted = enforce_core_budget()
    # Phase A: re-link the entity index so this fact joins any person it names (and a person
    # it INTRODUCES links to the facts already stored). Deterministic, no model, no re-embed.
    with closing(get_db()) as db:
        entities.reindex(db)
    # The AFTER-INSERT trigger indexes the fact in memory_fts immediately (keyword-
    # retrievable at once). `embedding` is left NULL; embed_pending() computes the vector
    # in the background — scheduled fire-and-forget by the async caller (memory_add / ask).
    return {"id": new_id, "content": content, "source": source, "created_at": now,
            "core": core, "health": health, "pinned": 0, "confidence": confidence,
            "origin": origin, "demoted": demoted}


def originating_user_seq(conv_id: str, content: str) -> int | None:
    """The `seq` of the HUMAN user turn whose content is `content` in `conv_id` — the turn that
    stated a fact, used as provenance for a restatement (SPEC §1). Latest match wins; None if not
    found. `human_owned=1` scoped so a peer turn can never be cited (oracle-safe)."""
    with closing(get_db()) as db:
        row = db.execute(
            "SELECT seq FROM conversations WHERE conv_id=? AND role='user' AND content=? "
            "AND human_owned=1 ORDER BY seq DESC LIMIT 1",
            (conv_id, content),
        ).fetchone()
    return row[0] if row else None


def record_mention(mem_id: int, src_conv_id: str, src_seq: int) -> bool:
    """Record that an EXISTING fact was restated in another conversation turn — the 1:N
    mention the dedup used to drop silently (SPEC §1). Invisible metadata: no new fact, no
    new confirmation, the user-facing proposal behaviour is unchanged. Returns True if a
    mention row was written.

    DECISION (a) — attach ONLY to a fact already `origin='conversation'`. A `user`/`unknown`
    fact keeps its origin and its zero mention rows, so (i) the biconditional holds without
    silently flipping `user → conversation`, and (ii) "you added this directly" stays true.
    The only thing dropped is the signal that a user-added fact was ALSO said in chat, which
    does not affect deletion honesty. (Promoting user→conversation is the alternative; this is
    a product call — see the spec note.) CALLER MUST be human-gated: a peer restating a fact
    must neither read memory nor write a mention."""
    with closing(get_db()) as db:
        row = db.execute("SELECT origin FROM memory WHERE id=?", (mem_id,)).fetchone()
        if row is None or row[0] != "conversation":
            return False
        # A RESTATEMENT (is_origin=0): this fact was said again, matched to an existing row by the
        # `_norm` dedup key (memory_suggest). Restatements are NOT consulted by the forget "learned
        # only here" decision — only the is_origin=1 originating row is — so a false `_norm` collision
        # that writes a spurious restatement here can never cause a Y-only fact to survive a forget-Y
        # (SPEC §1, over-merge → under-forget is structurally excluded). It stays honest metadata.
        cur = db.execute(
            "INSERT OR IGNORE INTO memory_provenance(memory_id, src_conv_id, src_seq, is_origin) "
            "VALUES(?,?,?,0)",
            (mem_id, src_conv_id, src_seq),
        )
        db.commit()
        return cur.rowcount > 0


def exclusive_delete_set(db, conv_id: str) -> list[int]:
    """The "also forget" delete set (SPEC §1, pinned 2026-12-17): facts with an is_origin=1 row in
    `conv_id` AND NO memory_provenance row in any OTHER conversation. A fact anchored here but restated
    in a conversation the user is KEEPING is excluded — it stays alive (and re-homes), honouring
    decision 1 and the dialog's "facts you also mentioned elsewhere are kept". EXCLUSIVE means exclusive,
    not anchored: delete-by-anchor alone would kill a fact live elsewhere."""
    return [r[0] for r in db.execute(
        "SELECT p.memory_id FROM memory_provenance p "
        "WHERE p.src_conv_id=? AND p.is_origin=1 "
        "  AND NOT EXISTS (SELECT 1 FROM memory_provenance q "
        "                   WHERE q.memory_id=p.memory_id AND q.src_conv_id<>?)",
        (conv_id, conv_id)).fetchall()]


def rows_for_export(db, mem_ids: list[int]) -> tuple[list, list]:
    """Full `memory` rows + their `memory_provenance` rows for the restore point (SPEC §1) — read BEFORE
    the delete so the targeted export holds exactly what is about to be removed. Returns (facts, prov)."""
    if not mem_ids:
        return [], []
    marks = ",".join("?" * len(mem_ids))
    facts = db.execute(
        f"SELECT id, content, source, created_at, core, health, pinned, confidence, origin "
        f"FROM memory WHERE id IN ({marks})", mem_ids).fetchall()
    prov = db.execute(
        f"SELECT memory_id, src_conv_id, src_seq, is_origin FROM memory_provenance "
        f"WHERE memory_id IN ({marks})", mem_ids).fetchall()
    return facts, prov


def forget_conversation_provenance(db, conv_id: str) -> None:
    """Tombstone side of deleting conversation `conv_id` (SPEC §1, HALF 2). Runs in the CALLER's open
    transaction so the whole conversation-delete is ATOMIC — a crash mid-way rolls back, never leaving a
    fact anchored-nowhere-yet-'conversation'. Non-destructive to facts (this is the default KEEP path;
    the opt-in "also forget" DELETE is a separate branch).

    Three steps, in order:
      1. RE-HOME — a surviving fact that loses its is_origin=1 anchor (its creating turn was in `conv_id`)
         gets the EARLIEST surviving mention promoted to the anchor, so it stays reachable by the forget
         query. "Earliest" is a TOTAL order — (conversations.ts, src_conv_id, src_seq) — so the pick is
         fully deterministic (ts is the turn time; (conv_id, seq) uniquely identifies a turn → no ties).
         is_origin is an INTERNAL forget-mechanism flag; re-homing it does NOT claim the fact was learned
         at the new conversation (the "why" rendering lists mentions, it makes no origin claim).
      2. Drop THIS conversation's mention rows.
      3. TOMBSTONE — any conversation fact left with no mention at all flips to 'source-deleted' (the
         last-source-gone case; a fact learned here and never restated lands here, correctly: no
         conversation remains where it was said, so only Settings → Memory can delete it now)."""
    # Facts whose anchor lives in this conversation (they will lose it in step 2).
    losing = [r[0] for r in db.execute(
        "SELECT memory_id FROM memory_provenance WHERE src_conv_id=? AND is_origin=1", (conv_id,)
    ).fetchall()]
    # Step 2 first (drop this conversation's mentions), so step 1 re-homes only onto SURVIVING rows.
    db.execute("DELETE FROM memory_provenance WHERE src_conv_id=?", (conv_id,))
    # Step 1 (re-home) — for each fact that just lost its anchor but still has a mention elsewhere.
    for mid in losing:
        row = db.execute(
            "SELECT p.src_conv_id, p.src_seq FROM memory_provenance p "
            "JOIN conversations c ON c.conv_id=p.src_conv_id AND c.seq=p.src_seq AND c.human_owned=1 "
            "WHERE p.memory_id=? "
            "ORDER BY c.ts ASC, p.src_conv_id ASC, p.src_seq ASC LIMIT 1", (mid,)
        ).fetchone()
        if row is not None:
            db.execute(
                "UPDATE memory_provenance SET is_origin=1 WHERE memory_id=? AND src_conv_id=? AND src_seq=?",
                (mid, row[0], row[1]))
    # Step 3 (tombstone) — a conversation fact with no mention left is honestly 'source-deleted'.
    db.execute(
        "UPDATE memory SET origin='source-deleted' WHERE origin='conversation' "
        "AND NOT EXISTS (SELECT 1 FROM memory_provenance p WHERE p.memory_id=memory.id)")


def list_all() -> list[dict]:
    """Every fact Vokter holds, newest first — the whole of what it knows about you."""
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT id, content, source, created_at, confidence, core, health, pinned, origin FROM memory"
            " ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [{"id": r[0], "content": r[1], "source": r[2], "created_at": r[3],
             "confidence": r[4], "core": r[5], "health": r[6], "pinned": r[7],
             "origin": r[8]} for r in rows]


def edit(mem_id: int, content: str) -> bool:
    """Correct a fact. Returns False if the id doesn't exist. Re-classifies core (the new
    text may change identity status) and NULLs the embedding so embed_pending re-embeds the
    corrected text; the AFTER-UPDATE trigger re-syncs memory_fts to the new content."""
    content = content.strip()
    health = 1 if _is_health(content) else 0
    core = 1 if (_is_core(content) or health) else 0
    with closing(get_db()) as db:
        # pinned is preserved (a user pin survives an edit); health/core re-derive from text.
        cur = db.execute("UPDATE memory SET content=?, core=?, health=?, embedding=NULL WHERE id=?",
                         (content, core, health, mem_id))
        db.commit()
        ok = cur.rowcount > 0
    if ok:
        enforce_core_budget()
        with closing(get_db()) as db:   # Phase A: re-link — the edited text may name someone new
            entities.reindex(db)
    return ok


def delete(mem_id: int) -> bool:
    """Forget one fact. Returns False if the id doesn't exist."""
    with closing(get_db()) as db:
        cur = db.execute("DELETE FROM memory WHERE id=?", (mem_id,))
        db.commit()
        ok = cur.rowcount > 0
    if ok:
        # The link rows cascade with the fact (FK ON DELETE CASCADE); reindex GCs any entity
        # left with no facts so the entity layer never shows a ghost person.
        with closing(get_db()) as db:
            entities.reindex(db)
    return ok


def system_block() -> str:
    """Phase 1b — the memory as a SYSTEM-prompt section, ALWAYS the whole of it
    (Phase 1 has no similarity retrieval; every fact is included). Returns "" when
    there are no facts, so a memory-less Vokter builds a system prompt BYTE-IDENTICAL
    to Phase 0 — memory can only ever add, never alter the baseline.

    This block reaches ONLY the local human session — never an agent-to-agent / A2A /
    Nostr / MCP caller. That invariant is not promised here, it is ENFORCED at the one
    point that can keep it: chat.build_chat_system appends this block only when
    chat.is_local_human_session(request) is true (deny-by-default; internal callers
    don't hold the per-launch human-session token). See
    docs/threat-model-prompt-injection.md §7-8. (A previous comment here *asserted*
    "never in A2A" without enforcing it — a promise with no test is worse than none.)

    Wording is deliberately gentle: 'refer to these when relevant, don't recite them
    unprompted'. A forceful 'always use these facts' makes a small local model blurt
    the list into a plain greeting and breaks natural conversation.
    """
    facts = list_all()
    if not facts:
        return ""
    lines = "\n".join(f"- {f['content']}" for f in facts)
    return _render_block(lines)


def has_facts() -> bool:
    """Cheap existence check — does the store hold ANY fact? Used for the fail-closed
    `memory_withheld` signal without materialising or ranking the whole memory."""
    with closing(get_db()) as db:
        return db.execute("SELECT EXISTS(SELECT 1 FROM memory)").fetchone()[0] == 1


async def _rank_relevant(query: str, noncore: list[tuple]) -> list[int]:
    """Rank NON-core facts against `query` (hybrid vector + FTS, RRF-fused) and return up
    to MEMORY_TOP_K ids. A candidate is eligible if it clears the (possibly relative) vector
    floor OR is a keyword hit that COVERS enough of the query (the precision gates below —
    both no-ops at their default settings). Core facts are handled separately (always
    injected), so they are excluded here.

    `noncore` rows are (id, content, embedding)."""
    if not noncore:
        return []
    ncids = {cid for cid, _c, _e in noncore}
    content_by_id = {cid: content for cid, content, _e in noncore}

    # vector arm — cosine of the query to each embedded non-core fact
    vec_ranked: list[int] = []
    sim_by_id: dict[int, float] = {}
    qn = 0.0
    try:
        q = np.asarray(await embed(query), dtype=np.float32)
        qn = float(np.linalg.norm(q))
    except Exception:
        qn = 0.0                      # engine down → lean on the keyword arm alone
    if qn:
        dim = q.shape[0]
        ids, vecs = [], []
        for cid, _content, emb in noncore:
            v = unpack_embedding(emb)
            if v is not None and v.shape[0] == dim:
                ids.append(cid)
                vecs.append(v)
        if vecs:
            matrix = np.vstack(vecs)
            sims = (matrix @ q) / (np.linalg.norm(matrix, axis=1) * qn + 1e-12)
            order = np.argsort(-sims)[: MEMORY_TOP_K * 4]
            vec_ranked = [ids[i] for i in order]
            sim_by_id = {ids[i]: float(sims[i]) for i in order}

    # keyword arm — FTS5 over the sanitised query, restricted to non-core rows
    kw_ranked: list[int] = []
    match = to_match_query(query)
    if match:
        with closing(get_db()) as db:
            try:
                kw = db.execute(
                    "SELECT rowid FROM memory_fts WHERE memory_fts MATCH ? "
                    "ORDER BY rank LIMIT ?", (match, MEMORY_TOP_K * 4)
                ).fetchall()
                kw_ranked = [r[0] for r in kw if r[0] in ncids]
            except Exception:
                kw_ranked = []

    scores = rrf(vec_ranked, kw_ranked)
    if not scores:
        return []
    kw_set = set(kw_ranked)
    # Per-query RELATIVE floor: on a query with a clear winner, drop vector candidates whose
    # cosine is > MEMORY_REL_MARGIN below the best eligible cosine (the leaks sit just over the
    # absolute floor but well below the real answer). Floored at MEMORY_MIN_SCORE, and a query
    # whose own best fact is weak keeps the low floor (its top anchors the margin low). Off (=
    # absolute floor only) when MEMORY_REL_MARGIN <= 0.
    top_sim = max((s for s in sim_by_id.values() if s >= MEMORY_MIN_SCORE), default=0.0)
    vec_floor = max(MEMORY_MIN_SCORE, top_sim - MEMORY_REL_MARGIN) if MEMORY_REL_MARGIN > 0 else MEMORY_MIN_SCORE
    # Eligibility gate (relevance gate preserved — this only ever TIGHTENS, never loosens):
    #   * vector-supported (cosine ≥ the — possibly relative — floor) → eligible;
    #   * keyword-only (a hit whose cosine is below the floor) → eligible ONLY if it covers
    #     at least KW_ONLY_MIN_COVERAGE of the query's content tokens (exact-term recall:
    #     an id/name/year query IS its content tokens, so the right fact covers ~all of them).
    eligible = []
    for cid in scores:
        if sim_by_id.get(cid, 0.0) >= vec_floor:
            eligible.append(cid)
        elif cid in kw_set and query_coverage(query, content_by_id.get(cid, "")) >= KW_ONLY_MIN_COVERAGE:
            eligible.append(cid)
    if not eligible:
        return []
    eligible.sort(key=lambda cid: scores[cid], reverse=True)
    return eligible[:MEMORY_TOP_K]


async def relevant_block(query: str) -> str:
    """Direction A / A1 — the query-aware replacement for system_block()'s dump-all.

    Injects CORE (identity) facts always + up to MEMORY_TOP_K facts RELEVANT to `query`
    (hybrid vector+FTS, RRF-fused, gated by the semantic floor OR a keyword hit). Bounded —
    NEVER the whole store. Same "" -when-empty and wording contract as system_block, and the
    SAME P2 guarantee: chat.build_chat_system calls it only for the local human session, so
    it never reaches an A2A/MCP/peer caller. An off-topic message pulls in no non-core fact,
    so a bare greeting still injects nothing beyond the (usually few) core identity facts."""
    with closing(get_db()) as db:
        # Phase A — entity-gather, STRICTLY gated. Fires ONLY when the message is an explicit
        # "what do I know about X" / "qué sabes de X" (entities.parse_entity_query) AND X
        # resolves to a known person with linked facts. In that one case we return ALL facts
        # connected to that person, deliberately BYPASSING the similarity/margin
        # gate (the user asked for everything about them). Every other message → `gathered` is
        # None and control falls through to the UNCHANGED hybrid+gated path below, so the
        # default conversational path is byte-identical to before and the precision gates
        # (margin 0.05 / kw-coverage 1.0) are never bypassed outside this explicit intent.
        entity_hit = entities.entity_query_facts(db, query)
        rows = db.execute("SELECT id, content, core, embedding FROM memory").fetchall()
    if entity_hit is not None:
        # Return ONLY the facts connected to the asked-about person, rendered with the
        # list-ALL instruction (_render_entity_block). We do NOT prepend the usual always-on
        # core block here: core includes OTHER identity facts (the user's own name/allergy,
        # "my son Leo…") that are noise in a focused "what do I know about Emma". Emma's own
        # identity facts already appear in `gathered` (reindex links the facts that name her,
        # core or not), so nothing about her is lost.
        name, gathered, connections = entity_hit
        return _render_entity_block(name, "\n".join(f"- {c}" for c in gathered), connections)
    if not rows:
        return ""
    content_by_id = {cid: content for cid, content, _core, _emb in rows}
    core_ids = [cid for cid, _content, core, _emb in rows if core]
    noncore = [(cid, content, emb) for cid, content, core, emb in rows if not core]

    picked = await _rank_relevant(query, noncore)
    ordered = core_ids + picked                      # core first, then relevant preferences
    if not ordered:
        return ""
    lines = "\n".join(f"- {content_by_id[cid]}" for cid in ordered)
    return _render_block(lines)


# --- Phase 2 (learn from conversation) — DETECTION ONLY -----------------------
# extract_candidate() PROPOSES facts it notices in chat; it NEVER stores. Nothing
# enters the memory table until the user clicks Guardar (that path is add()). So
# "never remember without the user's OK" holds BY CONSTRUCTION: a candidate lives
# only in the response/frontend, never on disk, and so can never reach
# system_block() (1b). Deterministic (temperature=0) and JSON-only; on any doubt
# it returns [] — proposing nothing beats proposing noise.
#
# Fabricated facts are as trust-eroding as 1b's false citations. llama3.2:3b, on a
# message that closely matches an example, echoes the OTHER examples' content as if
# the user had said it (measured: 6/6 runs invented "Vive en Madrid" from a Madrid
# example — it is NOT deterministic at temp 0 on CPU). Two structural defences,
# both measured over N runs (fiction examples + post-filter → 0 bleed, 0 trap
# noise, recall unchanged):
#   1) example CONTENT is made-up (Zolbria, Klemtar…) so an echo can never be a
#      real user fact — and cannot collide with a legitimate answer;
#   2) _drop_example_echoes() deletes any output carrying an example-only token,
#      turning "0/6 this run" into a HARD zero that does not rely on model luck.

_EXTRACT_SYSTEM = (
    "You watch a chat and note DURABLE personal facts the user reveals about "
    "THEMSELVES — things worth remembering for months. Read the conversation but "
    "focus on the user's LAST message; earlier lines are only context to resolve "
    "references (a name, 'she', 'there').\n"
    "Return STRICT JSON: {\"facts\": [\"...\", ...]} — short third-person facts, "
    "or {\"facts\": []} when the last message reveals none.\n"
    "DO note: where they live, their job or studies, health conditions and "
    "allergies, family and relationships, lasting likes/dislikes, important "
    "recurring dates.\n"
    "Do NOT note: greetings, questions, how they feel right now (tired, hungry, "
    "bored), one-off plans or errands, opinions about the world/weather/sports, or "
    "anything that is not a lasting fact about this person.\n"
    "Write each fact in the SAME LANGUAGE as the user's last message. Keep "
    "relationships explicit ('His daughter Nomi is 6', not 'Nomi is 6'). Split "
    "distinct facts into separate items.\n"
    "The examples below use MADE-UP names to show FORMAT only — never copy their "
    "content into a real answer.\n"
    "Examples:\n"
    "  U: me mudé a Zolbria y trabajo en Klemtar -> {\"facts\":[\"Vive en Zolbria\","
    "\"Trabaja en Klemtar\"]}\n"
    "  U: I'm allergic to quixel -> {\"facts\":[\"Allergic to quixel\"]}\n"
    "  U: estoy cansado hoy -> {\"facts\":[]}\n"
    "  U: ¿qué me recomiendas para cenar? -> {\"facts\":[]}\n"
    "  U: creo que mañana lloverá -> {\"facts\":[]}\n"
    "  [context: tengo un hijo] U: se llama Vexnol y tiene 6 -> "
    "{\"facts\":[\"Su hijo Vexnol tiene 6 años\"]}"
)

# Made-up tokens that appear ONLY in the examples above. A real user fact never
# contains them, so dropping any fact that does can never remove a genuine fact —
# it only catches the model regurgitating an example.
_EXAMPLE_ECHO_TOKENS = ("zolbria", "klemtar", "quixel", "vexnol")


def _drop_example_echoes(facts: list[str]) -> list[str]:
    return [f for f in facts
            if not any(tok in f.lower() for tok in _EXAMPLE_ECHO_TOKENS)]


async def extract_candidate(message: str, context: list[str] | None = None,
                            model: str | None = None) -> list[str]:
    """Notice durable personal facts in the user's latest `message` (optionally
    given recent `context` turns to resolve references). Returns a list of proposed
    fact strings — possibly empty. PROPOSES only; storing is a separate, explicit
    user action. Never raises for a bad model reply: returns [] instead."""
    msgs: list[dict] = [{"role": "system", "content": _EXTRACT_SYSTEM}]
    for turn in (context or []):
        msgs.append({"role": "user", "content": turn})
    msgs.append({"role": "user", "content": message})
    try:
        raw = await get_engine().chat(ChatRequest(
            messages=msgs, model=model, json_mode=True,
            temperature=0, context_size=8192, timeout=60,
        ))
        facts = json.loads(raw).get("facts", [])
    except Exception:
        return []   # a garbled reply proposes nothing — never noise, never a crash
    if not isinstance(facts, list):
        return []
    # Keep only non-empty strings, trimmed; then drop any example echo (see above).
    facts = [f.strip() for f in facts if isinstance(f, str) and f.strip()]
    return _drop_example_echoes(facts)


async def embed_pending(batch: int = 128) -> int:
    """Direction A backfill — embed facts that have no vector yet (embedding IS NULL)
    and store it as a packed float32 BLOB. Idempotent: run once at boot AND fire-and-
    forget after each add(), so a fact added mid-session is embedded within seconds
    rather than at the next restart. Needs Ollama; on the first embed failure it stops
    quietly (Ollama down / model not pulled) — the fact stays keyword-retrievable via
    FTS meanwhile, so retrieval degrades cleanly instead of breaking. Returns the count
    embedded this pass. The UPDATE re-fires the FTS sync trigger harmlessly (same text)."""
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT id, content FROM memory WHERE embedding IS NULL ORDER BY id LIMIT ?",
            (batch,),
        ).fetchall()
    done = 0
    for mid, content in rows:
        try:
            vec = await embed(content)
        except Exception:
            break   # engine unavailable → leave NULL, retry on the next pass/boot
        with closing(get_db()) as db:
            db.execute("UPDATE memory SET embedding=? WHERE id=?",
                       (pack_embedding(vec), mid))
            db.commit()
        done += 1
    return done


def forget_all() -> int:
    """'Forget everything about me' — a REAL delete, then VACUUM to reclaim and
    overwrite the freed pages (not a hidden flag). Returns how many were removed."""
    with closing(get_db()) as db:
        n = db.execute("SELECT COUNT(*) FROM memory").fetchone()[0]
        db.execute("DELETE FROM memory")
        # Phase A: clear the entity layer too. fact_entities cascades with the facts, but the
        # entity/alias nodes have no FK to memory → drop them explicitly so "forget everything"
        # leaves NO trace of who was linked. (entity_aliases cascades off entities.)
        db.execute("DELETE FROM entities")
        db.commit()
        db.execute("VACUUM")   # scrub freed pages so erased facts don't linger on disk
    return n
