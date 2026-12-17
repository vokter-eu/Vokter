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
