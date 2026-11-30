"""Template-pin test — a sideload template that drifts SILENTLY is a PRIVACY defect, not untidiness.

The Ollama import recipe for every MIRROR model carries a prompt `template` (layer-2: it frames how
user/assistant/tool turns and the think-block are laid out). A template that changes by accident —
a stray edit, a bad merge, a copy-paste from the wrong model — can leak reasoning, mis-place stops,
or expose a think channel: exactly why qwen3:4b was REJECTED from the Fase-1 sweep (template leak).
The sha256 pins below freeze each template that actually ships; a change must be DELIBERATE and
re-registered here, the same discipline as the GGUF sha256 pin and the registry digest pin.

Hermetic: hashes the in-use template string straight out of hwdetect.MIRROR_MODELS (the SSoT), no
network, no Ollama. RED (exit 1) if a template drifts, a mirror model has no registered pin, or a
pin is stale (points at a model that no longer ships).

Run:  desktop/runtime/venv/bin/python tests/template_pin_test.py
To RE-PIN after a deliberate template change: run it, copy the printed 'actual' into REGISTERED.

Provenance note: the qwen3:1.7b pin below equals the registry's own template-layer blob digest
(sha256 ae370d88…) — i.e. our hosted template is byte-identical to what `ollama pull qwen3:1.7b`
bakes, which is the whole point of mirror-serving it.
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import hwdetect  # noqa: E402  → MIRROR_MODELS (the single source of truth)

# sha256(template.encode()) for every template we ship. UPDATE DELIBERATELY on an intended change.
REGISTERED = {
    "qwen3:1.7b":              "ae370d884f108d16e7cc8fd5259ebc5773a0afa6e078b11f4ed7e39a27e0dfc4",
    "bge-m3":                  "b507b9c2f6ca642bffcd06665ea7c91f235fd32daeefdf875a0f938db05fb315",
    "salamandra-2b-instruct":  "e3b2721cec511e3a627ae0993753abbf5c72cdf4cfcdbc8f5c33ce15c4c4e04b",
}

fails: list[str] = []

# 1) Every shipped mirror template must match its registered pin (and be registered at all).
for name, meta in sorted(hwdetect.MIRROR_MODELS.items()):
    actual = hashlib.sha256(meta["template"].encode()).hexdigest()
    pin = REGISTERED.get(name)
    if pin is None:
        fails.append(f"{name}: template is UNREGISTERED — add its pin deliberately: "
                     f'"{name}": "{actual}"')
        print(f"  ✗ {name:26} unregistered (actual {actual[:16]}…)")
    elif actual != pin:
        fails.append(f"{name}: template DRIFTED — hash {actual} != pinned {pin}. If intended, "
                     f"re-register; if not, a template changed silently (privacy risk).")
        print(f"  ✗ {name:26} drift {actual[:16]}… != pin {pin[:16]}…")
    else:
        print(f"  ✓ {name:26} template == pin")

# 2) No stale pins (a pin for a model that no longer ships hides a real drift behind a pass).
for name in REGISTERED:
    if name not in hwdetect.MIRROR_MODELS:
        fails.append(f"{name}: registered pin but no MIRROR_MODELS entry — remove the stale pin")
        print(f"  ✗ {name:26} stale pin (model gone)")

print()
if fails:
    print(f"RED — template pin: {len(fails)} problem(s)")
    for f in fails:
        print("  •", f)
    sys.exit(1)
print(f"ALL GREEN — {len(REGISTERED)} mirror templates match their pins; none drifted or stale.")
