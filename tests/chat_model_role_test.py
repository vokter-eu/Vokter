#!/usr/bin/env python3
"""chat_model_role_test.py — day-seven audit item 2 (1.3.1): the embedder must never be offered,
or accepted, as the chat model.

Observed on packaged 1.3.0: bge-m3 (the product's own embedder, ALWAYS installed) is listed in the
Model & tone chat picker; one click sets it and every ask thereafter is "Something went wrong."
until the user guesses the cause. The existing backend filter is a NAME match ("embed" in name) —
it does not even catch the present embedder, let alone the next one.

Role source of truth (measured on the bundled engine 0.40.18): POST /api/show → "capabilities",
["embedding"] for bge-m3 vs ["completion", …] for chat models. The engine says what a model can do;
nothing is keyed on a model NAME.

Hermetic: a stub engine (local HTTP server) serves /api/tags + /api/show. Asserts:
  * GET /api/models drops a capabilities:["embedding"] model REGARDLESS of its name,
    keeps capabilities-with-"completion" models;
  * an engine with NO capabilities field (older/external) falls back to the legacy name
    heuristic — deliberate fail-open, so an external engine never shows an empty picker;
  * PATCH /api/config chat_model=<embedder> is REFUSED (400) — the state can't be entered;
  * heal_chat_model() clears an ALREADY-poisoned chat_model back to the default — the user
    stuck since 1.3.0 recovers at next boot without knowing why chat broke.

Run:  desktop/runtime/venv/bin/python tests/chat_model_role_test.py
"""
import asyncio
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

_TMP = tempfile.mkdtemp(prefix="vokter_modelrole_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_modelrole")

# ── stub engine: /api/tags + /api/show with controllable capabilities ──
MODELS = {
    # name → capabilities (None = engine predates capabilities; key absent from /api/show)
    "sneaky-vectors:latest": ["embedding"],            # embedder WITHOUT 'embed' in the name
    "qwen3:1.7b": ["completion", "tools", "thinking"],
    "mystery:7b": None,                                # no capabilities signal at all
    "nomic-embed-text:latest": None,                   # no signal, but the legacy name heuristic catches it
}


class _Stub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._json({"models": [{"name": n} for n in MODELS]})
        else:
            self._json({}, 404)

    def do_POST(self):
        if self.path == "/api/show":
            n = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(n) or b"{}")
            name = req.get("model") or req.get("name") or ""
            if name not in MODELS:
                self._json({"error": "model not found"}, 404)
                return
            caps = MODELS[name]
            out = {"details": {"family": "stub"}}
            if caps is not None:
                out["capabilities"] = caps
            self._json(out)
        else:
            self._json({}, 404)


_srv = HTTPServer(("127.0.0.1", 0), _Stub)
threading.Thread(target=_srv.serve_forever, daemon=True).start()
os.environ["VOKTER_OLLAMA_URL"] = f"http://127.0.0.1:{_srv.server_port}"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import config_routes                      # noqa: E402
from agent_config import get_config, set_config  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    # ── 1. the picker list: role-filtered, not name-filtered ──
    data = asyncio.run(config_routes.list_models())
    models = data["models"]
    check("sneaky-vectors:latest" not in models,
          "capabilities:['embedding'] model is dropped even with no 'embed' in its name")
    check("qwen3:1.7b" in models, "capabilities:['completion'] model is offered")
    check("mystery:7b" in models, "no-capabilities model falls back OPEN (external engines keep a picker)")
    check("nomic-embed-text:latest" not in models, "no-capabilities + 'embed' name → legacy heuristic still drops it")

    # ── 2. the state cannot be entered: PATCH refuses an embedder ──
    from fastapi import HTTPException
    TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
    try:
        config_routes.config_patch(config_routes.ConfigPatch(chat_model="sneaky-vectors:latest"), TOKEN)
        check(False, "PATCH chat_model=<embedder> is refused (400)")
    except HTTPException as e:
        check(e.status_code == 400, f"PATCH chat_model=<embedder> is refused (400) — got {e.status_code}")
    # chat-capable value still accepted
    config_routes.config_patch(config_routes.ConfigPatch(chat_model="qwen3:1.7b"), TOKEN)
    check(get_config().get("chat_model") == "qwen3:1.7b", "PATCH chat_model=<chat model> still accepted")
    # empty = back to default, no engine round-trip required
    config_routes.config_patch(config_routes.ConfigPatch(chat_model=""), TOKEN)
    check(get_config().get("chat_model", "") == "", "PATCH chat_model='' (default) accepted")

    # ── 3. the already-stuck user heals at boot ──
    set_config({"chat_model": "sneaky-vectors:latest"})      # the 1.3.0-poisoned state, entered directly
    healed = config_routes.heal_chat_model()
    check(healed is True, "heal_chat_model() reports it healed a poisoned chat_model")
    check(get_config().get("chat_model", "") == "", "poisoned chat_model cleared back to the default")
    healed2 = config_routes.heal_chat_model()
    check(healed2 is False, "heal is a no-op when the config is healthy")

    if FAILS:
        print(f"\n{len(FAILS)} FAILURE(S)")
        sys.exit(1)
    print("\nOK — chat-model role comes from the engine's capabilities, the embedder can't be "
          "picked, and an already-poisoned install self-heals at boot.")


if __name__ == "__main__":
    main()
