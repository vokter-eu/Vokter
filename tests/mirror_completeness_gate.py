"""Mirror completeness gate — PRE-RELEASE, NEEDS NETWORK (NOT hermetic; NOT in run_ci.sh).

The sovereign mirror promise: every MIRROR model the product will sideload on a fresh install
(`source: "mirror"` in hwdetect.CATALOG, provisioned from MIRROR_MODELS) must actually be HOSTED
at MODEL_ASSETS_BASE, with the EXACT bytes the pinned sha256 commits to. If an asset is missing,
a clean install dies at first-run sideload (404) — and NOTHING in the hermetic suite catches it,
because sideload_test serves the GGUF from a local file:// stub. This gate closes that hole.

Measured failure this guards against (2026-11-30): the qwen3:1.7b coronation flipped the default
to a mirror-served model whose GGUF was never uploaded to `models-v1` → HEAD 404 → fresh boot dead,
yet run_ci.sh was 25/25 green.

For EACH mirror asset it checks, RED (exit 1) on any of:
  * CATALOG marks a model `source:"mirror"` but it has no MIRROR_MODELS recipe (broken promise).
  * HEAD is not 200 (missing / 404 / unreachable).
  * Content-Length != the pinned `size` (truncated / wrong file).
  * [full mode] streamed sha256 != the pinned `sha256` (right size, wrong bytes).

Modes:
  * default    — HEAD + size for every asset, THEN a full streaming sha256 of each (downloads the
                 GGUFs; this is a release gate, run deliberately, not per-commit).
  * HEAD-only  — set MIRROR_GATE_HEAD_ONLY=1 to skip the downloads (fast presence+size check; still
                 catches the 404 that shipped). The on-device sideload re-verifies sha256 anyway.

Run (needs outbound HTTPS to the mirror host):
  desktop/runtime/venv/bin/python tests/mirror_completeness_gate.py
  MIRROR_GATE_HEAD_ONLY=1 desktop/runtime/venv/bin/python tests/mirror_completeness_gate.py
Override the host under test (e.g. a staging release) with VOKTER_MODEL_ASSETS_BASE.
"""
import hashlib
import os
import sys
import tempfile
import urllib.error
import urllib.request

# Import the SHIPPING sources of truth. orchestrator is stdlib-only (the bootstrap) and is what
# actually downloads on a real install; hwdetect holds the CATALOG tier table. Guard the import
# the same way sideload_test does so it never reaches for the real keychain / data dir.
os.environ.setdefault("VOKTER_KEY_SOURCE", "file")
os.environ.setdefault("VOKTER_DESKTOP_DATA", tempfile.mkdtemp(prefix="vokter-mirrorgate-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "desktop"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import orchestrator  # noqa: E402  → bootstrap sideloader: bge-m3 + the default chat model
import hardware      # noqa: E402  → app/picker side: salamandra + the default chat model
import hwdetect      # noqa: E402  → CATALOG

HEAD_ONLY = os.getenv("MIRROR_GATE_HEAD_ONLY") == "1"
fails: list[str] = []

# There are TWO MIRROR_MODELS dicts (orchestrator = the bootstrap sideloader; hardware = the
# app/picker) and TWO MODEL_ASSETS_BASE constants — MODEL_MAINTENANCE §B warns they must stay in
# sync. They are deliberately NOT identical (bge-m3 lives only in orchestrator, salamandra only in
# hardware), so the real asset set is their UNION; but any key present in BOTH must AGREE byte-for-
# byte, or the two code paths would sideload different bytes for the same model.
if orchestrator.MODEL_ASSETS_BASE != hardware.MODEL_ASSETS_BASE:
    fails.append(f"MODEL_ASSETS_BASE drift: orchestrator {orchestrator.MODEL_ASSETS_BASE!r} != "
                 f"hardware {hardware.MODEL_ASSETS_BASE!r}")
BASE = orchestrator.MODEL_ASSETS_BASE

MIRROR_MODELS: dict = {}
for src_name, src in (("orchestrator", orchestrator.MIRROR_MODELS), ("hardware", hardware.MIRROR_MODELS)):
    for name, meta in src.items():
        prev = MIRROR_MODELS.get(name)
        if prev and any(prev[k] != meta[k] for k in ("gguf", "sha256", "size")):
            fails.append(f"{name}: recipe drift between the two MIRROR_MODELS dicts "
                         f"(gguf/sha256/size differ) — the two sideload paths disagree")
        MIRROR_MODELS[name] = meta


def _head(url: str):
    """(status, content_length|None). Follows redirects (GitHub release → CDN). Network errors and
    4xx/5xx surface as a status so the caller can RED them rather than crashing the gate."""
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            cl = r.headers.get("Content-Length")
            return getattr(r, "status", 200), (int(cl) if cl is not None else None)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, OSError) as e:
        return f"network error: {e}", None


def _stream_sha256(url: str) -> str:
    h = hashlib.sha256()
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=1800) as r:
        for chunk in iter(lambda: r.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# 1) Consistency: a CATALOG tier that claims source:"mirror" MUST have a recipe to fetch.
catalog_mirror = {c["model"] for c in hwdetect.CATALOG if c.get("source") == "mirror"}
for model in sorted(catalog_mirror):
    if model not in MIRROR_MODELS:
        fails.append(f"CATALOG marks {model!r} source:mirror but MIRROR_MODELS has no recipe for it")

# 2) Every mirror asset must be hosted, correctly sized, and (full mode) byte-exact.
print(f"mirror base: {BASE}")
print(f"mode: {'HEAD + size (downloads skipped)' if HEAD_ONLY else 'HEAD + size + full sha256'}")
for name in sorted(MIRROR_MODELS):
    meta = MIRROR_MODELS[name]
    gguf, pin_sha, pin_size = meta["gguf"], meta["sha256"], meta["size"]
    url = f"{BASE}/{gguf}"
    status, clen = _head(url)
    if status != 200:
        fails.append(f"{name}: HEAD {url} → {status} (expected 200 — asset missing/unreachable)")
        print(f"  ✗ {name:28} HEAD {status}")
        continue
    if clen is not None and clen != pin_size:
        fails.append(f"{name}: Content-Length {clen} != pinned size {pin_size} ({gguf})")
        print(f"  ✗ {name:28} size {clen} != {pin_size}")
        continue
    if HEAD_ONLY:
        print(f"  ✓ {name:28} present, size {pin_size}")
        continue
    actual = _stream_sha256(url)
    if actual != pin_sha:
        fails.append(f"{name}: hosted sha256 {actual} != pin {pin_sha} ({gguf})")
        print(f"  ✗ {name:28} sha256 {actual[:16]}… != pin {pin_sha[:16]}…")
    else:
        print(f"  ✓ {name:28} present, size ok, sha256 == pin")

print()
if fails:
    print(f"RED — mirror completeness gate: {len(fails)} problem(s)")
    for f in fails:
        print("  •", f)
    sys.exit(1)
print(f"ALL GREEN — every mirror asset ({len(MIRROR_MODELS)}) is hosted"
      f"{'' if HEAD_ONLY else ' and byte-exact to its pin'}.")
