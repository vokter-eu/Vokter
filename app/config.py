import os
import sys
import sqlite3 as _plain_sqlite3

VOKTER_VERSION = "1.0.0"  # single source of truth — used by main.py and the agent card

_FROZEN = bool(getattr(sys, "frozen", False))  # running as the desktop binary


def _die(message: str) -> None:
    # Fatal misconfiguration: explain in plain words and refuse to run.
    # A desktop user must never see a raw traceback — or a silently
    # weakened Vokter.
    print(message, file=sys.stderr)
    sys.exit(1)


def _default_db_path() -> str:
    # Docker/venv keep the historical /data. The packaged (frozen) desktop app
    # does NOT guess its data location here: the desktop orchestrator is the
    # single source of truth for that path (desktop/datadir.py) and ALWAYS passes
    # it as VOKTER_DB (alongside the key). So a frozen process that reaches this
    # point was hand-launched without VOKTER_DB — it cannot store data safely
    # (it would also fail-closed on the missing key below). Refuse now, rather
    # than compute a path that could silently diverge from datadir.py's.
    if not _FROZEN:
        return "/data/vokter.db"
    _die(
        "ERROR: Vokter cannot start safely.\n\n"
        "This packaged Vokter was started without VOKTER_DB, so it does not\n"
        "know where your data lives. Start Vokter through the desktop app,\n"
        "which sets that for you.\n\n"
        "If you are launching this binary by hand, set VOKTER_DB (and\n"
        "VOKTER_DB_KEY) to the data you want to open."
    )
    raise SystemExit(1)  # unreachable: _die() already exited; keeps the -> str contract honest


OLLAMA_URL  = os.getenv("VOKTER_OLLAMA_URL",  "http://ollama:11434")
CHAT_MODEL  = os.getenv("VOKTER_CHAT_MODEL",  "qwen3:1.7b")  # default (Fase-1 coronation 2026-11-27,
                                                            # SWEEP_v1): NON-SWA (prompt cache works,
                                                            # first-token ~1s), beat the old qwen2.5
                                                            # 1.5b/3b controls outright — invoices
                                                            # 12/12 ZERO sign-flips, confab 5/5, clean
                                                            # template/es, 2.2 GiB. Curated chips =
                                                            # qwen3:1.7b (weak+mid) + llama3.1:8b
                                                            # (balanced) + qwen3:14b (powerful) +
                                                            # Salamandra (ca); see hwdetect CATALOG.
                                                            # Any other model reachable via free-text.
EMBED_MODEL = os.getenv("VOKTER_EMBED_MODEL", "bge-m3")  # multilingual embedder (1024-dim).
                                                          # Replaced nomic-embed-text: measured to
                                                          # FIX short/implicit non-English retrieval
                                                          # (ES team fact 0.487→0.540, ranks #1) and
                                                          # to separate off-topic cleanly (~0.37 vs
                                                          # nomic's ~0.53), which is what makes the
                                                          # relevance floor work. Sovereign-mirrored
                                                          # GGUF (Q4_K_M), sideloaded — not from HF.
DB_PATH     = os.getenv("VOKTER_DB") or _default_db_path()
DATA_DIR    = os.path.dirname(DB_PATH) or "/data"
DB_KEY      = os.getenv("VOKTER_DB_KEY",      "")

try:
    os.makedirs(DATA_DIR, exist_ok=True)
except OSError as exc:
    _die(
        "ERROR: Vokter could not create its data folder:\n"
        f"  {DATA_DIR}\n"
        f"({exc.strerror or exc})\n\n"
        "Check that you can write to that location, or set VOKTER_DB\n"
        "to a folder of your choice."
    )

CHUNK_SIZE    = 900
CHUNK_OVERLAP = 150
TOP_K         = 4
# Direction A / A2 — hybrid retrieval (vector + FTS5 keyword) fused with Reciprocal
# Rank Fusion. Per arm a candidate at rank r contributes w / (RRF_K + r); the two arms
# are summed. RRF_K=60 is the canonical constant (Cormack et al. 2009); equal weights
# means "trust the semantic and the keyword arm the same". VECTOR_TOP_N caps the
# candidate pool each arm contributes before fusion.
RRF_K        = int(os.getenv("VOKTER_RRF_K", "60"))
RRF_W_VEC    = float(os.getenv("VOKTER_RRF_W_VEC", "1"))
RRF_W_KW     = float(os.getenv("VOKTER_RRF_W_KW", "1"))
VECTOR_TOP_N = int(os.getenv("VOKTER_VECTOR_TOP_N", "20"))
# Direction A / A1 — personal-memory retrieval. Instead of dumping every fact into the
# prompt, inject core (identity) facts always + up to MEMORY_TOP_K facts relevant to the
# message. MEMORY_MIN_SCORE is the semantic floor a non-core fact must clear to be pulled
# in on similarity (a genuine keyword hit gets in regardless).
MEMORY_TOP_K    = int(os.getenv("VOKTER_MEMORY_TOP_K", "5"))
# Token budget for the ALWAYS-ON identity block (Direction A / core facts). When the
# non-health, non-pinned core pool exceeds this, the OLDEST identity facts are demoted to
# core=0 (still retrieved on relevance, never deleted) so the always-injected block can't
# grow unbounded over months. Health/allergy + user-pinned facts are EXEMPT (never counted,
# never demoted). Sized from measurement (~7 tok/fact → ~65 facts of headroom). Env-tunable.
CORE_BUDGET_TOKENS = int(os.getenv("VOKTER_CORE_BUDGET_TOKENS", "500"))
# 0.53 calibrated for bge-m3 (was 0.57 for nomic). Larger bilingual sample: real matches
# score min 0.537 (the hard implicit ES team case) … 0.763; off-topic peaks at 0.521 → a
# clean band (0.521, 0.537), floor 0.53. The band is thin (0.016) because the implicit team
# fact is the hardest true positive, so the FTS keyword arm is the safety net for exact terms.
# Env-overridable to retune if real use shows it too strict (matches lost) or loose (noise).
MEMORY_MIN_SCORE = float(os.getenv("VOKTER_MEMORY_MIN_SCORE", "0.53"))
# Direction A precision gating — a two-part PAIR that sharpens which non-core facts reach the
# prompt (pure re-ranking of already-eligible candidates; no schema change, no re-embed; the
# relevance gate and P2 gate are untouched). ON by default, VALIDATED on the larger realistic
# eval harness (tests/memory_precision_eval.py): the pair takes non-core precision@k 0.55→0.79
# at recall 1.0, leaks 3→0, with the relevance gate, exact-term recall and the implicit-ES hard
# TP all preserved. They work TOGETHER — each alone leaves a leak channel open:
#   * MEMORY_REL_MARGIN closes the VECTOR leak path, and
#   * KW_ONLY_MIN_COVERAGE closes the KEYWORD leak path.
# Both stay env-overridable (set to 0 to restore the pre-gating absolute-floor behavior).
# KNOWN LIMIT (tracked separately, NOT solved here): the margin gate does NOT fix the
# "no-force-pick" case — a topical query with NOTHING stored still pulls a loosely-related fact
# that clears the absolute floor, because the noise is its own top and anchors the margin low.
# That is an absolute-floor problem (can't just raise 0.53 without killing the 0.537 hard TP);
# it is the next memory-precision target and needs its own design work, not a bigger margin.
#
#   MEMORY_REL_MARGIN — per-query RELATIVE floor. On realistic phrasing the leak facts sit just
#   above the absolute floor (0.53–0.58), INTERLEAVED with the hardest true positives — an
#   absolute floor can't separate them. But on a leak query the real fact sits well ABOVE the
#   noise (e.g. 0.748 vs 0.58). So drop a vector candidate whose cosine is more than this margin
#   below the TOP eligible cosine, floored at MEMORY_MIN_SCORE. Relative-to-this-query, so a
#   query whose own best fact is weak (the implicit-ES hard TP ~0.537) is spared — its top
#   anchors the margin low, min_score backstops. 0 = off. Default 0.05: precision peaked at the
#   0.04–0.06 knee on the larger eval (past it, precision falls and a leak returns).
MEMORY_REL_MARGIN = float(os.getenv("VOKTER_MEMORY_REL_MARGIN", "0.05"))
#   KW_ONLY_MIN_COVERAGE — with the margin gate active, a keyword hit whose cosine is below the
#   (now higher) vector floor becomes the remaining leak channel. Keep such a keyword-only hit
#   only if it covers at least this FRACTION of the query's content tokens. This drops the
#   shared-token leak (an unrelated fact matching one common token / a colliding id like
#   "Flight AB-4471" vs "library card 4471-XZ") WITHOUT flooring the keyword arm — an exact-term
#   query (an id, a name, a year) IS its content tokens, so the right fact covers ~all of them
#   (coverage ~1.0) and survives. 0 = off (keyword hits admitted unconditionally); default 1.0
#   (paired with the non-zero MEMORY_REL_MARGIN — this is the validated pair).
KW_ONLY_MIN_COVERAGE = float(os.getenv("VOKTER_KW_ONLY_MIN_COVERAGE", "1.0"))
# max messages kept per conversation (= 10 turns)
# WARNING: process-local dict — do NOT run with multiple uvicorn workers
MAX_HISTORY   = 20

# Frozen default follows DATA_DIR so voice models land in the same per-user
# application-data folder as the DB, not in Docker's /data.
VOICE_MODELS_DIR = os.getenv("VOKTER_VOICE_MODELS_DIR") or (
    os.path.join(DATA_DIR, "models") if _FROZEN else "/data/models"
)
WHISPER_MODEL    = os.getenv("VOKTER_WHISPER_MODEL",    "small")  # small int8 ≈ 460MB: much
WHISPER_DEVICE   = os.getenv("VOKTER_WHISPER_DEVICE",   "cpu")     # better than 'base' on es/ca,
                                                                   # still usable on a CPU i3

# Bind address/port for entry points that serve the app themselves (the frozen
# desktop binary). Docker and the orchestrator pass uvicorn CLI flags instead,
# but every launch path must honour these same env names. Loopback by default:
# the admin API is unprotected when ADMIN_TOKEN is empty (see below).
BIND = os.getenv("VOKTER_BIND", "127.0.0.1")
try:
    PORT = int(os.getenv("VOKTER_PORT", "8080"))
except ValueError:
    PORT = 8080

EMAIL_IMAP_HOST = os.getenv("VOKTER_EMAIL_IMAP_HOST",  "")
EMAIL_IMAP_PORT = int(os.getenv("VOKTER_EMAIL_IMAP_PORT", "993"))
EMAIL_USER      = os.getenv("VOKTER_EMAIL_USER",        "")
EMAIL_PASSWORD  = os.getenv("VOKTER_EMAIL_PASSWORD",    "")
EMAIL_FOLDER    = os.getenv("VOKTER_EMAIL_FOLDER",      "INBOX")
EMAIL_MAX_SYNC  = int(os.getenv("VOKTER_EMAIL_MAX_SYNC", "200"))

# A2A (Agent2Agent) HTTP transport — Phase 6 interoperability.
# VOKTER_A2A_URL: the *publicly reachable* JSON-RPC endpoint for this Vokter.
#   Leave empty (default) when Vokter is only reachable locally / via Nostr —
#   the agent card then advertises Nostr, not an unreachable localhost URL.
#   Set it (e.g. via a tunnel) to advertise the HTTP A2A interface.
# VOKTER_A2A_TOKEN: optional bearer token. When set, an HTTP caller presenting
#   it is 'trusted' (may use ask/plan/browse). Unauthenticated callers
#   can only use the public 'introduce' handshake.
A2A_URL   = os.getenv("VOKTER_A2A_URL",   "")
A2A_TOKEN = os.getenv("VOKTER_A2A_TOKEN", "")

# Admin token — gates the HUMAN's admin API (everything under /api/ except the
# public agent card). A SEPARATE trust domain from VOKTER_A2A_TOKEN, which only
# elevates a peer *agent* over /a2a; a peer must never hold the admin token.
# Opt-in: when empty the admin API is unprotected (safe only because the app is
# loopback-bound by default and the browser UI is loopback-only). Set this
# before exposing Vokter to any network.
ADMIN_TOKEN = os.getenv("VOKTER_ADMIN_TOKEN", "")

# Human-session token — a THIRD, separate trust domain (P2: "this request is the
# local human session and may receive personal memory"). Minted per-launch by the
# Electron shell and injected here on every backend spawn (survives a Start-fresh
# respawn byte-identical); the backend only COMPARES it, never generates it. Only
# the local UI presents it, as the X-Vokter-Human-Session header on /api/ask.
# Internal callers (A2A/Nostr dispatch, MCP) do NOT hold it → they never receive
# memory, deny-by-default. When empty (raw uvicorn/docker dev, no Electron) the gate
# is STRICT: no memory is injected at all — fail-closed over P2, "seguridad sobre
# comodidad". In the packaged product Electron always mints it, so the gate is always
# live. See app/chat.py:is_local_human_session and docs/threat-model-prompt-injection.md §7.
HUMAN_SESSION_TOKEN = os.getenv("VOKTER_HUMAN_SESSION_TOKEN", "")

# Max request body accepted on the public /a2a endpoint (bytes). Bounds memory
# against an oversized-body DoS on the one networked-by-design surface.
try:
    A2A_MAX_BODY = int(os.getenv("VOKTER_A2A_MAX_BODY", "262144"))
except ValueError:
    A2A_MAX_BODY = 262144

sqlite_impl = _plain_sqlite3

_DEFAULT_DB_KEY = "change-me-before-first-run"
if DB_KEY == _DEFAULT_DB_KEY:
    print("WARNING: VOKTER_DB_KEY is still set to the default value. "
          "Change it to a strong, unique passphrase before storing sensitive data.")

if DB_KEY:
    try:
        from sqlcipher3 import dbapi2 as sqlite_impl  # type: ignore[no-redef]
    except ImportError:
        # Principle 4 (real privacy): an encryption key was provided, so
        # silently storing data in plaintext is never acceptable.
        _die(
            "ERROR: Vokter cannot start safely.\n\n"
            "Your data is set to be encrypted, but the encryption component\n"
            "(SQLCipher) could not be loaded on this machine. Starting anyway\n"
            "would store your documents and keys UNPROTECTED on disk, so\n"
            "Vokter refuses to run.\n\n"
            "What you can do: reinstall Vokter. If the problem persists,\n"
            "please report it: https://github.com/vokter-eu/Vokter/issues"
        )
elif _FROZEN:
    # The desktop binary has no legitimate unencrypted mode: the desktop app
    # (orchestrator) always creates a key. Keyless plaintext stays available
    # only as the long-documented dev/Docker opt-in below.
    _die(
        "ERROR: Vokter cannot start safely.\n\n"
        "Vokter was started without an encryption key (VOKTER_DB_KEY), so\n"
        "your documents and keys would be stored UNPROTECTED on disk.\n\n"
        "Start Vokter through the desktop app, which creates a key for you.\n"
        "If you are launching this binary by hand, set VOKTER_DB_KEY."
    )
else:
    print("WARNING: VOKTER_DB_KEY not set — database stored in plaintext. "
          "Set VOKTER_DB_KEY to enable encryption.")

# The "exposed without an admin token" case is now enforced as a hard refusal to
# start (see main.lifespan), not just a warning — fail closed before serving.
