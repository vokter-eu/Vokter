"""
Vokter — Your local AI guardian.

Not a single call leaves your machine. Check it: the only host this code
talks to is the local inference engine (Ollama by default), reached through
the engine adapter in engine.py — the one place a specific engine is named.
"""
import asyncio
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from auth import admin_token_ok, host_allowed, requires_admin

import identity  # noqa: F401 — triggers master key init on startup

from ingestion import router as ingestion_router
from chat import router as chat_router
from email_connector import router as email_router
from voice.whisper import router as whisper_router
from voice.registry import router as voice_speak_router
from voice.fetch import router as voice_fetch_router
from engine import warm_up
from browser import router as browser_router
from interactive_browser import router as interactive_browser_router
from web_login import router as web_login_router
from web_pay import router as web_pay_router
from web_pay_unattended import router as web_pay_unattended_router
from email_send import router as email_send_router
from backup_routes import router as backup_router
from planner import router as planner_router
from schedule_routes import router as schedule_router
from config_routes import router as config_router
from prefs_routes import router as prefs_router
from hardware import router as hardware_router
from safety import router as safety_router
from memory_routes import router as memory_router
from conversation_routes import router as conversation_router
from agent_routes import router as agent_router
import memory
from negotiation_routes import router as negotiation_router
from a2a_server import router as a2a_router
from config import VOKTER_VERSION, A2A_URL, ADMIN_TOKEN
from scheduler import scheduler_loop, _running_tasks
import nostr_listener


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Arm the capability gateway BEFORE anything can act. Fail-closed on the CAPABILITY,
    # not on boot: if the constitution doesn't load, the app still comes up and chats,
    # but every guarded action denies/confirms (see safety.py).
    import safety
    safety.load()
    # Fail closed: refuse to start when exposed without an admin token. A2A_URL
    # set signals intent to expose; without ADMIN_TOKEN the admin API (config,
    # documents, email) would be reachable by anyone who can reach the
    # port. (Heuristic, not proof of exposure — pair with a reverse proxy that
    # publishes only /a2a and /.well-known.)
    if A2A_URL and not ADMIN_TOKEN:
        raise RuntimeError(
            "Refusing to start: VOKTER_A2A_URL is set (Vokter is being exposed) "
            "but VOKTER_ADMIN_TOKEN is empty — the admin API (config, "
            "documents, email) would be UNPROTECTED. Set VOKTER_ADMIN_TOKEN, and "
            "reverse-proxy only /a2a and /.well-known."
        )
    # Direction A schema migration — one-time, idempotent, Ollama-free, so it is safe to
    # run synchronously before serving: repack document embeddings JSON→BLOB and populate
    # the FTS5 mirrors over existing rows. Fenced by meta markers → near-free on later boots.
    import migrations
    migrations.run_once()
    # Bound the always-on identity block on boot too (not just on add/edit): an existing store
    # that predates the cap, or a lowered VOKTER_CORE_BUDGET_TOKENS, gets enforced here. Cheap,
    # idempotent, Ollama-free; demotes oldest overflow core → core=0 (still retrievable).
    import memory
    memory.enforce_core_budget()
    # Restore-point hygiene (SPEC_memory_entities_provenance_v1 §1): drop any forget restore point past
    # 90 days. Deterministic, no model, no network — a plain file prune, safe synchronously at boot. The
    # user is the primary control (Settings → Memory); this is only the backstop against retaining
    # opted-in-recoverable deleted material forever.
    import memory_export
    try:
        memory_export.prune()
    except OSError:
        pass                      # a prune failure must never block boot; it retries next start
    # Chat-model self-heal (1.3.1, audit item 2): a pre-1.3.1 picker allowed selecting the
    # EMBEDDER as the chat model; that config persists and every ask fails generically. If the
    # engine positively reports the configured model can't chat, reset to the default. Engine
    # down / no signal → skipped (heals on a later boot); must never block boot.
    try:
        import config_routes
        if config_routes.heal_chat_model():
            print("[boot] configured chat_model is not chat-capable — reset to the default")
    except Exception:
        pass
    sched_task  = asyncio.create_task(scheduler_loop())
    nostr_task  = asyncio.create_task(nostr_listener.start())
    # Embedding backfill / re-embed — compute or refresh vectors for any chunk or fact whose
    # stored vector doesn't match the live embed model's dimension (missing, or a stale
    # nomic-768 vector after the switch to bge-m3-1024). Needs Ollama, so it runs in the
    # background (fire-and-forget) and can never block or fail boot; until a row is (re)embedded
    # its stale vector is dim-guarded out and it stays keyword-retrievable via FTS (clean degrade).
    backfill_task = asyncio.create_task(migrations.reembed_stale())
    # Voice assets are NOT fetched on boot (that was an unconsented GitHub beacon on every start,
    # even on a voiceless install — contradicting "nothing leaves your machine"). They download
    # ON DEMAND the first time the user actually uses voice: the renderer calls /api/voice/ensure
    # when speak/transcribe returns voice_not_ready (app.js voiceEnsure). A default boot makes zero
    # outbound calls.
    # Pre-warm the configured chat model so the user's FIRST message hits the warm ~2s
    # path, not the ~10-15s cold model-load. Fire-and-forget, best-effort — cannot block
    # or fail boot (see engine.warm_up).
    warm_task = asyncio.create_task(warm_up())
    yield
    # Cancel background tasks
    for t in (sched_task, nostr_task, warm_task, backfill_task):
        t.cancel()
        try:
            await t
        except asyncio.CancelledError:
            pass
    # Cancel and await all in-flight _run_task coroutines.
    if _running_tasks:
        for t in list(_running_tasks):
            t.cancel()
        await asyncio.gather(*_running_tasks, return_exceptions=True)


app = FastAPI(title="Vokter", version=VOKTER_VERSION, lifespan=lifespan)


@app.middleware("http")
async def admin_gate(request: Request, call_next):
    """Gate the human's admin API (H1). The public agent surface (/a2a,
    /.well-known, /api/agent/card) and the loopback-only UI pass through."""
    if requires_admin(request.url.path):
        # DNS-rebinding defense (CRITICAL-1): on the default loopback install, the admin API must be
        # addressed by a loopback Host — a hostile page that rebinds its domain to 127.0.0.1 keeps its
        # own hostname in the Host header, so this blocks it before any handler runs. No-op when an
        # admin token is configured (deliberate exposure → the token is the control).
        if not host_allowed(request.headers.get("host")):
            return JSONResponse(
                {"detail": "Forbidden — admin API is loopback-only"}, status_code=403
            )
        token = request.headers.get("x-vokter-admin-token")
        if not token:
            scheme, _, bearer = request.headers.get("authorization", "").partition(" ")
            if scheme.lower() == "bearer":
                token = bearer
        if not admin_token_ok(token):
            return JSONResponse(
                {"detail": "Unauthorized — admin token required"}, status_code=401
            )
    return await call_next(request)
app.include_router(ingestion_router)
app.include_router(chat_router)
app.include_router(email_router)
app.include_router(whisper_router)
app.include_router(voice_speak_router)
app.include_router(voice_fetch_router)
app.include_router(browser_router)
app.include_router(interactive_browser_router)
app.include_router(web_login_router)
app.include_router(web_pay_router)
app.include_router(web_pay_unattended_router)   # Tier-3 Phase 2B: opt-in, gated, dormant (TIER-7)
app.include_router(email_send_router)           # Tier-3 Phase 3: outbound email, gated, dormant (TIER-8)
app.include_router(backup_router)
app.include_router(planner_router)
app.include_router(schedule_router)
app.include_router(config_router)
app.include_router(prefs_router)
app.include_router(hardware_router)
app.include_router(safety_router)
app.include_router(memory_router)
app.include_router(conversation_router)
app.include_router(agent_router)
app.include_router(negotiation_router)
app.include_router(a2a_router)

# Resolve static/ from this file (or the PyInstaller bundle when frozen),
# never from the process CWD — the frozen binary is launched from anywhere.
_STATIC_DIR = os.path.join(
    getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "static"
)
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")


@app.get("/")
def index():
    # Inject the durable UI prefs INTO the page so theme + language apply at first paint with no
    # flash (they used to read synchronously from localStorage, which is now blank every launch —
    # see app/ui_prefs.py). The renderer reads window.__vokterPrefs synchronously; writes go to
    # PUT /api/prefs. JSON is </script>-escaped so a pref value can't break out of the inline tag.
    import json
    import ui_prefs
    html = open(os.path.join(_STATIC_DIR, "index.html"), encoding="utf-8").read()
    try:
        prefs = ui_prefs.get_prefs()
    except Exception:
        prefs = {}                       # a prefs read must never block the app from painting
    blob = json.dumps(prefs).replace("</", "<\\/")
    tag = f"<script>window.__vokterPrefs={blob};</script>"
    html = html.replace("</head>", tag + "</head>", 1) if "</head>" in html else tag + html
    return HTMLResponse(html)
