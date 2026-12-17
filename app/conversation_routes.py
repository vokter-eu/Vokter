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

DELETE (D3/D3.1): removes ONLY this conversation's rows. Extracted facts live in the `memory` table,
which has no `conv_id`, so they are NOT touched and cannot even be targeted per-conversation — the UI
discloses this at the point of deletion (the conversation goes, the facts stay; manage them in Memory).
"""
import logging
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException

import memory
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


@router.delete("/api/conversations/{conv_id}")
def conversation_delete(conv_id: str, x_vokter_human_session: str | None = Header(default=None)):
    """Delete THIS conversation's rows (human_owned=1) and maintain fact PROVENANCE in the SAME
    transaction (SPEC_memory_entities_provenance_v1 §1, HALF 2). The facts themselves are KEPT (the
    default keep-path, honouring decision 2 / the shipped D3.1 "facts stay" promise) — but their
    provenance is now updated so "why do you think X" and a later forget stay honest: this conversation's
    mention rows are dropped, a surviving fact that loses its originating turn here is RE-HOMED to its
    earliest surviving mention, and a fact with no mention left flips to 'source-deleted'. One
    transaction, so a crash can never leave a fact anchored-nowhere-yet-'conversation'.

    (The opt-in "also forget the facts I learned only here" DELETE + its targeted encrypted restore point
    is a separate HALF-2 branch; this route is the non-destructive keep-path.)"""
    _require_human(x_vokter_human_session)
    with closing(get_db()) as db:
        cur = db.execute(
            "DELETE FROM conversations WHERE conv_id = ? AND human_owned = 1", (conv_id,))
        memory.forget_conversation_provenance(db, conv_id)
        db.commit()
    return {"deleted": cur.rowcount, "conversation_id": conv_id}
