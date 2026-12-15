"""
Local hardware detection → model recommendation. STDLIB-ONLY on purpose: this is the SINGLE
SOURCE OF TRUTH for the curated model tiers, imported by BOTH the FastAPI backend (hardware.py,
which wraps it in GET /api/hardware) AND the desktop orchestrator (first-run model choice, before
any web framework is up). Keeping it free of fastapi/app deps is what lets the stdlib-only
orchestrator reuse it instead of duplicating the thresholds — so the picker, the recommendation,
and the first-run pull can never drift.

Everything is read on-device (no network, no phone-home). Recommendation bakes in the CPU/SWA
lesson: gemma3:4b uses sliding-window attention → ~10 s first token on a weak CPU (the prompt cache
can't help), while the qwen2.5/qwen3 family is non-SWA → ~1 s. A bigger model is only suggested with
a GPU or a capable CPU; weak and normal CPU-only machines get the default tier (qwen3:1.7b).
"""
import os
import platform
import subprocess

# Tier → curated model. size_gb is the first-run download size (what the user actually feels).
# `source`: "registry" → pulled from the Ollama registry (ollama.com); "mirror" → GGUF fetched
# from OUR host and sideloaded into Ollama (sovereign — see MIRROR_MODELS in hardware.py).
# `digest`: for REGISTRY entries, the pinned manifest sha256 — verified POST-PULL by the
# orchestrator (_verify_pulled_digest): a moved tag / different bytes = clean reject, never
# loaded. Mirror entries pin their GGUF sha256 in MIRROR_MODELS instead (verified at download).
# qwen3:14b (9.3 GB) exceeds GitHub's ~2 GiB/asset release limit → registry+digest-check for
# now; split-GGUF mirror is the noted fast-follow.
#
# FASE-1 model coronation (2026-11-27, A/B sweep vokter-internal/SWEEP_v1): qwen3:1.7b replaces
# BOTH 1.5b (weak) and 3b (mid) — it beat the controls on invoices (12/12, ZERO sign-flips vs the
# 3b's 4) with confab 5/5, clean template/ES, at 2.2 GiB / 15 tok·s. qwen3:14b replaces the 14b
# (perfect, beat qwen2.5:14b). Both passed the privacy admission gate (template identical to each
# other, no leak — unlike qwen3:4b which was rejected for a template leak).
CATALOG = [
    # qwen3:1.7b is served from OUR MIRROR from day one (Bilal 2026-11-29): the GGUF's sha256
    # is pinned+verified by the sideload (MIRROR_MODELS in hardware.py / orchestrator.py), so
    # no registry-manifest digest applies here — the GGUF hash IS the identity anchor.
    {"tier": "ultralight", "model": "qwen3:1.7b",      "size_gb": 1.4,  "source": "mirror"},
    {"tier": "light",    "model": "qwen3:1.7b",        "size_gb": 1.4,  "source": "mirror"},
    {"tier": "balanced", "model": "llama3.1:8b",      "size_gb": 4.9,  "source": "registry"},
    {"tier": "powerful", "model": "qwen3:14b",         "size_gb": 9.3,  "source": "registry",
     "digest": "sha256:bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8"},
    {"tier": "catalan",  "model": "salamandra-2b-instruct", "size_gb": 1.5, "source": "mirror"},
    # VISION (Phase 2, image understanding — NOT a chat tier): a VLM for true image Q&A
    # ("what's in this photo", read a diagram/chart, messy layouts Tesseract can't parse).
    # kind="vision" fences it off from every CHAT consumer (recommend / visible_catalog / the
    # orchestrator first-run pull) so it is NEVER auto-picked or auto-pulled as the chat model.
    # Capability-gated like balanced/powerful (see _can_run_vision): offered ONLY on GPU/Apple or a
    # strong CPU, never on the i3 floor. Pulled on-demand with consent, never at silent boot.
    # qwen2.5vl:7b: battle-tested on Ollama, strong ES/CA. Alternative = qwen3-vl:8b (newer) /
    # minicpm-v:8b (SOTA OCRBench). See docs/IMAGE_UNDERSTANDING.md.
    {"tier": "vision",   "model": "qwen2.5vl:7b",     "size_gb": 6.0,  "source": "registry", "kind": "vision"},
]
VISION_TIER = "vision"

# ── Sovereign mirror: GGUFs we host + sideload (SINGLE SOURCE OF TRUTH) ──────────────────────
# Defined HERE (stdlib-only) and imported by BOTH consumers so the two sideload paths can never
# drift to different bytes/templates for the same model: app/hardware.py re-exports these for
# config_routes' on-demand (picker) sideload; desktop/orchestrator.py imports them LAZILY inside
# ensure_models/_sideload_streaming (keeping the stdlib-only bootstrap uncoupled from app/ at
# import time — they are only ever needed at runtime, after Ollama is up).
MODEL_ASSETS_BASE = os.getenv(
    "VOKTER_MODEL_ASSETS_BASE",
    "https://github.com/vokter-eu/Vokter/releases/download/models-v1",
).rstrip("/")

# qwen3 ChatML+think template (layer-2). Its HASH is pinned by tests/template_pin_test.py: a
# template that drifts SILENTLY is a PRIVACY defect, not untidiness (qwen3:4b was rejected from the
# sweep for a template leak). Any change here must be deliberate and re-registered in that test.
QWEN3_17B_TEMPLATE = """
{{- $lastUserIdx := -1 -}}
{{- range $idx, $msg := .Messages -}}
{{- if eq $msg.Role "user" }}{{ $lastUserIdx = $idx }}{{ end -}}
{{- end }}
{{- if or .System .Tools }}<|im_start|>system
{{ if .System }}
{{ .System }}
{{- end }}
{{- if .Tools }}

# Tools

You may call one or more functions to assist with the user query.

You are provided with function signatures within <tools></tools> XML tags:
<tools>
{{- range .Tools }}
{"type": "function", "function": {{ .Function }}}
{{- end }}
</tools>

For each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:
<tool_call>
{"name": <function-name>, "arguments": <args-json-object>}
</tool_call>
{{- end -}}
<|im_end|>
{{ end }}
{{- range $i, $_ := .Messages }}
{{- $last := eq (len (slice $.Messages $i)) 1 -}}
{{- if eq .Role "user" }}<|im_start|>user
{{ .Content }}
{{- if and $.IsThinkSet (eq $i $lastUserIdx) }}
   {{- if $.Think -}}
      {{- " "}}/think
   {{- else -}}
      {{- " "}}/no_think
   {{- end -}}
{{- end }}<|im_end|>
{{ else if eq .Role "assistant" }}<|im_start|>assistant
{{ if (and $.IsThinkSet (and .Thinking (or $last (gt $i $lastUserIdx)))) -}}
<think>{{ .Thinking }}</think>
{{ end -}}
{{ if .Content }}{{ .Content }}
{{- else if .ToolCalls }}<tool_call>
{{ range .ToolCalls }}{"name": "{{ .Function.Name }}", "arguments": {{ .Function.Arguments }}}
{{ end }}</tool_call>
{{- end }}{{ if not $last }}<|im_end|>
{{ end }}
{{- else if eq .Role "tool" }}<|im_start|>user
<tool_response>
{{ .Content }}
</tool_response><|im_end|>
{{ end }}
{{- if and (ne .Role "assistant") $last }}<|im_start|>assistant
{{ if and $.IsThinkSet (not $.Think) -}}
<think>

</think>

{{ end -}}
{{ end }}
{{- end }}"""

# Each entry: the GGUF filename on MODEL_ASSETS_BASE + the Ollama import recipe. sha256/size pin
# OUR hosted copy (verified at sideload). A CATALOG entry with source:"mirror" MUST have a recipe
# here — enforced by tests/mirror_completeness_gate.py, which also HEADs/hashes every asset.
MIRROR_MODELS = {
    # qwen3:1.7b — the Fase-1 DEFAULT chat model (weak+mid tiers), served from OUR release
    # from day one (sovereign; Apache-2.0 allows redistribution). gguf = the registry Q4_K_M
    # weights blob verbatim (content-addressed: file sha256 == the blob digest). template and
    # params replicate the registry recipe EXACTLY (temp 0.6 / top_k 20 / top_p 0.95 /
    # repeat_penalty 1 / ChatML+think stops) so mirror-served behaves byte-identical to pulled.
    "qwen3:1.7b": {
        "gguf":     "qwen3-1.7b-Q4_K_M.gguf",
        "sha256":   "3d0b790534fe4b79525fc3692950408dca41171676ed7e21db57af5c65ef6ab6",
        "size":     1359279776,
        "template": QWEN3_17B_TEMPLATE,
        "stop":     ["<|im_start|>", "<|im_end|>"],
        "num_ctx":  8192,
        "params":   {"temperature": 0.6, "top_k": 20, "top_p": 0.95, "repeat_penalty": 1},
    },

    # bge-m3 — the multilingual EMBEDDING GGUF (bert arch): passthrough template, NO chat
    # stop/num_ctx. Provisioned by the bootstrap (orchestrator) at first run, always-on.
    "bge-m3": {
        "gguf":     "bge-m3-Q4_K_M.gguf",
        "sha256":   "6d39681b26c61279ac1f82db35a04a05009e94c415b51c858ff571489a82fc06",
        "size":     437778496,
        "template": "{{ .Prompt }}",
    },

    # salamandra-2b-instruct (BSC, Apache-2.0) — the Catalan pick; ChatML from its tokenizer_config.
    # Sideloaded ON DEMAND (app/config_routes) when the user selects Catalan, not at boot.
    "salamandra-2b-instruct": {
        "gguf": "salamandra-2b-instruct-Q4_K_M.gguf",
        "sha256": "3984c6f0204a981379aa02ddbe67a7c7ebe6f26c9bc0543832cf77bd2b665a33",
        "size": 1506089312,
        "template": "{{- range .Messages }}<|im_start|>{{ .Role }}\n{{ .Content }}<|im_end|>\n{{ end }}<|im_start|>assistant\n",
        "stop": ["<|im_end|>", "</s>"],
        "num_ctx": 8192,
    },
}

# BALANCED (mid) = llama3.1:8b: NON-SWA, multilingual, and it PASSED the N=5 harness (confab 0/5,
# no-preamble 0/10, one-language clean — incl. the English→Spanish slip that qwen2.5:7b FAILED 5/5,
# 2026-09-27). qwen2.5:7b was rejected for that slip; gemma3:4b is out (SWA → ~10 s/msg on weak CPU,
# golden rule); qwen3:30b-a3b was dropped from the curated list (thinking model, never gated) — all
# three remain reachable via the free-text "any Ollama model" field. See [[project_vokter_model_tiering]].
_BY_TIER = {c["tier"]: c for c in CATALOG}


def download_size_gb(model: str) -> "float | None":
    """First-run download size in GB for a model, from the pinned sizes already in this SSoT: a
    registry chat model's CATALOG `size_gb` (approximate, "what the user feels"), or a MIRROR GGUF's
    exact byte `size`. None when unknown — the caller must handle it (never advertise a guess)."""
    for c in CATALOG:
        if c["model"] == model and c.get("size_gb") is not None:
            return float(c["size_gb"])
    rec = MIRROR_MODELS.get(model)
    if rec and rec.get("size") is not None:
        return rec["size"] / 1e9
    return None


def _ram_gb() -> float:
    """Total physical RAM in GB, best-effort per OS. 0.0 if unknown (caller degrades gracefully)."""
    system = platform.system()
    try:
        if system == "Linux":
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        return round(int(line.split()[1]) / (1024 * 1024), 1)  # kB → GB
        if system == "Darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True,
                                 text=True, timeout=2)
            if out.returncode == 0:
                return round(int(out.stdout.strip()) / (1024 ** 3), 1)          # bytes → GB
        if system == "Windows":
            import ctypes

            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = _MS(); ms.dwLength = ctypes.sizeof(_MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            return round(ms.ullTotalPhys / (1024 ** 3), 1)
        # POSIX fallback (also covers Darwin if sysctl failed)
        return round(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / (1024 ** 3), 1)
    except Exception:
        return 0.0


def _gpu(arch: str, system: str) -> dict | None:
    """Best-effort discrete-GPU/VRAM probe. NVIDIA via nvidia-smi (absent = no NVIDIA, not an
    error); Apple Silicon = unified memory (RAM doubles as VRAM). Everything else → None
    (treated as CPU-only, which is the safe default for a CPU-first app)."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total,name", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2)
        if out.returncode == 0 and out.stdout.strip():
            mib, _, name = out.stdout.strip().splitlines()[0].partition(",")
            return {"kind": "nvidia", "vram_gb": round(int(mib.strip()) / 1024, 1),
                    "name": name.strip()}
    except Exception:
        pass
    if system == "Darwin" and arch in ("arm64", "aarch64"):
        return {"kind": "apple", "vram_gb": _ram_gb(), "name": "Apple Silicon"}
    return None


def detect() -> dict:
    system = platform.system()
    arch = platform.machine()
    return {
        "os": system,
        "arch": arch,
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": _ram_gb(),
        "gpu": _gpu(arch, system),
    }


def _capable_gpu(hw: dict) -> bool:
    """True when the box can run the powerful tier (qwen3:14b, ~9.3 GB) with dignity. Discrete GPU:
    ≥16 GB DEDICATED VRAM. Apple: unified memory is SHARED with the OS, so require ≥32 GB total (a
    16 GB Mac would be tight/swappy with a ~9 GB model) — don't let vram==ram trip the discrete
    threshold. Pure CPU is never capable (single-digit tok/s). This is the SINGLE definition of
    "14B fits" — recommend() and visible_catalog() both call it, so the recommendation and the
    curated chips can never disagree about what fits (the invariant holds by construction, not by
    copy-paste)."""
    gpu = hw.get("gpu")
    if gpu is None:
        return False
    ram = hw.get("ram_gb") or 0.0
    vram = gpu.get("vram_gb", 0.0)
    return (gpu.get("kind") != "apple" and vram >= 16) or (gpu.get("kind") == "apple" and ram >= 32)


def _can_run_balanced(hw: dict) -> bool:
    """True when the box can run the balanced tier (llama3.1:8b, ~4.9 GB) with dignity: ANY GPU/Apple
    (an 8B fits even a modest 8 GB card / 16 GB Mac), or a strong CPU (≥16 GB AND ≥8 cores). A weak
    CPU-only box (a 4-core i3, low RAM) stays on light/ultralight. Single definition, shared by
    recommend() and visible_catalog() so the recommendation and the curated chips can't drift."""
    if _capable_gpu(hw):
        return True                                     # capable-for-14B implies capable-for-8B
    if hw.get("gpu") is not None:
        return True                                     # any GPU/Apple runs an 8B fine
    return (hw.get("ram_gb") or 0.0) >= 16 and (hw.get("cpu_cores") or 1) >= 8


def _can_run_vision(hw: dict) -> bool:
    """True when the box can run the Phase-2 VLM (image understanding, ~6 GB + heavy image-encode)
    with dignity. Same capability bar as the balanced chat tier — ANY GPU/Apple, or a strong CPU
    (≥16 GB AND ≥8 cores). A weak CPU-only box (the i3 floor) is False: image *understanding* is
    simply not offered there (Tesseract still reads text off images via Phase 1). VLM image
    inference encodes the image on CPU before generating → tens of seconds/image on a weak box, so
    the floor stays OCR-only. Shares _can_run_balanced so 'capable' means one thing across tiers."""
    return _can_run_balanced(hw)


def vision_model(hw: dict) -> dict | None:
    """The VLM to offer for image Q&A on THIS box, or None if it can't run one with dignity (→ image
    understanding is not offered; never auto-pulled). VOKTER_VISION_MODEL overrides the model id AND
    forces availability (power-user / at-own-risk on a weak box; also how the capable path is
    dev-previewed on CPU hardware), mirroring the VOKTER_CHAT_MODEL / VOKTER_TESSERACT_* idiom.
    Capability only — whether the model is actually PULLED is a runtime check in hardware.py."""
    override = os.getenv("VOKTER_VISION_MODEL")
    if override:
        return {"tier": VISION_TIER, "model": override, "size_gb": None,
                "source": "registry", "kind": "vision"}
    if not _can_run_vision(hw):
        return None
    return _BY_TIER.get(VISION_TIER)


def visible_catalog(hw: dict) -> list[dict]:
    """The curated model chips a user should SEE in the picker — gated to what THEIR machine can run
    with dignity, instead of showing everyone every tier. Rationale (product): a big model on a
    normal/weak box is a bad first experience (scary download, eats/thrashes RAM). So:
      * ultralight==light (qwen3:1.7b = DEFAULT) and catalan (salamandra) → ALWAYS
        shown: small, non-SWA, run everywhere with dignity.
      * balanced (llama3.1:8b, ~4.9 GB) → any GPU/Apple or a strong CPU (see _can_run_balanced).
      * powerful (qwen3:14b, ~9.3 GB) → only where a GPU/Apple runs it well (see _capable_gpu); a
        CPU-only box (incl. a 4-core i3) never sees it.
    The free-text "any Ollama model name" field (power-user, at-own-risk) is SEPARATE and unaffected
    — a technical user who wants a huge model can still type it. Uses the SAME gates as recommend()
    (_can_run_balanced / _capable_gpu), so chips and recommendation can never disagree about fit."""
    tiers = {"ultralight", "light", "catalan"}          # always safe to offer, run everywhere
    if _can_run_balanced(hw):
        tiers.add("balanced")                           # 8 B: any GPU/Apple or a strong CPU
    if _capable_gpu(hw):
        tiers.add("powerful")                           # 14 B: only where a GPU/Apple runs it well
    # kind != "vision": these are the CHAT chips; the VLM is image-understanding, surfaced
    # separately via /api/hardware's `vision` field — never as a selectable chat model.
    return [c for c in CATALOG if c["tier"] in tiers and c.get("kind", "chat") != "vision"]


def recommend(hw: dict, lang: str = "auto") -> dict:
    """Map detected hardware (and the reply language) → a curated model. Catalan gets Salamandra
    (BSC, Apache-2.0) — measurably better Catalan than the general default and non-SWA/CPU-fast;
    qwen3:1.7b is the GLOBAL default for everything else. A capable GPU/Apple box is auto-recommended
    the powerful tier (qwen3:14b); CPU-only boxes NEVER get it (single-digit tok/s). A mid box (any
    GPU/Apple, or a strong CPU ≥16 GB/≥8c) gets the balanced tier (llama3.1:8b, non-SWA); a CPU-only
    box CAPS at balanced. NOTHING here blocks a user: every path returns a model the machine can run,
    and the free-text field remains for power users.

    Weak AND normal CPU-only machines both get qwen3:1.7b (ultralight==light after the Fase-1
    coronation): the A/B sweep (SWEEP_v1, 2026-11-27) showed it beats the old qwen2.5:1.5b/3b controls
    outright — invoices 12/12 with ZERO sign-flips (3b did 4), confab 5/5, clean template/ES — at
    ~1.4 GB download / 2.2 GiB RAM / 15 tok·s, non-SWA so keep_alive/prewarm still bite. It is strictly
    more careful than the models it replaces, so it is the default anywhere the machine can run it."""
    if lang == "ca":
        return _BY_TIER["catalan"]
    ram = hw.get("ram_gb") or 0.0
    cores = hw.get("cpu_cores") or 1

    if _capable_gpu(hw):                              # GPU/Apple that runs 14B with dignity
        tier = "powerful"
    elif _can_run_balanced(hw):                      # modest GPU/Apple, or strong CPU → 8B (CPU caps here)
        tier = "balanced"
    elif ram < 8 or cores <= 4:                      # weak CPU-only or low RAM → ultralight (qwen3:1.7b)
        tier = "ultralight"
    else:                                            # normal CPU-only → the 3b default
        tier = "light"
    return _BY_TIER[tier]
