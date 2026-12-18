#!/usr/bin/env bash
# CI suite runner — the anti-regression ratchet.
#
# Every test here is a SCRIPT-test (its own main + check()/FAILS + sys.exit(1) on red;
# they are NOT pytest tests — pytest collects nothing from them). Each is invoked the
# way its docstring documents: `python tests/<name>.py` with throwaway VOKTER_DB /
# VOKTER_DB_KEY env. The interpreter comes from $PYTHON (CI: a venv built from
# app/requirements.lock with --require-hashes; dev: desktop/runtime/venv).
#
# HERMETIC ONLY. What does NOT run here, and where its real venue is:
#   * the full containment fire-test (bwrap + pasta + nftables + real Chromium +
#     dual-stack IPv6) — needs a VM; venue = `vokter-backend --containment-selftest`
#     on the frozen .deb in the clean-VM acceptance (151/0 as of 2026-11-25).
#   * memory_precision_eval / memory_retrieval_eval — need a live Ollama with bge-m3.
#   * browser_containment_fire.py — needs bwrap/pasta on the host.
#   * mirror_completeness_gate.py — PRE-RELEASE gate: HEADs (and hashes) every mirror-served
#     GGUF at MODEL_ASSETS_BASE to prove the host actually serves what CATALOG/MIRROR_MODELS
#     promise. Needs outbound HTTPS → not hermetic. RUN IT before cutting a release or shipping
#     a model remap (a missing asset 404s a fresh install but is invisible to the suite below).
#   * core_memory_turn_gate.py — PRE-RELEASE gate: the PIPELINE arm is hermetic, but the GENERATION
#     arm (A/B chat-model x depth) needs a live Ollama; run before a release / any chat-model swap.
# See .github/workflows/README.md for the full honesty map.
set -u
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-desktop/runtime/venv/bin/python}"
command -v "$PYTHON" >/dev/null || PYTHON="$(pwd)/${PYTHON}"

SCRATCH="$(mktemp -d /tmp/vokter-ci.XXXXXX)"
trap 'rm -rf "$SCRATCH"' EXIT

PASS=(); FAIL=()
run () { # run <name> [extra env K=V ...]
  local name="$1"; shift
  local dir="$SCRATCH/$name"; mkdir -p "$dir"
  echo "──── $name"
  if env VOKTER_DB="$dir/x.db" VOKTER_DB_KEY=ci-throwaway "$@" \
       "$PYTHON" "tests/$name.py" > "$dir/out.log" 2>&1; then
    echo "PASS $name"; PASS+=("$name")
  else
    echo "FAIL $name (exit $?) — last lines:"; tail -15 "$dir/out.log" | sed 's/^/    /'
    FAIL+=("$name")
  fi
}

runjs () { # runjs <label> <path-to-.js> — a plain-node unit test (no browser)
  local label="$1" js="$2"
  echo "──── $label"
  if node "$js" > "$SCRATCH/$label.log" 2>&1; then
    echo "PASS $label"; PASS+=("$label")
  else
    echo "FAIL $label — last lines:"; tail -15 "$SCRATCH/$label.log" | sed 's/^/    /'
    FAIL+=("$label")
  fi
}

# ── capability gateway + its source-level tripwires (enforce_http wiring, no --no-sandbox) ──
run safety_test
# ── loopback auth hardening (C1: host-gate, require_human, redirect validation) ──
run loopback_auth_test
# ── browser cage env by inclusion (A4) ──
run cage_env_test
# ── zero outbound on default boot; voice is on-demand (beacon) ──
run boot_no_beacon_test
# ── P2 personal-memory gate + conversation gate + budget cap ──
run memory_gate_test
run conversation_gate_test
# ── a stopped/errored stream must still persist the user's turn (selective-forgetting gate) ──
run stream_turn_persistence_test
# ── oracle-safe "history unreadable" signal (SPEC §4 silence fix) ──
run history_silence_test
# ── conversation list/resume/delete: human-gated, oracle-safe, facts-survive-delete, error≠empty ──
run conversation_list_test
run memory_budget_test
# ── DB migration on a keyed SQLCipher fixture (Ollama stubbed) ──
run migration_test
# ── fact provenance (origin enum + 1:N mentions) — schema + write-path half (SPEC §4, half 1) ──
run memory_provenance_test
# ── dedup key MUST stay exact normalized equality (protects the FORGET guarantee, not just dedup) ──
run dedup_key_is_rulebased_test
# ── headless-visual guard for the forget dialog + restore-points surface (SKIPs without a browser) ──
run memory_forget_render_test
# ── 1.3.1 day-seven items 1+3: multiline composer (Enter/Shift+Enter, capped auto-grow) + copy-on-reply ──
run composer_render_test
# ── 1.3.1 day-seven item 2: chat-model role from engine capabilities; embedder unpickable + boot heal ──
run chat_model_role_test
# ── 1.4 item B: durable UI prefs in the encrypted DB (store/routes/injection) + the renderer wiring ──
run ui_prefs_test
run prefs_render_test
# ── route-shadow guard: a literal path must never sit behind an earlier parameterized sibling (routing-level) ──
run route_shadow_test
# ── secret non-leakage probe ──
run secret_leakage_probe_test
# ── input-edge credential redaction: unit, door coverage, and the echo-stub 6-channel probe ──
run secret_redaction_test
run door_coverage_test
run privacy_redaction_probe_test
# ── A2A trust boundary ──
run a2a_trust_boundary_test
# ── OAuth broker (PKCE, loopback) ──
run oauth_broker_test
# ── Tier-3 structural/unit guarantees (all DORMANT paths; mocks, no network, no funds) ──
run web_pay_test
run web_pay_e2e_test
run web_pay_nwc_test
run web_pay_x402_test
run web_login_e2e_test
run web_login_injector_test
run web_login_confirm_render_test
run email_send_test
run injector_test
# ── sovereign sideload sha256 (file:// mirror, Ollama API stubbed) ──
run sideload_test
# ── mirror-model prompt templates pinned by hash (silent drift = privacy defect) ──
run template_pin_test
# ── hardware tier picker ──
run hwdetect_test
# ── boot provisioning never pulls the Catalan model (salamandra stays on-demand) ──
run boot_provisioning_test
# ── loading screen's honest first-run total: aggregate over models pulled THIS run (UX fix #3) ──
run download_total_test
# ── entity layer heuristics (stdlib-only evals, adversarial fixtures) ──
run entity_link_eval
run entity_relation_eval

# ── Electron origin guard (pure predicates; node) ──
echo "──── originguard_test.js"
if node tests/originguard_test.js > "$SCRATCH/originguard.log" 2>&1; then
  echo "PASS originguard_test.js"; PASS+=("originguard_test.js")
else
  echo "FAIL originguard_test.js — last lines:"; tail -15 "$SCRATCH/originguard.log" | sed 's/^/    /'
  FAIL+=("originguard_test.js")
fi

# ── renderer invariants: settings-row icons + i18n parity (first-impression fixes #1/#4) ──
runjs app_renderer_test.js tests/app_renderer_test.js
# ── loading-screen render mapping: SVG shield + aggregate-total disclosure (fixes #2/#3) ──
runjs "loading.js.test.js" desktop/electron/loading.js.test.js

echo
echo "==== CI suite: ${#PASS[@]} passed / ${#FAIL[@]} failed ===="
if [ "${#FAIL[@]}" -gt 0 ]; then
  printf 'RED: %s\n' "${FAIL[@]}"
  exit 1
fi
echo "ALL GREEN"
