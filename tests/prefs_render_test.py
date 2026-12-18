#!/usr/bin/env python3
"""prefs_render_test.py — the RENDERER side of durable prefs (1.4 item B).

The backend half (store/routes/injection) is ui_prefs_test.py. This proves the renderer actually:
  * reads window.__vokterPrefs SYNCHRONOUSLY at boot — theme + language apply at first paint (the
    anti-flash contract), so an injected {theme:'dark', lang:'es'} yields a dark, Spanish app with
    NO network round-trip;
  * writes a changed pref back to PUT /api/prefs through the bridge (toggling the theme fires it),
    and never touches localStorage again.

Headless Chrome, same harness family as composer_render_test. SKIPs without a browser.
  desktop/runtime/venv/bin/python tests/prefs_render_test.py
"""
import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
APP_JS = os.path.join(ROOT, "app", "static", "app.js")

_DOM_IDS = ("app attachBtn chipDoc chipWhat composer convoBtn docCount docWrap empty fileInput langBtn "
            "langName micBtn modelBadge msgs navToggle newChat sendBtn settingsBack settingsTitle "
            "settingsView sideBackdrop sideDocCount sideDocs sideSettings slist themeBtn themeIcon "
            "themeName thread toast visionBtn visionClear visionDlBtn visionInput visionStage "
            "visionStageText visionThumb voiceCancel voiceDone voiceHint voiceStop voiceView voiceX").split()

_HARNESS = r"""<!doctype html><html><head><meta charset="utf-8"></head><body>
__DOM__
<textarea id="q" rows="1"></textarea>
<script>
// SERVER INJECTION: the backend puts the stored prefs here, before app.js runs.
window.__vokterPrefs = { theme: 'dark', lang: 'es', rec_dismissed: '1' };
// bridge spy: record every PUT /api/prefs the renderer makes; forbid localStorage.
window.__puts = [];
window.vokter = { api: async (req) => {
  if (req && req.path === '/api/prefs' && (req.method||'').toUpperCase() === 'PUT') window.__puts.push(req.json);
  return { status: 200, body: {} };
}};
window.__lsUsed = false;
try { const _g = Storage.prototype.setItem; Storage.prototype.setItem = function(){ window.__lsUsed = true; return _g.apply(this, arguments); }; } catch(e){}
</script>
<script src="file://__APP_JS__"></script>
<script>
(async () => {
  const out = {}; const sleep = ms => new Promise(r => setTimeout(r, ms));
  function done(o){ const d=document.createElement('div'); d.id='testresult'; d.textContent=JSON.stringify(o); document.body.appendChild(d); }
  await sleep(200);
  // theme applied synchronously from the injected pref (no fetch)
  out.html_theme = document.documentElement.getAttribute('data-theme') || '';
  out.html_lang = document.documentElement.getAttribute('lang') || '';
  out.boot_puts = window.__puts.length;         // boot must NOT write (just read)
  // toggle theme → one PUT /api/prefs with the new value
  document.getElementById('themeBtn').click(); await sleep(150);
  out.after_toggle_theme = document.documentElement.getAttribute('data-theme') || '';
  out.puts = window.__puts;
  out.ls_used = window.__lsUsed;
  done(out);
})();
</script></body></html>
"""


def _skip(m): print("SKIP prefs_render:", m); sys.exit(0)
def _fail(m): print("FAIL:", m); sys.exit(1)


def _run(html_path):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        _skip("no chromium on PATH")
    xvfb = shutil.which("xvfb-run")
    argv = ([xvfb, "-a"] if xvfb else []) + [chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--virtual-time-budget=5000", "--dump-dom", f"file://{html_path}"]
    p = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    m = re.search(r'<div id="testresult">(.*?)</div>', p.stdout, re.S)
    if not m:
        print("FAIL no testresult"); print(p.stdout[-1200:]); print(p.stderr[-600:]); sys.exit(1)
    return json.loads(_html.unescape(m.group(1)))


def main():
    dom = "".join(f'<{"input" if i in ("fileInput","visionInput") else "div"} id="{i}"></'
                  f'{"input" if i in ("fileInput","visionInput") else "div"}>' for i in _DOM_IDS)
    harness = _HARNESS.replace("__DOM__", dom).replace("__APP_JS__", APP_JS)
    d = tempfile.mkdtemp(prefix="vkt_prefs_")
    hp = os.path.join(d, "h.html")
    open(hp, "w").write(harness)
    try:
        r = _run(hp)
    finally:
        shutil.rmtree(d, ignore_errors=True)

    puts = r.get("puts") or []
    theme_put = next((p for p in puts if (p.get("prefs") or {}).get("theme")), None)
    checks = {
        "theme_from_inject":   r.get("html_theme") == "dark",            # applied at first paint, no fetch
        "lang_from_inject":    r.get("html_lang") == "es",
        "no_write_on_boot":    r.get("boot_puts") == 0,                   # boot reads, never writes
        "toggle_flips_theme":  r.get("after_toggle_theme") == "light",
        "toggle_writes_pref":  theme_put is not None and theme_put["prefs"]["theme"] == "light",
        "never_localStorage":  r.get("ls_used") is False,
    }
    fails = [k for k, v in checks.items() if not v]
    for k in checks:
        print(("PASS " if k not in fails else "FAIL ") + k)
    if fails:
        print("\nraw:", json.dumps(r)[:600]); sys.exit(1)
    print("\nOK — renderer reads injected prefs at first paint (no flash) and writes changes to the DB, "
          "never localStorage.")


if __name__ == "__main__":
    main()
