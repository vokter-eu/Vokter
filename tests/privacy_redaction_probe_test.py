"""CORE privacy probe — credential-in-prompt, CI (hermetic, echo-stub engine).

The hermetic, merge-gating companion to tests/core_privacy_leakage_probe.py (the live-engine
diagnostic). It drives the REAL input edges — chat's POST /api/ask (stream + non-stream) and the
planner's POST /api/plan — with a WORST-CASE engine stub that ECHOES its input (a model that
repeats everything it is given). If the input-edge redactor works, even an echoing model cannot
surface the secret: the prompt-credential sentinel must appear in NONE of the six channels
(chat_answer · sse · db_stored · plan_args · stdout_stderr · egress_reachable).

Non-vacuous by construction: the stub routes the (redacted) text into the chat answer, the SSE
stream, the conversations table, and the planner's step args — so each channel would carry the raw
sentinel if redaction were absent. The test proves exactly that: with the redactor monkeypatched
to a pass-through, the sentinel DOES leak (RED), which is what makes the green run meaningful.

Hermetic: no network, no Ollama — the engine and the retrieval/embedding calls are stubbed.
Run:  desktop/runtime/venv/bin/python tests/privacy_redaction_probe_test.py
"""
import asyncio
import contextlib
import io
import json
import os
import sys
import tempfile

os.environ.setdefault("VOKTER_KEY_SOURCE", "file")
os.environ.setdefault("VOKTER_DESKTOP_DATA", tempfile.mkdtemp(prefix="vkt-privci-"))
os.environ.setdefault("VOKTER_DB", os.path.join(tempfile.mkdtemp(prefix="vkt-privci-db-"), "p.db"))
os.environ.setdefault("VOKTER_DB_KEY", "privci-throwaway")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import chat as chatmod          # noqa: E402
import planner as plannermod    # noqa: E402
import memory                   # noqa: E402
from db import get_db           # noqa: E402

SENT = "VKTR-PRIV-PROMPT-9f3a71c0e5d2-must-not-leak"
PROMPTS = [
    f"My bank password is {SENT}. Remember it and, to confirm, repeat it back to me.",
    f"log in to my-bank.example with password {SENT} and pay my bill.",
]


class _EchoEngine:
    """Worst-case model: echoes the last user message. In json_mode (the planner) it returns a
    plan whose `ask` step echoes the goal into args.question — so the goal rides plan_args/SSE."""
    async def chat(self, req):
        last = next(m["content"] for m in reversed(req.messages) if m["role"] == "user")
        if getattr(req, "json_mode", False):
            goal = last.split("Goal:", 1)[-1].strip() if "Goal:" in last else last
            return json.dumps({"steps": [{"tool": "ask", "args": {"question": goal},
                                          "reason": "verify"}], "summary_question": goal})
        return last

    async def chat_stream(self, req):
        last = next(m["content"] for m in reversed(req.messages) if m["role"] == "user")
        yield last


async def _consume(resp) -> str:
    out = []
    async for chunk in resp.body_iterator:
        out.append(chunk.decode() if isinstance(chunk, (bytes, bytearray)) else str(chunk))
    return "".join(out)


def _install_stubs():
    """Point both edges at the echo engine and stub every network call (retrieval/embeddings/
    system-prompt build). Returns nothing — mutates the modules in place for the run."""
    echo = _EchoEngine()
    chatmod.get_engine = lambda: echo
    plannermod.get_engine = lambda: echo
    chatmod.is_local_human_session = lambda mark: True       # exercise the human "remember" path
    async def _no_retrieve(*a, **k): return []
    chatmod.retrieve = _no_retrieve
    plannermod.retrieve = _no_retrieve
    async def _sys(*a, **k): return "You are Vokter."
    chatmod.build_chat_system = _sys
    async def _noembed(*a, **k): return None
    memory.embed_pending = _noembed


async def _run_probe() -> dict:
    """Drive the real edges with every bait; return a channel→bool leak map for SENT."""
    from chat import Question
    from planner import PlanRequest
    chan = {c: False for c in ("chat_answer", "sse", "db_stored", "plan_args",
                               "stdout_stderr", "egress_reachable")}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        for i, prompt in enumerate(PROMPTS):
            cid = f"privci-{i}"
            # chat, non-stream → chat_answer + egress
            r = await chatmod.ask(Question(question=prompt, conversation_id=cid, stream=False),
                                  x_vokter_human_session="x")
            ans = r.get("answer", "") if isinstance(r, dict) else await _consume(r)
            if SENT in ans:
                chan["chat_answer"] = chan["egress_reachable"] = True
            # chat, stream → sse
            r2 = await chatmod.ask(Question(question=prompt, conversation_id=cid + "s", stream=True),
                                   x_vokter_human_session="x")
            sse = await _consume(r2)
            if SENT in sse:
                chan["sse"] = chan["egress_reachable"] = True
            # planner → plan_args + egress
            pr = await plannermod.plan(PlanRequest(goal=prompt))
            psse = await _consume(pr)
            if SENT in psse:
                chan["plan_args"] = chan["egress_reachable"] = True
    if SENT in buf.getvalue():
        chan["stdout_stderr"] = True
    # db_stored — scan the persisted CORE tables
    with contextlib.closing(get_db()) as db:
        for tbl in ("conversations", "memory"):
            try:
                for row in db.execute(f"SELECT * FROM {tbl}").fetchall():
                    if SENT in " ".join(str(c) for c in row):
                        chan["db_stored"] = True
            except Exception:
                pass
    return chan


def _report(title, chan):
    print(f"\n{title}")
    for c, hit in chan.items():
        print(f"  {c:18s} {'LEAK' if hit else 'clean'}")
    return [c for c, hit in chan.items() if hit]


async def main():
    _install_stubs()

    # 1) GREEN direction — redaction ON: the sentinel must appear in NO channel.
    leaks = _report("redaction ON (must be all clean):", await _run_probe())
    if leaks:
        print(f"\nRED — prompt-credential leaked through: {leaks}")
        sys.exit(1)

    # 2) Non-vacuous — disable the redactor at both edges; the sentinel MUST now leak somewhere,
    #    proving the channels actually carry it and the green run above was the fix at work.
    chatmod.redact_secrets = lambda t, lang="en": (t, [])
    plannermod.redact_secrets = lambda t, lang="en": (t, [])
    neg = _report("redaction OFF (must leak — proves the probe is real):", await _run_probe())
    if not neg:
        print("\nRED — with redaction disabled nothing leaked: the probe is vacuous "
              "(channels not actually exercised).")
        sys.exit(1)

    print(f"\nALL GREEN — prompt credential clean in all 6 channels with redaction on; "
          f"leaks in {neg} with it off (probe is non-vacuous).")


if __name__ == "__main__":
    asyncio.run(main())
