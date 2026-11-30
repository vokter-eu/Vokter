"""Input-edge secret redaction — the SINGLE chokepoint that keeps credentials out of the model,
the plan, and storage.

PRINCIPLE (reference-not-secret, extended from Tier-3 to general chat): a secret the user types in
free text is detected and replaced with a MARKER at the input edge — BEFORE the text reaches the
model, the planner, RAG, or the conversations/memory tables. One function, called at every
free-text input door (see tests/door_coverage_test.py). Redact-and-CONTINUE: never refuse; the
caller also shows a one-time notice (redaction_notice).

HONEST SCOPE — say it exactly, never "secrets never enter Vokter":
  * Redaction happens BEFORE the model / plan / storage. Those channels are clean by construction.
  * The raw value DOES exist transiently — in the HTTP request body and in process memory — until
    this function returns. We remove it from everything downstream and persisted; we do not claim
    it never physically arrived.
  * Detection is HEURISTIC. False negatives are inevitable (unusual formats, a secret split across
    two messages, a bare low-entropy PIN). The BIP39 detector is deliberately AGGRESSIVE because a
    seed phrase is money: a false positive there is free (redact-and-continue), a miss is
    irreversible. The password/key family is conservative to avoid redacting innocuous text.
  * Already-stored history is OUT OF SCOPE (retroactive scrub is a separate, consented feature).
"""
import os
import re
import sys

# ── severity order (most severe first): a seed phrase is the user's money ──
_SEVERITY = ("seed", "key", "password")

_MARKERS = {
    "seed":     {"en": "[seed phrase redacted — not stored]", "es": "[frase semilla redactada — no almacenada]"},
    "key":      {"en": "[key redacted — not stored]",         "es": "[clave redactada — no almacenada]"},
    "password": {"en": "[password redacted — not stored]",    "es": "[contraseña redactada — no almacenada]"},
}

_NOTICES = {
    "seed": {
        "en": ("Never type a seed phrase into any app — including this one. It was NOT saved, but a "
               "seed phrase should only ever be entered into your own wallet or hardware device."),
        "es": ("Nunca escribas una frase semilla en ninguna aplicación, tampoco en esta. No se ha "
               "guardado, pero una seed solo debe introducirse en tu monedero o en tu dispositivo "
               "hardware."),
    },
    "key": {
        "en": ("I detected something that looks like a password or key and removed it — it was NOT "
               "saved. For passwords, use your password manager, not the chat."),
        "es": ("Detecté algo que parece una contraseña o clave y la quité — no se ha guardado. Para "
               "contraseñas usa tu gestor de contraseñas, no el chat."),
    },
}
_NOTICES["password"] = _NOTICES["key"]   # same guidance for password/key


# ── BIP39 wordlist (reused from the bundle; self-contained load, no crypto import) ──
_WORDS: frozenset[str] | None = None


def _bip39_words() -> frozenset[str]:
    global _WORDS
    if _WORDS is None:
        here = os.path.dirname(__file__)
        cands = ([os.path.join(sys._MEIPASS, "bip39_english.txt")] if getattr(sys, "_MEIPASS", None)
                 else []) + [os.path.join(here, "bip39_english.txt")]
        for p in cands:
            if os.path.isfile(p):
                _WORDS = frozenset(open(p, encoding="utf-8").read().split())
                break
        else:
            _WORDS = frozenset()   # missing bundle file → structural fallback in _redact_seed
    return _WORDS


# ── structured-key shapes: unmistakable, near-zero false positives ──
_KEY_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z0-9 ]+-----[\s\S]+?-----END [A-Z0-9 ]+-----"),  # PEM private key
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),            # OpenAI-style
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),            # GitHub PAT
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{50,}\b"),   # GitHub fine-grained PAT
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),   # Slack
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),               # AWS access key id
]

# keyword-anchored value: "password is X", "clave: X", "API key = X", "password X". The separator
# is OPTIONAL (covers "with password <value>"), but the value is only redacted when it LOOKS like a
# credential (_looks_secretish) — so "the password field", "pin is important", "token expired" are
# left alone. Conservative by construction: a plain dictionary word after the anchor is NOT touched.
_KW = re.compile(
    r"(?i)\b(?P<kw>password|passwd|contraseña|passphrase|clave|pin|api[\s_-]?key|secret|token)\b"
    r"\s*(?:\bis\b|\bare\b|\bes\b|:|=|->)?\s*"
    r"(?P<q>[\"'`]?)(?P<val>[^\s\"'`]{3,})(?P=q)"
)


def _looks_secretish(v: str) -> bool:
    """A captured value is treated as a real credential only if it doesn't read like a plain word:
    has a digit, has a symbol, is mixed-case and >=8, or is very long (>=20). Conservative on
    purpose (password/key family): the bar is set so an ordinary word after the anchor ("the token
    is representative") is NOT redacted — a VISIBLE wrong "I removed a password" notice on innocent
    text is worse than the tolerated false-negative of missing an all-lowercase word password."""
    return (any(c.isdigit() for c in v)
            or any(not c.isalnum() for c in v)
            or (len(v) >= 8 and any(c.isupper() for c in v) and any(c.islower() for c in v))
            or len(v) >= 20)
# which marker class a keyword maps to (api key/secret/token → 'key'; password/pin → 'password')
_KW_CLASS = {"password": "password", "passwd": "password", "contraseña": "password",
             "passphrase": "password", "clave": "password", "pin": "password",
             "secret": "key", "token": "key"}  # "api key" handled below (kw contains 'key')


def _marker(cls: str, lang: str) -> str:
    return _MARKERS[cls][lang if lang in ("en", "es") else "en"]


def redact_secrets(text: str, lang: str = "en") -> tuple[str, list[str]]:
    """Replace detected secrets in `text` with a localized marker. Returns (clean_text, classes)
    where `classes` is the detected secret classes present, ordered most-severe first. Pure and
    deterministic.

    All detectors run on the ORIGINAL text and collect (start, end, class) spans; overlaps are
    resolved once and markers substituted right-to-left. (Doing sequential re-passes over already-
    marked text lets one detector re-munch another's marker.) See the module docstring for scope."""
    if not text:
        return text, []
    lang = lang if lang in ("en", "es") else "en"

    spans: list[tuple[int, int, str]] = []
    # 1) structured keys (PEM + known prefixes) — distinctive, near-zero false positives
    for pat in _KEY_PATTERNS:
        for m in pat.finditer(text):
            spans.append((m.start(), m.end(), "key"))
    # 2) keyword-anchored values — redact ONLY the value span (the anchor word stays, so the
    #    sentence still reads), and only when the value LOOKS like a credential
    for m in _KW.finditer(text):
        # strip trailing sentence punctuation before judging — otherwise "token expired," looks
        # "secretish" only because of the comma, a false positive on ordinary prose.
        if not _looks_secretish(m.group("val").strip(".,;:!?()[]{}\"'`")):
            continue
        kw_norm = m.group("kw").lower().replace(" ", "").replace("-", "").replace("_", "")
        cls = "key" if "key" in kw_norm else _KW_CLASS.get(m.group("kw").lower(), "password")
        spans.append((m.start("val"), m.end("val"), cls))
    # 3) BIP39 seed runs (aggressive)
    for s, e in _seed_runs(text):
        spans.append((s, e, "seed"))

    if not spans:
        return text, []

    # resolve overlaps: earliest start first, longer span wins a tie; drop anything overlapping
    # an already-chosen span (one marker per region).
    spans.sort(key=lambda t: (t[0], -(t[1] - t[0])))
    chosen: list[tuple[int, int, str]] = []
    last_end = -1
    for s, e, c in spans:
        if s >= last_end:
            chosen.append((s, e, c))
            last_end = e

    found: set[str] = set()
    for s, e, c in reversed(chosen):           # right-to-left keeps earlier offsets valid
        found.add(c)
        text = text[:s] + _marker(c, lang) + text[e:]
    return text, [c for c in _SEVERITY if c in found]


def _seed_runs(text: str) -> list[tuple[int, int]]:
    """Spans of >=12 consecutive BIP39 wordlist tokens (fallback: >=12 short all-lowercase a-z
    tokens if the bundle wordlist is absent). Aggressive on purpose — a seed phrase is money."""
    wl = _bip39_words()
    toks = list(re.finditer(r"[A-Za-z]+", text))

    def _is_seed_word(w: str) -> bool:
        return (w.lower() in wl) if wl else (w.islower() and 3 <= len(w) <= 8)

    runs: list[tuple[int, int]] = []
    i = 0
    while i < len(toks):
        j = i
        while j < len(toks) and _is_seed_word(toks[j].group()):
            j += 1
        if j - i >= 12:
            runs.append((toks[i].start(), toks[j - 1].end()))
        i = j + 1 if j == i else j
    return runs


def redaction_notice(classes: list[str], lang: str = "en") -> str | None:
    """The one-time user-facing notice for the most-severe class detected (None if nothing was
    redacted). Callers append this once per conversation."""
    lang = lang if lang in ("en", "es") else "en"
    for cls in _SEVERITY:          # most severe first
        if cls in classes:
            return _NOTICES[cls][lang]
    return None
