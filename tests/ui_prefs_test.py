#!/usr/bin/env python3
"""ui_prefs_test.py — durable client preferences (1.4 item B).

The audit's structural finding: the backend binds a random port per launch → the renderer's origin
changes → localStorage is blank every launch, so UI language, theme, the "Got it" card and the voice
ack reset every time. Vokter had NO durable client-side state. The fix moves prefs into the encrypted
DB that already exists, where the user's data belongs in a local-first product.

Hermetic — exercises the store + the routes directly (no browser, no engine):
  * get/set round-trip through the encrypted-DB KV store; unknown key → the caller's default.
  * GET /api/prefs returns the stored map (open read — these are the user's own UI prefs, not a secret).
  * PUT /api/prefs is HUMAN-GATED (peer token → 403), mirroring /api/config.
  * keys are validated (name charset + length, value length) so the open store can't be abused.
  * DURABILITY is the whole point: a value written under one "launch" is read back under a DIFFERENT
    simulated launch (fresh process state) — i.e. it lives in the DB, not in per-origin browser state.
  * index() injects the prefs synchronously (window.__vokterPrefs) so theme/lang apply at first paint
    with no flash, and the injection is </script>-safe.

Run:  desktop/runtime/venv/bin/python tests/ui_prefs_test.py
"""
import json
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="vokter_uiprefs_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_uiprefs_human")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import ui_prefs                    # RED before it exists (ModuleNotFoundError)
import prefs_routes
import main as backend_main
from fastapi import HTTPException

TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
PEER = "wrong-token"
FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    # ── store round-trip + default fallback ──
    ui_prefs.set_prefs({"theme": "dark", "lang": "es"})
    p = ui_prefs.get_prefs()
    check(p.get("theme") == "dark" and p.get("lang") == "es", "set/get round-trip through the DB KV store")
    check(ui_prefs.get_pref("nonexistent", "fallback") == "fallback", "unknown key → caller default")
    check(ui_prefs.get_pref("theme", "light") == "dark", "known key beats the default")

    # ── validation: junk keys/values rejected (the open store stays bounded) ──
    for bad in ({"has space": "x"}, {"x" * 100: "y"}, {"ok": "v" * 5000}):
        try:
            ui_prefs.set_prefs(bad)
            check(False, f"rejects invalid pref {list(bad)[0][:12]!r}")
        except (ValueError, Exception) as e:
            check(isinstance(e, ValueError), f"rejects invalid pref {list(bad)[0][:12]!r} ({type(e).__name__})")

    # ── route: GET open, PUT human-gated ──
    body = prefs_routes.get_prefs_route()
    check(isinstance(body, dict) and body.get("theme") == "dark", "GET /api/prefs returns the stored map (open read)")
    # peer write refused
    try:
        prefs_routes.put_prefs_route(prefs_routes.PrefsPatch(prefs={"theme": "light"}), PEER)
        check(False, "PUT /api/prefs with a peer token is refused (403)")
    except HTTPException as e:
        check(e.status_code == 403, f"PUT /api/prefs peer → 403 (got {e.status_code})")
    # human write accepted
    prefs_routes.put_prefs_route(prefs_routes.PrefsPatch(prefs={"theme": "light", "rec_dismissed": "1"}), TOKEN)
    check(ui_prefs.get_pref("theme") == "light", "human PUT persists a changed pref")
    check(ui_prefs.get_pref("rec_dismissed") == "1", "human PUT persists a new pref (the store is open-ended)")

    # ── durability across a simulated relaunch: new DB connection, same file, value survives ──
    import importlib
    importlib.reload(ui_prefs)
    check(ui_prefs.get_pref("theme") == "light",
          "a pref survives a fresh module/connection — it lives in the DB, not per-origin browser state")

    # ── index() injects prefs synchronously, </script>-safe ──
    html = backend_main.index().body.decode() if hasattr(backend_main.index(), "body") else ""
    # index() may return a FileResponse in dev; prefer the HTML-injecting path
    try:
        resp = backend_main.index()
        html = getattr(resp, "body", b"").decode() if getattr(resp, "body", None) else html
    except Exception:
        pass
    check("__vokterPrefs" in html, "index() injects window.__vokterPrefs for synchronous first-paint read")
    check("theme" in html and "light" in html, "injected prefs carry the current values (no flash)")
    # inject a hostile value and confirm it can't break out of the inline <script>
    ui_prefs.set_prefs({"evil": "</script><img src=x onerror=alert(1)>"})
    html2 = backend_main.index().body.decode()
    check("</script><img" not in html2, "injected prefs are </script>-escaped (no breakout)")

    if FAILS:
        print(f"\n{len(FAILS)} FAILURE(S)")
        sys.exit(1)
    print("\nOK — UI preferences are durable in the encrypted DB, gated on write, injected flash-free.")


if __name__ == "__main__":
    main()
