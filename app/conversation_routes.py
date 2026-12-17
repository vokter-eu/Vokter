"""Conversation list / resume / delete — v1.2 Part B. See vokter-internal/SPEC_conversation_list_v1.2.md.

Closes the "forgets on restart" restore-gap: the data always persisted and stayed readable, but the UI
had no screen to return to a past conversation. These three routes are that screen's backend.

SECURITY (D2 — the list is a NEW READ SURFACE on the DB): every route is DOUBLE-GATED, exactly like
the C2a bit-guard in chat._load_history — a human-session gate on the ROUTE (require-human → 403 for a
peer) AND a `human_owned=1` filter on the QUERY. A non-human caller never learns the human's conv_ids,
titles or content; resuming a non-existent conv is indistinguishable from resuming one that exists but
is not the human's (no "exists-but-forbidden" oracle). See conversation_gate_test / conversation_list_test.

TITLES (D1): the first USER message, truncated — never a model call (no latency/battery per conversation,
no confabulated title on a conversation the user is trying to find back).

DELETE (D3 / D3.1, extended by memory-provenance HALF 2): removes this conversation's rows and maintains
fact provenance in the SAME transaction. By default facts STAY (the shipped "conversation goes, facts
stay" promise) — their provenance is re-homed/tombstoned so "why" and a later forget stay honest. With
`?also_forget=true`, the facts the user learned ONLY in this conversation (anchored here AND said in no
other conversation — SPEC_memory_entities_provenance_v1 §1) are ALSO deleted, after a targeted encrypted
restore point is written; facts also mentioned elsewhere are kept. The UI discloses all of this and shows
the actual fact lines about to go (manage facts + restore points in Settings → Memory).
"""
import logging
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException

import memory
import memory_export
import entities
from chat import is_local_human_session
from db import get_db

router = APIRouter()
log = logging.getLogger("vokter.conversations")

TITLE_MAX = 60


def _require_human(mark: str | None) -> None:
    """Same P2 gate as personal memory and the conversation bit-guard: only THIS launch's local human
    session may read/prune the conversation list. Deny-by-default — a peer/MCP/webhook caller gets 403
    before any row is touched, so the gate also closes the oracle (it never reaches the query)."""
    if not is_local_human_session(mark):
        raise HTTPException(403, "conversations are available only to the local human session")


def _title(first_user_msg: str | None) -> str:
    """First user message → a title, ~TITLE_MAX chars, broken on a word boundary. No model (D1)."""
    s = (first_user_msg or "").strip()
    if len(s) <= TITLE_MAX:
        return s
    head = s[:TITLE_MAX].rsplit(" ", 1)[0] or s[:TITLE_MAX]
    return head + "…"


@router.get("/api/conversations")
def conversations_list(x_vokter_human_session: str | None = Header(default=None)):
    """List the human's conversations, newest activity first. D4: a READ FAILURE must NOT look like
    "empty" — a DB/query error propagates (→ 500 → the UI shows an error state), it is NEVER swallowed
    into an empty list. Only a genuine zero returns an empty `conversations`."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT conv_id, MAX(ts) AS last_ts, COUNT(*) AS turns,"
            "       (SELECT content FROM conversations c2"
            "          WHERE c2.conv_id = c.conv_id AND c2.human_owned = 1 AND c2.role = 'user'"
            "          ORDER BY seq ASC LIMIT 1) AS first_user"
            "  FROM conversations c"
            " WHERE human_owned = 1"
            " GROUP BY conv_id"
            " ORDER BY last_ts DESC",
        ).fetchall()
    return {"conversations": [
        {"conversation_id": r[0], "title": _title(r[3]), "last_ts": r[1], "turns": r[2]}
        for r in rows
    ]}


@router.get("/api/conversations/{conv_id}")
def conversation_get(conv_id: str, x_vokter_human_session: str | None = Header(default=None)):
    """The full thread, for RE-RENDERING on resume. No MAX_HISTORY cap here — that cap only bounds the
    payload sent to the MODEL in chat.ask(); the user may scroll the whole conversation. Oracle-safe:
    a non-existent id and a not-the-human's id both return empty `turns` (human_owned=1 filter)."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        rows = db.execute(
            "SELECT role, content FROM conversations"
            " WHERE conv_id = ? AND human_owned = 1 ORDER BY seq ASC",
            (conv_id,),
        ).fetchall()
    return {"conversation_id": conv_id, "turns": [{"role": r[0], "content": r[1]} for r in rows]}


def _forget_label(db, conv_id: str) -> str:
    """A short human label for the restore point — this conversation's first user message, truncated.
    Human-gated at the route; never a model call (same rule as the conversation list title, D1)."""
    row = db.execute(
        "SELECT content FROM conversations WHERE conv_id=? AND role='user' AND human_owned=1 "
        "ORDER BY seq ASC LIMIT 1", (conv_id,)).fetchone()
    text = (row[0] if row else "").strip() or conv_id
    return text[:TITLE_MAX]


@router.get("/api/conversations/{conv_id}/forget-preview")
def conversation_forget_preview(conv_id: str, x_vokter_human_session: str | None = Header(default=None)):
    """The exact fact LINES "also forget" would delete for this conversation — the EXCLUSIVE delete set
    (anchored here AND said nowhere else, SPEC §1). The delete dialog reads this BEFORE the user acts so
    it can (a) hide the "also forget" tick when the set is empty and say "Nothing was learned only in this
    conversation" (the silence rule — never an empty box), and (b) render the actual lines, not a count.

    Human-gated + oracle-safe (a peer never previews the human's facts). D4-fail-closed: a read failure
    propagates as 500 (the renderer treats non-200 as an error), so an empty `facts` means GENUINELY empty,
    never a swallowed failure."""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        ids = memory.exclusive_delete_set(db, conv_id)
        if not ids:
            return {"facts": []}
        marks = ",".join("?" * len(ids))
        rows = db.execute(f"SELECT content FROM memory WHERE id IN ({marks})", ids).fetchall()
    return {"facts": [r[0] for r in rows]}


@router.delete("/api/conversations/{conv_id}")
def conversation_delete(conv_id: str, x_vokter_human_session: str | None = Header(default=None),
                        also_forget: bool = False):
    """Delete THIS conversation's rows (human_owned=1) and maintain fact PROVENANCE in the SAME
    transaction (SPEC_memory_entities_provenance_v1 §1, HALF 2).

    Default (also_forget=False) — the KEEP path: facts stay (the shipped D3.1 promise); this
    conversation's mention rows are dropped, a surviving fact that loses its originating turn here is
    RE-HOMED to its earliest surviving mention, and a fact with no mention left flips to 'source-deleted'.

    also_forget=True — the opt-in FORGET: additionally delete the facts the user learned ONLY here (the
    exclusive delete set — anchored here AND said in no other conversation; facts also mentioned elsewhere
    are kept and re-homed). BEFORE deleting, a TARGETED encrypted restore point of exactly those facts +
    their provenance is written (memory_export); the DELETE proceeds ONLY if the export wrote
    (fail-closed). Export failure → 500, nothing deleted.

    One transaction, so a crash can never leave a fact anchored-nowhere-yet-'conversation', nor delete
    facts without a restore point."""
    _require_human(x_vokter_human_session)
    restore_point = None
    forgotten = 0
    with closing(get_db()) as db:
        if also_forget:
            ids = memory.exclusive_delete_set(db, conv_id)
            if ids:
                facts, prov = memory.rows_for_export(db, ids)
                label = _forget_label(db, conv_id)
                try:
                    # Restore point FIRST; proceed to the destructive delete only because this returned.
                    restore_point = memory_export.write_restore_point(
                        facts, prov, label=label, conv_id=conv_id)
                except Exception:
                    log.exception("forget: restore-point export FAILED — aborting, nothing deleted")
                    raise HTTPException(500, "could not write the restore point; nothing was deleted")
                marks = ",".join("?" * len(ids))
                db.execute(f"DELETE FROM memory WHERE id IN ({marks})", ids)  # CASCADE drops provenance/links
                forgotten = len(ids)
        cur = db.execute(
            "DELETE FROM conversations WHERE conv_id = ? AND human_owned = 1", (conv_id,))
        memory.forget_conversation_provenance(db, conv_id)      # re-home / tombstone the kept facts
        db.commit()
    if forgotten:
        with closing(get_db()) as db:          # GC entities left with no facts after the forget
            entities.reindex(db)
    return {"deleted": cur.rowcount, "conversation_id": conv_id,
            "forgotten": forgotten, "restore_point": restore_point}
