"""Red-first for the loading screen's HONEST download total (first-impression UX fix #3).

The splash used to advertise "~1.4 GB" (model 1's size) during a ~1.8 GB two-model first run. The fix:
the orchestrator emits an aggregate `total_gb` computed over the models ACTUALLY pulled THIS run, from
the sizes already pinned in hwdetect (CATALOG size_gb for registry chat models; MIRROR byte size for our
GGUFs). The load-bearing edge: a RETURNING user who already has the chat model but is missing only the
embedder downloads ~0.4 GB and must NOT be told "~1.8 GB" — so the total is scoped to to_pull, not the
static (chat, embed) plan.

Run:  desktop/runtime/venv/bin/python tests/download_total_test.py
"""
import os
import sys

os.environ.setdefault("VOKTER_KEY_SOURCE", "file")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))
sys.path.insert(0, os.path.join(HERE, "..", "desktop"))

import hwdetect
import orchestrator

FAILS = []
def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)

# --- hwdetect.download_size_gb: pinned sizes, unknown → None (never a guess) ---
check(abs((hwdetect.download_size_gb("qwen3:1.7b") or 0) - 1.4) < 1e-6,
      f"qwen3:1.7b should be 1.4 GB (CATALOG size_gb), got {hwdetect.download_size_gb('qwen3:1.7b')}")
emb = hwdetect.download_size_gb("bge-m3")
check(emb is not None and 0.3 < emb < 0.6,
      f"bge-m3 should derive ~0.4 GB from its pinned byte size, got {emb}")
check(hwdetect.download_size_gb("no-such-model-xyz") is None,
      "an unknown model must return None (caller falls back, never advertises a guess)")

# --- _first_run_total_gb: aggregate over the models pulled THIS run ---
full = orchestrator._first_run_total_gb(["qwen3:1.7b", "bge-m3"])
check(full is not None and abs(full - 1.8) < 0.11,
      f"full first run (chat+embed) should read ~1.8 GB, got {full}")

# THE EDGE: returning user missing only the embedder → ~0.4 GB, NOT the full 1.8
embed_only = orchestrator._first_run_total_gb(["bge-m3"])
check(embed_only is not None and embed_only < 0.6,
      f"embed-only run must advertise ~0.4 GB, not the full first-run total, got {embed_only}")

# Guards: nothing to pull / any unknown size → None (UI shows per-model size, never a wrong total)
check(orchestrator._first_run_total_gb([]) is None,
      "an empty to_pull must yield None (no bogus 0 GB / no total at all)")
check(orchestrator._first_run_total_gb(["no-such-model-xyz"]) is None,
      "any unknown size must collapse the whole total to None")

if FAILS:
    print(f"\n{len(FAILS)} FAILED")
    sys.exit(1)
print("ALL GREEN — download total aggregate (incl. the returning-user edge)")
