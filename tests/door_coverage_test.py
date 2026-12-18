"""Door-coverage guard — every free-text body field is a conscious decision, not a silent skip.

The credential-leak fix redacts at the input edge. That only holds if no free-text door is
forgotten. This test enumerates EVERY string field of EVERY request body across the assembled app
(via FastAPI's own route.body_field — reliable, not a hand-kept list) and requires each to be
CLASSIFIED: either "REDACT" (the handler must call redact_secrets) or an EXEMPT reason. A NEW string
field — whatever it is named — that nobody classified fails RED. Inverting it this way (classify
all, default-deny) is the point: field-name allowlists silently skip anything unnamed.

Hermetic: inspects route metadata + handler source; no network. Run it; a RED means "a new body
field appeared — decide whether it carries confided free text (REDACT) or not (EXEMPT, with why)."
"""
import inspect
import os
import sys
import tempfile
import typing

os.environ.setdefault("VOKTER_KEY_SOURCE", "file")
os.environ.setdefault("VOKTER_DESKTOP_DATA", tempfile.mkdtemp(prefix="vkt-doors-"))
os.environ.setdefault("VOKTER_DB", os.path.join(tempfile.mkdtemp(prefix="vkt-doors-db-"), "x.db"))
os.environ.setdefault("VOKTER_DB_KEY", "doors-throwaway")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from pydantic import BaseModel  # noqa: E402
import main  # noqa: E402

R = "REDACT"   # sentinel: this field MUST pass through redact_secrets in its handler

# Classification keyed by (BodyModel, field). REDACT = confided free text that reaches a leak
# channel (model / plan / storage / egress). Everything else is EXEMPT with a reason.
CLASSIFY: dict[tuple[str, str], str] = {
    # ── REDACTED: conversational free text a user might confide a secret into ──
    ("Question", "question"): R,
    ("PlanRequest", "goal"): R,
    ("MemoryIn", "content"): R,
    ("SuggestIn", "message"): R,
    ("CreateTask", "goal"): R,
    ("PatchTask", "goal"): R,
    ("TalkReq", "message"): R,
    ("AttestReq", "note"): R,     # PUBLISHED publicly to Nostr relays (NIP-32) — redact before broadcast
    ("CreateTask", "name"): R,    # persisted + shown; 20-char floor + anchor keeps FP low
    ("PatchTask", "name"): R,

    # ── EXEMPT: identifiers / enums / structured params (not confided prose) ──
    ("Question", "conversation_id"): "conversation id",
    ("Question", "image"): "base64 image blob, not prose",
    ("SuggestIn", "conversation_id"): "conversation id",
    ("RestorePointRef", "id"): "restore-point directory path (identifier from the list), not confided prose",
    ("EnsureRequest", "asset"): "voice asset id",
    ("BrowseRequest", "url"): "URL to fetch",
    ("AllowRequest", "pattern"): "URL permission pattern",
    ("WebActRequest", "op"): "enum action", ("WebActRequest", "url"): "URL",
    ("WebActRequest", "selector"): "DOM selector (code-side)", ("WebActRequest", "kind"): "enum",
    ("WebPayRequest", "payee"): "payment identifier",
    ("OnchainPayRequest", "rail"): "enum", ("OnchainPayRequest", "asset"): "enum",
    ("OnchainPayRequest", "network"): "enum", ("OnchainPayRequest", "destination"): "crypto address",
    ("OnchainPayRequest", "amount"): "numeric amount string",
    ("UnattendedPayRequest", "payee"): "payment id", ("UnattendedPayRequest", "alias"): "payee label",
    ("UnattendedConnectRequest", "alias"): "label", ("UnattendedConnectRequest", "allow_list"): "policy list",
    ("UnattendedRevokeRequest", "alias"): "label",
    ("EmailSendRequest", "task_id"): "id", ("EmailSendRequest", "to"): "recipient address",
    ("EmailSendRequest", "fields"): "structured template fields",
    ("EmailSendRequest", "counterparty"): "name/address",
    ("EmailTransportRequest", "host"): "server host",
    ("EmailTransportRequest", "username"): "account username",
    ("EmailTransportRequest", "from_domain"): "domain",
    ("PrefsPatch", "prefs"): "bounded UI prefs (theme/lang/dismissals) — keys ^[a-z0-9_]{1,40}$, "
                             "values <=2048ch, validated in ui_prefs.set_prefs; not confided prose",
    ("ConfigPatch", "agent_name"): "display-name setting", ("ConfigPatch", "tone"): "enum",
    ("ConfigPatch", "mode"): "enum", ("ConfigPatch", "language"): "enum",
    ("ConfigPatch", "chat_model"): "model id", ("ConfigPatch", "embed_model"): "model id",
    ("ConfigPatch", "engine_url"): "configured engine URL",
    ("PullRequest", "name"): "Ollama model name",
    ("MemoryIn", "source"): "enum ('told'|'learned')",
    ("CreateTask", "interval"): "interval string e.g. '5m'", ("PatchTask", "interval"): "interval string",
    ("ForgetReq", "id"): "agent id", ("RateReq", "id"): "agent id", ("RateReq", "trust"): "enum",
    ("AttestReq", "id"): "agent id", ("AttestReq", "label"): "attestation label/enum",
    ("DiscoverReq", "url"): "agent URL",
    ("TalkReq", "target"): "peer address (http/nostr)",
    ("Listing", "item"): "marketplace item label", ("Listing", "unit"): "unit label",
    ("ForgetListing", "item"): "item label",
    ("StartReq", "target"): "peer address", ("StartReq", "item"): "item label",
    ("AcceptReq", "target"): "peer address", ("AcceptReq", "session_id"): "session id",

    # ── EXEMPT: INTENTIONAL secrets/tokens for a specific op — redacting would BREAK the feature;
    #    each is handled by that feature's own secret path, never persisted to chat/memory ──
    ("EmailTransportRequest", "password"):
        "intentional email-account credential, consumed to connect + stored in the keychain; "
        "redacting would break transport-connect",
    ("UnattendedConnectRequest", "uri"):
        "NWC connection URI (intentional wallet credential for this op; its own secret path)",
    ("RestoreIn", "phrase"):
        "the BIP39 restore phrase IS this op's input, consumed locally to derive the key; never "
        "stored or sent; redacting would break restore",
    ("RestoreApplyIn", "phrase"): "BIP39 restore input (see RestoreIn.phrase)",
    ("TalkReq", "token"): "optional bearer the user supplies for the peer (intentional auth)",
    ("StartReq", "token"): "bearer for the peer", ("AcceptReq", "token"): "bearer for the peer",
    ("OnchainPayRequest", "confirm_token"): "one-time confirm token",
    ("EmailSendRequest", "confirm_token"): "one-time confirm token",
    ("ExportIn", "out_path"): "filesystem path chosen by the user",
    ("RestoreIn", "backup_path"): "filesystem path", ("RestoreApplyIn", "backup_path"): "filesystem path",
    ("WebActRequest", "value"):
        "typed into a page via the Tier-3 cage secret path, not the conversational surface",
    ("WebLoginRequest", "site"): "site id",
    ("WebLoginRequest", "identity_ref"): "Tier-3 reference-not-secret: a REFERENCE, never a value",
    ("SpeakRequest", "text"):
        "TTS renders to LOCAL audio; never reaches the model/plan/storage, no text egress",

    # ── DEFERRED to email activation (Bilal): the outbound subject is a deliberate, human-confirmed
    #    artifact; redacting it would mutate intended content. Email is DORMANT, so this is decided
    #    when email activates (alongside own-domain + attachment confirm-token), not now ──
    ("EmailSendRequest", "subject"): "PRE-EMAIL-ACTIVATION decision: outbound subject, email dormant",
}

fails: list[str] = []
seen: set[tuple[str, str]] = set()
redact_checked = 0


def _str_fields(model: type) -> list[str]:
    fs = getattr(model, "model_fields", None) or getattr(model, "__fields__", {})
    out = []
    for n, f in fs.items():
        ann = getattr(f, "annotation", None)
        if ann is str or (str in getattr(ann, "__args__", ())):
            out.append(n)
    return out


for route in main.app.routes:
    model = None
    bf = getattr(route, "body_field", None)
    if bf is not None:
        model = getattr(bf, "type_", None) or getattr(getattr(bf, "field_info", None), "annotation", None)
    try:
        is_model = isinstance(model, type) and issubclass(model, BaseModel)
    except TypeError:
        is_model = False
    if not is_model:
        continue
    try:
        src = inspect.getsource(route.endpoint)
    except (OSError, TypeError):
        src = ""
    for field in _str_fields(model):
        key = (model.__name__, field)
        seen.add(key)
        verdict = CLASSIFY.get(key)
        if verdict is None:
            fails.append(f"UNCLASSIFIED body field {model.__name__}.{field} ({route.path}) — decide: "
                         f'REDACT (confided free text) or add an EXEMPT reason')
        elif verdict == R:
            redact_checked += 1
            if "redact_secrets" not in src:
                fails.append(f"{model.__name__}.{field} is marked REDACT but {route.path}'s handler "
                             f"does not call redact_secrets")

stale = set(CLASSIFY) - seen
# (stale is informational — models can legitimately be absent if a router is disabled; don't fail)

print(f"enumerated {len(seen)} string body fields; "
      f"{sum(1 for v in CLASSIFY.values() if v == R)} REDACT, {len(CLASSIFY) - sum(1 for v in CLASSIFY.values() if v == R)} exempt")
if stale:
    print(f"note: {len(stale)} classified field(s) not seen this run (disabled router?): "
          f"{sorted(f'{m}.{f}' for m, f in stale)}")
if fails:
    print(f"\nRED — door coverage: {len(fails)} problem(s)")
    for f in fails:
        print("  •", f)
    sys.exit(1)
print(f"ALL GREEN — every free-text body field is classified; {redact_checked} REDACT fields verified "
      f"to pass through redact_secrets.")
