"""
Agent personalisation API.

GET    /api/config          — returns current settings (with defaults for unset keys)
PATCH  /api/config          — update one or more settings; returns full config after save
GET    /api/models          — installed models + active/default/engine_url (for the picker)
POST   /api/models/pull     — pull a model into the resolved engine, streaming SSE progress
POST   /api/config/avatar   — upload avatar image (jpg/png/webp/gif)
GET    /api/config/avatar   — serve current avatar image
DELETE /api/config/avatar   — remove avatar
"""
import hashlib
import json
import os
import shutil

import httpx
from fastapi import APIRouter, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from agent_config import DEFAULTS, get_config, set_config
from chat import is_local_human_session, require_human
from config import DATA_DIR, CHAT_MODEL
from engine import resolve_base_url
from hardware import MIRROR_MODELS, MODEL_ASSETS_BASE

router = APIRouter()

_VALID_TONE = {"formal", "neutral", "friendly"}
_VALID_MODE = {"productive", "conversational"}
_AVATAR_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


# ── chat-model role (audit item 2, 1.3.1) ─────────────────────────────────────────────────────
# The role signal comes from the ENGINE, not from a model's name: POST /api/show →
# "capabilities" (measured on the bundled 0.40.18: ["embedding"] for bge-m3 vs
# ["completion", …] for chat models). The old filter was a NAME match ("embed" in name)
# and did not even catch the product's own embedder — bge-m3 sat in the chat picker and
# one tap broke chat. Name matching stays ONLY as the fallback for engines that predate
# capabilities (external engine_url overrides), where we deliberately fail OPEN so the
# picker never goes empty on someone's own engine.

def _caps_verdict(caps) -> bool | None:
    """capabilities list → True (chat-capable) / False (not) / None (no signal)."""
    if isinstance(caps, list):
        return "completion" in caps
    return None


def _name_fallback(name: str) -> bool:
    """Legacy heuristic, used ONLY when the engine gives no capabilities signal."""
    return "embed" not in name.lower()


async def _chat_capable(client: httpx.AsyncClient, base: str, name: str) -> bool | None:
    try:
        r = await client.post(f"{base}/api/show", json={"model": name})
        r.raise_for_status()
        return _caps_verdict(r.json().get("capabilities"))
    except Exception:
        return None                      # engine flaky/old → no signal, caller falls back


def _chat_capable_sync(name: str) -> bool | None:
    """Sync twin for the PATCH guard and the boot heal (both sync call sites)."""
    try:
        with httpx.Client(timeout=5.0) as client:
            r = client.post(f"{resolve_base_url()}/api/show", json={"model": name})
            r.raise_for_status()
            return _caps_verdict(r.json().get("capabilities"))
    except Exception:
        return None


def heal_chat_model() -> bool:
    """Boot-time self-heal for an install whose configured chat_model is not chat-capable
    (the pre-1.3.1 picker allowed selecting the embedder; that config persists and every ask
    fails until changed). If the engine POSITIVELY says the configured model can't chat,
    clear it back to the default. No signal / engine down → do nothing (never guess).
    Returns True when it healed."""
    current = (get_config().get("chat_model") or "").strip()
    if not current:
        return False
    if _chat_capable_sync(current) is False:
        set_config({"chat_model": ""})
        return True
    return False


class ConfigPatch(BaseModel):
    agent_name:  str | None = None
    tone:        str | None = None
    mode:        str | None = None
    language:    str | None = None
    chat_model:  str | None = None
    embed_model: str | None = None
    engine_url:  str | None = None
    max_history: int | None = None
    rag_chunks:  int | None = None
    onboarded:   bool | None = None


@router.get("/api/config")
def config_get():
    return get_config()


@router.patch("/api/config")
def config_patch(patch: ConfigPatch, x_vokter_human_session: str | None = Header(default=None)):
    # Human-session gate (CRITICAL-1): engine_url redirects WHERE every prompt — including the P2
    # personal-memory block — is sent, so an unauthenticated loopback caller must not be able to set
    # it. Same gate as /api/memory; the renderer reaches this through the authed bridge.
    require_human(x_vokter_human_session)
    updates: dict[str, str] = {}

    if patch.agent_name is not None:
        name = patch.agent_name.strip()
        if not name:
            raise HTTPException(400, "agent_name cannot be empty")
        updates["agent_name"] = name

    if patch.tone is not None:
        if patch.tone not in _VALID_TONE:
            raise HTTPException(400, f"tone must be one of: {', '.join(sorted(_VALID_TONE))}")
        updates["tone"] = patch.tone

    if patch.mode is not None:
        if patch.mode not in _VALID_MODE:
            raise HTTPException(400, f"mode must be one of: {', '.join(sorted(_VALID_MODE))}")
        updates["mode"] = patch.mode

    if patch.language is not None:
        updates["language"] = patch.language.strip() or "auto"

    if patch.chat_model is not None:
        wanted = patch.chat_model.strip()
        # Refuse a model the engine POSITIVELY reports as not chat-capable (e.g. the bundled
        # embedder) — selecting one broke every ask with a generic error until hand-reverted.
        # Empty (= back to default) needs no engine round-trip; no signal → fail open (the
        # user's own/older engine stays usable).
        if wanted and _chat_capable_sync(wanted) is False:
            raise HTTPException(400, f"'{wanted}' is an embedding model — it can't chat. Pick a chat model.")
        updates["chat_model"] = wanted

    if patch.embed_model is not None:
        updates["embed_model"] = patch.embed_model.strip()

    if patch.engine_url is not None:
        # Empty → back to the bundled sovereign engine. A value must be an http(s) URL
        # (this is the one setting that redirects WHERE the user's data goes, so reject
        # anything that isn't plainly an engine endpoint — file://, javascript:, etc.).
        # Trailing slash trimmed so it composes with the adapter's f"{base}/api/…".
        url = patch.engine_url.strip()
        if url and not url.startswith(("http://", "https://")):
            raise HTTPException(400, "engine_url must be an http(s) URL, "
                                     "or empty to use the bundled engine")
        updates["engine_url"] = url.rstrip("/")

    if patch.max_history is not None:
        if not 2 <= patch.max_history <= 200:
            raise HTTPException(400, "max_history must be between 2 and 200")
        updates["max_history"] = str(patch.max_history)

    if patch.rag_chunks is not None:
        if not 1 <= patch.rag_chunks <= 20:
            raise HTTPException(400, "rag_chunks must be between 1 and 20")
        updates["rag_chunks"] = str(patch.rag_chunks)

    if patch.onboarded is not None:
        updates["onboarded"] = "1" if patch.onboarded else "0"

    if updates:
        set_config(updates)
    return get_config()


@router.get("/api/models")
async def list_models():
    """Chat models installed in the RESOLVED engine (bundled by default, or the user's
    engine_url override), for the Model & tone picker and the chat model badge.

    Proxies the engine's model list (Ollama /api/tags) — the loopback UI can't reach
    the engine directly under its same-origin CSP. Embedding models are filtered out.
    `active` is the model chat.py will actually use (cfg.chat_model or the env default)
    computed IDENTICALLY so the badge can never disagree with real resolution; `default`
    is that env fallback's real name (shown as "(current default)" instead of an abstract
    "Default"). `engine_url` lets the UI show whether an external engine is in effect.
    On any engine error the model list is empty but active/default/engine_url still return
    so the UI degrades gracefully."""
    cfg = get_config()
    default = CHAT_MODEL
    active = (cfg.get("chat_model") or "").strip() or default
    engine_url = (cfg.get("engine_url") or "").strip()
    try:
        import asyncio
        base = resolve_base_url()
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{base}/api/tags")
            r.raise_for_status()
            data = r.json()
            names = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            # Role-filter by the engine's own capabilities; a model with no signal falls back
            # to the legacy name heuristic (fail-open for external/older engines).
            verdicts = await asyncio.gather(*(_chat_capable(client, base, n) for n in names))
        models = sorted(n for n, v in zip(names, verdicts)
                        if (v if v is not None else _name_fallback(n)))
    except Exception:
        models = []
    return {"models": models, "active": active, "default": default, "engine_url": engine_url}


class PullRequest(BaseModel):
    name: str


async def _sideload_gen(name: str, meta: dict):
    """Sovereign sideload: download the GGUF from OUR host (sha256-verified, progress 0–95%), push
    it as an Ollama blob if absent, then create the model with its ChatML template — no registry,
    no third-party host at runtime. Emits the same SSE frames as the registry pull."""
    def _sse(d: dict) -> str:
        return f"data: {json.dumps(d)}\n\n"

    base = resolve_base_url()
    digest = "sha256:" + meta["sha256"]
    url = f"{MODEL_ASSETS_BASE}/{meta['gguf']}"
    cache = os.path.join(DATA_DIR, "gguf-cache")
    os.makedirs(cache, exist_ok=True)
    tmp = os.path.join(cache, meta["gguf"] + ".part")
    try:
        # 1) download from our host, verify sha256, report progress (0–95%)
        h = hashlib.sha256(); total = int(meta["size"]); done = 0; last = -1.0
        async with httpx.AsyncClient(timeout=httpx.Timeout(None), follow_redirects=True) as client:
            async with client.stream("GET", url) as r:
                if r.status_code != 200:
                    yield _sse({"error": f"model host returned {r.status_code}"}); return
                with open(tmp, "wb") as f:
                    async for chunk in r.aiter_bytes(1 << 20):
                        f.write(chunk); h.update(chunk); done += len(chunk)
                        pct = (done / total * 95.0) if total else 0.0
                        if pct - last >= 0.5:
                            last = pct
                            yield _sse({"status": "downloading", "completed": done, "total": total,
                                        "percent": round(pct, 1), "indeterminate": False})
        if h.hexdigest() != meta["sha256"]:
            os.remove(tmp); yield _sse({"error": "download checksum mismatch"}); return

        # 2) push the blob (if Ollama doesn't already have it) then create the model
        yield _sse({"status": "importing", "percent": 96.0, "indeterminate": True})
        async with httpx.AsyncClient(timeout=httpx.Timeout(None)) as client:
            head = await client.request("HEAD", f"{base}/api/blobs/{digest}")
            if head.status_code != 200:
                async def _body():
                    with open(tmp, "rb") as f:
                        while True:
                            b = f.read(1 << 20)
                            if not b:
                                break
                            yield b
                push = await client.post(f"{base}/api/blobs/{digest}", content=_body(),
                                         headers={"Content-Length": str(os.path.getsize(tmp))})
                if push.status_code not in (200, 201):
                    yield _sse({"error": f"blob import failed ({push.status_code})"}); return
            # parameters = the model's full baked recipe: stop/num_ctx plus any sampling
            # params (meta["params"]) — a mirror-served model must behave identical to its
            # registry-pulled twin (qwen3 bakes temp 0.6/top_k 20/top_p 0.95; omitting them
            # would silently run engine defaults instead).
            async with client.stream("POST", f"{base}/api/create", json={
                    "model": name, "files": {meta["gguf"]: digest}, "template": meta["template"],
                    "parameters": {**meta.get("params", {}),
                                   "stop": meta["stop"], "num_ctx": meta["num_ctx"]},
                    "stream": True}) as r:
                if r.status_code != 200:
                    await r.aread(); yield _sse({"error": f"create failed ({r.status_code})"}); return
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        o = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if o.get("error"):
                        yield _sse({"error": str(o["error"])}); return
                    if o.get("status") == "success":
                        yield _sse({"status": "success", "percent": 100.0, "done": True})
                        try:
                            os.remove(tmp)          # Ollama has its own blob copy now
                        except OSError:
                            pass
                        return
                    yield _sse({"status": "importing", "percent": 98.0, "indeterminate": True})
        yield _sse({"percent": 100.0, "done": True})
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        yield _sse({"error": "model import failed — check disk space and your connection"})


@router.post("/api/models/pull")
async def pull_model(req: PullRequest):
    """Pull a model into the RESOLVED engine (bundled by default) and stream progress as
    SSE, so a non-technical user never needs a terminal. Same-origin (the page fetches
    this endpoint under connect-src 'self'); the loading-screen IPC is startup-only and
    doesn't fit here.

    Progress mirrors desktop/model_pull.py's two non-obvious rules WITHOUT importing it
    (that module isn't on the web backend's dev path): aggregate completed/total across
    every layer SEEN, and clamp the percent MONOTONIC so a new layer never bounces the bar
    backward. The pull client uses NO timeout — a multi-GB pull has manifest/verify gaps
    far longer than httpx's 5s default, which would otherwise kill the stream mid-download."""
    name = (req.name or "").strip()
    if not name:
        raise HTTPException(400, "model name required")
    # Sovereign-mirrored models (e.g. Salamandra for Catalan) aren't in the Ollama registry — fetch
    # the GGUF from OUR host and sideload it. Same SSE frame shape, so the picker's pullModel is
    # unchanged. Only the bundled engine can be sideloaded (a user's external engine_url isn't ours).
    if name in MIRROR_MODELS and not (get_config().get("engine_url") or "").strip():
        return StreamingResponse(_sideload_gen(name, MIRROR_MODELS[name]),
                                 media_type="text/event-stream")
    base = resolve_base_url()

    def _sse(d: dict) -> str:
        return f"data: {json.dumps(d)}\n\n"

    async def gen():
        seen: dict[str, tuple[int, int]] = {}   # digest → (completed, total) across layers
        last_pct = 0.0
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(None)) as client:
                async with client.stream("POST", f"{base}/api/pull",
                                         json={"name": name, "stream": True}) as r:
                    if r.status_code != 200:
                        await r.aread()
                        yield _sse({"error": f"engine returned {r.status_code} for '{name}'"})
                        return
                    async for line in r.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            o = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if o.get("error"):
                            yield _sse({"error": str(o["error"])})
                            return
                        status = o.get("status", "")
                        digest = o.get("digest")
                        if digest and o.get("total"):
                            seen[digest] = (int(o.get("completed", 0)), int(o.get("total", 0)))
                        comp = sum(c for c, _ in seen.values())
                        tot = sum(t for _, t in seen.values())
                        pct = (comp / tot * 100.0) if tot else last_pct
                        if pct < last_pct:            # monotonic: a new layer must not rewind the bar
                            pct = last_pct
                        last_pct = pct
                        if status == "success":
                            yield _sse({"status": "success", "percent": 100.0, "done": True})
                            return
                        yield _sse({"status": status, "completed": comp, "total": tot,
                                    "percent": round(pct, 1), "indeterminate": tot == 0})
        except Exception:
            yield _sse({"error": "pull failed — check the model name, disk space and your connection"})
            return
        yield _sse({"percent": 100.0, "done": True})   # stream ended without an explicit 'success'

    return StreamingResponse(gen(), media_type="text/event-stream")


def _avatar_path() -> str | None:
    for ext in _AVATAR_EXTS:
        p = os.path.join(DATA_DIR, f"avatar{ext}")
        if os.path.exists(p):
            return p
    return None


@router.post("/api/config/avatar")
async def avatar_upload(file: UploadFile = File(...),
                        x_vokter_human_session: str | None = Header(default=None)):
    require_human(x_vokter_human_session)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _AVATAR_EXTS:
        raise HTTPException(400, f"Unsupported format. Use: jpg, png, webp, gif")
    os.makedirs(DATA_DIR, exist_ok=True)
    # Remove previous avatar (any extension)
    for old_ext in _AVATAR_EXTS:
        old = os.path.join(DATA_DIR, f"avatar{old_ext}")
        if os.path.exists(old):
            os.remove(old)
    dest = os.path.join(DATA_DIR, f"avatar{ext}")
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"ok": True, "url": "/api/config/avatar"}


@router.api_route("/api/config/avatar", methods=["GET", "HEAD"])
def avatar_get():
    path = _avatar_path()
    if not path:
        raise HTTPException(404, "No avatar set")
    return FileResponse(path)


@router.delete("/api/config/avatar")
def avatar_delete(confirm: bool = False, x_vokter_human_session: str | None = Header(default=None)):
    # Derive the gateway context from the verified token (CRITICAL-1): "human" must come from proof of
    # the human session, never a caller-asserted flag. A tokenless caller → nonhuman → gateway BLOCK.
    from safety import HUMAN, enforce_http
    context = HUMAN if is_local_human_session(x_vokter_human_session) else "autonomous"
    enforce_http("avatar.delete", None, context=context, confirmed=confirm)
    path = _avatar_path()
    if not path:
        raise HTTPException(404, "No avatar to delete")
    os.remove(path)
    return {"ok": True}
