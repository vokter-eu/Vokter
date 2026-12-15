// Phase 3.3-D (step 2c): render download progress on the loading screen.
//
// applyProgress() is PURE — it takes an event and an `els` adapter (setTitle,
// setStatus, setFill, mode) — so the phase→UI mapping unit-tests in node with a
// fake adapter (loading.js.test.js). The browser bootstrap at the bottom wires
// that adapter to the real DOM and to window.vokter.onDownloadProgress (the
// one-way channel from preload.js).
//
// Copy rules (Bilal): reassuring, human, NO Ollama jargon on screen — the user
// never sees "pulling", "blob", a sha256, or a model id. A determinate bar while
// bytes flow; a spinner (never a bar stuck at 100%) for the non-download phases.
// English, to match the rest of the UI (app/static/index.html). All on-screen
// wording lives HERE — the orchestrator emits structured index/count, not text —
// so future i18n has a single place to touch.

'use strict';

const PHASE_TEXT = {
  manifest: 'Preparing the download…',
  verifying: 'Verifying the download…',
  writing: 'Almost there…',
};

// Human-readable size for the first-run DISCLOSURE (never a byte count / model id on screen).
function fmtSize(bytes) {
  if (!bytes || bytes <= 0) return '';
  if (bytes >= 1e9) return `~${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes >= 1e6) return `~${Math.round(bytes / 1e6)} MB`;
  return '';
}

// The first-run disclosure shown WHILE the base model downloads: names what is fetched, its size, and
// that it is the ONLY thing leaving the machine — so the user proceeds informed (audit beacon fix #2).
function disclosure(bytes, totalGb) {
  // The advertised TOTAL is the aggregate over ALL models pulled this run (orchestrator → total_gb),
  // so a two-model first run reads "~1.8 GB", not model-1's "~1.4 GB". The per-model byte count is the
  // fallback for when the orchestrator couldn't size the run (total_gb absent) — never a wrong number.
  // The "N of 2" STEP lives in the status line, so the user sees the total AND where they are in it.
  const sz = (typeof totalGb === 'number' && totalGb > 0)
    ? (totalGb >= 1 ? `~${totalGb.toFixed(1)} GB` : `~${Math.round(totalGb * 1000)} MB`)
    : fmtSize(bytes);
  return `One-time download${sz ? ' (' + sz + ')' : ''}: Vokter's AI model, so it runs entirely on `
       + `your device. This is the only thing it fetches — nothing else leaves your machine.`;
}

function applyProgress(p, els) {
  if (p.phase === 'downloading') {
    const pct = Math.max(0, Math.min(100, p.percent));
    els.mode('bar');
    els.setFill(pct);
    els.setTitle("Downloading Vokter's model");
    const ofN = (p.index && p.count) ? `${p.index} of ${p.count} · ` : '';
    els.setStatus(ofN + Math.round(pct) + '%');
    if (els.setNote) els.setNote(disclosure(p.total, p.total_gb));   // aggregate total, every download tick
    return;
  }
  if (p.phase === 'done') {
    // done fires PER model. Only the last one means "downloads finished, backend
    // is coming up". A non-last done is transient — the next model's events land
    // in milliseconds — so leave the screen as-is and avoid a flicker.
    const last = (p.index && p.count) ? p.index === p.count : true;
    if (last) {
      els.mode('spinner');
      els.setTitle('Starting Vokter…');
      els.setStatus('Almost ready.');
      if (els.setNote) els.setNote('');                    // download done — drop the disclosure
    }
    return;
  }
  // manifest / verifying / writing / anything else → indeterminate spinner,
  // never a filled bar.
  els.mode('spinner');
  els.setTitle("Downloading Vokter's model");
  els.setStatus(PHASE_TEXT[p.phase] || 'Preparing…');
}

// --- browser bootstrap (skipped under node's unit test) ---------------------
if (typeof document !== 'undefined') {
  const $ = (s) => document.querySelector(s);
  const spinner = $('.spinner');
  const progress = $('.progress');
  const fill = $('.fill');
  const els = {
    setTitle: (t) => { $('.title').textContent = t; },
    setStatus: (t) => { $('.status').textContent = t; },
    setNote: (t) => { const n = $('.note'); if (n) n.textContent = t; },
    setFill: (pct) => { fill.style.width = pct + '%'; },
    mode: (m) => {
      const bar = m === 'bar';
      // 'block', NOT '': the .progress CSS default is display:none, so clearing the inline style would
      // fall BACK to none and the bar would never actually show (the shipped first-run bug this fix is
      // about). An explicit value overrides the CSS. The spinner's CSS has no display rule, so '' is fine.
      progress.style.display = bar ? 'block' : 'none';
      spinner.style.display = bar ? 'none' : '';
    },
  };
  if (typeof window !== 'undefined' && window.vokter) {
    window.vokter.onDownloadProgress((p) => applyProgress(p, els));
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { applyProgress };
}
