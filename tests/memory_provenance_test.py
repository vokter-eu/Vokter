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
    """The keystone, pinned to option (1): origin=='conversation' ⟺ EXACTLY ONE is_origin=1 row (and ≥1
    mention); every other origin (user/unknown/source-deleted) ⟺ ZERO memory_provenance rows."""
    with closing(db.get_db()) as d:
        for mid, origin in d.execute("SELECT id, origin FROM memory").fetchall():
            n = d.execute("SELECT COUNT(*) FROM memory_provenance WHERE memory_id=?", (mid,)).fetchone()[0]
            anchors = d.execute(
                "SELECT COUNT(*) FROM memory_provenance WHERE memory_id=? AND is_origin=1", (mid,)).fetchone()[0]
            if origin == "conversation":
                if anchors != 1 or n < 1:
                    _fail(f"[{tag}] invariant broken: id={mid} 'conversation' but anchors={anchors}, mentions={n}")
            elif n != 0:
                _fail(f"[{tag}] invariant broken: id={mid} origin={origin!r} but has {n} mention rows")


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

# ============================================================================
# 7. TOMBSTONE + RE-HOME (HALF 2, SPEC §4.9) — deleting the ORIGIN conversation of a surviving fact
#    re-homes its anchor to the earliest surviving mention; a fact with no mention left tombstones.
# ============================================================================
_use_fresh_db()
with closing(db.get_db()) as d:
    # Human turns (explicit global seq; ts chosen to exercise the (ts, conv_id, seq) ordering).
    for seq, conv, ts in [(1, "Y", 100.0), (2, "Z", 200.0), (3, "W", 150.0),  # F: origin Y, restated Z & W
                          (4, "Y", 110.0),                                     # G: origin Y, never restated
                          (5, "Y", 120.0), (6, "A", 300.0), (7, "B", 300.0)]:  # H: origin Y, tie in A & B
        d.execute("INSERT INTO conversations(seq, conv_id, role, content, ts, human_owned) "
                  "VALUES(?,?,?,?,?,1)", (seq, conv, "user", f"turn {seq}", ts))
    d.commit()
F = memory.add("I am vegetarian", origin="conversation", src_conv_id="Y", src_seq=1)
memory.record_mention(F["id"], "Z", 2)
memory.record_mention(F["id"], "W", 3)            # F now: anchor Y/1, restatements Z/2 (ts200), W/3 (ts150)
G = memory.add("I like hiking", origin="conversation", src_conv_id="Y", src_seq=4)  # Y only, never restated
H = memory.add("I drive a Saab", origin="conversation", src_conv_id="Y", src_seq=5)
memory.record_mention(H["id"], "A", 6)
memory.record_mention(H["id"], "B", 7)            # H restatements tie on ts=300 → (conv_id,seq) breaks it

# Delete conversation Y (mirror the route: drop Y's conversation rows, then run the provenance transaction).
with closing(db.get_db()) as d:
    d.execute("DELETE FROM conversations WHERE conv_id='Y' AND human_owned=1")
    memory.forget_conversation_provenance(d, "Y")
    d.commit()

# F: survives, still 'conversation', anchor re-homed to the EARLIEST surviving mention W (ts150 < Z ts200).
if _origin(F["id"]) != "conversation":
    _fail(f"re-home: F should stay 'conversation', got {_origin(F['id'])!r}")
f_rows = _prov_rows(F["id"])
if sorted(f_rows) != sorted([("Z", 2, 0), ("W", 3, 1)]):
    _fail(f"re-home: F anchor not moved to earliest-by-ts (W/3), got {f_rows}")
if sum(r[2] for r in f_rows) != 1:
    _fail(f"re-home: F must keep EXACTLY ONE is_origin=1 row, got {f_rows}")
# The different-door failure is CLOSED: a later "forget everything learned in W" now reaches F.
with closing(db.get_db()) as d:
    reach = d.execute("SELECT memory_id FROM memory_provenance WHERE src_conv_id='W' AND is_origin=1").fetchall()
if F["id"] not in [r[0] for r in reach]:
    _fail("re-home: F is NOT reachable by the forget query after re-home (the exact failure is_origin closes)")
# G: no surviving mention → tombstone to 'source-deleted', zero rows.
if _origin(G["id"]) != "source-deleted" or _mentions(G["id"]) != 0:
    _fail(f"tombstone: G should be 'source-deleted' with 0 rows, got {_origin(G['id'])!r}/{_mentions(G['id'])}")
# H: tie on ts=300 broken deterministically by (conv_id, seq) → A/6 wins over B/7.
h_rows = _prov_rows(H["id"])
if sorted(h_rows) != sorted([("A", 6, 1), ("B", 7, 0)]):
    _fail(f"re-home tie-break: H anchor should be A/6 (conv_id 'A' < 'B'), got {h_rows}")
_assert_invariant("after tombstone + re-home")
print("7. tombstone + re-home OK — anchor moves to earliest surviving mention (ts, then conv_id/seq), "
      "forget stays reachable, no-mention fact → source-deleted, invariant holds")

# ============================================================================
# 8. "ALSO FORGET" — exclusive delete set + targeted encrypted restore point (HALF 2 part 2, SPEC §4.5/§4b.5).
# ============================================================================
import memory_export  # noqa: E402

_use_fresh_db()
_backups = os.path.join(_TMP, "backups")
with closing(db.get_db()) as d:
    for seq, conv, ts in [(1, "A", 100.0), (2, "B", 110.0), (3, "A", 120.0),
                          (4, "A", 130.0), (5, "C", 140.0)]:
        d.execute("INSERT INTO conversations(seq, conv_id, role, content, ts, human_owned) "
                  "VALUES(?,?,?,?,?,1)", (seq, conv, "user", f"turn {seq}", ts))
    d.commit()
G = memory.add("learned only in A", origin="conversation", src_conv_id="A", src_seq=1)   # A only → forget
Fx = memory.add("anchored in B", origin="conversation", src_conv_id="B", src_seq=2)
memory.record_mention(Fx["id"], "A", 3)                                                  # restated in A (keep)
K = memory.add("anchored in A but said in C too", origin="conversation", src_conv_id="A", src_seq=4)
memory.record_mention(K["id"], "C", 5)                                                   # restated in C (keep)

# Exclusive delete set for A = {G} only. F is anchored in B; K is restated in a KEPT conv (C).
with closing(db.get_db()) as d:
    dset = memory.exclusive_delete_set(d, "A")
if dset != [G["id"]]:
    _fail(f"exclusive delete set for A should be exactly [G]={[G['id']]}, got {dset} "
          "(delete-by-anchor would wrongly include K; a 1:1 model would include F)")
# EMPTY-set edge (dialog edge 1): conv B holds only F's anchor, and F is also said in A → F is NOT
# exclusive to B → forgetting B learns-only-here nothing. The dialog hides the tick on this [] (silence rule).
with closing(db.get_db()) as d:
    if memory.exclusive_delete_set(d, "B") != []:
        _fail("exclusive delete set for B must be EMPTY (F is said in A too) — the 'nothing learned only here' case")

# Targeted restore point: write it, then assert it holds EXACTLY the delete set and nothing else.
with closing(db.get_db()) as d:
    facts, prov = memory.rows_for_export(d, dset)
point = memory_export.write_restore_point(facts, prov, label="turn 1", conv_id="A",
                                          backups_dir=_backups, ts=1234.5)
if not os.path.isfile(os.path.join(point, "export.db")):
    _fail("restore point export.db not present after write")
if os.path.exists(os.path.join(point, ".export.db.tmp")):
    _fail("temp file left behind — write is not complete-or-absent (os.replace should consume it)")
# The restore point holds facts the user asked to FORGET — "it's encrypted" is the core privacy claim,
# so enforce it (like §0 does for the main DB): the file on disk must NOT be plaintext SQLite.
with open(os.path.join(point, "export.db"), "rb") as _fh:
    if _fh.read(16).startswith(b"SQLite format 3"):
        _fail("restore point is PLAINTEXT on disk — SQLCipher not active; the privacy claim is FALSE")
meta = memory_export.read_meta(point)
if meta.get("n_facts") != "1" or meta.get("source_conv_id") != "A" or meta.get("label") != "turn 1":
    _fail(f"restore point meta wrong: {meta}")
with closing(memory_export._keyed(os.path.join(point, "export.db"))) as ex:
    xf = ex.execute("SELECT orig_id, content FROM memory").fetchall()
    xp = ex.execute("SELECT memory_orig_id, src_conv_id, src_seq, is_origin FROM memory_provenance").fetchall()
if xf != [(G["id"], "learned only in A")]:
    _fail(f"restore point must hold EXACTLY the delete-set fact (G) and nothing else, got {xf}")
if sorted(xp) != sorted([(G["id"], "A", 1, 1)]):
    _fail(f"restore point must hold EXACTLY G's provenance, got {xp}")
# Complete-or-absent: a dir with only a temp (crash before os.replace) is NOT a restore point.
_halfdir = os.path.join(_backups, "half")
os.makedirs(_halfdir)
open(os.path.join(_halfdir, ".export.db.tmp"), "wb").close()
if memory_export.read_meta(_halfdir) is not None:
    _fail("a half-written point (only .tmp, no export.db) was mistaken for a restore point")

# Now perform the forget exactly as the route does: delete the set, delete conv A, re-home the rest.
with closing(db.get_db()) as d:
    d.execute("DELETE FROM memory WHERE id IN (%s)" % ",".join("?" * len(dset)), dset)
    d.execute("DELETE FROM conversations WHERE conv_id='A' AND human_owned=1")
    memory.forget_conversation_provenance(d, "A")
    d.commit()
if _origin(G["id"]) is not None:
    _fail("forget: G (learned only in A) should be DELETED")
if _origin(Fx["id"]) != "conversation" or [r for r in _prov_rows(Fx["id"]) if r[2] == 1] != [("B", 2, 1)]:
    _fail(f"forget: F (anchored in B) must survive with its B anchor intact, got {_prov_rows(Fx['id'])}")
if _origin(K["id"]) != "conversation" or [r for r in _prov_rows(K["id"]) if r[2] == 1] != [("C", 5, 1)]:
    _fail(f"forget: K (said in kept conv C) must survive and re-home its anchor to C, got {_prov_rows(K['id'])}")
_assert_invariant("after also-forget")
print("8. also-forget OK — exclusive delete set is {learned-only-here}; targeted restore point holds "
      "EXACTLY that set (complete-or-absent); facts said elsewhere survive + re-home; invariant holds")

# ============================================================================
# 9. RESTORE + RETENTION (HALF 2 part 3a) — restore is idempotent & honest; list/delete/prune/purge.
# ============================================================================
def _origin_by_content(txt):
    with closing(db.get_db()) as d:
        r = d.execute("SELECT origin FROM memory WHERE content=?", (txt,)).fetchone()
        return r[0] if r else None

# Restore the point written in §8 (holds G, whose only source conv A was deleted by the forget).
with closing(db.get_db()) as d:
    n1 = memory_export.restore(point, d)
    d.commit()
if n1 != 1 or _origin_by_content("learned only in A") != "source-deleted":
    _fail(f"restore should re-insert G as 'source-deleted' (source conv A is gone), got n={n1} "
          f"origin={_origin_by_content('learned only in A')!r}")
if _mentions([m["id"] for m in memory.list_all() if m["content"] == "learned only in A"][0]) != 0:
    _fail("restored source-deleted fact must have ZERO provenance rows (§1 table)")
# Idempotent: restoring again is a no-op (G now present by exact content → skipped).
with closing(db.get_db()) as d:
    n2 = memory_export.restore(point, d)
    d.commit()
if n2 != 0:
    _fail(f"restore is not idempotent — a second restore re-inserted {n2} duplicate(s)")
_assert_invariant("after restore")

# list_points: the complete `point` is listed; the half-written dir from §8 is NOT.
pts = memory_export.list_points(_backups)
if len(pts) != 1 or pts[0]["n_facts"] != 1 or pts[0]["label"] != "turn 1":
    _fail(f"list_points should return exactly the one COMPLETE point, got {pts}")

# prune (90-day hygiene) + purge_all (full-wipe) on a fresh dir with controlled timestamps.
_b2 = os.path.join(_TMP, "backups2")
_now = 1_000_000_000.0
_oldfact = [(1, "old fact", "user", 1.0, 0, 0, 0, 1.0, "user")]
memory_export.write_restore_point(_oldfact, [], label="old", conv_id="x",
                                  backups_dir=_b2, ts=_now - 100 * 86400)   # 100 days old → prune
memory_export.write_restore_point(_oldfact, [], label="recent", conv_id="y",
                                  backups_dir=_b2, ts=_now - 10 * 86400)    # 10 days old → keep
if memory_export.prune(backups_dir=_b2, max_age_days=90, now=_now) != 1:
    _fail("prune should remove exactly the one point older than 90 days")
left = memory_export.list_points(_b2)
if len(left) != 1 or left[0]["label"] != "recent":
    _fail(f"prune removed the wrong point — expected only 'recent' to remain, got {left}")
# delete one by hand, then purge_all leaves nothing.
if not memory_export.delete_point(left[0]["dir"]) or memory_export.list_points(_b2) != []:
    _fail("hand-delete did not remove the restore point")
memory_export.write_restore_point(_oldfact, [], label="z", conv_id="z", backups_dir=_b2, ts=_now)
if memory_export.purge_all(_b2) != 1 or memory_export.list_points(_b2) != []:
    _fail("purge_all (full-wipe) did not remove every restore point")
print("9. restore + retention OK — restore idempotent & returns source-deleted when the conv is gone, "
      "list skips half-written points, prune drops >90d, hand-delete + purge_all erase")

print("\nOK — provenance: schema migrates both births (memory + memory_provenance, incl. is_origin) to "
      "one identical shape; origin is a total enum populated at every write; the 1:N dedup mention grows "
      "as a restatement (is_origin=0) over a single is_origin=1 anchor; delete cascades; deleting the "
      "ORIGIN conversation RE-HOMES the anchor to the earliest surviving mention (keeping forget "
      "reachable) and tombstones a no-mention fact to source-deleted; and the invariant "
      "`origin=conversation ⟺ exactly one is_origin=1 row` holds after add/dedup/delete/tombstone; and "
      "'also forget' deletes EXACTLY the learned-only-here set behind a targeted complete-or-absent "
      "restore point, keeping facts said elsewhere; restore is idempotent and honest (source-deleted "
      "when the conv is gone), with 90d prune / hand-delete / full-wipe purge. "
      "(HALF 2 Settings → Memory renderer surface + dialog fact-lines still to come, with part 4 packaged.)")
