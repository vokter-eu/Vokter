"""Route-shadow guard — a LITERAL path must never sit behind an earlier PARAMETERIZED sibling.

FastAPI/Starlette match routes in registration order, and `{mem_id}` has no path-level type constraint,
so `/api/memory/{mem_id}` registered before `/api/memory/restore-points` SWALLOWS the literal — DELETE
.../restore-points parsed "restore-points" as a fact id and 422'd, breaking the retention policy's primary
control (hand-delete). The hermetic suite tests FUNCTIONS and the headless render test STUBS the bridge, so
both stepped over routing entirely. This test closes that seam: it inspects the REAL assembled app's routing
table and fails on ORDER, not on any handler.

Hermetic, offline. Run: desktop/runtime/venv/bin/python tests/route_shadow_test.py
"""
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="vokter-routeshadow-")
os.environ.setdefault("VOKTER_DB", os.path.join(_TMP, "vokter.db"))
os.environ.setdefault("VOKTER_DB_KEY", "routeshadow-" + "a" * 32)
os.environ.pop("VOKTER_OLLAMA_URL", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from main import app  # noqa: E402 — the FULL assembled app, every router, in registration order


def _fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def _segs(path):
    return [s for s in path.strip("/").split("/") if s != ""]


def _is_param(s):
    return s.startswith("{") and s.endswith("}")


# Real routes, in registration order, that carry an HTTP path + methods.
_routes = [r for r in app.routes if getattr(r, "methods", None) and getattr(r, "path", None)]

# --- 1) SPECIFIC: the restore-points routes resolve to THEIR handlers, not a {mem_id} sibling ---
def _resolves(method, path):
    """First route (registration order) whose compiled regex matches + serves `method` — Starlette's own
    first-match-wins. Returns the endpoint function name."""
    for r in _routes:
        if method in r.methods and r.path_regex.match(path):
            return getattr(r.endpoint, "__name__", str(r.endpoint))
    return None


_SPECIFIC = [
    ("GET", "/api/memory/restore-points", "restore_points_list"),
    ("POST", "/api/memory/restore-points/restore", "restore_points_restore"),
    ("DELETE", "/api/memory/restore-points", "restore_points_delete"),
    ("DELETE", "/api/memory/42", "memory_delete"),          # the param route still works for a real id
]
for method, path, expect in _SPECIFIC:
    got = _resolves(method, path)
    if got != expect:
        _fail(f"{method} {path} resolves to {got!r}, expected {expect!r} — route shadow / ordering bug")
print(f"1. restore-points + {{mem_id}} routes resolve correctly ({len(_SPECIFIC)} checks)")

# --- 2) THE CLASS SWEEP: no literal path anywhere is shadowed by an EARLIER parameterized sibling ---
# For each route L, build a representative concrete path (params → a sentinel that matches any segment),
# then see if an EARLIER route of the same method also matches it. If so, L is unreachable for the segment
# where it has a literal that the earlier route accepts as a param → a shadow. Reports ALL, including none.
_SENT = "zZshadowprobe0"
shadows = []
for i, L in enumerate(_routes):
    lseg = _segs(L.path)
    concrete = "/" + "/".join(_SENT if _is_param(s) else s for s in lseg)
    for j, E in enumerate(_routes):
        if j >= i:
            break                                           # only EARLIER-registered routes can shadow
        if not (E.methods & L.methods):
            continue
        if E.path == L.path:
            continue                                        # same template (e.g. different method) — not a shadow
        eseg = _segs(E.path)
        if len(eseg) != len(lseg):
            continue
        # E shadows L iff E matches L's concrete path AND the collision is E-param-over-L-literal somewhere.
        if E.path_regex.match(concrete) and any(_is_param(e) and not _is_param(l) for e, l in zip(eseg, lseg)):
            shadows.append((f"{','.join(sorted(E.methods))} {E.path}", f"{','.join(sorted(L.methods))} {L.path}"))

if shadows:
    print(f"RED — {len(shadows)} shadowed route(s):")
    for e, l in shadows:
        print(f"  • [{l}] is shadowed by the earlier [{e}]")
    sys.exit(1)
print(f"2. class sweep OK — scanned {len(_routes)} routes across every router; NO literal path sits behind "
      "an earlier parameterized sibling (nothing found).")
print("\nOK — route-shadow guard: restore-points resolve to their handlers; no shadowed literals anywhere.")
