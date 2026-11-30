"""Boot-provisioning guard — the bootstrap must NEVER pull the Catalan model.

Salamandra is the Catalan pick, sideloaded ON DEMAND (app/config_routes) the moment a user selects
`ca` — it is a ~1.3 GB download that a user who never touches Catalan must never pay for. Before the
mirror SSoT this was a STRUCTURAL guarantee: salamandra lived only in the app-side MIRROR_MODELS, so
the bootstrap physically couldn't reach it. The SSoT union put every recipe in one dict, which makes
the guarantee CONVENTIONAL — today it's inert (ensure_models looks models up BY NAME), but the day
someone writes `for m in MIRROR_MODELS: ensure(m)` at boot, every user silently pulls salamandra and
the hermetic suite still passes green. This test is the net that replaces the structural one.

Two guards, both hermetic (no network, no Ollama — downloads stubbed):
  A. Selection — recommend() only ever yields salamandra for an EXPLICIT Catalan request (lang="ca");
     for every other language it returns a non-Catalan tier. That single entry point is on-demand,
     reached from the picker, never from boot.
  B. Provisioning — run the real ensure_models() with the download calls stubbed to RECORD names;
     assert salamandra is never provisioned and the boot set is BOUNDED to (chat default, embedder).
     If ensure_models ever iterates the whole MIRROR_MODELS dict, salamandra shows up here → RED.

Run:  desktop/runtime/venv/bin/python tests/boot_provisioning_test.py
"""
import os
import sys
import tempfile

os.environ.setdefault("VOKTER_KEY_SOURCE", "file")
os.environ.setdefault("VOKTER_DESKTOP_DATA", tempfile.mkdtemp(prefix="vokter-boot-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "desktop"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import hwdetect      # noqa: E402
import orchestrator  # noqa: E402

CATALAN = "salamandra-2b-instruct"


def _fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


# ── A. Selection: salamandra is reachable ONLY via an explicit Catalan request ──────────────
hw = hwdetect.detect()                          # real local hardware (read on-device, no network)
weak = {**hw, "ram_gb": 4.0, "cores": 2, "vram_gb": 0.0}   # force the ultralight branch too
if hwdetect.recommend(hw, lang="ca")["model"] != CATALAN:
    _fail("recommend(lang='ca') no longer returns the Catalan model — the single entry point moved")
for profile_name, profile in (("local", hw), ("weak-cpu", weak)):
    for lang in ("auto", "en", "es", "fr", "de", "pt", "nl"):
        got = hwdetect.recommend(profile, lang=lang)["model"]
        if got == CATALAN:
            _fail(f"recommend({profile_name}, lang={lang!r}) returned salamandra — Catalan leaked "
                  f"into a non-Catalan path")
print("A. selection OK — salamandra only via lang='ca'; no non-Catalan path yields it")

# ── B. Provisioning: run ensure_models() with downloads stubbed; record what it would fetch ──
provisioned: list[str] = []
orchestrator._boot_chat_model = lambda: "qwen3:1.7b"        # fixed non-Catalan default (no Ollama)
orchestrator._model_present = lambda m: False              # force every chosen model to "provision"
orchestrator.log = lambda *a, **k: None
orchestrator._verify_pulled_digest = lambda m: None
orchestrator._sideload_streaming = lambda model, meta, index, count: provisioned.append(model)
orchestrator._pull_streaming = lambda model, index, count: provisioned.append(model)

orchestrator.ensure_models()

if CATALAN in provisioned:
    _fail(f"BOOT provisioned the Catalan model — ensure_models brought salamandra: {provisioned}")
allowed = {"qwen3:1.7b", orchestrator.EMBED_MODEL}         # the ONLY things boot may fetch
extra = set(provisioned) - allowed
if extra:
    _fail(f"BOOT provisioned more than (chat default, embedder): unexpected {sorted(extra)} "
          f"(all: {provisioned}) — did someone iterate MIRROR_MODELS at boot?")
print(f"B. provisioning OK — boot fetched only {provisioned} (no salamandra, set bounded)")

print("\nOK — the bootstrap never provisions the Catalan model; salamandra stays on-demand only.")
