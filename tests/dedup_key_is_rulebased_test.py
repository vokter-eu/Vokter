"""The dedup key MUST stay EXACT normalized-string equality — never a similarity/embedding threshold.

WHAT THIS PROTECTS: not dedup quality, the FORGET GUARANTEE. The forget-path deletes facts whose
provenance is EXCLUSIVE to the forgotten conversation (SPEC_memory_entities_provenance_v1 §1). If the
dedup key becomes an UNBOUNDED semantic matcher, two genuinely different facts can be merged — one fact's
restatement recorded against another — so "forget this conversation" would spare a fact it should delete
(over-merge → under-forget → a silent privacy leak). An exact normalized-equality rule has a bounded,
enumerable collision set (case/accent/punctuation/whitespace) and false-positives at ≈0 on whole facts;
a threshold does not. This test goes RED the moment `_norm` stops being that rule — e.g. if someone
"improves" it into embedding similarity, the near-synonyms below start colliding.

A docstring forbidding the change never goes red; this does. Hermetic, no Ollama. Run:
  desktop/runtime/venv/bin/python tests/dedup_key_is_rulebased_test.py
"""
import os
import sys
import tempfile

# config reads DB_PATH/DB_KEY at import; give it a throwaway keyed DB so importing memory_routes is safe.
_TMP = tempfile.mkdtemp(prefix="vokter-dedupkey-")
os.environ.setdefault("VOKTER_DB", os.path.join(_TMP, "vokter.db"))
os.environ.setdefault("VOKTER_DB_KEY", "dedupkey-test-" + "a" * 32)
os.environ.pop("VOKTER_OLLAMA_URL", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from memory_routes import _norm  # noqa: E402


def _fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


# 1) The INTENDED merges — form-only variants of the SAME fact must share a key.
_SAME = [
    ("Es vegetariano.", "es vegetariano"),          # trailing punctuation + case (the frequent real dup)
    ("  es   vegetariano  ", "es vegetariano"),      # surrounding + internal whitespace
    ("Vive en México", "vive en mexico"),            # accents + case (Spanish typed without accents)
    ("I live in Oslo!!", "i live in oslo"),          # trailing punctuation run
]
for a, b in _SAME:
    if _norm(a) != _norm(b):
        _fail(f"expected form-variants to MERGE but keys differ: {a!r}→{_norm(a)!r} vs {b!r}→{_norm(b)!r}")

# 2) The GUARD — semantically close but TEXTUALLY DIFFERENT facts must NOT merge. These are exactly the
#    pairs a similarity threshold would collapse and exact equality keeps apart. If any of these starts
#    merging, the dedup key is no longer a rule and the forget guarantee is compromised (see module doc).
_DIFFERENT = [
    ("es vegetariano", "no come carne"),             # near-synonyms, different strings
    ("I live in Oslo", "I live in Bergen"),          # one token differs → a DIFFERENT fact
    ("my daughter is Emma", "my daughter is Emma Watson"),  # substring, not the same assertion
    ("allergic to peanuts", "allergic to walnuts"),  # one word → a different, safety-critical fact
    ("I am vegetarian", "I am not vegetarian"),       # negation — the most dangerous false merge
]
for a, b in _DIFFERENT:
    if _norm(a) == _norm(b):
        _fail(f"dedup key MERGED two DIFFERENT facts {a!r} and {b!r} (both→{_norm(a)!r}) — the key is no "
              f"longer exact normalized equality; this breaks the forget guarantee, not just dedup")

# 3) Determinism — same input, same key, every call (a rule, not a sampled score).
if _norm("Es vegetariano.") != _norm("Es vegetariano."):
    _fail("_norm is not deterministic on identical input")

print(f"OK — dedup key is exact normalized equality: {len(_SAME)} form-variants merge, "
      f"{len(_DIFFERENT)} different-but-close facts stay DISTINCT, deterministic. "
      "(Protects the forget guarantee — RED if _norm becomes a similarity threshold.)")
