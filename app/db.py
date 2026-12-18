import os
import re
from config import DB_PATH, DB_KEY, sqlite_impl

# Restore-scoped: a DB RESTORED from a backup is SQLCipher raw-key form `x'<64 hex>'` (the 32 bytes
# ARE the key — see backup.py). The NORMAL install is passphrase-mode and takes the unchanged branch
# below; this only adds a raw-key branch for a restored DB, never altering the passphrase open.
_RAW_KEY_RE = re.compile(r"^x'[0-9a-fA-F]{64}'$")


def get_db():
    if d := os.path.dirname(DB_PATH):
        os.makedirs(d, exist_ok=True)
    conn = sqlite_impl.connect(DB_PATH)
    if DB_KEY:
        # H1: SQLCipher secure-memory — lock/zero the key + decrypted pages in RAM. MUST be set
        # BEFORE PRAGMA key. (Plain sqlite3 in keyless dev ignores unknown PRAGMAs.)
        conn.execute("PRAGMA cipher_memory_security = ON")
        if _RAW_KEY_RE.match(DB_KEY):
            conn.execute(f'PRAGMA key="{DB_KEY}"')          # restored raw-key DB (x'<hex>')
        else:
            safe_key = DB_KEY.replace("'", "''")            # normal passphrase install — UNCHANGED
            conn.execute(f"PRAGMA key='{safe_key}'")
    # H1: never spill sorts / index builds / FTS5 work to plaintext temp files on disk.
    conn.execute("PRAGMA temp_store = MEMORY")
    # H3: scrub freed pages so 'forget' (delete) actually erases, not just unlinks.
    conn.execute("PRAGMA secure_delete = ON")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS chunks (
               id        INTEGER PRIMARY KEY AUTOINCREMENT,
               doc       TEXT NOT NULL,
               content   TEXT NOT NULL,
               embedding TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS synced_emails (
               message_id TEXT PRIMARY KEY,
               subject    TEXT,
               sender     TEXT,
               date       TEXT,
               synced_at  TEXT DEFAULT CURRENT_TIMESTAMP
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS identity_keys (
               key_id TEXT PRIMARY KEY,
               value  BLOB NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS session_nonces (
               session_id TEXT PRIMARY KEY,
               nonce      BLOB NOT NULL,
               context    TEXT NOT NULL,
               created_at TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS browse_allowlist (
               pattern    TEXT PRIMARY KEY,
               added_at   TEXT NOT NULL
           )"""
    )
    # Tier-3 Phase 3 (outbound email): the per-task unlinkable-alias ↔ task map. Load-bearing because
    # email is bidirectional — an inbound REPLY to `alias` routes back to its task via this map. The alias
    # is a truncation of identity.email_alias_key(task_id) (never the social npub); the map holds only the
    # non-secret alias + task reference, never a key or a transport credential. DORMANT until TIER-8.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS email_aliases (
               alias        TEXT PRIMARY KEY,
               task_id      TEXT NOT NULL,
               counterparty TEXT,
               created_at   TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scheduled_tasks (
               id               TEXT PRIMARY KEY,
               name             TEXT NOT NULL,
               goal             TEXT NOT NULL,
               interval_seconds INTEGER NOT NULL,
               next_run         REAL NOT NULL,
               last_run         REAL,
               enabled          INTEGER NOT NULL DEFAULT 1,
               created_at       REAL NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS task_runs (
               id          TEXT PRIMARY KEY,
               task_id     TEXT NOT NULL REFERENCES scheduled_tasks(id) ON DELETE CASCADE,
               started_at  REAL NOT NULL,
               finished_at REAL,
               status      TEXT NOT NULL DEFAULT 'running',   -- running | done | error
               output      TEXT NOT NULL DEFAULT ''
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS agent_config (
               key   TEXT PRIMARY KEY,
               value TEXT NOT NULL
           )"""
    )
    conn.execute(
        # Durable UI/client preferences (theme, UI language, dismissed cards…). Separate from
        # agent_config (agent BEHAVIOUR) — this is renderer state that used to live in per-origin
        # localStorage and reset every launch. Open key→value; see app/ui_prefs.py.
        """CREATE TABLE IF NOT EXISTS ui_prefs (
               key   TEXT PRIMARY KEY,
               value TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS conversations (
               seq         INTEGER PRIMARY KEY AUTOINCREMENT,
               conv_id     TEXT NOT NULL,
               role        TEXT NOT NULL,
               content     TEXT NOT NULL,
               ts          REAL NOT NULL,
               human_owned INTEGER NOT NULL DEFAULT 0  -- C2a: 1 = the local human's thread
           )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS conversations_conv_id_idx ON conversations(conv_id)"
    )
    # Migrate conversations tables created before human_owned existed (C2a bit-guard).
    # Runs ONCE, only when the column is missing. Backfill B: existing rows predate persisted
    # peer threads in practice (peer continuity lives in the process-local _conversations map,
    # lost on restart), so treat all prior rows as the human's — otherwise old human chats
    # would stay human_owned=0 and remain readable by a non-human caller that knew the id.
    # The UPDATE is DML, so it needs an explicit commit (unlike the autocommitting ALTER).
    cols = [r[1] for r in conn.execute("PRAGMA table_info(conversations)").fetchall()]
    if "human_owned" not in cols:
        conn.execute("ALTER TABLE conversations ADD COLUMN human_owned INTEGER NOT NULL DEFAULT 0")
        conn.execute("UPDATE conversations SET human_owned=1")
        conn.commit()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS known_agents (
               id           TEXT PRIMARY KEY,   -- nostr hex pubkey, or a2a endpoint url
               npub         TEXT,               -- bech32, for display (nostr peers)
               name         TEXT,               -- from their agent card, if known
               transport    TEXT NOT NULL,      -- 'nostr' | 'a2a-http'
               direction    TEXT NOT NULL,      -- 'inbound' | 'outbound' | 'both'
               card_json    TEXT,               -- their A2A card, if fetched
               trust        TEXT NOT NULL DEFAULT 'neutral',  -- blocked | neutral | trusted
               interactions INTEGER NOT NULL DEFAULT 0,
               first_seen   REAL NOT NULL,
               last_seen    REAL NOT NULL
           )"""
    )
    # Migrate known_agents tables created before the trust column existed.
    cols = [r[1] for r in conn.execute("PRAGMA table_info(known_agents)").fetchall()]
    if "trust" not in cols:
        conn.execute(
            "ALTER TABLE known_agents ADD COLUMN trust TEXT NOT NULL DEFAULT 'neutral'"
        )
    # What the human is willing to sell, and the bounds Vokter negotiates within.
    # 'floor' is the secret reserve price — it is never serialised into a message.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS negotiation_listings (
               item       TEXT PRIMARY KEY,
               opening    INTEGER NOT NULL,   -- first asking price (sats)
               floor      INTEGER NOT NULL,   -- reserve; never sell below, never disclosed
               max_rounds INTEGER NOT NULL DEFAULT 4,
               unit       TEXT NOT NULL DEFAULT 'sat'
           )"""
    )
    # Phase 1: personal memory — facts the user explicitly asks Vokter to remember
    # ("remember that ..."). Lives in THIS encrypted DB (same keychain-backed key),
    # never leaves the device, fully user-visible/editable/deletable (see
    # memory_routes + the "What Vokter knows about you" view).
    #   embedding: Direction A top-k retrieval — a packed float32 BLOB, NULL until the
    #     background pass embeds the fact (keyword-retrievable via FTS meanwhile).
    #   core: 1 = an identity fact (name/allergies/family) always in the prompt; 0 = a
    #     preference retrieved only when the message is relevant (see memory.relevant_block).
    conn.execute(
        """CREATE TABLE IF NOT EXISTS memory (
               id         INTEGER PRIMARY KEY AUTOINCREMENT,
               content    TEXT NOT NULL,                -- the fact, in the user's words
               source     TEXT NOT NULL DEFAULT 'told',  -- told | learned (Phase 2)
               created_at REAL NOT NULL,
               embedding  BLOB,                          -- packed float32; NULL until embedded
               core       INTEGER NOT NULL DEFAULT 0,    -- 1 = identity fact, always injected
               health     INTEGER NOT NULL DEFAULT 0,    -- 1 = health/allergy: always-on, EXEMPT from the budget
               pinned     INTEGER NOT NULL DEFAULT 0,    -- 1 = user-pinned always-on, EXEMPT from the budget
               confidence REAL NOT NULL DEFAULT 1.0,
               -- Provenance summary enum (SPEC_memory_entities_provenance_v1 §1). MUST be declared
               -- byte-identically to the ALTER below AND kept LAST, so a fresh DB and a migrated DB
               -- are schema-identical incl. column order (ADD COLUMN also appends last). A fresh
               -- install diverging here would be invisible to an upgrade-in-place test — §4b.1b guards it.
               origin     TEXT NOT NULL DEFAULT 'unknown'  -- conversation | user | unknown | source-deleted
           )"""
    )
    # Migrate memory tables created before Direction A (embedding was TEXT, no core) and
    # before the core-budget cap (no health/pinned). The embedding column already exists
    # (reserved, all-NULL) so it needs no change — SQLite stores a BLOB regardless of the
    # column's TEXT affinity. New scalar columns are added ALTER-guarded, default 0, so an
    # existing store keeps working and no fact loses always-on status on upgrade (the
    # tightened classifier only applies to future add/edit; the budget demotes, never deletes).
    mcols = [r[1] for r in conn.execute("PRAGMA table_info(memory)").fetchall()]
    if "core" not in mcols:
        conn.execute("ALTER TABLE memory ADD COLUMN core INTEGER NOT NULL DEFAULT 0")
    if "health" not in mcols:
        conn.execute("ALTER TABLE memory ADD COLUMN health INTEGER NOT NULL DEFAULT 0")
    if "pinned" not in mcols:
        conn.execute("ALTER TABLE memory ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
    # Fact provenance (SPEC §1/§2): ONE additive migration — `origin` on `memory` + a 1:N mentions
    # table. `ADD COLUMN … DEFAULT 'unknown'` backfills every pre-migration fact INSTANTLY (SQLite
    # applies a constant default without rewriting rows) and appends LAST, so a migrated DB matches
    # the fresh CREATE above byte-for-byte, column order included. The declaration here is IDENTICAL
    # to the fresh-CREATE column — same type, NOT NULL, DEFAULT. Pre-migration facts are honestly
    # `unknown` (zero mention rows) — their sources predate the link and are gone; we do not guess.
    if "origin" not in mcols:
        conn.execute("ALTER TABLE memory ADD COLUMN origin TEXT NOT NULL DEFAULT 'unknown'")
    # The fact <-> conversation-turn mentions, ONE-TO-MANY: a fact restated in two chats has two rows.
    # `origin='conversation' ⟺ ≥1 row here` is the load-bearing invariant (SPEC §1); the other three
    # origins (user/unknown/source-deleted) carry zero rows. Created EMPTY — no backfill pass (pre-
    # migration mentions are unrecoverable). ON DELETE CASCADE (foreign_keys=ON, set above) drops a
    # fact's mentions with the fact, so deleting the last source turns origin honest, never dangling.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS memory_provenance (
               memory_id   INTEGER NOT NULL REFERENCES memory(id) ON DELETE CASCADE,
               src_conv_id TEXT    NOT NULL,   -- conversations.conv_id of the mention
               src_seq     INTEGER NOT NULL,   -- conversations.seq of the mention's USER turn
               is_origin   INTEGER NOT NULL DEFAULT 0,  -- 1 = the turn that CREATED this fact; 0 = a restatement
               PRIMARY KEY (memory_id, src_conv_id, src_seq)
           )"""
    )
    # `is_origin` (SPEC §1) distinguishes the ONE turn that created a fact (written by memory.add)
    # from later restatements (written by the `_norm`-matched dedup in memory_suggest). The forget
    # path keys "learned ONLY in conversation Y" off the is_origin=1 row ALONE, so forget correctness
    # is independent of how noisy the dedup key is: a false `_norm` collision can only ever add a
    # restatement (is_origin=0) row and can NEVER forge an origin row, so it cannot make a Y-only fact
    # look multi-sourced and survive a forget it should not (the over-merge → under-forget leak). The
    # originating row is written by a RULE at creation, not by a model-fed match — same spine as the
    # rest of the layer, one level deeper. ALTER-guarded for a provenance table born under an earlier
    # HALF-1 build that predates is_origin: such a table can exist ONLY in a pre-release internal DB
    # (HALF 1 is unreleased), which is regenerated for the gate, so the DEFAULT-0 backfill never touches
    # real user rows — the guard keeps the ALTER pattern consistent and the write-path INSERTs valid.
    pcols = {r[1] for r in conn.execute("PRAGMA table_info(memory_provenance)").fetchall()}
    if "is_origin" not in pcols:
        conn.execute("ALTER TABLE memory_provenance ADD COLUMN is_origin INTEGER NOT NULL DEFAULT 0")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS memory_provenance_conv_idx ON memory_provenance(src_conv_id)"
    )

    # Phase A — person-entity layer over the flat memory store, so "what do I know about X"
    # answers with ALL facts CONNECTED to that person, not just the ones that individually
    # score against the query. Purely ADDITIVE (new tables only): `memory.content` and
    # `memory.embedding` are untouched, so there is NO re-embed. Links are deterministic —
    # a fact joins an entity only when the entity's name/alias LITERALLY appears in it
    # (entities.py; ~100% link precision, measured in tests/entity_link_eval.py). No model.
    #   entities        — a discovered person (canonical name + normalised key).
    #   entity_aliases  — role labels ("my daughter"/"mi hija") and merged nicknames that
    #                     also resolve to the entity; doubles as the merge mechanism.
    #   fact_entities   — the fact<->entity links; `suppressed=1` is a user "this fact isn't
    #                     about them" correction that survives reindex (never auto-resurrected).
    # ON DELETE CASCADE everywhere → deleting a fact drops its links; the forget path and
    # entity GC stay consistent for free. type is 'person' in v1 (places/orgs = Phase C).
    conn.execute(
        """CREATE TABLE IF NOT EXISTS entities (
               id         INTEGER PRIMARY KEY AUTOINCREMENT,
               name       TEXT NOT NULL,                 -- canonical surface form ("Emma")
               norm       TEXT NOT NULL,                 -- lowercased + accent-stripped key
               type       TEXT NOT NULL DEFAULT 'person',
               created_at REAL NOT NULL,
               UNIQUE(norm, type)
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS entity_aliases (
               entity_id  INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
               alias_norm TEXT NOT NULL,                 -- "my daughter", "mi hija", "em"
               PRIMARY KEY(entity_id, alias_norm)
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS fact_entities (
               memory_id  INTEGER NOT NULL REFERENCES memory(id)   ON DELETE CASCADE,
               entity_id  INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
               suppressed INTEGER NOT NULL DEFAULT 0,    -- 1 = user-unlinked (never re-added)
               PRIMARY KEY(memory_id, entity_id)
           )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS fact_entities_entity_idx ON fact_entities(entity_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS entity_aliases_norm_idx ON entity_aliases(alias_norm)"
    )

    # Phase B — HEURISTIC typed relations (closed predicate set, NO model). A directed edge
    # src --predicate--> dst, grounded in a fact's verbatim text (entities.extract_relations;
    # precision earned by subject-adjacency + known-person + negation + proper-noun guards,
    # measured adversarially in tests/entity_relation_eval.py). Predicates: child-of /
    # parent-of (dst = the reserved 'you' self node) / attends / lives-in / works-at (dst = a
    # place/org entity created as the relation ENDPOINT). Additive, no re-embed. Relations are
    # DERIVED — reindex rebuilds them from current text each pass (no suppression flag yet; the
    # corrections UI is the deferred follow-up). src_entity/dst_entity NOT NULL so the GC's
    # NOT EXISTS keep-set can't be poisoned by a NULL. ON DELETE CASCADE from entities AND the
    # source fact → a deleted fact/entity drops its edges.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS relations (
               id         INTEGER PRIMARY KEY AUTOINCREMENT,
               src_entity INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
               predicate  TEXT    NOT NULL,     -- child-of|parent-of|attends|lives-in|works-at
               dst_entity INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
               memory_id  INTEGER NOT NULL REFERENCES memory(id)   ON DELETE CASCADE,  -- provenance
               created_at REAL    NOT NULL,
               UNIQUE(src_entity, predicate, dst_entity)
           )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS relations_src_idx ON relations(src_entity)"
    )

    # A key/value marker table so the one-time heavy migrations (migrations.run_once)
    # know what has already run and never repeat it.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS meta (
               key   TEXT PRIMARY KEY,
               value TEXT NOT NULL
           )"""
    )

    # FTS5 external-content mirrors of chunks + memory — the keyword half of hybrid
    # retrieval (Direction A / A2). `content=` points each mirror at its base table so
    # the text isn't duplicated; triggers keep them in lock-step. Existing rows are
    # populated once by migrations.run_once ('rebuild') — triggers only fire on new writes.
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5("
        "content, doc UNINDEXED, content='chunks', content_rowid='id')"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5("
        "content, content='memory', content_rowid='id')"
    )
    # Sync triggers. For an external-content FTS5 table a DELETE (and the delete half of
    # an UPDATE) MUST use the special 'delete' command with the OLD text — a plain DELETE
    # from the FTS table silently corrupts the index. INSERT is a plain insert.
    for base, fts in (("chunks", "chunks_fts"), ("memory", "memory_fts")):
        conn.execute(
            f"CREATE TRIGGER IF NOT EXISTS {base}_ai AFTER INSERT ON {base} BEGIN"
            f"  INSERT INTO {fts}(rowid, content) VALUES (new.id, new.content);"
            f" END"
        )
        conn.execute(
            f"CREATE TRIGGER IF NOT EXISTS {base}_ad AFTER DELETE ON {base} BEGIN"
            f"  INSERT INTO {fts}({fts}, rowid, content) VALUES ('delete', old.id, old.content);"
            f" END"
        )
        conn.execute(
            f"CREATE TRIGGER IF NOT EXISTS {base}_au AFTER UPDATE ON {base} BEGIN"
            f"  INSERT INTO {fts}({fts}, rowid, content) VALUES ('delete', old.id, old.content);"
            f"  INSERT INTO {fts}(rowid, content) VALUES (new.id, new.content);"
            f" END"
        )
    return conn
