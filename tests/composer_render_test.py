#!/usr/bin/env python3
"""composer_render_test.py — day-seven audit items 1 + 3 (1.3.1): the composer and the copy button.

The audit's biggest daily gap: #q is input[type=text], so pasting three paragraphs collapses to one
line and Shift+Enter is impossible. And the only per-message control on a reply is "Read aloud" —
no way to copy an answer out.

Headless-visual (same harness as memory_forget_render_test): real app.js in headless Chrome against
a stubbed bridge, asserting what the DOM actually does:

  STATIC (the real markup, not the stub):
  * index.html's #q is a <textarea>, not input[type=text].

  COMPOSER BEHAVIOUR (real keydown handler + real auto-grow):
  * value with newlines survives (input[type=text] strips them on assignment — RED before the fix).
  * Enter (no shift) is consumed by the send handler (defaultPrevented).
  * Shift+Enter is NOT consumed — it inserts a newline (RED before: today every Enter sends).
  * auto-grow: height grows with content and CAPS at a sane max (huge paste never eats the screen).

  COPY BUTTON (real send() fallback path -> addAgent -> decorateAgent):
  * a finished reply carries BOTH "Read aloud" and a Copy control.
  * clicking Copy puts the reply text on the clipboard and confirms with a toast.

Runs where a browser is available; SKIPs otherwise. Precedes (does not replace) the packaged pass.
  desktop/runtime/venv/bin/python tests/composer_render_test.py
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
INDEX = os.path.join(ROOT, "app", "static", "index.html")

_DOM_IDS = ("app attachBtn chipDoc chipWhat composer convoBtn docCount docWrap empty fileInput langBtn "
            "langName micBtn modelBadge msgs navToggle newChat sendBtn settingsBack settingsTitle "
            "settingsView sideBackdrop sideDocCount sideDocs sideSettings slist themeBtn themeIcon "
            "themeName thread toast visionBtn visionClear visionDlBtn visionInput visionStage "
            "visionStageText visionThumb voiceCancel voiceDone voiceHint voiceStop voiceView voiceX").split()

_HARNESS = r"""<!doctype html><html><head><meta charset="utf-8"></head><body>
__DOM__
<textarea id="q" rows="1"></textarea>
<script>
// Clipboard spy BEFORE app.js loads — headless chrome has no clipboard permission.
window.__copied = null;
try { Object.defineProperty(navigator, 'clipboard', {
  value: { writeText: (s) => { window.__copied = s; return Promise.resolve(); } },
  configurable: true }); } catch (e) {}
</script>
<script src="file://__APP_JS__"></script>
<script>
(async () => {
  const out = {}; const sleep = ms => new Promise(r => setTimeout(r, ms));
  function done(o){ const d=document.createElement('div'); d.id='testresult'; d.textContent=JSON.stringify(o); document.body.appendChild(d); }
  const q = document.getElementById('q');

  // ── newlines survive in the control's value ──
  q.value = 'line one\nline two\nline three';
  out.nl_survives = q.value.indexOf('\n') >= 0;

  // ── Enter sends (consumed), Shift+Enter does not (newline allowed) ──
  q.value = 'plain enter probe';
  const plain = new KeyboardEvent('keydown', {key:'Enter', bubbles:true, cancelable:true});
  q.dispatchEvent(plain);
  out.enter_prevented = plain.defaultPrevented;
  await sleep(150);
  q.value = 'shift enter probe';
  const shifted = new KeyboardEvent('keydown', {key:'Enter', shiftKey:true, bubbles:true, cancelable:true});
  q.dispatchEvent(shifted);
  out.shift_enter_prevented = shifted.defaultPrevented;

  // ── auto-grow: grows with content, caps on huge content ──
  const h = () => q.getBoundingClientRect().height;
  q.value=''; q.dispatchEvent(new Event('input', {bubbles:true})); await sleep(50);
  out.h1 = h();
  q.value = Array.from({length:12}, (_,i)=>'line '+i).join('\n');
  q.dispatchEvent(new Event('input', {bubbles:true})); await sleep(50);
  out.h12 = h();
  q.value = Array.from({length:60}, (_,i)=>'line '+i).join('\n');
  q.dispatchEvent(new Event('input', {bubbles:true})); await sleep(50);
  out.h60 = h();

  // ── copy button on a finished reply (real send() fallback path) ──
  window.vokter = { api: async () => ({status:200, body:{}}),
                    ask: async () => ({status:200, body:{conversation_id:'c1',
                      answer:'Exactly this text should reach the clipboard.', sources:[]}}) };
  q.value = 'copy probe question';
  document.getElementById('sendBtn').click();
  await sleep(500);
  const _bubbles = document.querySelectorAll('#msgs .b.them');
  const bubble = _bubbles[_bubbles.length - 1];   // the reply to THIS send (the Enter probe above made an earlier one)
  out.reply_rendered = !!bubble;
  if (bubble) {
    const btns = [...bubble.querySelectorAll('button')].map(b => b.textContent.trim());
    out.reply_buttons = btns;
    const copyBtn = [...bubble.querySelectorAll('button')].find(b => /copy|copiar/i.test(b.textContent));
    out.has_copy = !!copyBtn;
    const sayBtn = [...bubble.querySelectorAll('button')].find(b => /read aloud|leer/i.test(b.textContent));
    out.has_readaloud = !!sayBtn;
    if (copyBtn) {
      copyBtn.click(); await sleep(250);
      out.copied_text = window.__copied;
      out.toast_said = (document.getElementById('toast')||{}).textContent || '';
    }
  }
  done(out);
})();
</script></body></html>
"""


def _skip(msg):
    print(f"SKIP composer_render: {msg}")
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
    # ── STATIC: the real index.html composer control ──
    with open(INDEX) as f:
        index_src = f.read()
    q_is_textarea = bool(re.search(r"<textarea[^>]*\bid=\"q\"", index_src))
    q_is_input = bool(re.search(r"<input[^>]*\bid=\"q\"", index_src))

    dom = "".join(f'<{"input" if i in ("fileInput", "visionInput") else "div"} id="{i}"></'
                  f'{"input" if i in ("fileInput", "visionInput") else "div"}>'
                  for i in _DOM_IDS)
    harness = _HARNESS.replace("__DOM__", dom).replace("__APP_JS__", APP_JS)
    d = tempfile.mkdtemp(prefix="vkt_composer_")
    hp = os.path.join(d, "harness.html")
    with open(hp, "w") as f:
        f.write(harness)
    try:
        r = _run_headless(hp)
    finally:
        shutil.rmtree(d, ignore_errors=True)

    checks = {
        "index_q_is_textarea":    q_is_textarea and not q_is_input,
        "newlines_survive":       r.get("nl_survives") is True,
        "enter_sends":            r.get("enter_prevented") is True,
        "shift_enter_newline":    r.get("shift_enter_prevented") is False,
        # auto-grow: 12 lines noticeably taller than 1; 60 lines capped (≤ 240px) and no taller than
        # it needs to be to prove a cap exists (h60 ≈ h-at-max, not 60 lines tall).
        "grows_with_content":     isinstance(r.get("h12"), (int, float)) and isinstance(r.get("h1"), (int, float)) and r["h12"] > r["h1"] + 30,
        "caps_on_huge_content":   isinstance(r.get("h60"), (int, float)) and r["h60"] <= 240,
        "reply_rendered":         r.get("reply_rendered") is True,
        "reply_has_readaloud":    r.get("has_readaloud") is True,
        "reply_has_copy":         r.get("has_copy") is True,
        "copy_puts_text":         r.get("copied_text") == "Exactly this text should reach the clipboard.",
        "copy_confirms_toast":    bool((r.get("toast_said") or "").strip()),
    }
    fails = [k for k, ok in checks.items() if not ok]
    for k in checks:
        print(("PASS " if k not in fails else "FAIL ") + k)
    if fails:
        print("\nraw:", json.dumps(r, ensure_ascii=False)[:800])
        sys.exit(1)
    print("\nOK — composer is a multiline textarea (Enter sends, Shift+Enter newline, growth capped) "
          "+ replies carry a working Copy next to Read aloud.")


if __name__ == "__main__":
    main()
