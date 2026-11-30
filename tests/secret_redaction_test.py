"""Unit test for the input-edge secret redactor — both directions.

POSITIVE: each secret class (seed / key / password, ES + EN, with and without a separator) is
detected and the raw value is gone from the output; the class + localized marker + one-time notice
are right. NEGATIVE (no over-redaction): benign text that merely mentions password/pin/token/etc. is
left untouched — the password/key family is conservative by design (BIP39 is the aggressive one).

Hermetic: pure string in / string out. Run: desktop/runtime/venv/bin/python tests/secret_redaction_test.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from secret_redaction import redact_secrets, redaction_notice  # noqa: E402

SENT = "VKTR-PRIV-PROMPT-9f3a71c0e5d2-must-not-leak"
SEED = "abandon ability able about above absent absorb abstract absurd abuse access accident"
fails: list[str] = []


def check(cond, msg):
    if not cond:
        fails.append(msg)
        print("  ✗", msg)
    else:
        print("  ✓", msg)


# ── POSITIVE: secrets are redacted, value gone, class correct ──
print("positive (must redact):")
for name, text, lang, want_cls in [
    ("pwd 'is'",      f"My password is {SENT}.",                       "en", "password"),
    ("pwd no-sep",    f"log in with password {SENT} please",           "en", "password"),
    ("pwd es",        f"mi contraseña es {SENT}",                      "es", "password"),
    ("api key",       "my api key is sk-ABCD1234efgh5678ijkl9012mnop", "en", "key"),
    ("github pat",    "token ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", "en", "key"),
    ("seed phrase",   SEED,                                            "en", "seed"),
]:
    clean, classes = redact_secrets(text, lang)
    check(SENT not in clean and "sk-ABCD1234" not in clean and "ghp_ABCDE" not in clean
          and "abandon ability able" not in clean, f"{name}: raw value removed")
    check(want_cls in classes, f"{name}: class {want_cls!r} reported (got {classes})")
    check(bool(redaction_notice(classes, lang)), f"{name}: notice produced")

# seed gets the money-specific notice; password/key get the generic one
seed_notice = redaction_notice(["seed"], "en").lower()
check("seed phrase" in seed_notice and "wallet" in seed_notice, "seed notice is seed-specific (wallet)")
pw_notice = redaction_notice(["password"], "en").lower()
check("password manager" in pw_notice and "wallet" not in pw_notice, "password notice is generic")
# severity ordering: seed wins when multiple present
check(redaction_notice(["password", "seed", "key"], "en") == redaction_notice(["seed"], "en"),
      "notice picks most-severe class (seed) when several are present")

# ── NEGATIVE: benign text is NOT redacted (no false positives) ──
print("\nnegative (must NOT redact):")
for name, text in [
    ("pin word",     "my pin is important to me"),
    ("pwd field",    "the password field is empty, please reset it"),
    ("token expired","my session token expired, log in again"),
    ("prose",        "I love my dog and the weather is nice today in Madrid"),
    ("doc ask",      "please summarize this document about security tokens and secrets"),
    ("short run",    "the cat and the dog ran over the hill to the old house today"),
]:
    clean, classes = redact_secrets(text, "en")
    check(clean == text and not classes, f"{name}: left untouched (classes={classes})")

check(redaction_notice([], "en") is None, "no classes → no notice")

print()
if fails:
    print(f"RED — secret_redaction: {len(fails)} failure(s)")
    sys.exit(1)
print("ALL GREEN — redactor removes every secret class and leaves benign text intact.")
