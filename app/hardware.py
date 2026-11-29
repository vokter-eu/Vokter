"""
HTTP surface for hardware detection → model recommendation. The detection + tier logic + CATALOG
live in the stdlib-only `hwdetect` module (SINGLE SOURCE OF TRUTH, also imported by the desktop
orchestrator for the first-run model choice). This file only wraps them in GET /api/hardware and
holds the sovereign-mirror model metadata used by config_routes' sideload.

The picker chips are built from GET /api/hardware, so the recommendation and the picker can never
disagree — and because first-run reuses the same `hwdetect.recommend`, the first-run pull can't
drift from what the picker shows either.
"""
import os

from fastapi import APIRouter

from hwdetect import CATALOG, detect, recommend, visible_catalog, vision_model  # noqa: F401 (CATALOG kept for callers)

router = APIRouter()

# Sovereign mirror for GGUF chat models: our own release. Overridable (tests / a future CDN).
MODEL_ASSETS_BASE = os.getenv(
    "VOKTER_MODEL_ASSETS_BASE",
    "https://github.com/vokter-eu/Vokter/releases/download/models-v1",
).rstrip("/")

# Models we host ourselves and sideload into Ollama (GGUF + the Ollama import recipe). Salamandra
# (BSC, Apache-2.0) is the Catalan pick — see the ChatML template from its tokenizer_config.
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

    "salamandra-2b-instruct": {
        "gguf": "salamandra-2b-instruct-Q4_K_M.gguf",
        "sha256": "3984c6f0204a981379aa02ddbe67a7c7ebe6f26c9bc0543832cf77bd2b665a33",
        "size": 1506089312,
        "template": "{{- range .Messages }}<|im_start|>{{ .Role }}\n{{ .Content }}<|im_end|>\n{{ end }}<|im_start|>assistant\n",
        "stop": ["<|im_end|>", "</s>"],
        "num_ctx": 8192,
    },
}


@router.get("/api/hardware")
async def hardware(lang: str | None = None):
    # `lang` lets the picker PREVIEW the recommendation for the currently-selected reply language
    # (before Save); without it we fall back to the saved config language.
    from agent_config import get_config
    hw = detect()
    lang = (lang or get_config().get("language") or "auto").strip()
    # `catalog` is the HARDWARE-GATED curated list (the chips the user sees): a CPU-only box never
    # gets the powerful (14B) chip. The free-text "any model name" field is separate/unaffected.
    # `vision` (Phase 2) is SEPARATE from the chat catalog: image understanding, offered only on
    # capable HW. `capable` = can run a VLM with dignity; `installed` = one is actually pulled; the
    # UI uses the pair to pick absent / "download to enable" / "ask about an image". Never autopulled.
    vm = vision_model(hw)
    from chat import _vision_installed    # local import avoids a module-load cycle
    vision = {
        "capable":   vm is not None,
        "model":     vm["model"] if vm else None,
        "size_gb":   vm["size_gb"] if vm else None,
        "installed": (await _vision_installed(vm["model"])) if vm else False,
    }
    return {"hardware": hw, "recommended": recommend(hw, lang),
            "catalog": visible_catalog(hw), "vision": vision}
