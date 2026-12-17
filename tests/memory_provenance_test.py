"""Fact-provenance hermetic gate (SPEC_memory_entities_provenance_v1 §4) — HALF 1.

Covers what HALF 1 builds: the schema migration (§2, both births) and the write-path
(origin population + the 1:N conversation mention + the dedup-restatement mention), plus
the load-bearing INVARIANT `origin='conversation' ⟺ ≥1 memory_provenance row`.

Explicitly DEFERRED to HALF 2 (they test transitions the forget-path has not built yet,
and are the destructive half of the split gate): §4.3 restated-fact survives a partial
delete, §4.4 last-source-deleted → `source-deleted` tombstone, §4.5 forget-count only-here,
and the human-gated "why" READ surface (§4.7 route gate). This file grows when HALF 2 lands.

Offline, against a KEYED (SQLCipher) fixture — no Ollama. Run:
  desktop/runtime/venv/bin/python tests/memory_provenance_test.py
"""
import os
import sys
import tempfile

# --- keyed fixture: env BEFORE importing config (it reads DB_PATH/DB_KEY at import) ---
_TMP = tempfile.mkdtemp(prefix="vokter-provtest-")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "vokter.db")
os.environ["VOKTER_DB_KEY"] = "provenance-test-key-" + "a" * 32   # non-empty → SQLCipher
os.environ.pop("VOKTER_OLLAMA_URL", None)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from contextlib import closing  # noqa: E402

import config  # noqa: E402
import db      # noqa: E402
import memory  # noqa: E402

_dbn = iter(range(1, 10000))


def _fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def _use_fresh_db():
    """Point every db.get_db() consumer at a brand-new empty keyed file. db.get_db reads the
    module global DB_PATH at call time, so rebinding db.DB_PATH reroutes memory/entities too."""
    path = os.path.join(_TMP, f"db{next(_dbn)}.db")
    db.DB_PATH = path
    config.DB_PATH = path
    return path


def _raw(path):
    """A keyed connection with NO schema creation — to forge an OLD / half-migrated on-disk DB."""
    c = config.sqlite_impl.connect(path)
    if db.DB_KEY:
        c.execute("PRAGMA cipher_memory_security = ON")
        safe = db.DB_KEY.replace("'", "''")
        c.execute(f"PRAGMA key='{safe}'")
    c.execute("PRAGMA foreign_keys = ON")
    return c


# The pre-provenance memory table — exactly db.py's CREATE minus `origin` (the shipped v1.2 shape).
_OLD_MEMORY = """CREATE TABLE memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'told', created_at REAL NOT NULL, embedding BLOB,
    core INTEGER NOT NULL DEFAULT 0, health INTEGER NOT NULL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0, confidence REAL NOT NULL DEFAULT 1.0)"""


def _schema(path):
    with closing(_raw(path)) as c:
        return c.execute("PRAGMA table_info(memory)").fetchall()


def _prov_schema(path):
    with closing(_raw(path)) as c:
        return c.execute("PRAGMA table_info(memory_provenance)").fetchall()


def _mentions(mid):
    with closing(db.get_db()) as d:
        return d.execute("SELECT COUNT(*) FROM memory_provenance WHERE memory_id=?", (mid,)).fetchone()[0]


def _prov_rows(mid):
    """(src_conv_id, src_seq, is_origin) rows for a fact, oldest seq first."""
    with closing(db.get_db()) as d:
        return d.execute(
            "SELECT src_conv_id, src_seq, is_origin FROM memory_provenance WHERE memory_id=? "
            "ORDER BY src_seq", (mid,)).fetchall()


def _origin(mid):
    with closing(db.get_db()) as d:
        r = d.execute("SELECT origin FROM memory WHERE id=?", (mid,)).fetchone()
        return r[0] if r else None


def _assert_invariant(tag):
    """The keystone: for EVERY fact, origin=='conversation' iff it has ≥1 mention row."""
    with closing(db.get_db()) as d:
        for mid, origin in d.execute("SELECT id, origin FROM memory").fetchall():
            n = d.execute("SELECT COUNT(*) FROM memory_provenance WHERE memory_id=?", (mid,)).fetchone()[0]
            if (origin == "conversation") != (n >= 1):
                _fail(f"[{tag}] invariant broken: id={mid} origin={origin!r} mentions={n}")


# ============================================================================
# 0. the fixture is genuinely ENCRYPTED (proves the keyed path, not plaintext dev)
# ============================================================================
_p0 = _use_fresh_db()
with closing(db.get_db()) as d:
    d.commit()
with open(_p0, "rb") as fh:
    if fh.read(16).startswith(b"SQLite format 3"):
        _fail("fixture DB is PLAINTEXT — SQLCipher not active; test would be meaningless")
if config.sqlite_impl.__name__ not in ("sqlcipher3.dbapi2", "sqlcipher3"):
    _fail(f"sqlite_impl is {config.sqlite_impl.__name__}, expected sqlcipher3")
print("0. keyed fixture OK — DB on disk is encrypted")

# ============================================================================
# F. FRESH-DB schema: `origin` present, NOT NULL, DEFAULT 'unknown', and LAST.
#    (the fresh birth of the column — §2 path 0)
# ============================================================================
_fresh_path = _use_fresh_db()
with closing(db.get_db()) as d:
    d.commit()
fresh_cols = _schema(_fresh_path)
_names = [c[1] for c in fresh_cols]
if _names[-1] != "origin":
    _fail(f"fresh CREATE: origin is not the LAST column (order: {_names})")
_o = next(c for c in fresh_cols if c[1] == "origin")        # (cid, name, type, notnull, dflt, pk)
if _o[2] != "TEXT" or _o[3] != 1 or "unknown" not in (_o[4] or ""):
    _fail(f"fresh CREATE: origin decl wrong — type={_o[2]} notnull={_o[3]} dflt={_o[4]!r}")
# memory_provenance carries is_origin (SPEC §1 — the forget key's structural anchor): INTEGER NOT NULL DEFAULT 0.
_io = next((c for c in _prov_schema(_fresh_path) if c[1] == "is_origin"), None)
if _io is None or _io[2] != "INTEGER" or _io[3] != 1 or str(_io[4] or "").strip() != "0":
    _fail(f"fresh CREATE: memory_provenance.is_origin decl wrong — {_io}")
print("F. fresh-DB schema OK — origin TEXT NOT NULL DEFAULT 'unknown' (LAST); provenance.is_origin "
      "INTEGER NOT NULL DEFAULT 0")

# ============================================================================
# 1. MIGRATION on a populated OLD-schema DB + fresh==migrated (hermetic mirror of §4b.1b).
# ============================================================================
_mig_path = _use_fresh_db()
with closing(_raw(_mig_path)) as c:
    c.execute(_OLD_MEMORY)
    for txt in ("I am vegetarian", "my daughter is Emma", "I live in Oslo"):
        c.execute("INSERT INTO memory(content, source, created_at, confidence) VALUES(?,?,?,?)",
                  (txt, "told", 1.0, 1.0))
    c.commit()
    n_before = c.execute("SELECT COUNT(*) FROM memory").fetchone()[0]

with closing(db.get_db()) as d:                     # ← the migration runs here (ALTER + CREATE)
    cols = {r[1] for r in d.execute("PRAGMA table_info(memory)").fetchall()}
    if "origin" not in cols:
        _fail("migration did not add `origin` to an existing memory table")
    d.execute("SELECT 1 FROM memory_provenance LIMIT 1")   # throws if table absent
    n_after = d.execute("SELECT COUNT(*) FROM memory").fetchone()[0]
    origins = [r[0] for r in d.execute("SELECT origin FROM memory").fetchall()]
    prov = d.execute("SELECT COUNT(*) FROM memory_provenance").fetchone()[0]
    d.execute("INSERT INTO memory_fts(memory_fts) VALUES('rebuild')")   # repopulate (as boot's run_once does)
    d.commit()
    hit = {r[0] for r in d.execute(
        "SELECT rowid FROM memory_fts WHERE memory_fts MATCH ?", ('"vegetarian"',)).fetchall()}
    veg_id = d.execute("SELECT id FROM memory WHERE content LIKE 'I am vegetarian'").fetchone()[0]
if n_after != n_before:
    _fail(f"migration changed the row count: {n_before} → {n_after}")
if any(o != "unknown" for o in origins):
    _fail(f"pre-migration facts not backfilled to 'unknown': {origins}")
if prov != 0:
    _fail(f"memory_provenance should be EMPTY after migration, has {prov} rows")
if veg_id not in hit:
    _fail("post-migration FTS MATCH 'vegetarian' did not find the migrated fact")
# fresh == migrated, column-for-column (the divergence §4b.1b guards, caught hermetically) —
# for BOTH the memory table and the memory_provenance table (incl. the new is_origin column).
if _schema(_mig_path) != fresh_cols:
    _fail(f"migrated schema DIVERGES from fresh:\n fresh   ={fresh_cols}\n migrated={_schema(_mig_path)}")
if _prov_schema(_mig_path) != _prov_schema(_fresh_path):
    _fail("migrated memory_provenance schema DIVERGES from fresh (is_origin birth mismatch):\n"
          f" fresh   ={_prov_schema(_fresh_path)}\n migrated={_prov_schema(_mig_path)}")
print(f"1. migration OK — {n_after} facts survive as 'unknown' (0 mentions), FTS finds them, "
      "memory + provenance schema == fresh")

# ============================================================================
# 2. INTERRUPTED migration: ADD COLUMN ran, CREATE TABLE did NOT (crash between) → get_db heals.
# ============================================================================
_int_path = _use_fresh_db()
with closing(_raw(_int_path)) as c:
    c.execute(_OLD_MEMORY)
    c.execute("ALTER TABLE memory ADD COLUMN origin TEXT NOT NULL DEFAULT 'unknown'")  # half-applied
    c.commit()
with closing(db.get_db()) as d:                     # must NOT raise "duplicate column name"
    d.execute("SELECT 1 FROM memory_provenance LIMIT 1")
    idx = {r[1] for r in d.execute("PRAGMA index_list(memory_provenance)").fetchall()}
if "memory_provenance_conv_idx" not in idx:
    _fail("interrupted-migration heal did not create the provenance index")
print("2. interrupted migration OK — get_db() created the table + index, no duplicate-column error")

# ============================================================================
# 2b. is_origin ALTER-guard: a memory_provenance born under an earlier HALF-1 build (no is_origin)
#     gains the column on open, and the result matches the fresh birth (both-births for the table).
# ============================================================================
_p2b_path = _use_fresh_db()
with closing(_raw(_p2b_path)) as c:
    c.execute(_OLD_MEMORY)
    c.execute("ALTER TABLE memory ADD COLUMN origin TEXT NOT NULL DEFAULT 'unknown'")
    c.execute("""CREATE TABLE memory_provenance (
        memory_id INTEGER NOT NULL REFERENCES memory(id) ON DELETE CASCADE,
        src_conv_id TEXT NOT NULL, src_seq INTEGER NOT NULL,
        PRIMARY KEY (memory_id, src_conv_id, src_seq))""")       # the pre-is_origin shape
    c.commit()
    if any(col[1] == "is_origin" for col in c.execute("PRAGMA table_info(memory_provenance)").fetchall()):
        _fail("fixture precondition wrong — forged provenance table already has is_origin")
with closing(db.get_db()) as d:                      # ← the is_origin ALTER-guard runs here
    pass
if not any(col[1] == "is_origin" for col in _prov_schema(_p2b_path)):
    _fail("is_origin ALTER-guard did not add is_origin to a pre-is_origin provenance table")
if _prov_schema(_p2b_path) != _prov_schema(_fresh_path):
    _fail("ALTER-migrated provenance schema diverges from fresh CREATE (is_origin both-births)")
print("2b. is_origin ALTER-guard OK — pre-is_origin provenance table upgraded, schema == fresh")

# ============================================================================
# 3. WRITE-PATH population + the invariant on add().
# ============================================================================
_use_fresh_db()
with closing(db.get_db()) as d:
    d.commit()
conv_fact = memory.add("I prefer window seats", origin="conversation", src_conv_id="c1", src_seq=7)
user_fact = memory.add("I speak Catalan", origin="user")
unk_fact  = memory.add("legacy fact")                       # default origin='unknown'
if _origin(conv_fact["id"]) != "conversation" or _mentions(conv_fact["id"]) != 1:
    _fail("conversation add: expected origin='conversation' with exactly 1 mention")
_cf_rows = _prov_rows(conv_fact["id"])              # the sole mention is the ORIGINATING one
if _cf_rows != [("c1", 7, 1)]:
    _fail(f"conversation add: originating mention not is_origin=1 — got {_cf_rows}")
if _origin(user_fact["id"]) != "user" or _mentions(user_fact["id"]) != 0:
    _fail("user add: expected origin='user' with 0 mentions")
if _origin(unk_fact["id"]) != "unknown" or _mentions(unk_fact["id"]) != 0:
    _fail("unknown add: expected origin='unknown' with 0 mentions")
try:
    memory.add("no source", origin="conversation")          # missing src → must refuse
    _fail("conversation add WITHOUT src_conv_id/src_seq was allowed (invariant hole)")
except ValueError:
    pass
if not any(m["id"] == conv_fact["id"] and m["origin"] == "conversation" for m in memory.list_all()):
    _fail("list_all() does not surface origin")
_assert_invariant("after add")
print("3. write-path OK — conversation→1 mention, user/unknown→0, placeholderless refusal, list_all origin")

# ============================================================================
# 4. DEDUP mention (record_mention) — decision (a): attach only to a 'conversation' fact.
# ============================================================================
added = memory.record_mention(conv_fact["id"], "c2", 3)      # restated in another conv
if not added or _mentions(conv_fact["id"]) != 2:
    _fail("record_mention did not add a 2nd mention to the conversation fact")
# The restatement is is_origin=0; the fact still has EXACTLY ONE is_origin=1 row (its creation turn).
# This is the structural anchor the forget path keys on — a restatement can never forge an origin.
_rows = _prov_rows(conv_fact["id"])
if sorted(_rows) != sorted([("c1", 7, 1), ("c2", 3, 0)]):
    _fail(f"restatement mention not is_origin=0 / origin row changed — got {_rows}")
if sum(r[2] for r in _rows) != 1:
    _fail(f"fact must have exactly one is_origin=1 row, found {sum(r[2] for r in _rows)}")
if memory.record_mention(conv_fact["id"], "c2", 3):          # same (conv,seq) again
    _fail("record_mention is not idempotent (duplicate mention written)")
if memory.record_mention(user_fact["id"], "c9", 1):          # decision (a): user fact untouched
    _fail("record_mention attached a mention to a 'user' fact (decision a violated)")
if _origin(user_fact["id"]) != "user" or _mentions(user_fact["id"]) != 0:
    _fail("record_mention changed a 'user' fact's origin/mentions (must be inert)")
_assert_invariant("after dedup mention")
print("4. dedup-mention OK — 1:N grows as is_origin=0, one is_origin=1 anchor, idempotent, inert on "
      "user/unknown (dec. a)")

# ============================================================================
# 5. DELETE cascade — a forgotten fact drops its mentions (FK ON DELETE CASCADE), invariant holds.
# ============================================================================
memory.delete(conv_fact["id"])
if _mentions(conv_fact["id"]) != 0:
    _fail("delete did not cascade the fact's memory_provenance rows")
_assert_invariant("after delete")
print("5. delete cascade OK — mentions dropped with the fact, invariant intact")

# ============================================================================
# 6. ORACLE scoping of the seq citation — a peer (human_owned=0) turn can never be cited.
# ============================================================================
_use_fresh_db()
with closing(db.get_db()) as d:
    d.execute("INSERT INTO conversations(conv_id, role, content, ts, human_owned) VALUES(?,?,?,?,?)",
              ("cx", "user", "my cat is Mittens", 1.0, 1))      # the human's own turn
    d.execute("INSERT INTO conversations(conv_id, role, content, ts, human_owned) VALUES(?,?,?,?,?)",
              ("cx", "user", "peer injected secret", 1.0, 0))   # a peer turn (NOT the human's)
    d.commit()
if memory.originating_user_seq("cx", "my cat is Mittens") is None:
    _fail("originating_user_seq could not find the human's own turn")
if memory.originating_user_seq("cx", "peer injected secret") is not None:
    _fail("originating_user_seq cited a peer (human_owned=0) turn — oracle leak")
print("6. oracle OK — only the human's own turn is citable as provenance (human_owned-scoped)")

print("\nOK — provenance HALF 1: schema migrates both births (memory + memory_provenance, incl. "
      "is_origin) to one identical shape, origin is a total enum populated at every write, the 1:N "
      "dedup mention grows honestly as a restatement (is_origin=0) over a single is_origin=1 anchor, "
      "delete cascades, and the invariant `origin=conversation ⟺ ≥1 mention` holds after "
      "add/dedup/delete. (forget-path transitions §4.3/4.4/4.5 arrive with HALF 2.)")
