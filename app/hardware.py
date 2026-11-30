"""
HTTP surface for hardware detection → model recommendation. The detection + tier logic + CATALOG
live in the stdlib-only `hwdetect` module (SINGLE SOURCE OF TRUTH, also imported by the desktop
orchestrator for the first-run model choice). This file only wraps them in GET /api/hardware and
holds the sovereign-mirror model metadata used by config_routes' sideload.

The picker chips are built from GET /api/hardware, so the recommendation and the picker can never
disagree — and because first-run reuses the same `hwdetect.recommend`, the first-run pull can't
drift from what the picker shows either.
"""
from fastapi import APIRouter

from hwdetect import (  # noqa: F401 (CATALOG + mirror consts re-exported for callers/config_routes)
    CATALOG, MIRROR_MODELS, MODEL_ASSETS_BASE, detect, recommend, visible_catalog, vision_model,
)

router = APIRouter()

# MODEL_ASSETS_BASE + MIRROR_MODELS now live in hwdetect (the stdlib-only SSoT, shared with the
# orchestrator) and are re-exported via the import above — so config_routes' sideload and the
# first-run bootstrap can never disagree on the bytes/template for a model.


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
