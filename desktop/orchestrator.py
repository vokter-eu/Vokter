#!/usr/bin/env python3
"""Vokter desktop orchestrator — Phase 1 prototype.

One entry point that boots the two heavy pieces Docker used to run for us and
supervises both, with NO Docker involved:

  * the "brain"  — a NATIVE Ollama binary (app-local, not the system/Docker one)
  * the "engine" — our FastAPI backend (uvicorn), pointed at that native Ollama

Goal of this file: PROVE the difficult pieces start together outside Docker.
It is intentionally throwaway-quality. Later phases replace it:
  * Phase 2 — DONE: the backend can run as a frozen, self-contained executable
             (see backend_flavour(); build recipe in desktop/freeze/).
  * Phase 3 — the Electron shell performs this same supervision from the app,
             and the DB key moves from a local file to the OS keychain.

Non-negotiables honoured here:
  * Encryption is REAL — we generate a strong VOKTER_DB_KEY and refuse to accept
    a silent fall-back to plaintext (config.py degrades quietly if sqlcipher is
    missing; `verify_encryption.py` checks the result on disk).
  * No third parties — the only outbound traffic is the one-time model download
    from Ollama's registry (same as before) and local loopback between pieces.
"""
import hashlib
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import keysource   # local, stdlib-only: the key-source DECISION (Phase 3.2)
import datadir     # local, stdlib-only: data-dir resolution + guardrail (Phase 3.3-B)
import model_pull  # local, stdlib-only: /api/pull stream → per-model bar (Phase 3.3-D)

# --- Layout -----------------------------------------------------------------
def _here() -> Path:
    """The desktop/ directory, resolved whether we run from source or frozen.

    From source: the folder this file lives in. Frozen (the 3.3-A --orchestrate
    binary): __file__ points inside the bundle, so derive desktop/ from the
    executable — desktop/freeze/dist/vokter-backend/<exe> → parents[3]. This is a
    DEV-LAYOUT assumption on purpose; Phase 3.3-B replaces it with a proper
    split of read-only resources vs the user's writable data dir. VOKTER_DESKTOP_HOME
    overrides either way (escape hatch / tests).
    """
    env = os.environ.get("VOKTER_DESKTOP_HOME")
    if env:
        return Path(env).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parents[3]
    return Path(__file__).resolve().parent

HERE      = _here()                                  # …/Vokter/desktop
REPO      = HERE.parent                               # …/Vokter
APP_DIR   = REPO / "app"                              # the FastAPI backend
RUNTIME   = HERE / "runtime"                          # app-local, git-ignored
VENV_PY   = RUNTIME / "venv" / "bin" / "python"       # backend interpreter
FROZEN_BIN = HERE / "freeze" / "dist" / "vokter-backend" / "vokter-backend"
OLLAMA_BIN = RUNTIME / "ollama" / "bin" / "ollama"    # native Ollama binary
# Phase 3.3-B: the WRITABLE user-data dir is resolved from the ROBUST `frozen`
# signal (never folder-existence). Dev stays byte-identical (HERE/runtime/data);
# the packaged app lands in the per-user application-data dir. The RESOURCE paths
# above (venv, ollama, frozen bin) stay app-local under HERE on purpose.
DATA_DIR, _DATA_WHY = datadir.resolve_data_dir(
    frozen=bool(getattr(sys, "frozen", False)),
    home=HERE,
    env_override=os.environ.get("VOKTER_DESKTOP_DATA"),  # a DIRECTORY, not VOKTER_DB
)
# Phase 3.3-C (C2): the model store and Ollama's home MUST be writable, so they
# hang off DATA_DIR (the per-user writable dir from 3.3-B), NOT RUNTIME — under a
# packaged install RUNTIME is read-only /opt and `ollama serve`'s mkdir would die
# here. OLLAMA_HOME keeps Ollama's keypair app-local too (no stray ~/.ollama),
# matching Vokter's sovereignty stance. Dev: DATA_DIR = HERE/runtime/data.
OLLAMA_MODELS_DIR = DATA_DIR / "ollama-models"        # writable model store
OLLAMA_HOME       = DATA_DIR / "ollama-home"          # keypair etc., app-local
# Phase 3.3-C (C2): the piper + whisper voice models ship inside the package as a
# READ-ONLY resource under HERE, and get seeded into DATA_DIR/models on first run
# (see seed_voice). This keeps "speaks + listens OFFLINE out of the box" true —
# the property the 9/9 clean-machine test certified — with no hidden first-use
# download. RESOURCE path (like venv/ollama), not writable data.
VOICE_SEED_DIR = HERE / "runtime" / "voice-seed"      # bundled piper + whisper
# Image OCR (Tier-1): vendored Tesseract — a READ-ONLY bundled resource under HERE,
# like ollama/voice-seed (populated by desktop/freeze/fetch_tesseract.sh at build time).
TESSERACT_DIR    = RUNTIME / "tesseract"
TESSERACT_BIN    = TESSERACT_DIR / "usr" / "bin" / "tesseract"
TESSDATA_DIR     = TESSERACT_DIR / "usr" / "share" / "tesseract-ocr" / "5" / "tessdata"
TESSERACT_LIBDIR = TESSERACT_DIR / "usr" / "lib" / "x86_64-linux-gnu"
DBKEY_FILE = DATA_DIR / ".db_key"                     # Phase 1 only → keychain later

# --- Config (overridable via env) -------------------------------------------
# Native Ollama runs on 11435 ON PURPOSE — the leftover Docker Ollama squats on
# 11434, and we must never bind against it or we would be testing the very thing
# Phase 1 exists to eliminate.
OLLAMA_PORT = int(os.environ.get("VOKTER_DESKTOP_OLLAMA_PORT", "11435"))
# 8081 on purpose: the leftover Docker vokter-app squats on 8080. A desktop app
# also shouldn't collide with a dev server on the conventional 8080.
BACKEND_PORT = int(os.environ.get("VOKTER_DESKTOP_BACKEND_PORT", "8081"))
CHAT_MODEL  = os.environ.get("VOKTER_CHAT_MODEL",  "qwen3:1.7b")  # first-run pull default (see
EMBED_MODEL = os.environ.get("VOKTER_EMBED_MODEL", "bge-m3")  # config.py rationale)

# The mirror SSoT — MODEL_ASSETS_BASE, MIRROR_MODELS, the qwen3 template — lives in app/hwdetect,
# the SAME stdlib-only module this bootstrap already reuses for the first-run model pick. It is
# imported LAZILY (see _mirror_ssot, used by ensure_models / _sideload_streaming) so this
# stdlib-only bootstrap stays uncoupled from app/ at import time; the recipes are only ever needed
# at runtime, after Ollama is up.

OLLAMA_HOST = f"127.0.0.1:{OLLAMA_PORT}"
OLLAMA_URL  = f"http://{OLLAMA_HOST}"

_procs: list[subprocess.Popen] = []

# ── Resilient supervision (1.4 item A) ────────────────────────────────────────────────────────
# Each long-lived child (ollama, the backend) is spawned as its OWN process-group leader
# (start_new_session=True) and registered here with a `spawn` closure so the supervise loop can
# RESTART a crashed child instead of cascading a shutdown. OLLAMA_URL is a FIXED port, so the
# surviving backend reconnects to a restarted ollama on its own — chat degrades through a cold
# model reload and recovers. A crash LOOP is itself a failure: bounded by RESTART_CAP within
# RESTART_WINDOW_S, after which the orchestrator stops (Electron's post-boot net takes over).
_children: dict[str, dict] = {}        # role -> {"proc": Popen, "pgid": int, "spawn": callable, "restarts": [monotonic]}
_shutting_down = False
RESTART_CAP = 5                        # >5 restarts of one child within the window = crash loop → give up
RESTART_WINDOW_S = 60.0


def _register_child(role: str, proc: "subprocess.Popen", spawn) -> None:
    """Track a supervised child + how to respawn it. pgid == pid because it leads its own session."""
    prior = _children.get(role, {})
    _children[role] = {"proc": proc, "pgid": proc.pid, "spawn": spawn, "restarts": prior.get("restarts", [])}
    _procs.append(proc)                # keep the flat list for any legacy reference


def _reap_group(pgid: int) -> None:
    """SIGKILL an entire process group. Used (a) when a child DIES — ollama killed by SIGKILL/OOM
    can't reap its own llama-server children, which then orphan into init but STAY in ollama's
    original group (a dead leader doesn't change its group's id); sweeping the group kills those
    orphans before they pile up and exhaust RAM on a 4-core/6-8GB floor machine — and (b) on quit.
    Group id equals the leader's original pid (start_new_session). Best-effort; already-gone is fine."""
    if not pgid:
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _restart_ok(child: dict, now: float) -> bool:
    """Crash-loop bound: record this restart, drop timestamps older than the window, and allow the
    restart only while fewer than RESTART_CAP have happened inside it. Pure (now passed in) so the
    policy is unit-testable without real processes."""
    child["restarts"] = [t for t in child["restarts"] if now - t < RESTART_WINDOW_S]
    child["restarts"].append(now)
    return len(child["restarts"]) <= RESTART_CAP


def log(msg: str) -> None:
    print(f"[orchestrator] {msg}", flush=True)


# Phase 3.3-D: model-download progress for the Electron loading screen. We print
# one machine-readable line per meaningful step to stdout; main.js already reads
# this child's stdout (it only forwarded it to the terminal before) and, in step
# 2b, parses lines with this exact prefix and relays them to loading.html. The
# prefix is deliberately distinct from the human "[orchestrator] " lines.
PROGRESS_PREFIX = "[progress] "


def emit_progress(event: dict) -> None:
    print(PROGRESS_PREFIX + json.dumps(event, separators=(",", ":")), flush=True)


# The loading screen's honest aggregate download size (GB) over the models pulled THIS run — set once
# by ensure_models, merged into every download-progress event. None → the UI shows the per-model size
# (today's behaviour), never a wrong number. See _first_run_total_gb and electron/loading.js disclosure().
_download_total_gb: float | None = None


def _progress_event(model: str, index: int, count: int, snap) -> dict:
    ev = {"model": model, "index": index, "count": count, **snap.as_event()}
    if _download_total_gb is not None:
        ev["total_gb"] = _download_total_gb
    return ev


# Phase 3.3 (start-fresh button): when the keychain guardrail halts a blank boot,
# the Electron window shows a clickable "[2] start fresh". Clicking it re-spawns
# this orchestrator with VOKTER_START_FRESH=1 (the "answer" is a boot parameter,
# not a live channel). We emit a STRUCTURED [guardrail] line (facts only — the UI
# composes its own English copy; the Spanish guardrail message stays in the logs).
START_FRESH_ENV = "VOKTER_START_FRESH"
GUARDRAIL_PREFIX = "[guardrail] "


def _start_fresh_requested() -> bool:
    return os.environ.get(START_FRESH_ENV, "").strip() == "1"


def emit_guardrail(event: dict) -> None:
    print(GUARDRAIL_PREFIX + json.dumps(event, separators=(",", ":")), flush=True)


def backend_flavour() -> str:
    """Which backend to launch: 'venv' or 'frozen'.

    Dev default is the venv — never silently run a possibly-stale frozen
    build next to freshly edited app/ code. A user machine has no venv, so
    it gets the frozen binary automatically. VOKTER_DESKTOP_BACKEND forces
    either one (that is also how the frozen path is tested on a dev box).
    """
    choice = os.environ.get("VOKTER_DESKTOP_BACKEND", "").strip().lower()
    if choice in ("venv", "frozen"):
        return choice
    if choice:
        log(f"FATAL: VOKTER_DESKTOP_BACKEND must be 'venv' or 'frozen', not {choice!r}")
        sys.exit(1)
    return "venv" if VENV_PY.exists() else "frozen"


def preflight(flavour: str) -> None:
    """Fail loud and early with an actionable message if setup is missing."""
    problems = []
    if not OLLAMA_BIN.exists():
        problems.append(f"native Ollama not found at {OLLAMA_BIN} — run desktop/setup.sh")
    if flavour == "venv" and not VENV_PY.exists():
        problems.append(f"backend venv not found at {VENV_PY} — run desktop/setup.sh")
    if flavour == "frozen" and not FROZEN_BIN.exists():
        problems.append(f"frozen backend not found at {FROZEN_BIN} — build it first "
                        f"(see desktop/freeze/README.md)")
    if problems:
        for p in problems:
            log("MISSING: " + p)
        sys.exit(1)


def ensure_db_key() -> str:
    """Load or mint the DB encryption key — STAGE 3b: keychain-first.

    Precedence is now KEYCHAIN-FIRST with the file as the proven fallback, driven
    by keysource.decide() over the real world (file / keychain / DB facts). The
    golden rule holds: if the keychain can't help we fall back to the file key,
    and a new key is minted in exactly ONE situation (proven-empty keychain, no
    file, no DB) — never over data we merely failed to unlock.

    Emergency switch: VOKTER_KEY_SOURCE=file forces file-only mode and skips the
    keychain ENTIRELY — not even the availability write-probe runs, so "ignore
    the keychain" is literally true (no probe item, slot untouched).

    Effects are executed here (decide() only decides): seed the keychain on the
    migration/mint paths, and re-create the file backup where needed — BOTH
    best-effort, NEVER a boot condition (a keychain or backup-write hiccup must
    not lock anyone out).
    """
    db_path = DATA_DIR / "vokter.db"
    override = os.environ.get(keysource.OVERRIDE_ENV)  # None unless the switch is set

    if override == keysource.SRC_FILE:
        # Emergency switch: do NOT touch the keychain at all (skip the write-probe).
        file_state, file_key = keysource.read_file_key(DBKEY_FILE)
        facts = dict(file_state=file_state, file_key=file_key,
                     db_present=db_path.exists(),
                     kc_state=keysource.KC_UNAVAILABLE, kc_key=None)
    else:
        facts = _keychain_first_facts(db_path)

    # Phase 3.3-B guardrail — gate BEFORE the key decision, and before we create
    # the dir or mint a key: never silently boot a BLANK Vokter over existing data.
    guard = _guardrail_check(facts, override)
    if guard.triggered:
        # Halt (default) OR, if the user clicked [2] "start fresh", proceed
        # create-only. Either way we do NOT fall through to the normal key path.
        return _handle_guardrail(guard, facts)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    decision = keysource.decide(**facts, opens_db=_db_opener(db_path), override=override)
    log(f"key source → situation {decision.situation}, source={decision.source} "
        f"— {decision.reason}")
    if decision.warn:
        log("WARNING (key source): " + decision.reason)
    if decision.fail:
        die("refusing to boot without a usable DB key: " + decision.reason)

    if decision.mint:
        key = _mint_key_file()
    else:
        key = decision.key
        if decision.recreate_file:
            _recreate_key_file(key)  # best-effort, never a boot condition
    if decision.seed_keychain:
        _seed_keychain(key)          # best-effort, never a boot condition
    return key


def _guardrail_check(facts: dict, override: str | None) -> "datadir.Guardrail":
    """Phase 3.3-B — decide whether booting now would be a BLANK Vokter over data.

    Runs BEFORE the key decision and REUSES the keychain state keysource already
    gathered (no second probe). Returns the Guardrail; the caller halts (default)
    or, on an explicit [2], proceeds create-only. PURE apart from the guardrail's
    own filesystem read — no side effects here.
    """
    if override == keysource.SRC_FILE:
        # Keychain DELIBERATELY skipped (emergency file mode): that is "we chose
        # not to ask", NOT the cautious "we couldn't ask", so it carries no
        # keychain signal here. Prior-DB files still protect via the candidates.
        kc = datadir.KeychainState.NO_KEY
    elif facts["kc_state"] == keysource.KC_UNAVAILABLE:
        kc = datadir.KeychainState.UNREACHABLE
    elif facts["kc_state"] == keysource.KC_HAS_KEY:
        kc = datadir.KeychainState.HAS_KEY
    else:  # KC_EMPTY — proven reachable and empty
        kc = datadir.KeychainState.NO_KEY

    return datadir.guardrail(resolved_dir=DATA_DIR, keychain=kc, home=HERE)


def _handle_guardrail(guard: "datadir.Guardrail", facts: dict) -> str:
    """The guardrail fired. Two paths:

    * DEFAULT (no [2]): halt loudly and start NOTHING — emit a structured
      [guardrail] line so the window can offer the choice, log the human message,
      and die(). This is byte-for-byte the old "never an empty Vokter" behaviour
      plus the one new stdout line the UI needs.
    * START FRESH ([2], VOKTER_START_FRESH=1): the user has CONFIRMED a fresh
      start → resolve a key create-only (never touches existing data or the
      keychain) and proceed. die() only if it cannot proceed without clobbering.
    """
    if _start_fresh_requested():
        log("start-fresh CONFIRMED by the user — proceeding create-only; no "
            "existing database, key file, keychain slot, or prior location is touched")
        key = _start_fresh_key(facts)  # owns its own mkdir (create-only)
        if key is None:
            die("cannot start fresh without overwriting an existing key file — "
                "refusing (it may be your real key)")
        return key

    # Default: halt. Structured signal for the UI (facts only), then the human
    # message to the logs, then die — exactly as before.
    emit_guardrail({
        "triggered": True,
        "has_candidates": bool(guard.candidates),
        "keychain": guard.keychain.name.lower(),  # has_key | unreachable | no_key
    })
    for line in guard.message().splitlines():
        log(line)
    die("refusing to start an EMPTY Vokter (see the options above) — no "
        "backend started, no database created")


def _keychain_first_facts(db_path: Path) -> dict:
    """Read the real world for the keychain-first decision: file + DB + keychain.

    Availability is proven with the write-probing keychain.is_available (which
    distinguishes PROVEN-EMPTY from UNAVAILABLE — the whole reason a naive port
    would lock a user out). Any keychain problem (missing deps, locked, hung)
    degrades to UNAVAILABLE, so decide() falls back to the proven file key and
    never mints over data. NOTE: is_available writes a self-deleting probe item;
    the read-only dry run uses is_reachable_readonly instead, so a real boot may
    land in Situation 3 (file) where the dry run reported 2 — still safe, no
    lock-out, just no seed that boot.
    """
    try:
        import keychain
        return keysource.gather_facts(
            file_path=DBKEY_FILE, db_path=db_path,
            kc_available=keychain.is_available, kc_get=keychain.get_key,
        )
    except Exception as exc:  # keychain deps missing → treat as unavailable
        log(f"keychain not consultable ({exc!r}); treating it as unavailable")
        file_state, file_key = keysource.read_file_key(DBKEY_FILE)
        return dict(file_state=file_state, file_key=file_key,
                    db_present=db_path.exists(),
                    kc_state=keysource.KC_UNAVAILABLE, kc_key=None)


def _db_opener(db_path: Path):
    """Validator for decide(): does a candidate key open the real DB? Shells out
    to whatever carries sqlcipher3 (venv in dev, frozen --verify-key on a user
    machine). Never raises → any problem is a plain False, degrading to the file."""
    def opens(key: str) -> bool:
        return keysource.key_opens_db(key, db_path, venv_py=VENV_PY, frozen_bin=FROZEN_BIN)
    return opens


def _write_key_file_excl(key: str) -> None:
    """Write the key file with O_EXCL: it FAILS (FileExistsError) rather than
    overwrite an existing key — the OS enforces "never clobber a key". Also loses
    no race and never leaves the master key world-readable (0600 from creation)."""
    fd = os.open(DBKEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(key)


def _mint_key_file() -> str:
    key = secrets.token_urlsafe(32)
    _write_key_file_excl(key)
    log(f"minted a fresh DB encryption key → {DBKEY_FILE} (0600)")
    return key


def _start_fresh_key(facts: dict) -> str | None:
    """Create-only key resolution for a user-CONFIRMED fresh start ([2]). Returns
    the key to use, or None if it cannot proceed without overwriting an existing
    key file (then we refuse — that file may be the user's real key).

    The safety invariant is OWNED here, not inherited from helpers: this writes
    ONLY the resolved data dir's key file, and only through an O_EXCL create —
    it NEVER truncates, NEVER seeds/writes the keychain (an UNREACHABLE slot may
    hold the real user's key), and NEVER touches candidate DBs or any other
    location. Idempotent: a second [2] after a prior mint reuses the file key.
    """
    if facts["file_state"] == keysource.FILE_PRESENT and facts["file_key"]:
        log("start-fresh: reusing the existing key file (idempotent; no new key)")
        return facts["file_key"]
    # No readable file key → we must create one. Value: adopt the keychain's key
    # if we can READ it (HAS_KEY, a read not a write), otherwise mint a new one.
    if facts["kc_state"] == keysource.KC_HAS_KEY and facts["kc_key"]:
        key, why = facts["kc_key"], "adopting the keychain key"
    else:
        key, why = secrets.token_urlsafe(32), "minting a new key"
    # First boot on a clean machine: the resolved data dir usually does NOT exist
    # yet (this is the first data-touching step). Create it before the O_EXCL write
    # so it fails only on a real pre-existing key file, not on a missing parent.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        _write_key_file_excl(key)
    except FileExistsError:
        log("start-fresh: a key file exists but is UNREADABLE — refusing to "
            "overwrite it (it may be your real key); cannot start fresh safely")
        return None
    log(f"start-fresh: {why} → wrote {DBKEY_FILE} (0600). Keychain untouched.")
    return key


def _recreate_key_file(key: str) -> None:
    """Best-effort re-creation of the .db_key backup (situations 4b/4c). NEVER a
    boot condition: if the keychain key opened the DB but rewriting the file
    fails (e.g. it was unreadable by perms → probably not writable either), the
    boot still succeeds with that key; we only log the miss. Written atomically
    (temp + os.replace), already 0600."""
    try:
        tmp = DBKEY_FILE.with_name(DBKEY_FILE.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(key)
        os.replace(tmp, DBKEY_FILE)
        log(f"recreated the .db_key backup (0600) → {DBKEY_FILE}")
    except Exception as exc:
        log(f"could not recreate the .db_key backup ({exc!r}); continuing — "
            f"recreate is best-effort, never a boot condition")


def _apply_staged_restore() -> None:
    """Place a validated backup the UI staged, if any — the one write-side of restore.

    The backend (restore-apply) already did the crypto: it rekeyed a COPY of the backup to a fresh
    PASSPHRASE and wrote DATA_DIR/.restore/{vokter.db, db_key, ready} WITHOUT touching the live DB.
    Here, at the very top of boot (before the guardrail + ensure_db_key), we atomically swap that
    staging into place: os.replace the restored DB over vokter.db (same filesystem → atomic), write
    the fresh passphrase to .db_key (0600) + seed the keychain, then delete the staging. After this
    the normal key path reads the passphrase, opens the restored DB, and migrations.run_once() (which
    fires on every boot) upgrades an older-schema backup forward. Destructive by design — the UI
    collected the confirm before restore-apply staged anything; reaching this point means "do it".

    Fail-safe: if staging is incomplete (no db/key), we remove it and boot normally rather than
    half-apply. The swap itself is the last irreversible step and is a single os.replace."""
    staging = DATA_DIR / ".restore"
    ready, staged_db, staged_key = staging / "ready", staging / "vokter.db", staging / "db_key"
    if not ready.exists():
        return
    if not (staged_db.exists() and staged_key.exists()):
        log("staged restore is incomplete (missing db or key) — ignoring it and booting normally")
        shutil.rmtree(staging, ignore_errors=True)
        return
    log("staged restore found — placing the restored database (this replaces the current install)")
    key = staged_key.read_text().strip()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    os.replace(staged_db, DATA_DIR / "vokter.db")                 # atomic overwrite of the live DB
    # Write the restored DB's key atomically (temp + replace, 0600) — this IS the new source of truth.
    tmp = DBKEY_FILE.with_name(DBKEY_FILE.name + ".restore-tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(key)
    os.replace(tmp, DBKEY_FILE)
    _seed_keychain(key)                                          # best-effort; file stays source of truth
    shutil.rmtree(staging, ignore_errors=True)
    log("restore placed → the restored Vokter will boot on the next key resolution")


def _seed_keychain(key: str) -> None:
    """Best-effort file→keychain seed (migration and first-mint paths). NEVER
    breaks the boot: keychain.mirror swallows every keychain hiccup, and the file
    remains the source of truth regardless."""
    try:
        import keychain
        status = keychain.mirror(key)
        log(f"keychain seed → {status}")
    except Exception as exc:
        log(f"keychain seed skipped ({exc!r}); the file remains the source of truth")


def wait_http(url: str, timeout: float = 60.0) -> bool:
    """Poll an HTTP endpoint until it answers or we give up."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except Exception:
            time.sleep(0.5)
    return False


def _ollama_already_up() -> bool:
    """True if an Ollama is already answering on our port. Prevents spawning a
    second `ollama serve` that dies on EADDRINUSE — which the supervise loop
    would then see as a dead child and use to tear the whole orchestrator down."""
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/version", timeout=2):
            return True
    except Exception:
        return False


def _spawn_ollama() -> "subprocess.Popen | None":
    """Spawn `ollama serve` as its own process-group leader (start_new_session) and wait until it
    answers. Returns the Popen on success, None on failure (no die — the caller decides: fatal on
    the initial boot, a counted restart afterwards). An already-up ollama → None with a note (the
    supervise loop won't double-spawn)."""
    OLLAMA_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if _ollama_already_up():
        log(f"an Ollama is already serving on {OLLAMA_URL} — reusing it, not "
            f"starting a second instance (stop it first if it isn't ours)")
        return None
    OLLAMA_HOME.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_HOST          # bind + where the CLI looks
    env["OLLAMA_HOME"] = str(OLLAMA_HOME)     # keypair app-local, no stray ~/.ollama
    env["OLLAMA_MODELS"] = str(OLLAMA_MODELS_DIR)  # app-local, sovereign store
    # Non-negotiable #2 ("zero hidden calls"): Ollama otherwise pings ollama.com
    # for cloud inference / web search / model recommendations. Off, hard.
    env["OLLAMA_NO_CLOUD"] = "1"
    # Keep the loaded model resident instead of evicting it after 5 min idle. On slow
    # local CPU the cold model-load is the ~10-15s "dead" wait before the first token;
    # keeping it in RAM makes every message after the first (and, with the startup
    # pre-warm, the first too) hit the warm ~2s path. Costs one model's RAM (~3.3 GB for
    # a 4B) held for the session — a deliberate usability trade on this hardware.
    env["OLLAMA_KEEP_ALIVE"] = os.environ.get("VOKTER_OLLAMA_KEEP_ALIVE", "-1")
    log(f"starting native Ollama on {OLLAMA_URL} (models → {OLLAMA_MODELS_DIR})")
    proc = subprocess.Popen([str(OLLAMA_BIN), "serve"], env=env, start_new_session=True)
    if not wait_http(f"{OLLAMA_URL}/api/version", timeout=30):
        log("native Ollama did not come up on " + OLLAMA_URL)
        _reap_group(proc.pid)                 # don't leak a half-started serve + its runners
        return None
    log("native Ollama is up")
    return proc


def start_ollama() -> None:
    """Initial-boot ollama: fatal if it can't come up (Electron shows the boot-error screen); on
    success, register it for restart-on-crash supervision."""
    proc = _spawn_ollama()
    if proc is None and not _ollama_already_up():
        die("native Ollama did not come up on " + OLLAMA_URL)
    if proc is not None:
        _register_child("ollama", proc, _spawn_ollama)


_boot_chat_model_cache: str | None = None


def _boot_chat_model() -> str:
    """The chat model THIS boot ensures + hands the backend. qwen3:1.7b (CHAT_MODEL) is the GLOBAL
    default; after the Fase-1 coronation ultralight==light==qwen3:1.7b, so a weak box and a normal
    box get the SAME default model (the old 1.5b/3b split is gone — qwen3:1.7b beat both controls at
    ~1.4 GB). Computed once (needs a running Ollama for the store check):

      1. An ALREADY-INSTALLED candidate wins — a returning user is never surprise-pulled a second
         model. Covers upgrades (a leftover qwen2.5 bootstrap already there) and second boots.
      2. Genuine first run (no known chat model present) → hardware-appropriate via recommend():
         capable GPU/Apple → powerful (qwen3:14b); everyone else → the qwen3:1.7b default.

    Reuses hwdetect — the picker's own SINGLE SOURCE OF TRUTH — so the first-run pull can't drift
    from what Settings shows. Any failure degrades to the default and is LOGGED (never silently
    masks a broken bundle); model selection must never block boot."""
    global _boot_chat_model_cache
    if _boot_chat_model_cache is not None:
        return _boot_chat_model_cache
    chosen = CHAT_MODEL
    try:
        if str(APP_DIR) not in sys.path:
            sys.path.insert(0, str(APP_DIR))      # let the stdlib-only orchestrator reach app/hwdetect
        import hwdetect
        rec = hwdetect.recommend(hwdetect.detect())    # hardware pick (language chosen later)
        have = _installed_models()                     # ONE /api/tags round-trip for all checks below
        # Returning user: keep the model they already have — never surprise-pull another. Prefer the
        # hardware-RECOMMENDED model first, so a box that upgraded to 14b in onboarding boots on 14b
        # (and prewarms it) rather than the leftover 3b bootstrap; then the global default, then any
        # other curated model present. (chat.py already uses the persisted chat_model; this keeps the
        # orchestrator's pull + prewarm env in agreement with it.)
        ordered: list[str] = []
        # kind != "vision": the Phase-2 VLM lives in CATALOG but is NOT a chat model — never let a
        # returning user who pulled it have it selected as `chosen` (and prewarmed) as their chat model.
        chat_catalog = [c["model"] for c in hwdetect.CATALOG if c.get("kind", "chat") != "vision"]
        for m in [rec.get("model"), CHAT_MODEL, *chat_catalog]:
            if m and m not in ordered:
                ordered.append(m)
        installed = next((m for m in ordered if _model_present(m, have)), None)
        if installed:
            chosen = installed                    # returning user → keep it, never surprise-pull another
            log(f"chat model already installed → {chosen} (no first-run pick)")
        else:
            # Genuine first run: pull a SMALL BOOTSTRAP so the app is usable fast and we NEVER
            # silently pull a big model. Weak box → ultra-light tier; everyone else → the light
            # default (3b, ~2 GB). Onboarding then offers the hardware-recommended model (e.g. 14b on
            # a capable GPU/Apple box) as a size-disclosed, one-tap, opt-down upgrade — so the big
            # pull only ever happens with the user's consent, never at silent boot (Fix 2 Option A).
            chosen = rec["model"] if rec.get("tier") == "ultralight" else CHAT_MODEL
            log(f"first run: bootstrap pull = {chosen}; onboarding will offer recommended tier "
                f"'{rec.get('tier')}' ({rec.get('model')}) as a consent-gated upgrade")
    except Exception as e:
        # A broken bundle (hwdetect missing) must be VISIBLE, not a silent no-save of the saving.
        log(f"chat-model selection failed, using default {CHAT_MODEL}: {e!r}")
    _boot_chat_model_cache = chosen
    return chosen


def _mirror_ssot():
    """Lazy handle to the mirror SSoT in app/hwdetect (MIRROR_MODELS, MODEL_ASSETS_BASE). Lazy on
    purpose: it keeps this stdlib-only bootstrap uncoupled from app/ at import time (same APP_DIR
    trick as _boot_chat_model). The recipes are only needed at runtime, once Ollama is serving."""
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))
    import hwdetect
    return hwdetect


def ensure_models() -> None:
    """Pull the chat + embedding models into the app-local store if absent,
    reporting real progress to the UI. First run downloads ~2 GB — that is
    expected, not a hang.

    Same operation as before, moved from the `ollama pull` CLI to the running
    server's HTTP /api/pull so we can stream progress into the Electron window
    (Phase 3.3-D). Behaviour kept IDENTICAL on the three things that matter:
      * idempotency — /api/pull is the same op as the CLI: if the model is
        already present it streams a few status lines and finishes without
        re-downloading a byte (its presence check is the manifest).
      * failure    — any transport error, an {"error": …} line, or a stream that
        ends without "success" → die() (loud, non-zero exit), as before.
      * store      — the download location is owned by the RUNNING server
        (OLLAMA_MODELS, set in start_ollama), NOT by the pull call. Talking to it
        over HTTP cannot move the store; this function no longer sets any env.
    An interrupted download can never masquerade as complete: Ollama names blobs
    by content sha256 (final name appears only after verify) and writes the
    manifest last, so a half-pull leaves no manifest → not present → resumes next
    run.
    """
    models = (_boot_chat_model(), EMBED_MODEL)
    mirror = _mirror_ssot().MIRROR_MODELS      # SSoT recipes (lazy import — see _mirror_ssot)
    # Offline-safe: /api/pull still contacts the registry to check the manifest, so a network blip
    # would fail the pull and die() even when the model is already here. Skip the network entirely for
    # models present locally — only pull the genuinely-missing ones (first run needs the network).
    to_pull = []
    for m in models:
        if _model_present(m):
            log(f"model already present, skipping pull: {m}")
        else:
            to_pull.append(m)
    # The loading screen's honest TOTAL (and the 'N of M' step) is scoped to the models ACTUALLY pulled
    # THIS run: a returning user missing only the embedder downloads ~0.4 GB and must not be told the
    # full first-run ~1.8 GB. None → the UI falls back to the per-model size, never a wrong number.
    global _download_total_gb
    _download_total_gb = _first_run_total_gb(to_pull)
    for i, model in enumerate(to_pull, start=1):
        log(f"ensuring model present: {model} (first run may download a lot)")
        # A mirror model (our sovereign GGUF, e.g. the bge-m3 embedder) isn't in the Ollama
        # registry — sideload it from our host instead of a registry pull. Same progress
        # frames, so the loading bar is identical. Everything else registry-pulls.
        if model in mirror:
            _sideload_streaming(model, mirror[model], index=i, count=len(to_pull))
        else:
            _pull_streaming(model, index=i, count=len(to_pull))
            # A pin without a check is decorative: a registry pull must land the EXACT bytes
            # the CATALOG pinned, or the model is never loaded (fail-closed, like a failed pull).
            _verify_pulled_digest(model)


def _first_run_total_gb(models) -> "float | None":
    """Aggregate first-run download size (GB) over `models`, for the loading screen's honest total.
    Reads the pinned sizes from hwdetect (the picker's SSoT: CATALOG size_gb for registry chat models,
    MIRROR_MODELS byte size for our GGUFs). GUARDED: an empty list or ANY unknown size returns None,
    so the UI shows the per-model size rather than advertise a number we can't stand behind."""
    try:
        if str(APP_DIR) not in sys.path:
            sys.path.insert(0, str(APP_DIR))
        import hwdetect
        sizes = [hwdetect.download_size_gb(m) for m in models]
    except Exception as e:                      # size lookup must never brick boot
        log(f"first-run total size unavailable (non-fatal): {e}")
        return None
    if not sizes or any(s is None for s in sizes):
        return None
    return round(sum(sizes), 3)   # keep sub-GB precision so the UI can render e.g. "~438 MB", not "~0.4 GB"


def _verify_pulled_digest(model: str) -> None:
    """Supply-chain check for REGISTRY pulls (Fase-1): the just-pulled manifest's sha256 must
    equal the digest pinned in hwdetect.CATALOG. Mirror models never reach here (their GGUF
    sha256 is verified at download by the sideload); a model with no pin (free-text picks,
    legacy entries) has nothing to check. A MISMATCH means the tag moved or the registry served
    different bytes than the ones the A/B gates validated → clean reject via die(): loud
    message, model NEVER handed to the backend — same fail-closed semantics as a failed pull."""
    try:
        if str(APP_DIR) not in sys.path:
            sys.path.insert(0, str(APP_DIR))
        import hwdetect
        pin = next((c.get("digest") for c in hwdetect.CATALOG
                    if c["model"] == model and c.get("source") == "registry"), None)
    except Exception as e:                      # pin lookup must never brick boot by itself
        log(f"digest-pin lookup failed for {model} (skipping check): {e}")
        return
    if not pin:
        return
    name, _, tag = model.partition(":")
    manifest = (OLLAMA_MODELS_DIR / "manifests" / "registry.ollama.ai" / "library"
                / name / (tag or "latest"))
    try:
        actual = "sha256:" + hashlib.sha256(manifest.read_bytes()).hexdigest()
    except OSError as e:
        die(f"digest check: cannot read the pulled manifest for {model}: {e}")
        return
    if actual != pin:
        die(f"SUPPLY-CHAIN REJECT: {model} pulled as {actual} but the catalog pins {pin} — "
            f"the tag moved or the registry served different bytes than the validated ones. "
            f"The model was NOT loaded. Re-validate and re-pin deliberately before using it.")
    log(f"digest verified for {model}: {actual[:19]}… == catalog pin")


def _installed_models() -> set[str]:
    """Model names in the local store, fetched with ONE /api/tags round-trip. Empty set on any
    error (callers fall through to a pull). Batch membership tests against this instead of calling
    _model_present in a loop, which would re-fetch and re-parse the same list per candidate."""
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=10) as resp:
            return {m.get("name", "") for m in json.load(resp).get("models", [])}
    except (urllib.error.URLError, OSError, json.JSONDecodeError, ValueError):
        return set()


def _model_present(model: str, have: set[str] | None = None) -> bool:
    """True if `model` is already in the local store, so starting needs no network.

    Matches Ollama's implicit ':latest' tag. Pass a pre-fetched `have` set (from _installed_models)
    to avoid a per-call /api/tags round-trip when checking several models. On any error reading the
    local /api/tags we return False (fall through to the pull) rather than wrongly skip — the tags
    endpoint is the same local server we just started, so this normally succeeds and keeps boot
    offline-safe."""
    want = {model, model if ":" in model else f"{model}:latest"}
    if have is None:
        have = _installed_models()
    return bool(want & have)


def _pull_streaming(model: str, index: int, count: int) -> None:
    """Stream one model pull from the local Ollama server, feeding model_pull and
    emitting a per-model progress line per meaningful step. die()s on failure.

    We emit STRUCTURED index/count (not a localized "modelo 1 de 2" string): the
    UI owns the wording, so the on-screen language lives in exactly one place
    (electron/loading.js) — cleaner for real i18n later, and it keeps Ollama
    jargon (the model id) off the orchestrator→UI wire entirely."""
    parser = model_pull.PullParser()
    last_key = None          # (phase, percent@0.1, indeterminate) — throttles output
    saw_success = False
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/pull",
        data=json.dumps({"model": model, "stream": True}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        # timeout is per-socket-read: a download that keeps sending progress never
        # hits it; a genuinely stalled connection eventually does → die, not hang.
        with urllib.request.urlopen(req, timeout=120) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue  # tolerate a stray non-JSON line, keep streaming
                snap = parser.update(obj)
                if snap.phase == model_pull.PHASE_ERROR:
                    die(f"failed to pull model {model}: {snap.error}")
                if snap.phase == model_pull.PHASE_DONE:
                    saw_success = True
                key = (snap.phase, round(snap.percent, 1), snap.indeterminate)
                if key != last_key:
                    last_key = key
                    _emit(model, index, count, snap)
    except (urllib.error.URLError, OSError) as e:
        # connection refused / dropped mid-download / read timeout
        die(f"failed to pull model {model}: {e}")
    if not saw_success:
        # stream ended without a "success" line → incomplete pull
        die(f"failed to pull model {model}: download ended before completion")


def _emit(model, index, count, snap) -> None:
    emit_progress(_progress_event(model, index, count, snap))


def _sideload_streaming(model: str, meta: dict, index: int, count: int) -> None:
    """Provision a MIRROR model (our sovereign GGUF) into Ollama, streaming the same
    per-model progress as _pull_streaming so the loading bar shows 'N of 2' identically.

    Steps, all feeding model_pull.Snapshot events: download OUR GGUF (real %/bytes) →
    verify sha256 → push the blob to Ollama if absent → /api/create (embedding recipe:
    passthrough template, no stop). This is the pre-backend counterpart of the backend's
    _sideload_gen — mirror models used to be provisioned ONLY post-boot via the picker,
    but the DEFAULT embedder must be here, before the backend and the first retrieval.
    die()s (loud, non-zero) on any failure, exactly like a failed registry pull."""
    digest = "sha256:" + meta["sha256"]
    base = _mirror_ssot().MODEL_ASSETS_BASE
    url = f"{base}/{meta['gguf']}"
    total = int(meta["size"])
    cache = DATA_DIR / "gguf-cache"
    cache.mkdir(parents=True, exist_ok=True)
    tmp = cache / (meta["gguf"] + ".part")

    # 1) download from OUR host, hash as we go, report a real bar (never a hung spinner)
    h = hashlib.sha256(); done = 0; last = -1.0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "vokter-orchestrator"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
            # HTTP sets status=200; a file:// URL (tests/local mirror) sets it to None — both OK.
            if getattr(resp, "status", 200) not in (200, None):
                die(f"embedder host returned {resp.status} for {url}")
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk); h.update(chunk); done += len(chunk)
                pct = round(100.0 * done / total, 1) if total else 0.0
                if pct != last:
                    last = pct
                    _emit(model, index, count, model_pull.Snapshot(
                        phase=model_pull.PHASE_DOWNLOADING, completed=done, total=total,
                        percent=pct, indeterminate=False))
    except (urllib.error.URLError, OSError) as e:
        die(f"failed to download embedder {model} from {url}: {e}")
    if h.hexdigest() != meta["sha256"]:
        try: os.remove(tmp)
        except OSError: pass
        die(f"embedder {model} download checksum mismatch (host tampered or truncated)")

    # 2) push blob if Ollama doesn't already have it, then create the model (indeterminate)
    _emit(model, index, count, model_pull.Snapshot(
        phase=model_pull.PHASE_WRITING, completed=total, total=total, percent=99.0,
        indeterminate=True))
    try:
        present = False
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    f"{OLLAMA_URL}/api/blobs/{digest}", method="HEAD"), timeout=30) as r:
                present = getattr(r, "status", 200) == 200
        except urllib.error.HTTPError as e:
            present = e.code == 200        # 404 → not present → push below
        if not present:
            size = os.path.getsize(tmp)
            with open(tmp, "rb") as body:
                push = urllib.request.Request(
                    f"{OLLAMA_URL}/api/blobs/{digest}", data=body, method="POST",
                    headers={"Content-Type": "application/octet-stream",
                             "Content-Length": str(size)})
                with urllib.request.urlopen(push, timeout=1800) as r:
                    if getattr(r, "status", 200) not in (200, 201):
                        die(f"embedder {model} blob import failed ({r.status})")
        # A CHAT mirror model (qwen3:1.7b) carries its full baked recipe — stop/num_ctx plus
        # sampling params — so mirror-served behaves identical to registry-pulled. The embedder
        # (bge-m3) has none of these keys and keeps its minimal template-only create.
        create_body: dict = {"model": model, "files": {meta["gguf"]: digest},
                             "template": meta["template"], "stream": True}
        params = dict(meta.get("params", {}))
        if "stop" in meta:
            params["stop"] = meta["stop"]
        if "num_ctx" in meta:
            params["num_ctx"] = meta["num_ctx"]
        if params:
            create_body["parameters"] = params
        create = urllib.request.Request(
            f"{OLLAMA_URL}/api/create",
            data=json.dumps(create_body).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        saw_success = False
        with urllib.request.urlopen(create, timeout=1800) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if o.get("error"):
                    die(f"embedder {model} create failed: {o['error']}")
                if o.get("status") == "success":
                    saw_success = True
    except (urllib.error.URLError, OSError) as e:
        die(f"failed to import embedder {model} into Ollama: {e}")
    if not saw_success:
        die(f"embedder {model} create ended before completion")
    try: os.remove(tmp)          # Ollama has its own blob copy now
    except OSError: pass
    _emit(model, index, count, model_pull.Snapshot(
        phase=model_pull.PHASE_DONE, completed=total, total=total, percent=100.0,
        indeterminate=False))
    log(f"sideloaded mirror model: {model}")


def seed_voice() -> None:
    """Copy the bundled piper + whisper models into the writable data dir on first
    run, so the app speaks and listens OFFLINE from the very first launch — no
    hidden first-use download (Vokter non-negotiable #2). Idempotent: only fills
    in what's missing, never overwrites the user's models. A dev checkout without
    the build-prep seed (VOICE_SEED_DIR absent) simply falls back to the code's
    existing on-demand download path."""
    models = DATA_DIR / "models"
    # (seed subdir, destination subdir, sentinel that proves it's already there)
    jobs = [
        ("piper",   "piper",   "en_US-lessac-medium.onnx"),
        ("whisper", "whisper", "base-int8/model.bin"),
    ]
    for name, dst_name, sentinel in jobs:
        src = VOICE_SEED_DIR / name
        dst = models / dst_name
        if not src.is_dir():
            continue                          # not bundled → on-demand fallback
        if (dst / sentinel).exists():
            continue                          # already present → leave user's dir
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)
        log(f"seeded voice model '{name}' → {dst}")


# ── Tier-3 login SECRET gate: set VOKTER_TIER3_SECRET_GATE=passed ONLY when THIS exact frozen
#    binary has passed the containment self-test (all tiers, incl. TIER 4 secret-non-leakage). ──
SECRET_GATE_ENV = "VOKTER_TIER3_SECRET_GATE"
_GATE_CACHE = DATA_DIR / "containment_selftest.pass"   # stores the sha256 of the binary that last passed


def _frozen_binary_hash() -> str | None:
    try:
        h = hashlib.sha256()
        with open(FROZEN_BIN, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def verify_secret_gate(env: dict, flavour: str) -> None:
    """Gate the Tier-3 login SECRET path on a GREEN containment self-test for THIS binary.

    Cached by binary hash: a matching cached pass skips the (slow) re-run; a NEW or MODIFIED binary
    (different hash) is a cache miss and re-runs; a TAMPERED binary cannot inherit a pass (the cache
    records the hash that passed, and the running binary's hash won't match it). On exit!=0 or any
    error the gate is LEFT UNSET — the login secret path stays dormant (fail-safe). Dev/venv or a
    platform without the cage attests nothing → gate stays unset (the browser is absent there anyway).
    The self-test is self-contained (its TIER-4 probe opens its own throwaway gate + DB), so we run it
    with the inherited env and never hand it the real DB/key."""
    if flavour != "frozen":
        return
    binhash = _frozen_binary_hash()
    if not binhash:
        return
    try:
        if _GATE_CACHE.read_text().strip() == binhash:
            env[SECRET_GATE_ENV] = "passed"
            log("containment self-test: cached pass for this binary — Tier-3 secret gate ON")
            return
    except OSError:
        pass
    log("containment self-test: verifying this binary (TIER 1-4, incl. secret-non-leakage)…")
    try:
        r = subprocess.run([str(FROZEN_BIN), "--containment-selftest"], timeout=600)
    except Exception as e:
        log(f"containment self-test could not run ({e}) — Tier-3 secret gate stays OFF")
        return
    if r.returncode == 0:
        try:
            _GATE_CACHE.parent.mkdir(parents=True, exist_ok=True)
            _GATE_CACHE.write_text(binhash)
        except OSError:
            pass
        env[SECRET_GATE_ENV] = "passed"
        log("containment self-test GREEN — Tier-3 secret gate ON")
    else:
        log(f"containment self-test FAILED (exit {r.returncode}) — Tier-3 secret gate stays OFF "
            "(login secret path dormant)")


def _spawn_backend(db_key: str, flavour: str) -> "subprocess.Popen | None":
    """Spawn the FastAPI backend as its own process-group leader. Returns the Popen once it answers,
    or None on failure (caller decides fatal-vs-restart). The backend talks to ollama over the FIXED
    OLLAMA_URL, so after an ollama restart it reconnects with no change here."""
    env = os.environ.copy()
    env["VOKTER_OLLAMA_URL"] = OLLAMA_URL        # ← native Ollama, not Docker DNS
    env["VOKTER_DB_KEY"]     = db_key            # real encryption
    env["VOKTER_DB"]         = str(DATA_DIR / "vokter.db")
    env["VOKTER_VOICE_MODELS_DIR"] = str(DATA_DIR / "models")
    env["VOKTER_CHAT_MODEL"]  = _boot_chat_model()   # same pick as ensure_models (cached): backend agrees
    env["VOKTER_EMBED_MODEL"] = EMBED_MODEL
    # Image OCR (Tier-1): point the backend at the vendored Tesseract (binary + libs +
    # cat/spa/eng traineddata) bundled under HERE/runtime/tesseract, exactly like the
    # bundled ollama/voice-seed resources. Absent (not yet fetched) → the backend's
    # OCR simply degrades to "couldn't read this image"; nothing else is affected.
    if TESSERACT_BIN.exists():
        env["VOKTER_TESSERACT_CMD"]    = str(TESSERACT_BIN)
        env["VOKTER_TESSDATA_PREFIX"]  = str(TESSDATA_DIR)
        env["VOKTER_TESSERACT_LIBDIR"] = str(TESSERACT_LIBDIR)
    # The frozen binary (Phase 2+) reads these instead of uvicorn CLI flags —
    # export them so every backend flavour binds where wait_http() checks.
    env["VOKTER_BIND"] = "127.0.0.1"
    env["VOKTER_PORT"] = str(BACKEND_PORT)
    # Attest the containment cage before the backend serves: turns the Tier-3 login secret path ON
    # (env gate) ONLY if this exact binary passed the self-test; otherwise it stays dormant.
    verify_secret_gate(env, flavour)
    if flavour == "frozen":
        # Self-contained: no interpreter, no cwd dependence.
        cmd, cwd = [str(FROZEN_BIN)], None
        log(f"starting backend (FROZEN binary {FROZEN_BIN}) "
            f"on http://127.0.0.1:{BACKEND_PORT}")
    else:
        cmd = [str(VENV_PY), "-m", "uvicorn", "main:app",
               "--host", "127.0.0.1", "--port", str(BACKEND_PORT)]
        cwd = str(APP_DIR)
        log(f"starting backend (venv uvicorn) on http://127.0.0.1:{BACKEND_PORT}")
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True)
    if not wait_http(f"http://127.0.0.1:{BACKEND_PORT}/", timeout=60):
        log("backend did not come up")
        _reap_group(proc.pid)
        return None
    log(f"backend is up — open http://127.0.0.1:{BACKEND_PORT}")
    return proc


def start_backend(db_key: str, flavour: str) -> None:
    """Initial-boot backend: fatal if it can't come up; on success, register for restart supervision
    (the spawn closure captures db_key + flavour so a restart rebinds the same way)."""
    proc = _spawn_backend(db_key, flavour)
    if proc is None:
        die("backend did not come up")
    _register_child("backend", proc, lambda: _spawn_backend(db_key, flavour))


def shutdown(signum=None, frame=None, code: int = 0) -> None:
    global _shutting_down
    _shutting_down = True
    log("shutting down — stopping child processes")
    # SIGTERM each child's whole GROUP (ollama then reaps its own llama-server children; a direct
    # SIGTERM to the leader alone would, on a hard kill, leave those runners orphaned — the leak
    # this release fixes). reversed() stops the backend before ollama.
    for p in reversed(_procs):
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                p.terminate()
    for p in reversed(_procs):
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _reap_group(p.pid)            # SIGKILL the whole group, not just the leader
    sys.exit(code)


def die(msg: str) -> None:
    # Exit non-zero: a fatal boot failure must NOT look like success to whatever
    # supervises this (Phase-3 Electron, CI). A clean Ctrl-C still exits 0 above.
    log("FATAL: " + msg)
    shutdown(code=1)


def main() -> None:
    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    log(f"desktop home → {HERE}  (frozen={getattr(sys, 'frozen', False)})")
    log(f"data dir → {DATA_DIR}  ({_DATA_WHY})")
    flavour = backend_flavour()
    preflight(flavour)
    _apply_staged_restore()          # place a UI-staged backup, if any, BEFORE the key/guardrail path
    db_key = ensure_db_key()
    start_ollama()
    ensure_models()
    seed_voice()
    start_backend(db_key, flavour)
    log("all pieces are up. Ctrl-C to stop. Now open the UI and verify a chat.")
    _supervise()


def _supervise() -> None:
    """Keep the children alive. A crashed child is RESTARTED (not cascaded into a shutdown): the
    group is reaped first — so a SIGKILLed ollama's orphaned llama-server runners don't leak — then
    the child is respawned. OLLAMA_URL is fixed, so the still-running backend reconnects to a fresh
    ollama by itself; chat degrades through a cold reload and recovers. A crash LOOP (RESTART_CAP in
    RESTART_WINDOW_S) is a real failure: stop, so Electron's post-boot net shows the user a real
    screen rather than a window pointed at a dead port."""
    while True:
        if _shutting_down or not _supervise_once():
            return
        time.sleep(1)


def _supervise_once() -> bool:
    """One supervision pass: reap+restart any dead child; return False to STOP (crash loop → give up,
    so Electron's net takes over). Factored out of the loop so it is unit-testable with fakes."""
    for role, child in list(_children.items()):
        proc = child["proc"]
        if proc.poll() is None:
            continue
        code = proc.returncode
        log(f"child '{role}' exited (code {code}) — reaping its group and restarting")
        _reap_group(child["pgid"])                     # part 3: sweep orphaned grandchildren FIRST
        if not _restart_ok(child, time.monotonic()):
            log(f"FATAL: '{role}' restarted {RESTART_CAP}x within {int(RESTART_WINDOW_S)}s "
                f"— crash loop, giving up")
            shutdown(code=1)                           # → Electron post-boot net (part 2)
            return False
        new = child["spawn"]()
        if new is None:
            log(f"'{role}' did not come back up — will retry on the next tick")
            continue                                   # proc stays dead → re-counted next tick, caps out
        child["proc"] = new
        child["pgid"] = new.pid
        _procs.append(new)
        log(f"child '{role}' restarted (pid {new.pid})")
    return True


if __name__ == "__main__":
    main()
