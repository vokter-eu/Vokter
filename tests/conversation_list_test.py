#!/usr/bin/env python3
"""conversation_list_test.py — the conversation list / resume / delete (v1.2 Part B).

Guards the SPEC_conversation_list_v1.2.md contract, decided by reading the ROWS the routes return:
  * D2 oracle-safety: every route human-gated; a peer gets 403; resuming a non-existent conv is
    INDISTINGUISHABLE from resuming one that exists but isn't the human's (no exists-but-forbidden
    oracle — the same invariant conversation_gate_test protects, extended to the new read surface).
  * D1 titles come from the first USER message (~60 chars), never a model (these routes never touch
    the engine).
  * D3/D3.1 delete removes ONLY this conversation's rows; extracted FACTS in the `memory` table
    (no conv_id) survive — "the conversation goes, the facts stay".
  * D4 a READ FAILURE must not look like "empty": the list raises on a DB error, it does NOT return
    an empty list.

Run:  desktop/runtime/venv/bin/python tests/conversation_list_test.py
"""
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="vokter_convlist_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_convlist_human")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import chat
import memory
import conversation_routes as cr          # RED before Part B exists (ModuleNotFoundError)
from fastapi import HTTPException

TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
PEER = "wrong-token"

FAILS = []
def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)

def denied(fn, *a):
    try:
        fn(*a)
        return False
    except HTTPException as e:
        return e.status_code == 403


FIRST = ("My cat is named Mittens and I would like a very long opening line so the title must be "
         "truncated well past sixty characters to exercise the cutter")

def seed():
    chat._save_turn("C1", FIRST, "Mittens is lovely.", human=True)
    chat._save_turn("C2", "What is 2+2?", "4.", human=True)
    chat._save_turn("P",  "peer question", "peer answer", human=False)   # human_owned=0
    return memory.add("the cat is named Mittens", source="told")          # a FACT in the memory table


def run():
    fact = seed()
    fact_id = fact.get("id")

    # 1. LIST (human): only the human's convs, titles from first user msg, newest first.
    print("1. list (human):")
    res = cr.conversations_list(TOKEN)
    convs = res["conversations"]
    ids = [c["conversation_id"] for c in convs]
    check("C1" in ids and "C2" in ids, "human's own conversations listed")
    check("P" not in ids, "peer-owned conversation NOT listed (human_owned gate on the list itself)")
    c1 = next(c for c in convs if c["conversation_id"] == "C1")
    check(c1["title"].startswith("My cat is named Mittens"), "title comes from the first USER message")
    check(len(c1["title"]) <= 61 and c1["title"].endswith("…"), "title truncated ~60 chars (no model)")

    # 2. LIST (peer): 403 — the gate applies to the LIST surface, not just opening a conversation.
    print("2. list (peer):")
    check(denied(cr.conversations_list, PEER), "peer denied the list (403)")

    # 3. RESUME (human) + oracle-safety.
    print("3. resume (human) + oracle:")
    g = cr.conversation_get("C1", TOKEN)
    check(len(g["turns"]) == 2, "resume returns the full thread")
    none = cr.conversation_get("conv-does-not-exist", TOKEN)["turns"]
    peer = cr.conversation_get("P", TOKEN)["turns"]            # human reading peer's conv → 0 rows
    check(none == [] == peer, "non-existent == not-the-human's (no exists-but-forbidden oracle)")

    # 4. RESUME (peer): 403.
    print("4. resume (peer):")
    check(denied(cr.conversation_get, "C1", PEER), "peer denied resume (403)")

    # 5. DELETE (human): the conversation goes, the FACT stays (D3.1); other convs untouched.
    print("5. delete (human) — conversation goes, facts stay:")
    d = cr.conversation_delete("C1", TOKEN)
    check(d["deleted"] == 2, "delete removed this conversation's rows")
    check(cr.conversation_get("C1", TOKEN)["turns"] == [], "conversation is gone after delete")
    facts_now = [m["content"] for m in memory.list_all()]
    check(any("Mittens" in f for f in facts_now), "extracted FACT survives the conversation delete (D3.1)")
    check("C2" in [c["conversation_id"] for c in cr.conversations_list(TOKEN)["conversations"]],
          "other conversations untouched by the delete")

    # 6. DELETE (peer): 403, and nothing removed.
    print("6. delete (peer):")
    check(denied(cr.conversation_delete, "C2", PEER), "peer denied delete (403)")
    check(cr.conversation_get("C2", TOKEN)["turns"], "C2 still intact after a peer's denied delete")

    # 7. D4: a read failure must RAISE, not return an empty list (error != empty).
    print("7. list read-failure (D4):")
    real = cr.get_db
    def boom(*a, **k):
        raise RuntimeError("db unreadable")
    cr.get_db = boom
    try:
        raised = False
        try:
            cr.conversations_list(TOKEN)
        except Exception:
            raised = True
        check(raised, "list RAISES on a read failure (never a silent empty list)")
    finally:
        cr.get_db = real

    print()
    if FAILS:
        print(f"RED: {len(FAILS)} assertion(s) fail:")
        for m in FAILS:
            print("   - " + m)
        return 1
    print("GREEN: list/resume/delete are human-gated, oracle-safe, title-from-first-message, "
          "facts-survive-delete, error-not-empty.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
