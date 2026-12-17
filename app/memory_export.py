"""Targeted restore point for the forget-path (SPEC_memory_entities_provenance_v1 §1).

NOT the whole-DB BIP39 backup (backup.py). This is a SMALL SQLCipher file holding ONLY the facts a
forget is about to delete + their memory_provenance rows, keyed from the SAME keyring key (db.DB_KEY) —
no BIP39 phrase, no manifest.

Key-source asymmetry vs backup.py, deliberate (SPEC §1): the whole-DB backup wraps K under a phrase so it
survives KEY LOSS (disaster recovery). The restore point exists for "Vokter forgot too much", NOT disaster
recovery — losing the keyring loses the main DB too, so there is nothing extra to protect, and a phrase
would put a second long-lived portable secret on disk for no gain (the same shape as the declined
TOKEN-FLIP fix). So a restore point outliving its keyring is unreadable, which is correct.

COMPLETE-OR-ABSENT: the export DB is written to a temp name, fsync'd, then os.replace()'d to its final
name (export.db) and the directory fsync'd. A crash before the replace leaves only the temp file; a reader
keys on export.db, so a half-written point is never mistaken for a way back (SPEC §4b.3b).
"""
import os
import time
from contextlib import closing

import config
import db

EXPORT_NAME = "export.db"          # the restore point IS this file; a dir without it is incomplete → ignored
_TMP_NAME = ".export.db.tmp"
SCHEMA_VERSION = 1


def _keyed(path):
    """A SQLCipher connection keyed with the LIVE keyring key (db.DB_KEY) — same key as the main DB."""
    c = config.sqlite_impl.connect(path)
    if db.DB_KEY:
        c.execute("PRAGMA cipher_memory_security = ON")
        safe = db.DB_KEY.replace("'", "''")
        c.execute(f"PRAGMA key='{safe}'")
    return c


def _fsync_path(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_restore_point(facts, provenance, *, label, conv_id,
                        backups_dir=None, ts=None) -> str:
    """Write `facts` (full memory rows about to be deleted) + `provenance` to a keyed SQLCipher export
    under <backups_dir>/<ts>/export.db and RETURN its directory. Raises on ANY failure before the final
    rename, so the caller proceeds to the DELETE only if this returns (the file is present) — fail-closed.

    `facts` rows: (id, content, source, created_at, core, health, pinned, confidence, origin).
    `provenance` rows: (memory_id, src_conv_id, src_seq, is_origin).
    """
    backups_dir = backups_dir or os.path.join(os.path.expanduser("~"), "vokter-backups")
    ts = time.time() if ts is None else ts
    point_dir = os.path.join(backups_dir, f"{ts:.6f}")
    os.makedirs(point_dir, exist_ok=True)
    tmp = os.path.join(point_dir, _TMP_NAME)
    final = os.path.join(point_dir, EXPORT_NAME)
    if os.path.exists(tmp):
        os.unlink(tmp)                                   # never append to a stale temp
    with closing(_keyed(tmp)) as c:
        c.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        c.executemany("INSERT INTO meta(key,value) VALUES(?,?)", [
            ("schema_version", str(SCHEMA_VERSION)),
            ("created_ts", repr(ts)),
            ("source_conv_id", conv_id),
            ("label", label),
            ("n_facts", str(len(facts))),
        ])
        # Faithful copies for restore (increment 3 re-inserts with NEW ids and remaps provenance via orig_id).
        c.execute("CREATE TABLE memory (orig_id INTEGER, content TEXT, source TEXT, created_at REAL, "
                  "core INTEGER, health INTEGER, pinned INTEGER, confidence REAL, origin TEXT)")
        c.executemany("INSERT INTO memory VALUES(?,?,?,?,?,?,?,?,?)", facts)
        c.execute("CREATE TABLE memory_provenance (memory_orig_id INTEGER, src_conv_id TEXT, "
                  "src_seq INTEGER, is_origin INTEGER)")
        c.executemany("INSERT INTO memory_provenance VALUES(?,?,?,?)", provenance)
        c.commit()
    _fsync_path(tmp)
    os.replace(tmp, final)          # atomic within the dir — export.db appears whole or not at all
    _fsync_path(point_dir)          # durably record the rename
    return point_dir


def read_meta(point_dir: str) -> dict | None:
    """Read a restore point's meta (for the Settings → Memory list) — human-gated at the route, not here.
    Returns None if the point is incomplete (no export.db) so an in-flight/half-written dir is never listed."""
    path = os.path.join(point_dir, EXPORT_NAME)
    if not os.path.isfile(path):
        return None
    with closing(_keyed(path)) as c:
        return {k: v for k, v in c.execute("SELECT key, value FROM meta").fetchall()}


def list_points(backups_dir=None) -> list[dict]:
    """Every COMPLETE restore point, newest first — the Settings → Memory list (SPEC §1 retention).
    Human-gating + oracle-safety + D4-fail-closed are the ROUTE's job; this is the raw read, and it
    DOES let an OSError propagate (a read failure must surface as an error, never an empty list — §D4).
    An incomplete dir (no export.db, read_meta None) is skipped, not an error — it is genuinely not a point."""
    base = backups_dir or os.path.join(os.path.expanduser("~"), "vokter-backups")
    if not os.path.isdir(base):
        return []
    points = []
    for name in os.listdir(base):                     # OSError here propagates → route renders an error
        d = os.path.join(base, name)
        if not os.path.isdir(d):
            continue
        meta = read_meta(d)
        if meta is None:
            continue
        points.append({"dir": d, "created_ts": float(meta.get("created_ts", "0") or 0),
                       "label": meta.get("label", ""), "n_facts": int(meta.get("n_facts", "0") or 0),
                       "source_conv_id": meta.get("source_conv_id", "")})
    points.sort(key=lambda p: p["created_ts"], reverse=True)
    return points


def delete_point(point_dir: str) -> bool:
    """Hand-delete one restore point: unlink its files then rmdir (SPEC §1 — a plain file delete, not a
    DB txn). Returns False if the dir doesn't exist. Erases the opted-in-recoverable material for real."""
    if not os.path.isdir(point_dir):
        return False
    for name in os.listdir(point_dir):
        os.unlink(os.path.join(point_dir, name))
    os.rmdir(point_dir)
    return True


def prune(backups_dir=None, max_age_days: int = 90, now: float | None = None) -> int:
    """Hygiene bound (SPEC §1): drop any restore point older than max_age_days. Deterministic, evaluated
    once at app start. `now` is injectable for tests. Returns how many were pruned. A point with an
    unreadable/incomplete meta is left ALONE (we never silently delete something we can't date)."""
    import time as _t
    base = backups_dir or os.path.join(os.path.expanduser("~"), "vokter-backups")
    now = _t.time() if now is None else now
    cutoff = now - max_age_days * 86400
    pruned = 0
    for p in list_points(base):
        if p["created_ts"] and p["created_ts"] < cutoff:
            if delete_point(p["dir"]):
                pruned += 1
    return pruned


def purge_all(backups_dir=None) -> int:
    """A full wipe is a full wipe (SPEC §1): "forget everything" ALSO removes every restore point, or the
    nuke-it-all button would leave encrypted exports of facts it claimed to erase — a backdoor. Returns
    how many points were removed. Only touches COMPLETE points + their dirs; leaves unrelated files alone."""
    removed = 0
    base = backups_dir or os.path.join(os.path.expanduser("~"), "vokter-backups")
    for p in list_points(base):
        if delete_point(p["dir"]):
            removed += 1
    return removed


def restore(point_dir: str, db) -> int:
    """Re-insert the facts in a restore point back into `memory` (SPEC §1 restore mechanics). Runs in the
    CALLER's transaction. IDEMPOTENT by exact content — a fact whose identical content is already present
    is SKIPPED, so a double-restore, or a restore after the forget transaction rolled back (the fact was
    never actually deleted — the orphaned-point window), never duplicates or errors. Returns how many
    facts were re-inserted.

    Provenance on restore: if the fact was `origin='conversation'` and at least one of its exported source
    conversations STILL EXISTS, re-insert its provenance (remapped to the new id, is_origin preserved) and
    keep origin='conversation'. If no source survives, the fact returns as **'source-deleted'** with zero
    mention rows (the §1 rendering — the source genuinely is gone). `user`/`unknown` facts re-insert as-is."""
    path = os.path.join(point_dir, EXPORT_NAME)
    if not os.path.isfile(path):
        return 0
    with closing(_keyed(path)) as ex:
        facts = ex.execute("SELECT orig_id, content, source, created_at, core, health, pinned, "
                           "confidence, origin FROM memory").fetchall()
        prov = ex.execute("SELECT memory_orig_id, src_conv_id, src_seq, is_origin "
                          "FROM memory_provenance").fetchall()
    prov_by_fact: dict = {}
    for mid, sc, ss, io in prov:
        prov_by_fact.setdefault(mid, []).append((sc, ss, io))
    restored = 0
    for orig_id, content, source, created_at, core, health, pinned, confidence, origin in facts:
        if db.execute("SELECT 1 FROM memory WHERE content=? LIMIT 1", (content,)).fetchone():
            continue                                   # idempotent: identical fact already present → skip
        # Surviving sources only, in the SAME deterministic order as the tombstone re-home
        # (conversations.ts, src_conv_id, src_seq) — one ordering rule for the whole feature.
        live = []
        for sc, ss, io in prov_by_fact.get(orig_id, []):
            tsrow = db.execute("SELECT ts FROM conversations WHERE conv_id=? AND seq=? AND human_owned=1",
                               (sc, ss)).fetchone()
            if tsrow:
                live.append((tsrow[0], sc, ss, io))
        live.sort(key=lambda r: (r[0], r[1], r[2]))
        if origin == "conversation" and not live:
            origin = "source-deleted"                  # the source conversation(s) are gone — honest §1 rendering
        cur = db.execute(
            "INSERT INTO memory(content, source, created_at, core, health, pinned, confidence, origin) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (content, source, created_at, core, health, pinned, confidence, origin))
        new_id = cur.lastrowid
        if origin == "conversation":
            # Exactly-one-anchor invariant: if the original anchor's conversation survived, keep it; if it
            # is gone but a restatement survived, RE-HOME the anchor to the earliest surviving mention.
            has_anchor = any(io == 1 for (_ts, _sc, _ss, io) in live)
            db.executemany(
                "INSERT OR IGNORE INTO memory_provenance(memory_id, src_conv_id, src_seq, is_origin) "
                "VALUES(?,?,?,?)",
                [(new_id, sc, ss, (1 if (not has_anchor and i == 0) else io))
                 for i, (_ts, sc, ss, io) in enumerate(live)])
        restored += 1
    return restored
