"""
Durable UI preferences API.

GET /api/prefs   — the stored UI prefs map. OPEN read: these are the user's own interface
                   preferences (theme, language, dismissed cards), not personal memory — and the
                   backend already injects them into index.html for a flash-free first paint, so a
                   gate here would only break that. No secret crosses this boundary.
PUT /api/prefs   — set one or more prefs. HUMAN-GATED, exactly like /api/config PATCH: only THIS
                   launch's human-session token may mutate the user's settings.
"""
from fastapi import APIRouter, Header
from pydantic import BaseModel

import ui_prefs
from chat import require_human

router = APIRouter()


class PrefsPatch(BaseModel):
    prefs: dict[str, str]


@router.get("/api/prefs")
def get_prefs_route() -> dict[str, str]:
    return ui_prefs.get_prefs()


@router.put("/api/prefs")
def put_prefs_route(patch: PrefsPatch, x_vokter_human_session: str | None = Header(default=None)) -> dict[str, str]:
    require_human(x_vokter_human_session)        # 403 for anyone but the local human UI
    ui_prefs.set_prefs(patch.prefs)              # validates each key/value, all-or-nothing
    return ui_prefs.get_prefs()
