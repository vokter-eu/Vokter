"""Headless-visual guard for the HALF-2 forget/restore RENDERER (SPEC_memory_entities_provenance_v1 §1).

Hermetic green cannot see a renderer that draws wrong — it took a real browser to catch the download
bar that never drew (the v1.2 lesson). This renders the delete-confirm dialog and the restore-points
surface in headless Chrome against injected synthetic state and asserts what actually appeared in the DOM,
including the two pinned dialog edges and CSP-safety (fact text / labels carry XSS-shaped markup that must
stay INERT text):

  - EMPTY delete set  → NO "also forget" tick; the "nothing was learned only here" line is shown.
  - MANY facts        → tick + first 5 lines + "…and N more"; the expander reveals the FULL set in-dialog.
  - PREVIEW FAILURE   → fail-closed: no tick (no forget offered), only the messages removed.
  - restore points    → list rows with label + "N facts" + Restore; a read error shows an ERROR state (D4),
                        never an empty "no restore points".
  - every fact line / label with markup renders as text (0 injected <img>/<b>/<script>; nothing executes).

Runs where a browser is available; SKIPs otherwise. Precedes (does not replace) the packaged-GUI pass.
  desktop/runtime/venv/bin/python tests/memory_forget_render_test.py
"""
import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

APP_JS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app", "static", "app.js"))

# XSS-shaped values in fact lines / restore-point label — must come back as inert text, never DOM.
XSS_FACT = '<img src=x onerror="window.__xss=1">I am vegetarian'
XSS_LABEL = '<b>tell me <i>about</i> France</b><script>window.__xss=1</script>'

# app.js wires these ids at top level ($('id').onclick=…); null would throw before our seams are set.
# Stub them all so the IIFE runs to completion (the login test only needed DOM up to its earlier seam).
_DOM_IDS = ("app attachBtn chipDoc chipWhat composer convoBtn docCount docWrap empty fileInput langBtn "
            "langName micBtn modelBadge msgs navToggle newChat q sendBtn settingsBack settingsTitle "
            "settingsView sideBackdrop sideDocCount sideDocs sideSettings slist themeBtn themeIcon "
            "themeName thread toast visionBtn visionClear visionDlBtn visionInput visionStage "
            "visionStageText visionThumb voiceCancel voiceDone voiceHint voiceStop voiceView voiceX").split()

_HARNESS = r"""<!doctype html><html><head><meta charset="utf-8"></head><body>
__DOM__
<script src="file://__APP_JS__"></script>
<script>
(async () => {
  const out = {}; const sleep = ms => new Promise(r => setTimeout(r, ms));
  function done(o){ const d=document.createElement('div'); d.id='testresult'; d.textContent=JSON.stringify(o); document.body.appendChild(d); }
  out.seam_forget = (typeof window.__vokterForgetConfirm === 'function');
  out.seam_rp = (typeof window.__vokterRenderRestorePoints === 'function');
  if (!out.seam_forget || !out.seam_rp) { done(out); return; }

  let mode = 'MANY';
  // vapi() calls window.vokter.api({path,method,json}) and expects {status, body}.
  window.vokter = { api: async (req) => {
    const path = req.path || '', method = (req.method || 'GET').toUpperCase();
    if (path.indexOf('/forget-preview') >= 0) {
      if (mode === 'MANY')  return { status: 200, body: { facts: Array.from({length:8}, (_,i)=> i===0 ? __XSS_FACT__ : ('fact number ' + (i+1)) ) } };
      if (mode === 'EMPTY') return { status: 200, body: { facts: [] } };
      if (mode === 'FAIL')  return { status: 500, body: null };
    }
    if (path === '/api/memory/restore-points' && method === 'GET') {
      if (mode === 'RPERR') return { status: 500, body: null };
      return { status: 200, body: { restore_points: [ { id:'/tmp/rp/1', created_ts:1, label: __XSS_LABEL__, n_facts:3 },
                                                      { id:'/tmp/rp/2', created_ts:2, label:'one lonely fact', n_facts:1 } ] } };
    }
    return { status: 200, body: {} };
  }};

  // ── MANY: tick + 5 inline lines + "…and N more", expander reveals all; markup inert ──
  mode='MANY'; window.__vokterForgetConfirm('c1'); await sleep(350);
  let ov = document.querySelector('.lgn-ov');
  out.many_rendered = !!ov;
  if (ov) {
    out.many_tick = !!ov.querySelector('.fg-tick input[type=checkbox]');
    const lines = () => [...ov.querySelectorAll('.fg-list li')].filter(li => !li.classList.contains('fg-moreli'));
    out.many_lines_collapsed = lines().length;
    out.many_more = !!ov.querySelector('.fg-more');
    out.many_more_text = (ov.querySelector('.fg-more') || {}).textContent || '';
    out.many_first_line = lines().length ? lines()[0].textContent : '';
    out.many_injected = ov.querySelectorAll('.fg-list img, .fg-list b, .fg-list script').length;
    if (ov.querySelector('.fg-more')) { ov.querySelector('.fg-more').click(); await sleep(60); }
    out.many_lines_expanded = lines().length;
    ov.querySelector('.lgn-cancel').click(); await sleep(60);
  }

  // ── EMPTY: no tick, say "nothing learned only here" ──
  mode='EMPTY'; window.__vokterForgetConfirm('c2'); await sleep(350);
  ov = document.querySelector('.lgn-ov');
  if (ov) {
    out.empty_tick = !!ov.querySelector('.fg-tick input');
    out.empty_body = (ov.querySelector('.fg-body') || {}).textContent || '';
    ov.querySelector('.lgn-cancel').click(); await sleep(60);
  }

  // ── FAIL: preview read failed → fail-closed, no tick ──
  mode='FAIL'; window.__vokterForgetConfirm('c3'); await sleep(350);
  ov = document.querySelector('.lgn-ov');
  if (ov) {
    out.fail_tick = !!ov.querySelector('.fg-tick input');
    out.fail_body = (ov.querySelector('.fg-body') || {}).textContent || '';
    ov.querySelector('.lgn-cancel').click(); await sleep(60);
  }

  // ── restore points list: row with label + "N facts" + Restore; markup inert ──
  mode='RP'; const c1 = document.createElement('div'); document.body.appendChild(c1);
  window.__vokterRenderRestorePoints(c1, ()=>{}); await sleep(250);
  out.rp_rows = c1.querySelectorAll('.memrow').length;
  out.rp_label = (c1.querySelector('.memrow .memc') || {}).textContent || '';
  out.rp_nfacts = [...c1.querySelectorAll('.memrow .mbadge')].map(e => e.textContent.trim());
  out.rp_has_restore = !!c1.querySelector('.memrow .membtn');
  out.rp_injected = c1.querySelectorAll('.memrow img, .memrow b, .memrow script').length;

  // ── D4: a restore-points read error shows an error state, never an empty list ──
  mode='RPERR'; const c2 = document.createElement('div'); document.body.appendChild(c2);
  window.__vokterRenderRestorePoints(c2, ()=>{}); await sleep(250);
  out.rperr_text = c2.textContent || '';

  out.xss_executed = (window.__xss === 1);
  done(out);
})();
</script></body></html>
"""


def _skip(msg):
    print(f"SKIP memory_forget_render: {msg}")
    sys.exit(0)


def _fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def _run_headless(html_path):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        _skip("no google-chrome/chromium on PATH (renderer guard runs where a browser is available)")
    xvfb = shutil.which("xvfb-run")
    argv = ([xvfb, "-a"] if xvfb else []) + [
        chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--virtual-time-budget=6000", "--dump-dom", f"file://{html_path}"]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        _fail("headless render timed out")
    m = re.search(r'<div id="testresult">(.*?)</div>', p.stdout, re.S)
    if not m:
        print("FAIL no testresult in rendered DOM")
        print("--- chrome stdout tail ---"); print(p.stdout[-1500:])
        print("--- chrome stderr tail ---"); print(p.stderr[-800:])
        sys.exit(1)
    return json.loads(_html.unescape(m.group(1)))


def main():
    # Escape "</" → "<\/" so a "</script>" inside an injected string literal can't close this inline
    # <script> tag early (JS treats <\/ as </). json.dumps gives a valid JS string; this keeps it one.
    def _js(s):
        return json.dumps(s).replace("</", "<\\/")
    dom = "".join((f'<{"textarea" if i in ("q","composer") else "input" if i in ("fileInput","visionInput") else "div"} id="{i}"></'
                   f'{"textarea" if i in ("q","composer") else "input" if i in ("fileInput","visionInput") else "div"}>')
                  for i in _DOM_IDS)
    harness = (_HARNESS
               .replace("__DOM__", dom)
               .replace("__APP_JS__", APP_JS)
               .replace("__XSS_FACT__", _js(XSS_FACT))
               .replace("__XSS_LABEL__", _js(XSS_LABEL)))
    d = tempfile.mkdtemp(prefix="vkt_forget_render_")
    hp = os.path.join(d, "harness.html")
    with open(hp, "w") as f:
        f.write(harness)
    try:
        r = _run_headless(hp)
    finally:
        shutil.rmtree(d, ignore_errors=True)

    if not r.get("seam_forget") or not r.get("seam_rp"):
        _fail(f"renderer seams not exposed (app.js did not reach them) — {r}")

    checks = {
        # MANY: tick shown, exactly 5 inline lines, visible "…and 3 more", expands to all 8, markup inert
        "many_rendered":        r.get("many_rendered") is True,
        "many_has_tick":        r.get("many_tick") is True,
        "many_5_lines":         r.get("many_lines_collapsed") == 5,
        "many_more_shown":      r.get("many_more") is True,
        "many_more_counts_3":   "3" in (r.get("many_more_text") or ""),
        "many_expands_to_8":    r.get("many_lines_expanded") == 8,
        "many_fact_is_text":    r.get("many_injected") == 0 and "I am vegetarian" in (r.get("many_first_line") or ""),
        # EMPTY: no tick, "nothing learned only here" explained (silence rule, not an empty box)
        "empty_no_tick":        r.get("empty_tick") is False,
        "empty_explains":       "only" in (r.get("empty_body") or "").lower(),
        # FAIL: fail-closed — no forget offered on a preview read failure
        "fail_no_tick":         r.get("fail_tick") is False,
        "fail_explains":        len(r.get("fail_body") or "") > 0,
        # restore points: rows with label + a GRAMMATICAL count + Restore; markup inert
        "rp_two_rows":          r.get("rp_rows") == 2,
        "rp_label_is_text":     r.get("rp_injected") == 0 and "France" in (r.get("rp_label") or ""),
        # plurals (audit D8): "3 facts" stays plural, ONE fact must NOT read "1 facts"
        "rp_plural_count":      "3 facts" in (r.get("rp_nfacts") or []),
        "rp_singular_count":    "1 fact" in (r.get("rp_nfacts") or []),
        "rp_has_restore":       r.get("rp_has_restore") is True,
        # D4: read error → error state, never a misleading empty list
        "rperr_is_error":       "read" in (r.get("rperr_text") or "").lower(),
        # nothing executed from any injected payload
        "no_xss_executed":      r.get("xss_executed") is not True,
    }
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    fails = [k for k, v in checks.items() if not v]
    if fails:
        print("\nFAILED:", fails, "\nraw:", json.dumps(r))
        sys.exit(1)
    print("\nOK — forget dialog + restore-points surface render correctly (both edges + CSP-safe).")


if __name__ == "__main__":
    main()
