// Static renderer invariants for app/static/app.js — plain node, no DOM (the renderer is an IIFE that
// can't be required). Parses the source to guard two first-impression regressions:
//   #1  a Settings row whose `k` has no ICONS entry → a blank icon AND a literal "undefined" in the DOM
//       (the shipped "Vokter's rules" bug). Invariant: ROWS keys ⊆ ICONS keys, + the lookup is guarded.
//   #4  a cold-load / i18n key present in one language only (drift). Invariant: wakingModel in EN AND ES.
// Run: `node tests/app_renderer_test.js`.
'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const src = fs.readFileSync(path.join(__dirname, '..', 'app', 'static', 'app.js'), 'utf8');

// --- #1: every ROWS row.k has an ICONS entry ---
const iconsBlock = src.match(/const ICONS\s*=\s*\{([\s\S]*?)\n\s*\};/);
assert.ok(iconsBlock, 'could not locate the ICONS map');
const iconKeys = new Set([...iconsBlock[1].matchAll(/(\w+)\s*:/g)].map((m) => m[1]));

const rowsBlock = src.match(/const ROWS\s*=\s*\[([\s\S]*?)\];/);
assert.ok(rowsBlock, 'could not locate the ROWS list');
// \b so `k:'…'` doesn't also match the `k` inside `lk:'…'`
const rowKeys = [...rowsBlock[1].matchAll(/\bk:'(\w+)'/g)].map((m) => m[1]);
assert.ok(rowKeys.length >= 8, `sanity: expected many settings rows, found ${rowKeys.length}`);

for (const k of rowKeys) {
  assert.ok(
    iconKeys.has(k),
    `settings row '${k}' has no ICONS['${k}'] — it renders a blank icon and leaks a literal "undefined"`
  );
}

// --- #1 guard: a FUTURE missing key must never inject "undefined" again ---
assert.ok(
  /\(ICONS\[row\.k\]\s*\|\|\s*''\)/.test(src),
  "the icon lookup must be guarded as (ICONS[row.k]||'') so a missing key can never leak undefined"
);

// --- #4: the cold-load key is defined in BOTH languages (EN + ES), not one ---
const wakingCount = [...src.matchAll(/wakingModel\s*:/g)].length;
assert.ok(
  wakingCount >= 2,
  `wakingModel must exist in both the EN and ES i18n blocks (found ${wakingCount})`
);

console.log('ALL GREEN — app renderer invariants (settings icons, guard, i18n parity)');
