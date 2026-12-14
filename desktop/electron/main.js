// Vokter desktop shell — Phase 3.1: the "hollow" Electron window.
//
// Scope of this phase, deliberately narrow:
//   * launch the EXISTING Python orchestrator (desktop/orchestrator.py) as a child,
//   * show a loading screen until the backend answers on 127.0.0.1:8081,
//   * then load that URL into the window,
//   * and — the part that actually matters — shut the orchestrator down cleanly
//     on quit so we never orphan Ollama or the backend holding the port.
//
// What this phase does NOT do (on purpose): package anything, touch the DB key,
// or move the key to the OS keychain (that is 3.2). The Node side reimplements
// ZERO orchestration — orchestrator.py remains the single source of truth for
// booting and supervising Ollama + the backend.
// (Phase 3.3-D later adds ONE thing: a one-way, receive-only preload channel
// that relays the orchestrator's model-download progress to the loading screen.)

const { app, BrowserWindow, ipcMain, session, shell } = require('electron');
const { spawn } = require('child_process');
const http = require('http');
const crypto = require('crypto');
const path = require('path');
const fs = require('fs');
const { makeGuards } = require('./originguard');
const { LineBuffer, parseProgressLine, parseGuardrailLine } = require('./progress_pipe');
const { pickFreePort } = require('./netutil');
const { guardrailHtml } = require('./guardrail_screen');
const { installCsp } = require('./csp');

// …/Vokter/desktop/electron -> …/Vokter (dev layout only; not valid when packaged)
const REPO_ROOT = path.resolve(__dirname, '..', '..');

// Phase 3.3-C (C0): resolve the desktop "home" — where the frozen binary and its
// runtime resources (Ollama, etc.) live — from WHERE WE ACTUALLY ARE:
//   * dev (electron .)         -> the repo's desktop/ tree, exactly as before.
//   * packaged (.deb/AppImage) -> the extraResources copy under resourcesPath,
//       laid out to MIRROR desktop/ so the orchestrator finds everything by its
//       usual relative paths. We hand that home to the child via
//       VOKTER_DESKTOP_HOME (which orchestrator._here() already honours), because
//       the orchestrator's own parents[3] guess assumes the dev layout, which a
//       package does not reproduce.
// In dev, DESKTOP_HOME === REPO_ROOT/desktop, so every path below is byte-for-byte
// what it was before — dev behaviour is unchanged.
const PACKAGED = app.isPackaged;
const DESKTOP_HOME = PACKAGED
  ? path.join(process.resourcesPath, 'desktop')
  : path.join(REPO_ROOT, 'desktop');

const ORCHESTRATOR = path.join(DESKTOP_HOME, 'orchestrator.py');
const PYTHON = process.env.VOKTER_PYTHON || 'python3';
// The frozen binary's --orchestrate mode (3.3-A): boots the whole stack from
// inside the bundle, so a user machine needs no system python3.
const FROZEN_BIN = path.join(DESKTOP_HOME, 'freeze', 'dist', 'vokter-backend', 'vokter-backend');
const VENV_DIR = path.join(DESKTOP_HOME, 'runtime', 'venv');

// Mirror orchestrator.backend_flavour(): a dev box (has the venv) runs the
// Python source so freshly edited code is never shadowed by a stale freeze; a
// user machine (no venv) runs the frozen binary. VOKTER_DESKTOP_ORCHESTRATOR
// forces 'python' or 'frozen'.
function orchestratorCommand() {
  const forced = (process.env.VOKTER_DESKTOP_ORCHESTRATOR || '').trim().toLowerCase();
  // A packaged app has neither a venv nor a system python3 to rely on — always
  // the frozen binary. In dev, keep the venv-vs-frozen choice unchanged.
  const useFrozen = PACKAGED || forced === 'frozen' || (forced !== 'python' && !fs.existsSync(VENV_DIR));
  return useFrozen
    ? { cmd: FROZEN_BIN, args: ['--orchestrate'] }
    : { cmd: PYTHON, args: [ORCHESTRATOR] };
}

// Must match orchestrator.py's BACKEND_PORT (same env var, same default).
// Per-instance backend port (#2): chosen once at startup — a free port unless the
// env pins one (dev/tests). main.js polls/loads ONLY this port, so an orphaned
// backend squatting on a different port can never be adopted (the zombie bug).
let backendPort = null;
const healthUrl = () => `http://127.0.0.1:${backendPort}/`;

// ─── Navigation fence (ALTO-3): keep external web content out of the trusted shell ───────────────
// After CRITICAL-1 the IPC bridges attach a valid human-session token, so a navigation hijack would be
// AUTHENTICATED access to window.vokter. This fence shuts that door: external links open in the SYSTEM
// browser (never a new Vokter-chrome window), and top-level navigation is confined to our own loopback
// origin, so a clicked/dragged external link can never point the main webContents (and its token-bearing
// bridge) at an attacker page.
const _guards = makeGuards(() => backendPort);
app.on('web-contents-created', (_e, contents) => {
  contents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) { try { shell.openExternal(url); } catch { /* ignore */ } }
    return { action: 'deny' };                       // never open an in-app Electron window
  });
  const fence = (ev, url) => {
    if (_guards.isOwn(url)) return;                   // same-origin app navigation is allowed
    ev.preventDefault();                              // block the navigation…
    if (/^https?:\/\//i.test(url)) { try { shell.openExternal(url); } catch { /* ignore */ } }  // …hand http(s) to the system browser
  };
  contents.on('will-navigate', fence);
  contents.on('will-redirect', fence);
});

// Reject IPC from any frame that is not our own app surface (defence-in-depth behind the fence): even
// if a frame were somehow pointed at a foreign origin, window.vokter / vokter:api stay inert to it — so
// the human-session token the bridges attach can never be driven from attacker content. Wrapping
// ipcMain.handle/on ONCE covers every bridge (current and future) with no per-handler opt-in to forget.
function _senderIsApp(event) {
  try { return _guards.senderIsApp(event && event.senderFrame && event.senderFrame.url); }
  catch { return false; }
}
const _ipcHandle = ipcMain.handle.bind(ipcMain);
ipcMain.handle = (channel, fn) => _ipcHandle(channel, (event, ...args) =>
  _senderIsApp(event) ? fn(event, ...args) : { status: 403, body: null });
const _ipcOn = ipcMain.on.bind(ipcMain);
ipcMain.on = (channel, fn) => _ipcOn(channel, (event, ...args) => {
  if (_senderIsApp(event)) fn(event, ...args);
});

// Human-session token (P2): minted ONCE per Electron launch and handed to the backend
// on EVERY spawn (see startOrchestrator) so it survives a Start-fresh respawn without
// desyncing — the backend re-reads the same value, the reloaded renderer re-reads it
// via the IPC proxy. It authorises personal memory to reach ONLY this local human
// session; internal callers (A2A/Nostr/MCP) never hold it. It lives ONLY in the main
// process — never in page JS — so a renderer XSS cannot steal it. See
// docs/threat-model-prompt-injection.md §7-8.
const HUMAN_SESSION_TOKEN = crypto.randomBytes(32).toString('hex');

let win = null;
let child = null;
let childExited = false;   // orchestrator process has terminated
let ready = false;         // backend answered → real UI is loaded
let lastProgress = null;   // most recent download-progress event, for replay
let guardrailEvent = null; // parsed [guardrail] facts if the boot halted at the guardrail
let halted = false;        // stopped at the guardrail screen, awaiting the user's choice
let restarting = false;    // a start-fresh respawn is in flight (anti double-click)
const stderrTail = [];     // last lines of orchestrator stderr, for the error screen

function createWindow() {
  win = new BrowserWindow({
    width: 1100,
    height: 780,
    title: 'Vokter',
    backgroundColor: '#0f1115',
    webPreferences: {
      // We only ever load trusted localhost, and keep the renderer locked down:
      // contextIsolation ON, no nodeIntegration, sandboxed. The preload is a
      // single ONE-WAY receive channel (download progress) — see preload.js
      // (Phase 3.3-D). No send/invoke is exposed to the page.
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: path.join(__dirname, 'preload.js'),
    },
  });
  win.loadFile(path.join(__dirname, 'loading.html'));

  // The loading page may finish loading AFTER the first progress events arrive
  // (Ollama can start pulling within a second). Replay the latest event once the
  // page is ready so the bar never starts blank. Guard on !ready so this never
  // fires for the real UI (which loads only after ready flips true).
  win.webContents.on('did-finish-load', () => {
    if (!ready && lastProgress && win && !win.isDestroyed()) {
      win.webContents.send('download-progress', lastProgress);
    }
  });
}

// A parsed [progress] event from the orchestrator → the loading screen. Only
// while we're still on that screen (!ready); once the backend is up the real UI
// has replaced it and there is nothing more to download.
function onProgress(ev) {
  lastProgress = ev;
  if (win && !win.isDestroyed() && !ready) {
    win.webContents.send('download-progress', ev);
  }
}

function startOrchestrator(opts = {}) {
  const { cmd, args } = orchestratorCommand();
  // When packaged, tell the orchestrator where its resources live (see
  // DESKTOP_HOME above) and give it a real cwd — REPO_ROOT points inside the
  // asar and is not a usable directory. In dev nothing changes.
  const env = { ...process.env };
  if (PACKAGED) env.VOKTER_DESKTOP_HOME = DESKTOP_HOME;
  // Bind the backend to OUR per-instance port (chosen at startup, reused across a
  // start-fresh respawn) so we only ever adopt our own child's backend.
  env.VOKTER_DESKTOP_BACKEND_PORT = String(backendPort);
  // Hand the backend THIS launch's human-session token on every spawn (initial and
  // Start-fresh respawn), exactly like the port above — so the token the backend
  // compares against and the token the renderer presents can never drift apart.
  env.VOKTER_HUMAN_SESSION_TOKEN = HUMAN_SESSION_TOKEN;
  // Start-fresh respawn (the user clicked [2]): the orchestrator, seeing this
  // flag, proceeds past the keychain guardrail create-only (see orchestrator.py).
  // Transient to THIS launch only.
  if (opts.startFresh) env.VOKTER_START_FRESH = '1';

  // Reset per-launch state; on a respawn put the loading spinner back up. `ready`
  // is reset with the rest so a respawn re-polls (pollUntilReady early-returns if
  // `ready` is still true from a prior/foreign backend).
  childExited = false;
  guardrailEvent = null;
  ready = false;
  if (opts.startFresh && win && !win.isDestroyed()) {
    win.loadFile(path.join(__dirname, 'loading.html'));
  }

  child = spawn(cmd, args, {
    cwd: PACKAGED ? DESKTOP_HOME : REPO_ROOT,
    stdio: ['ignore', 'pipe', 'pipe'],
    env,
  });

  // Surface the orchestrator's own logs in our stdout so `[orchestrator] …`
  // and, critically, `[orchestrator] FATAL: …` lines are visible — AND pick the
  // machine-readable `[progress] …` lines out of the same stream to drive the
  // download bar. stdout arrives as byte chunks, not lines, so we buffer and
  // split on '\n' (see progress_pipe) before parsing — otherwise a JSON line
  // split across two chunks would parse-fail intermittently.
  const outBuf = new LineBuffer();
  child.stdout.on('data', (d) => {
    process.stdout.write(d);
    for (const line of outBuf.push(d)) {
      const prog = parseProgressLine(line);
      if (prog) { onProgress(prog); continue; }
      // The guardrail emits its structured facts just before die(); remember them
      // and render the choice screen when the child exits (below).
      const guard = parseGuardrailLine(line);
      if (guard) guardrailEvent = guard;
    }
  });
  child.stderr.on('data', (d) => {
    process.stderr.write(d);
    stderrTail.push(d.toString());
    while (stderrTail.length > 40) stderrTail.shift();
  });

  // Spawn itself failing (ENOENT on a wrong FROZEN_BIN path or an unusable cwd —
  // exactly the failure mode C0's packaged paths could hit) emits 'error', NOT
  // 'exit'. Without this handler that error is unhandled and the user sits on the
  // loading spinner forever. Route it to the same diagnostic error screen.
  child.on('error', (err) => {
    childExited = true;
    stderrTail.push(`failed to launch the background service: ${err.message}\n`);
    if (!ready) showError(null, err.code || 'spawn-error');
  });

  // 'exit' fires as soon as the process dies — use it only to stop polling and to
  // finish a pending quit. The SCREEN decision waits for 'close' (below).
  child.on('exit', () => {
    childExited = true;
    if (app.isQuitting) app.quit();
  });

  // 'close' fires AFTER the stdio streams have drained, so every [guardrail] line
  // is already parsed — this closes the exit-beats-stdout race (#4). We also flush
  // any final unterminated line as a belt. With the per-instance port, `ready` is
  // true only if OUR backend answered, so a halted boot can't be masked (#3).
  child.on('close', (code, signal) => {
    for (const line of outBuf.flush()) {
      const g = parseGuardrailLine(line);
      if (g) guardrailEvent = g;
    }
    if (!app.isQuitting) {
      // A halted boot is AUTHORITATIVE: the guardrail screen wins regardless of a
      // foreign `ready` — guardrailEvent and a genuine own-backend `ready` are
      // mutually exclusive (the guardrail halts before any backend binds our port).
      if (guardrailEvent) {
        console.log('Vokter: the keychain guardrail halted the boot — showing the recovery screen.');
        showGuardrail(guardrailEvent);
      } else if (!ready) {
        console.log('Vokter: the background service exited before it was ready — showing the error screen.');
        showError(code, signal);
      }
    }
  });

  pollUntilReady();
}

function pollUntilReady() {
  const attempt = () => {
    if (childExited || ready) return;
    const req = http.get(healthUrl(), (res) => {
      res.resume();
      if (res.statusCode && res.statusCode < 500) {
        ready = true;
        if (win && !win.isDestroyed()) win.loadURL(healthUrl());
      } else {
        setTimeout(attempt, 500);
      }
    });
    req.on('error', () => setTimeout(attempt, 500));
    req.setTimeout(2000, () => req.destroy());
  };
  // No overall deadline here on purpose: first run pulls ~2 GB of models, which
  // can take minutes. The abort condition is the child dying (childExited),
  // handled above — not an arbitrary timer.
  attempt();
}

function showError(code, signal) {
  if (!win || win.isDestroyed()) return;
  const esc = (s) => s.replace(/[<>&]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' }[c]));
  const detail = esc(stderrTail.join('').slice(-2000)) || 'No output captured.';
  const html = `<!doctype html><meta charset="utf-8">
<style>
  body { background:#0f1115; color:#e6e6e6; font-family:system-ui,-apple-system,sans-serif;
         padding:2.5rem; line-height:1.5; }
  h1 { color:#ff6b6b; font-size:1.25rem; margin:0 0 .5rem; }
  p  { color:#b8bcc4; }
  pre{ white-space:pre-wrap; background:#181b21; padding:1rem; border-radius:8px;
       color:#c9c9c9; font-size:.8rem; max-height:52vh; overflow:auto; }
</style>
<h1>Vokter could not start</h1>
<p>The background service exited (code ${code}, signal ${signal || 'none'}) before it was ready.</p>
<pre>${detail}</pre>`;
  win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
}

// The guardrail halted a blank boot. Show a reassuring, plain-language screen
// with a clickable [2] "Start fresh". Copy is composed from the structured facts
// — no "guardrail"/"keychain" jargon reaches the user.
function showGuardrail(ev) {
  if (!win || win.isDestroyed()) return;
  halted = true;
  win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(guardrailHtml(ev)));
}

// The renderer's ONE privileged request: proxy /api/ask through MAIN so the
// human-session token never touches page JS. The page sends only {question,
// conversation_id}; main attaches X-Vokter-Human-Session. Returns {status, body} so
// the renderer keeps its ok/error handling. A renderer XSS could invoke this (and it
// already sees the answer), but cannot read the token to reuse it from another process.
ipcMain.handle('vokter:ask', (_event, body) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const payload = JSON.stringify(body && typeof body === 'object' ? body : {});
  const req = http.request({
    host: '127.0.0.1', port: backendPort, path: '/api/ask', method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(payload),
      'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
    },
  }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* leave null → renderer shows error */ }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  req.on('error', () => resolve({ status: 0, body: null }));
  // Local CPU inference can take minutes (backend's own chat timeout is 300s); allow past it.
  // Resolve explicitly on timeout: req.destroy() with no error argument does NOT emit
  // 'error', so without this the renderer's `await ask()` would hang forever.
  req.setTimeout(310000, () => { req.destroy(); resolve({ status: 0, body: null }); });
  req.write(payload);
  req.end();
}));

// Streaming twin of 'vokter:ask'. Same privileged request, same human-session token
// (this line is the memory bridge — drop it and personal memory silently withholds),
// but the reply is SSE: main parses each `data:` frame and pushes tokens to the renderer
// over 'vokter:ask-token', then resolves this invoke() with the final authoritative
// {answer, sources, conversation_id, memory_withheld} — the same body shape 'vokter:ask'
// returns, so the renderer's end-of-turn handling is unchanged.
// The in-flight streaming request + its resolver, so the renderer's Stop button can end it
// DETERMINISTICALLY. Abort resolves the invoke() itself (not via a stream 'error' event, which
// is unreliable across Node versions) and destroys the request so the backend drops the
// connection → its generator gets CancelledError and discards the partial turn.
let _askStreamReq = null;
let _askStreamFinish = null;
ipcMain.on('vokter:ask-abort', () => {
  const finish = _askStreamFinish;
  if (_askStreamReq) { try { _askStreamReq.destroy(); } catch { /* already gone */ } }
  _askStreamReq = null; _askStreamFinish = null;
  if (finish) finish({ status: 0, body: null });   // resolve NOW — never leave the renderer hanging
});

ipcMain.handle('vokter:ask-stream', (event, body) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  let settled = false;
  const finish = (v) => {                  // idempotent: first caller wins (done / error / timeout / abort)
    if (settled) return; settled = true;
    _askStreamReq = null; _askStreamFinish = null;
    resolve(v);
  };
  const payload = JSON.stringify({ ...(body && typeof body === 'object' ? body : {}), stream: true });
  const req = http.request({
    host: '127.0.0.1', port: backendPort, path: '/api/ask', method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(payload),
      'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,   // SAME bridge as 'vokter:ask'
    },
  }, (res) => {
    res.setEncoding('utf8');
    let buf = '';
    let done = null;      // set from the 'done' frame; the promise resolves with it
    let errored = false;
    res.on('data', (chunk) => {
      buf += chunk;
      let idx;
      // SSE frames are '\n\n'-separated (see chat.py _sse). Parse whole frames only.
      while ((idx = buf.indexOf('\n\n')) !== -1) {
        const frame = buf.slice(0, idx); buf = buf.slice(idx + 2);
        const line = frame.startsWith('data:') ? frame.slice(5).trim() : frame.trim();
        if (!line) continue;
        let msg; try { msg = JSON.parse(line); } catch { continue; }
        if (msg.type === 'token') {
          if (!event.sender.isDestroyed()) event.sender.send('vokter:ask-token', { text: msg.text });
        } else if (msg.type === 'done') {
          done = { answer: msg.answer, sources: msg.sources,
                   conversation_id: msg.conversation_id, memory_withheld: msg.memory_withheld,
                   history_withheld: msg.history_withheld };
        } else if (msg.type === 'error') {
          errored = true;
        }
      }
    });
    res.on('end', () => finish((errored || done == null) ? { status: 502, body: null } : { status: res.statusCode || 200, body: done }));
    res.on('error', () => finish({ status: 0, body: null }));       // socket torn (e.g. abort) — resolve, don't crash
    res.on('aborted', () => finish({ status: 0, body: null }));
  });
  _askStreamReq = req; _askStreamFinish = finish;   // expose for 'vokter:ask-abort'
  req.on('error', () => finish({ status: 0, body: null }));
  // Same generous ceiling as 'vokter:ask' — local CPU inference is slow; resolve on timeout so
  // the renderer's await never hangs forever.
  req.setTimeout(310000, () => { try { req.destroy(); } catch {} finish({ status: 0, body: null }); });
  req.write(payload);
  req.end();
}));

// The renderer's SECOND privileged request: proxy /api/memory/suggest through MAIN so the
// human-session token never touches page JS — same discipline as 'vokter:ask'. This endpoint
// reads the human's own conversation turns to propose personal facts (C2a), so the backend
// gates it on the token: without it the shell-less path (a plain browser / peer / MCP) gets
// no suggestions. The page sends only {message, conversation_id}. Returns {status, body}.
ipcMain.handle('vokter:memory-suggest', (_event, body) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const payload = JSON.stringify(body && typeof body === 'object' ? body : {});
  const req = http.request({
    host: '127.0.0.1', port: backendPort, path: '/api/memory/suggest', method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(payload),
      'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
    },
  }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* leave null → renderer skips suggestions */ }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  req.on('error', () => resolve({ status: 0, body: null }));
  // Fact extraction runs a local model; allow time but resolve on timeout so the renderer's
  // `await memorySuggest()` never hangs (suggestions are best-effort, non-blocking to chat).
  req.setTimeout(120000, () => { req.destroy(); resolve({ status: 0, body: null }); });
  req.write(payload);
  req.end();
}));

// The renderer's memory-management bridge: proxy ALL /api/memory CRUD through MAIN so the
// human-session token never touches page JS (same discipline as vokter:ask/suggest). The page
// sends {op,id,content,source,confidence,confirm}; MAIN WHITELISTS op → method+path — the page
// can never choose an arbitrary path or forge a header — and attaches the token. Destructive
// ops require confirm===true from the page (its confirm() dialog is the human gate; the backend
// re-checks the same confirm flag). Returns {status, body}.
ipcMain.handle('vokter:memory', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  const id = Number.isInteger(r.id) ? r.id : null;
  const idNeeded = ['edit', 'pin', 'unpin', 'delete'];
  if (idNeeded.includes(r.op) && id == null) { resolve({ status: 400, body: null }); return; }
  // Phase A/B entity-layer ops carry their own integer ids; validate here so a bad page
  // request can never build a malformed path.
  const entId = Number.isInteger(r.entityId) ? r.entityId : null;
  const memId = Number.isInteger(r.memId) ? r.memId : null;
  const fromId = Number.isInteger(r.fromId) ? r.fromId : null;
  const intoId = Number.isInteger(r.intoId) ? r.intoId : null;
  if (r.op === 'entityUnlink' && (entId == null || memId == null)) { resolve({ status: 400, body: null }); return; }
  if (r.op === 'entityMerge' && (fromId == null || intoId == null)) { resolve({ status: 400, body: null }); return; }
  let method, path, payload = null;
  switch (r.op) {
    case 'list':  method = 'GET';  path = '/api/memory'; break;
    // People view (entity layer): list people + their facts + typed connections; unlink a
    // wrong fact; merge two same-named people. Same token bridge, page-whitelisted paths.
    case 'entities':     method = 'GET';  path = '/api/memory/entities'; break;
    case 'entityUnlink': method = 'POST'; path = `/api/memory/entities/${entId}/unlink/${memId}`; break;
    case 'entityMerge':
      method = 'POST'; path = '/api/memory/entities/merge';
      payload = JSON.stringify({ from_id: fromId, into_id: intoId });
      break;
    case 'add':
      method = 'POST'; path = '/api/memory';
      payload = JSON.stringify({
        content: String(r.content || ''),
        source: r.source === 'learned' ? 'learned' : 'told',
        confidence: typeof r.confidence === 'number' ? r.confidence : 1.0,
      });
      break;
    case 'edit':
      method = 'PATCH'; path = `/api/memory/${id}`;
      payload = JSON.stringify({ content: String(r.content || '') });
      break;
    case 'pin':   method = 'POST'; path = `/api/memory/${id}/pin`; break;
    case 'unpin': method = 'POST'; path = `/api/memory/${id}/unpin`; break;
    case 'delete':
      if (r.confirm !== true) { resolve({ status: 400, body: null }); return; }
      method = 'DELETE'; path = `/api/memory/${id}?confirm=true`; break;
    case 'forgetAll':
      if (r.confirm !== true) { resolve({ status: 400, body: null }); return; }
      method = 'DELETE'; path = '/api/memory?confirm=true'; break;
    default: resolve({ status: 400, body: null }); return;
  }
  const headers = { 'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN };
  if (payload != null) {
    headers['Content-Type'] = 'application/json';
    headers['Content-Length'] = Buffer.byteLength(payload);
  }
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path, method, headers }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* non-JSON (e.g. 204) → null */ }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(30000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  if (payload != null) rq.write(payload);
  rq.end();
}));

// Generic authenticated API bridge: proxy a same-origin /api call through MAIN so the human-session
// token is attached HERE and never lives in page JS (same discipline as vokter:memory). This is what
// lets the renderer drive the human-gated settings / schedule / browse-allowlist routes. JSON bodies
// only; the page supplies a RELATIVE /api path (absolute URLs rejected, so the bridge can't be turned
// into an SSRF primitive). Read routes may also use it, but ungated GETs still work via plain fetch.
ipcMain.handle('vokter:api', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  const path = typeof r.path === 'string' ? r.path : '';
  const method = String(r.method || 'GET').toUpperCase();
  if (!path.startsWith('/api/') || path.includes('://')) { resolve({ status: 400, body: null }); return; }
  if (!['GET', 'POST', 'PATCH', 'DELETE'].includes(method)) { resolve({ status: 400, body: null }); return; }
  const headers = { 'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN };
  let payload = null;
  if (r.json !== undefined) {
    payload = JSON.stringify(r.json);
    headers['Content-Type'] = 'application/json';
    headers['Content-Length'] = Buffer.byteLength(payload);
  }
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path, method, headers }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* non-JSON (e.g. 204) → null */ }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(30000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  if (payload != null) rq.write(payload);
  rq.end();
}));

// web.login bridge: proxy /api/web/login through MAIN so the human-session token never touches page
// JS (same discipline as vokter:memory). Two-phase + stateless — the page sends {site, identity_ref}
// (phase 1 → 428 carrying the RESOLVED origin for the confirm sheet), then {…, confirm:true} (phase 2
// → the backend dereferences + types the password entirely server-side, status-only). The page never
// carries a secret: there is no value field, and the token lives only here.
ipcMain.handle('vokter:web-login', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  const site = String(r.site || ''); const identity = String(r.identity_ref || '');
  if (!site || !identity) { resolve({ status: 400, body: null }); return; }
  const payload = JSON.stringify({ site, identity_ref: identity, confirm: r.confirm === true });
  const headers = {
    'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(payload),
  };
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path: '/api/web/login', method: 'POST', headers }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* non-JSON → null */ }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(120000, () => { rq.destroy(); resolve({ status: 0, body: null }); });  // a real login navigates + injects
  rq.write(payload); rq.end();
}));

// web.pay bridge: proxy /api/web/pay through MAIN so the human-session token never touches page JS.
// Two-phase + stateless — the page sends {payee, amount_sats} (phase 1 → 428 with payee_domain+amount
// for the confirm sheet), then {…, confirm:true} (phase 2 → a public `lightning:` request). Vokter holds
// nothing that can move money; the request is surfaced as handoff_uri for the renderer to present as a
// QR + deep-link, and the user confirms + signs entirely in their own wallet.
ipcMain.handle('vokter:web-pay', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  const payee = String(r.payee || ''); const amount = Number.isInteger(r.amount_sats) ? r.amount_sats : 0;
  if (!payee || amount <= 0) { resolve({ status: 400, body: null }); return; }
  const payload = JSON.stringify({ payee, amount_sats: amount, confirm: r.confirm === true });
  const headers = {
    'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(payload),
  };
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path: '/api/web/pay', method: 'POST', headers }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null;
      try { parsed = JSON.parse(data); } catch { /* non-JSON → null */ }
      // Phase 2 success: the lightning: invoice is a PUBLIC, inert payment request — the renderer presents
      // it as a QR + deep-link (same as the on-chain rails), so the user pays from their own wallet by
      // scanning or tapping. Surface it as handoff_uri; the raw `handoff` key is dropped to keep one shape.
      if (res.statusCode === 200 && parsed && typeof parsed.handoff === 'string' && parsed.handoff.startsWith('lightning:')) {
        const { handoff, ...safe } = parsed;
        resolve({ status: 200, body: { ...safe, handoff_uri: handoff } });
        return;
      }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(60000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  rq.write(payload); rq.end();
}));

// web.pay opaque-crypto bridge (x402 + direct on-chain). Like vokter:web-pay but the destination is NOT
// human-verifiable, so MAIN holds the CONFIRM-TOKEN between phases — it never reaches page JS. Phase 1
// {rail, asset, network, destination, amount, challenge} → MAIN calls the backend, gets a 428 with a
// confirm_token, STASHES the exact request + token, and returns to the page only the sheet fields
// (incl. verifiable:false + caveat), confirm_token STRIPPED. Phase 2 {confirm:true} → MAIN REPLAYS the
// stashed fields + token (the page cannot substitute an address: it supplies nothing payable in phase 2),
// opens the hand-off (BIP21/EIP-681) in the user's OWN wallet, and returns {status} only. Vokter holds
// no funds/keys and signs nothing.
let pendingOnchainPay = null;   // the single in-flight confirm (fields + token), MAIN-side only
ipcMain.handle('vokter:web-pay-onchain', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  let reqObj, confirm_token = '';
  if (r.confirm === true) {
    if (!pendingOnchainPay) { resolve({ status: 409, body: null }); return; }  // no sheet was confirmed
    reqObj = { ...pendingOnchainPay.req, confirm: true };
    confirm_token = pendingOnchainPay.token;
    pendingOnchainPay = null;                                                   // single-use
  } else {
    reqObj = {
      rail: r.rail === 'x402' ? 'x402' : 'onchain',
      asset: String(r.asset || ''), network: String(r.network || ''),
      destination: String(r.destination || ''), amount: String(r.amount || ''),
      challenge: (r.challenge && typeof r.challenge === 'object') ? r.challenge : null,
      confirm: false,
    };
  }
  const payload = JSON.stringify({ ...reqObj, confirm_token });
  const headers = {
    'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(payload),
  };
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path: '/api/web/pay/onchain', method: 'POST', headers }, (res) => {
    let data = '';
    res.setEncoding('utf8');
    res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null; try { parsed = JSON.parse(data); } catch {}
      // Phase 1: a 428 carries the confirm_token — STASH it in MAIN, strip it from what the page sees.
      if (res.statusCode === 428 && parsed && typeof parsed === 'object') {
        const detail = parsed.detail || parsed;
        pendingOnchainPay = { req: reqObj, token: String(detail.confirm_token || '') };
        const { confirm_token: _drop, ...sheet } = detail;
        resolve({ status: 428, body: sheet });
        return;
      }
      // Phase 2 success: the hand-off is an INERT, public payment request (address/invoice + amount) — the
      // renderer presents it as a QR + deep-link (no secret, no session). Pass the uri through for display;
      // the user opens their own wallet by scanning or tapping "Open in wallet" (→ vokter:open-pay-uri).
      if (res.statusCode === 200 && parsed && parsed.handoff && typeof parsed.handoff.uri === 'string') {
        resolve({ status: 200, body: parsed });
        return;
      }
      resolve({ status: res.statusCode || 0, body: parsed });
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(60000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  rq.write(payload); rq.end();
}));

// Open an inert payment deep-link in the user's OWN wallet (the "Open in wallet" button beside the QR).
// WHITELIST the scheme to the three crypto payment URIs — the page cannot ask MAIN to open an arbitrary
// URL (no http/file/custom-protocol pivot). No session, no signing authority: the wallet shows + confirms.
ipcMain.handle('vokter:open-pay-uri', (_event, uri) => {
  const u = String(uri || '');
  if (/^(lightning:|bitcoin:|ethereum:)/i.test(u)) { try { shell.openExternal(u); } catch {} return true; }
  return false;
});

// Backup & recovery bridge: proxy /api/backup/* through MAIN so the human-session token never
// touches page JS (same discipline as vokter:memory). The page sends {op,...}; MAIN whitelists
// op → method+path. The recovery phrase is returned to the page for display ONCE and never stored.
ipcMain.handle('vokter:backup', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  let method, path, payload = null;
  switch (r.op) {
    case 'status':         method = 'GET';  path = '/api/backup/status'; break;
    case 'setup':
      method = 'POST'; path = '/api/backup/setup';
      payload = JSON.stringify({ words: r.words === 24 ? 24 : 12 });
      break;
    case 'confirmWritten': method = 'POST'; path = '/api/backup/confirm-written'; break;
    case 'export':
      method = 'POST'; path = '/api/backup/export';
      payload = JSON.stringify({ out_path: String(r.outPath || '') });
      break;
    case 'restoreValidate':
      method = 'POST'; path = '/api/backup/restore-validate';
      payload = JSON.stringify({ backup_path: String(r.backupPath || ''), phrase: String(r.phrase || '') });
      break;
    default: resolve({ status: 400, body: null }); return;
  }
  const headers = { 'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN };
  if (payload != null) { headers['Content-Type'] = 'application/json'; headers['Content-Length'] = Buffer.byteLength(payload); }
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path, method, headers }, (res) => {
    let data = ''; res.setEncoding('utf8'); res.on('data', (c) => { data += c; });
    res.on('end', () => { let parsed = null; try { parsed = JSON.parse(data); } catch { /* */ } resolve({ status: res.statusCode || 0, body: parsed }); });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(30000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  if (payload != null) rq.write(payload);
  rq.end();
}));

// Restore (new-machine recovery): the page sends {backupPath, phrase, confirm}. MAIN proxies it to
// restore-apply (which STAGES the restored DB under the data dir without touching the live one), and
// on success RESTARTS the orchestrator — on reboot it swaps the staging into place (_apply_staged_restore)
// and the backend comes up on the restored DB. The human-session token stays in MAIN; the phrase is a
// request body here and never written to disk by MAIN. confirm MUST be true (the backend re-checks).
ipcMain.handle('vokter:restore', (_event, reqIn) => new Promise((resolve) => {
  if (!ready || backendPort == null) { resolve({ status: 0, body: null }); return; }
  const r = (reqIn && typeof reqIn === 'object') ? reqIn : {};
  const payload = JSON.stringify({
    backup_path: String(r.backupPath || ''), phrase: String(r.phrase || ''), confirm: r.confirm === true,
  });
  const headers = { 'X-Vokter-Human-Session': HUMAN_SESSION_TOKEN,
                    'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(payload) };
  const rq = http.request({ host: '127.0.0.1', port: backendPort, path: '/api/backup/restore-apply', method: 'POST', headers }, (res) => {
    let data = ''; res.setEncoding('utf8'); res.on('data', (c) => { data += c; });
    res.on('end', () => {
      let parsed = null; try { parsed = JSON.parse(data); } catch { /* */ }
      resolve({ status: res.statusCode || 0, body: parsed });
      if (res.statusCode === 200 && parsed && parsed.ok) restartForRestore();   // staging ready → reboot into it
    });
  });
  rq.on('error', () => resolve({ status: 0, body: null }));
  rq.setTimeout(60000, () => { rq.destroy(); resolve({ status: 0, body: null }); });
  rq.write(payload); rq.end();
}));

// Reboot the orchestrator into a just-staged restore. Unlike start-fresh (which runs while HALTED),
// restore fires while the backend is RUNNING — so we SIGTERM the live child and respawn only AFTER its
// 'close' has fired, so the running child's close handler still sees ready===true and never flashes the
// error screen (startOrchestrator resets `ready`, so respawning before close would race into it). No
// startFresh flag: that forces create-only mint — the opposite of placing a restored DB.
function restartForRestore() {
  if (restarting) return;
  restarting = true;
  if (win && !win.isDestroyed()) win.loadFile(path.join(__dirname, 'loading.html'));
  const c = child;
  if (c && !childExited) {
    c.once('close', () => { restarting = false; startOrchestrator(); });
    c.kill('SIGTERM');
    setTimeout(() => { if (!childExited && c) c.kill('SIGKILL'); }, 15000);
  } else {
    restarting = false; startOrchestrator();
  }
}

// The window's ONE outbound action: the user clicked [2] "Start fresh". Honour it
// ONLY while halted at the guardrail, and ONLY once — a nervous double click must
// not spawn two orchestrators contending for the ports and Ollama.
ipcMain.on('vokter:start-fresh', () => {
  if (!halted || restarting) return;
  restarting = true;
  halted = false;
  startOrchestrator({ startFresh: true });
});

// --- Lifecycle: the clean-shutdown contract ---------------------------------
// On quit we SIGTERM the orchestrator and WAIT for it to exit before the app
// actually dies. orchestrator.py's own handler then terminate()s Ollama + the
// backend. If we skipped this (or SIGKILLed the parent), we would orphan a
// backend still holding :8081 and an Ollama eating RAM/GPU.
app.on('before-quit', (e) => {
  app.isQuitting = true;
  if (child && !childExited) {
    e.preventDefault();
    child.kill('SIGTERM');
    // Safety net: if the graceful stop hangs, force it. orchestrator.py already
    // gives its own children 10s before SIGKILL, so 15s here is comfortably past that.
    setTimeout(() => {
      if (!childExited && child) child.kill('SIGKILL');
    }, 15000);
  }
});

app.on('window-all-closed', () => {
  app.quit();
});

// Single-instance lock (#1): only one Vokter may run. A second launch fails to
// get the lock and quits silently; the FIRST instance is notified and brings its
// window to the front. This prevents concurrent Vokters — the usual way an
// orphaned backend is born. (The start-fresh respawn is a CHILD process, not a
// new Electron instance, so the lock never interferes with it.)
if (!app.requestSingleInstanceLock()) {
  console.log('Vokter is already running — focusing the existing window and exiting.');
  app.quit();
} else {
  app.on('second-instance', () => {
    if (win && !win.isDestroyed()) {
      if (win.isMinimized()) win.restore();
      win.show();
      win.focus();
    }
  });

  app.whenReady().then(async () => {
    // CSP lote (§8.6): impose the renderer Content-Security-Policy from the shell, on
    // every http(s) response, BEFORE any window loads content. See csp.js for the policy
    // and why the inline <script> blocks were extracted. Covers the http main UI (the
    // attack surface); file://loading and data: screens are our own, uncovered by design.
    installCsp(session.defaultSession);

    // Honour a pinned port (dev/tests); otherwise grab a free one for this run.
    const pinned = parseInt(process.env.VOKTER_DESKTOP_BACKEND_PORT || '', 10);
    try {
      backendPort = Number.isInteger(pinned) && pinned > 0 ? pinned : await pickFreePort();
    } catch (e) {
      // Falling back to the fixed port reopens the shared-port risk — worth a shout.
      console.error('Vokter: could not obtain a free port, falling back to 8081:', e && e.message);
      backendPort = 8081;
    }
    createWindow();
    startOrchestrator();  // spawns + polls; re-invoked with {startFresh} on [2]
  });
}
