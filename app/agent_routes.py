"""
Agent identity & registry API — Phase 6 (agent-to-agent).

Public card (served to any peer; the Nostr/MCP adapters fetch it from here):
  GET  /.well-known/agent-card.json  — A2A-standard discovery path
  GET  /api/agent/card               — friendly alias

Local-only admin endpoints — the human (or, later, the planner) drives these to
see and reach other agents. NOTE: like the rest of the app, these are
unauthenticated and assume localhost. Do NOT expose port 8080 publicly to make
A2A work — expose only /a2a + /.well-known via a reverse proxy.
  GET  /api/agents           — list known agents (incl. trust level)
  POST /api/agents/rate      — set a peer's PRIVATE trust (blocked|neutral|trusted)
  POST /api/agents/attest    — publish a PUBLIC signed reputation attestation (Nostr)
  GET  /api/agents/reputation — what the network says about a peer (web of trust)
  POST /api/agents/forget    — delete one agent (real deletion)
  POST /api/agents/discover  — fetch a peer's agent card over HTTP
  POST /api/agents/talk      — initiate: send a message to a peer, get the reply
"""
from contextlib import contextmanager

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from chat import require_human
from memory import trigger_lang
from secret_redaction import redact_secrets
from agent_client import call_a2a, fetch_card
from nostr_outbound import call_nostr
from agent_profile import build_agent_card
from known_agents import TRUST_LEVELS, forget_agent, list_agents, set_trust
from reputation import (
    ATTESTATION_LABELS,
    publish_attestation,
    reliability_of,
    reputation_of,
)

router = APIRouter()


@router.get("/.well-known/agent-card.json")
def agent_card_well_known():
    return build_agent_card()


@router.get("/api/agent/card")
def agent_card():
    return build_agent_card()


@router.get("/api/agents")
def agents_list():
    return list_agents()


class ForgetReq(BaseModel):
    id: str


@router.post("/api/agents/forget")
def agents_forget(req: ForgetReq):
    return {"removed": forget_agent(req.id)}


class RateReq(BaseModel):
    id:    str
    trust: str   # 'blocked' | 'neutral' | 'trusted'


@router.post("/api/agents/rate")
def agents_rate(req: RateReq, x_vokter_human_session: str | None = Header(default=None)):
    # Trusting a peer grants it private tools over inbound A2A/Nostr — a capability the human alone may
    # grant (CRITICAL-1: was ungated, so any loopback caller could elevate an attacker pubkey).
    require_human(x_vokter_human_session)
    if req.trust not in TRUST_LEVELS:
        raise HTTPException(400, f"trust must be one of: {', '.join(TRUST_LEVELS)}")
    if not set_trust(req.id, req.trust):
        raise HTTPException(404, "unknown agent")
    return {"id": req.id, "trust": req.trust}


class AttestReq(BaseModel):
    id:    str            # the target agent's hex Nostr pubkey
    label: str            # 'trusted' | 'blocked' | 'spam'
    note:  str = ""


@router.post("/api/agents/attest")
async def agents_attest(req: AttestReq, x_vokter_human_session: str | None = Header(default=None)):
    """Publish a signed, PUBLIC NIP-32 reputation attestation about a peer.

    Explicit and opt-in: this broadcasts the human's judgement to Nostr relays under the human's own
    key, so only the human session may trigger it (CRITICAL-1: was ungated).
    Distinct from /rate, which only updates the private local trust list.
    """
    require_human(x_vokter_human_session)
    # INPUT-EDGE redaction: the note is PUBLISHED PUBLICLY to Nostr relays (NIP-32, under the
    # human's key) — an irrevocable broadcast, strictly worse than storage. Strip secrets first.
    req.note, _ = redact_secrets(req.note, trigger_lang(req.note))
    try:
        event_id = await publish_attestation(req.id, req.label, req.note)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if event_id is None:
        raise HTTPException(503, "no Nostr relays configured (VOKTER_NOSTR_RELAYS)")
    return {"published": event_id, "label": req.label}


@router.get("/api/agents/reputation")
async def agents_reputation(id: str):
    """What the network says about a peer (hex pubkey), weighted by web of trust."""
    try:
        return await reputation_of(id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/api/agents/reliability")
async def agents_reliability(id: str):
    """What trust anchors attest about a provider's reliability.

    An OUTBOUND signal for deciding which provider to use — expired claims are
    dropped (revocation). This never grants inbound access; that is /reputation
    + the web-of-trust gate.
    """
    try:
        return await reliability_of(id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@contextmanager
def _peer_errors():
    """Map outbound-peer failures (SSRF gate, blocked, bad URL, unreachable) to
    HTTP responses — shared by the endpoints that call another agent."""
    try:
        yield
    except ValueError as exc:                       # SSRF gate / blocked / bad URL
        raise HTTPException(400, str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"could not reach peer: {exc}")


class DiscoverReq(BaseModel):
    url: str


@router.post("/api/agents/discover")
async def agents_discover(req: DiscoverReq):
    with _peer_errors():
        return await fetch_card(req.url)


class TalkReq(BaseModel):
    target:  str                 # 'http(s)://host/a2a' or 'nostr:npub...'
    message: str
    token:   str | None = None   # optional bearer for an authenticated A2A peer


@router.post("/api/agents/talk")
async def agents_talk(req: TalkReq, x_vokter_human_session: str | None = Header(default=None)):
    # Human-initiated outbound only (CRITICAL-1): the HTTP target path had no gateway choke, so a
    # loopback caller could make Vokter message arbitrary endpoints.
    require_human(x_vokter_human_session)
    # INPUT-EDGE secret redaction: this message goes OUTBOUND to a peer (egress). A credential the
    # user typed must not leave the box. Redact-and-continue, same chokepoint. See secret_redaction.
    req.message, _ = redact_secrets(req.message, trigger_lang(req.message))
    target = req.target.strip()
    if target.startswith("nostr:"):
        # Fire-and-forget transport: call_nostr publishes the DM and waits for the
        # correlated reply (see nostr_outbound). Needs the listener running.
        try:
            reply = await call_nostr(target, req.message)
        except ValueError as exc:        # bad target / blocked / no relays set
            raise HTTPException(400, str(exc))
        except TimeoutError as exc:      # no reply within the TTL
            raise HTTPException(504, str(exc))
        return {"reply": reply}
    with _peer_errors():
        return {"reply": await call_a2a(target, req.message, token=req.token)}
