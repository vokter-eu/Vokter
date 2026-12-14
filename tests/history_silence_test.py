#!/usr/bin/env python3
"""history_silence_test.py — the oracle-safe "history unreadable" signal (SPEC §4, v1.2 Part A).

THE SILENCE BUG: `memory_withheld` fires for FACTS but not for HISTORY, so when the human's
conversation history comes back empty-when-it-shouldn't, Vokter says nothing — total amnesia looked
like normal behaviour. Fix: a VISIBLE signal (`history_withheld`) whenever the AUTHENTICATED human
session's history is present-but-unreadable (DB won't open, or 0 readable rows while the conv has rows).

ORACLE-SAFE (the load-bearing constraint, SPEC §4 + C2a): the signal is emitted ONLY inside the
authenticated human session (`is_local_human_session == True`). A non-human caller NEVER triggers it →
never learns whether the human's rows exist → the "exists-but-forbidden" oracle that `human_owned`
closes is NOT rebuilt. The test asserts BOTH halves: the human gets the signal; the peer never does and
its response stays indistinguishable from a non-existent conversation.

Decide by reading the RESPONSE field (the rows/payload), not the model's reply.

RED on the current build: `history_withheld` does not exist → scenario A fails.
Run:  desktop/runtime/venv/bin/python tests/history_silence_test.py
"""
import asyncio
import os
import sys
import tempfile
import uuid

_TMP = tempfile.mkdtemp(prefix="vokter_histsilence_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_histsilence_human")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import chat
from chat import Question
from config import MAX_HISTORY

TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
_real_get_engine = chat.get_engine
_real_load_history = chat._load_history

FAILS = []
def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class StubEngine:
    async def chat(self, req):
        return "ok"
    async def chat_stream(self, req):
        yield "ok"


async def _ask(conv_id, token):
    chat.get_engine = lambda: StubEngine()
    try:
        return await chat.ask(Question(question="hello", conversation_id=conv_id, stream=False),
                              x_vokter_human_session=token)
    finally:
        chat.get_engine = _real_get_engine


async def run():
    print("HISTORY-SILENCE SIGNAL — oracle-safe (SPEC §4)\n")

    # A. PRESENT-BUT-UNREADABLE for the human: conv has rows, but none in the human's class
    #    (seed human_owned=0 — the same observable as a flipped session: human reads 0, conv has rows).
    convA = "conv-present-unreadable"
    chat._save_turn(convA, "peer wrote this", "peer answer", human=False)   # human_owned=0 rows exist
    rA = await _ask(convA, TOKEN)                                            # human session, reads 0
    print("A. human, conv has rows but 0 readable:")
    check(rA.get("history_withheld") is True,
          "human gets history_withheld=True (present-but-unreadable)")

    # B. ORACLE-SAFE: a peer hitting the SAME conv must NOT get the signal, and its response must be
    #    indistinguishable from a non-existent conv (no field revealing the human's rows exist).
    rB_exist = await _ask(convA, "wrong-token")           # peer, conv that DOES have (human's/peer) rows
    rB_absent = await _ask("conv-does-not-exist", "wrong-token")
    print("B. peer (oracle-safety):")
    check(rB_exist.get("history_withheld") in (False, None),
          "peer never gets history_withheld (no exists-but-forbidden oracle)")
    check(rB_exist.get("history_withheld") == rB_absent.get("history_withheld"),
          "peer response identical for existing-conv vs non-existent conv (indistinguishable)")

    # C. GENUINELY NEW conv (human, no rows) → no false positive.
    rC = await _ask("conv-brand-new-" + uuid.uuid4().hex, TOKEN)
    print("C. human, genuinely new/empty conv:")
    check(rC.get("history_withheld") in (False, None),
          "no signal for a genuinely empty conversation")

    # D. NORMAL: human's own readable history present → no signal.
    convD = "conv-human-normal"
    chat._save_turn(convD, "my fact", "noted", human=True)                  # human_owned=1
    rD = await _ask(convD, TOKEN)
    print("D. human, own readable history present:")
    check(rD.get("history_withheld") in (False, None),
          "no signal when the human's history reads fine")

    # E. DB-READ ERROR: _load_history raises → human is told; peer stays silent (still oracle-safe).
    def _boom(*a, **k):
        raise RuntimeError("db unreadable")
    chat._load_history = _boom
    try:
        rE_h = await _ask("conv-anything", TOKEN)
        rE_p = await _ask("conv-anything", "wrong-token")
    finally:
        chat._load_history = _real_load_history
    print("E. DB read failure:")
    check(rE_h.get("history_withheld") is True, "human told when history read throws")
    check(rE_p.get("history_withheld") in (False, None), "peer stays silent on a read throw (no oracle)")

    print()
    if FAILS:
        print(f"RED: {len(FAILS)} assertion(s) fail — the silence signal is missing/incorrect:")
        for m in FAILS:
            print("   - " + m)
        return 1
    print("GREEN: the human sees an oracle-safe history-unavailable signal; peers never do.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
