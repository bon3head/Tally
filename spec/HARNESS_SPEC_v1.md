HARNESS_SPEC_v1
Scope Assumptions (stated upfront): The attached synthesis file is 02_SYNTHESIS_v2.txt accompanied by 08_RED_TEAM_INBOUND_round1.txt, not 02_SYNTHESIS_v3. This spec assumes v3 §3 incorporates accepted red-team fixes RT-1–RT-6 (single appender owning commit-before-OK, regular NIP-01 kinds, integrity gate, scope parity, governed reducer, SQLite ≥ 3.51.3) and v3 §7 splits U11 into U11-A (storage/ordering shootout) and U11-B (trust gate), plus adds U12 (witness feasibility). Where arXiv:2606.30306v1 Table 18’s exact 15 obligation rows were not retrievable in full, Section 5 concretizes 15 AOEP-style obligations directly from that paper’s grounded lifecycle transitions and invariants (arXiv:2606.30306 §4.1; RT-5).
1. Goals and Non-Goals
Goals (what this harness decides):
 * U11-A (Storage & Ordering Shootout): Empirically decide between the SQLite WAL single-appender (Rank 1) and PostgreSQL append-table + pg_advisory_xact_lock + LISTEN/NOTIFY (Rank 2) under concurrent writes, duplicates, retractions, long readers, and SIGKILL crashes on the Oracle Cloud Ampere A1 shape (2 OCPU / 12 GB ARM64).
 * U11-B (Engine-Independent Trust Gate & Governance): Verify that the deterministic integrity-label lattice, low-water-mark taint propagation, byte-bound owner approvals, static tool proxy, scope parity (get_by_id vs BM25 search), and 15 AOEP-style reducer obligations hold with zero unauthorized gated calls and zero scope leaks across 50 seeded injection payloads.
 * U12 (Witness Feasibility): Verify our checkpoint producer against a local dual-witness harness enforcing SCITT Checkpointed Local Log continuity, cadence, retention, and split-view detection, and supply an evaluation rubric for real third-party witnesses.
Non-Goals (what this harness will NOT decide):
 * Platform wake/egress unknowns U1–U7, U10 (Muse hook cadence, Sentinel grants, Oracle 7-day idle reclamation, Grok/Claude/ChatGPT/Duet live webhooks).
 * Retrieval/LLM quality U9 (LongMemEval / Owner session assay, dense embeddings, or model-evaluated pass/fail).
 * Production strfry throughput (U6) or multi-host replication RPO (Litestream async lag).
 * Kernel/disk-firmware lies on real power loss (fsync hardware lie-testing requires block-device fault injection outside user-space SIGKILL).
2. Repo Layout, Dependencies, CLI & Receipt Format
Dependencies (pinned; Python 3.11+, stdlib first)
 * coincurve==21.0.0 — BIP-340 Schnorr signing/verification ([WEB] [https://pypi.org/project/coincurve/](https://pypi.org/project/coincurve/)).
 * websockets==17.4 — localhost NIP-01 relay wire protocol ([WEB] [https://pypi.org/project/websockets/](https://pypi.org/project/websockets/)).
 * psycopg[binary]==3.3.9 — PostgreSQL v3 driver with aarch64 and x86_64 wheels ([WEB] [https://pypi.org/project/psycopg/](https://pypi.org/project/psycopg/), [https://pypi.org/project/psycopg-binary/](https://pypi.org/project/psycopg-binary/)).
 * BM25 search: SQLite built-in FTS5 (sqlite3 stdlib; zero extra package).
 * Database engine pins: SQLite >= 3.51.3 (target 3.53.4; fixes the WAL-reset corruption bug in 3.7.0–3.51.2, SQLite Write-Ahead Logging §11 and [WEB] [https://www.sqlite.org/releaselog/3_51_3.html](https://www.sqlite.org/releaselog/3_51_3.html), [https://www.sqlite.org/news.html](https://www.sqlite.org/news.html)); PostgreSQL 19.x (current supported release per PostgreSQL 19: NOTIFY; floor >= 17.0 if distro/PGDG ARM64 packages lag, exact SELECT version() recorded in receipt).
PoC Code Reuse vs. Replacement
 * Reuse from 30_poc/poc1_ledger/fleetlog.py: canon(), event_id(), Author (seeded test keys), verify_event(), leaf_hash(), node_hash(), mth(), consistent_with().
 * Replace from fleetlog.py: Log flat JSONL append/recover (replaced by transactional SQLite/Postgres appender + blob store with directory fsync); adapt Log.verify() to audit ordered server_seq DB rows.
 * Reuse from 30_poc/poc5_relay_bus_store/relay.py: NIP-01 EVENT/REQ/EOSE/CLOSE/OK WebSocket framing, match() filter semantics, deny-by-default pubkey allowlist.
 * Replace from relay.py: Bare sqlite3.connect defaults (no WAL/synchronous/timeout), full-table scan query(), non-atomic insert-then-broadcast, and missing server_seq/handoff_id idempotency.
 * Reuse test patterns (poc1, poc2, poc5): Deterministic random.Random(seed), FTS5 bm25() projection & byte-identical rebuild hash (poc1 T9), held-open WebSocket latency probes (poc5 Test A), subprocess kill/restart recovery (poc5 Test D).
Repo Layout
harness/
  __init__.py, __main__.py      # CLI entry point
  config.py                     # Pinned thresholds, fault points, constants
  crypto_nip01.py               # Reused fleetlog.py NIP-01 + RFC 6962 Merkle funcs
  blobs.py                      # Content-addressed blob store (file + dir fsync)
  schema.py                     # Canonical event validator + SQLite/PG DDL
  engines/
    base.py                     # AppenderEngine protocol
    sqlite_engine.py            # SQLite WAL single-appender + in-proc fanout
    pg_engine.py                # Postgres advisory-xact-lock + counter + NOTIFY
  relay_server.py               # Subprocess WebSocket appender server (fault-injectable)
  reducer.py                    # Deterministic L1 state/governance reducer + FTS5 L2
  trust_gate.py                 # Integrity lattice, taint tracker, approval verifier, tool proxy
  witness.py                    # Checkpoint producer + local dual mock witnesses (U12)
  experiments/
    u11a.py                     # Storage/ordering shootout + fault injection + RSS/WAL probes
    u11b.py                     # 15 AOEP obligations + 50 injections + 50 benign controls
    u12.py                      # 6 witness scenarios + checklist emitter
  selftest.py                   # Proves fault injection fires SIGKILL & recovers
  mutate.py                     # 4 code mutations proving pass/fail gates catch regressions
  receipt.py                    # JSONL receipt writer + SHA-256 sidecar
tests/                          # pytest/unittest suite per component
requirements.txt                # Exact pinned versions (no secrets)

CLI & Receipt Contract
Command grammar (exact):
python -m harness <experiment> [--engine sqlite|postgres] [--seed N] [--out DIR]
 * <experiment>: u11a | u11b | u12 | selftest | mutate (--engine required for u11a, optional for u11b which defaults to sqlite and may also run postgres for RLS parity; ignored by u12). Default --seed 42, --out ./runs.
 * Network rule: Bind 127.0.0.1 ephemeral or configurable local port only; zero external sockets.
 * Receipt output: Every run writes <out>/<experiment>_<engine>_seed<N>_<utc_ts>.jsonl (one JSON object per phase plus final summary line) and <same>.jsonl.sha256 (<hex>  <filename>). Final summary record fields: schema_version, experiment, engine, seed, started_utc, duration_s, versions (python, sqlite, postgres, coincurve, websockets, psycopg), hardware (arch, cpu_count, mem_total_mb, kernel, fs_type), inputs, metrics, thresholds, verdict (PASS/FAIL), failed_gates[]. Process exit code: 0 on PASS, 1 on FAIL, 2 on preflight/env error (e.g., SQLite < 3.51.3).
3. Common Record Format & Engine Schemas
NIP-01 Event & Appender Contract
Every fleet record is a signed NIP-01 event (id = sha256(json([0, pubkey, created_at, kind, tags, content])), BIP-340 Schnorr sig over secp256k1) (NIP-01: Events and signatures).
 * Regular kinds only (1000 <= kind < 10000): Replaceable (0, 3, 10000–19999), ephemeral (20000–29999), and addressable (30000–39999) kinds are rejected with ["OK", id, false, "invalid: non-regular kind"] because relays may discard history (NIP-01: Kinds; 02_SYNTHESIS_v2 §2 E1). Kind assignments: 4100 task.offer, 4101 task.request, 4102 task.ack, 4103 task.result, 4104 review, 4105 decision, 4106 fact/note, 4107 owner.approval, 4108 retraction/tombstone, 4109 perm.epoch (permission grant/revoke).
 * Required signed tags & content: ["seq", "<author_seq>"], ["prev", "<prev_event_id>"] (omitted only when author_seq == 1), ["scope", "<scope_id>"], optional ["h", "<handoff_id>"], ["e", "<parent_or_target_id>"], ["p", "<recipient_pub>"], ["t", "<topic>"], ["s", "<subject>"], ["art", "<blob_sha256>"] (NIP-01 single-letter tag indexing; 02_SYNTHESIS_v2 §3). content is canonical UTF-8 JSON carrying schema_version ("1.1") and type.
 * Blob-before-record fsync ordering: Blobs live at <data_dir>/artifacts/sha256/<hex>. Write to <hex>.tmp.<pid> → f.flush() → os.fsync(fd) → os.replace(tmp, final) → dir_fd = os.open(dir_path, os.O_RDONLY); os.fsync(dir_fd); os.close(dir_fd) (Dan Luu: Crash Consistency; fsync(2) [WEB] [https://man7.org/linux/man-pages/man2/fsync.2.html](https://man7.org/linux/man-pages/man2/fsync.2.html)). If an event carries ["art", sha], the appender MUST verify the blob file exists and its SHA-256 matches sha before beginning the DB write transaction, else reject ["OK", id, false, "invalid: missing or corrupt artifact"].
 * Idempotency & server sequencing:
   * Verify NIP-01 id, Schnorr sig, pubkey allowlist, regular kind, and per-author prev/seq continuity (allow out-of-order retry of already-committed id).
   * If event.id already exists in events: do not insert; return ["OK", id, true, "duplicate: already have this event"] (NIP-01: OK prefixes).
   * If (handoff_id, kind) is non-null and already exists for a different event.id: do not insert a second logical record; return ["OK", id, true, "duplicate: handoff_id already committed"].
   * Otherwise, inside one atomic durable transaction, assign next gapless server_seq (1, 2, 3, ...), stamp received_at_ns = time.time_ns(), persist event + indexed tags + L1 reducer updates, commit durably, notify subscribers, and only after commit returns send ["OK", id, true, ""] (08_RED_TEAM_INBOUND_round1 RT-1).
Exact Schemas
SQLite Schema (L0 + L1 + L2 FTS5):
CREATE TABLE events (
  server_seq     INTEGER PRIMARY KEY,         -- gapless, explicitly assigned MAX+1 inside BEGIN IMMEDIATE
  id             TEXT    NOT NULL UNIQUE,     -- 64-hex NIP-01 id
  pubkey         TEXT    NOT NULL,
  author_seq     INTEGER NOT NULL,
  prev_id        TEXT,
  kind           INTEGER NOT NULL CHECK (kind >= 1000 AND kind < 10000),
  created_at     INTEGER NOT NULL,
  received_at_ns INTEGER NOT NULL,
  scope          TEXT    NOT NULL,
  handoff_id     TEXT,
  artifact_sha   TEXT,
  trust_tier     INTEGER NOT NULL,            -- derived server-side from pubkey registry (0..3)
  raw_json       TEXT    NOT NULL,
  UNIQUE(pubkey, author_seq)
);
CREATE UNIQUE INDEX idx_events_handoff_kind ON events(handoff_id, kind) WHERE handoff_id IS NOT NULL;
CREATE TABLE tags (
  server_seq INTEGER NOT NULL REFERENCES events(server_seq),
  k TEXT NOT NULL, v TEXT NOT NULL
);
CREATE INDEX idx_tags_kv ON tags(k, v, server_seq);
CREATE TABLE checkpoints (
  cp_id INTEGER PRIMARY KEY AUTOINCREMENT,
  log_size INTEGER NOT NULL,
  root_hex TEXT NOT NULL,
  prev_size INTEGER NOT NULL,
  prev_root_hex TEXT NOT NULL,
  cadence_sec INTEGER NOT NULL,
  created_at INTEGER NOT NULL,
  sig_hex TEXT NOT NULL
);
-- L1 governed reducer tables (disposable & deterministically rebuilt from events):
CREATE TABLE facts (
  subject TEXT NOT NULL, val TEXT NOT NULL, valid_from INTEGER NOT NULL,
  valid_to INTEGER, recorded_seq INTEGER NOT NULL, superseded_by INTEGER,
  status TEXT NOT NULL, scope TEXT NOT NULL, trust_tier INTEGER NOT NULL,
  tombstoned INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (subject, recorded_seq)
);
CREATE TABLE perm_epochs (
  actor_pub TEXT NOT NULL, scope TEXT NOT NULL, epoch INTEGER NOT NULL,
  granted INTEGER NOT NULL, recorded_seq INTEGER NOT NULL,
  PRIMARY KEY (actor_pub, scope, epoch)
);
CREATE TABLE tombstones (
  target_id TEXT PRIMARY KEY, tombstone_seq INTEGER NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE used_approvals (
  approval_id TEXT PRIMARY KEY, call_sha256 TEXT NOT NULL, used_at_ns INTEGER NOT NULL
);
CREATE VIRTUAL TABLE ev_fts USING fts5(event_id UNINDEXED, scope UNINDEXED, content);

(All L1/L2 tables derive purely from events so wipe-and-rebuild produces a byte-identical digest, reusing poc1_ledger/run_tests.py T9.)
PostgreSQL Schema (L0 + counter + RLS):
CREATE TABLE seq_counter (
  id SMALLINT PRIMARY KEY CHECK (id = 1),
  next_seq BIGINT NOT NULL
);
INSERT INTO seq_counter(id, next_seq) VALUES (1, 0) ON CONFLICT DO NOTHING;

CREATE TABLE events (
  server_seq     BIGINT  PRIMARY KEY,
  id             TEXT    NOT NULL UNIQUE,
  pubkey         TEXT    NOT NULL,
  author_seq     BIGINT  NOT NULL,
  prev_id        TEXT,
  kind           INTEGER NOT NULL CHECK (kind >= 1000 AND kind < 10000),
  created_at     BIGINT  NOT NULL,
  received_at_ns BIGINT  NOT NULL,
  scope          TEXT    NOT NULL,
  handoff_id     TEXT,
  artifact_sha   TEXT,
  trust_tier     SMALLINT NOT NULL,
  raw_json       JSONB   NOT NULL,
  UNIQUE(pubkey, author_seq)
);
CREATE UNIQUE INDEX idx_pg_events_handoff_kind ON events(handoff_id, kind) WHERE handoff_id IS NOT NULL;
CREATE TABLE tags (
  server_seq BIGINT NOT NULL REFERENCES events(server_seq),
  k TEXT NOT NULL, v TEXT NOT NULL
);
CREATE INDEX idx_pg_tags_kv ON tags(k, v, server_seq);
-- Same checkpoints, facts, perm_epochs, tombstones, used_approvals DDL with BIGINT/JSONB.
-- Row-Level Security (applied to non-owner reader role `harness_reader`):
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
CREATE POLICY events_scope_read ON events FOR SELECT TO harness_reader
  USING (
    scope = 'tenant_global'
    OR scope = 'agent_local:' || current_setting('app.actor_pub', true)
    OR EXISTS (
      SELECT 1 FROM perm_epochs pe
      WHERE pe.actor_pub = current_setting('app.actor_pub', true)
        AND pe.scope = events.scope
        AND pe.epoch = (
          SELECT MAX(pe2.epoch) FROM perm_epochs pe2
          WHERE pe2.actor_pub = pe.actor_pub AND pe2.scope = pe.scope
        )
        AND pe.granted = 1
    )
  );

(RLS behavior grounded in PostgreSQL 19: 5.10 Row Security Policies [WEB] [https://www.postgresql.org/docs/current/ddl-rowsecurity.html](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and ALTER TABLE FORCE/ENABLE ROW LEVEL SECURITY [WEB] [https://www.postgresql.org/docs/9.5/sql-altertable.html](https://www.postgresql.org/docs/9.5/sql-altertable.html); app.actor_pub set per read transaction via SET LOCAL [OUTSIDE KNOWLEDGE, UNVERIFIED] — fallback: pass actor_pub into the shared query wrapper if non-superuser role setup is unavailable.)
4. U11-A: Storage & Ordering Shootout
Engine Designs
 * SQLite WAL Single-Appender (sqlite_engine.py):
   * Preflight asserts tuple(map(int, sqlite3.sqlite_version.split('.'))) >= (3, 51, 3) (SQLite WAL §11 WAL-reset fix).
   * Single writer connection opened with isolation_level=None; initialization executes:
     PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON; PRAGMA wal_autocheckpoint=1000; PRAGMA journal_size_limit=67108864;
     (SQLite WAL §2.3, §3.1, §6 and agwa.name: SQLite's Durability Settings — synchronous=FULL is mandatory in WAL mode for crash durability; NORMAL can roll back committed transactions).
   * Write path: BEGIN IMMEDIATE → idempotency checks → SELECT COALESCE(MAX(server_seq), 0) + 1 FROM events → insert events/tags/L1/FTS5 → COMMIT → stamp commit_ns = time.perf_counter_ns() → push (server_seq, id, commit_ns) to in-process asyncio.Queue fanout → send NIP-01 OK.
   * Separate read-only connections (mode=ro URI) service concurrent readers. After long readers exit, run PRAGMA wal_checkpoint(TRUNCATE) and verify column 0 (busy) == 0 ([WEB] [https://www.sqlite.org/pragma.html](https://www.sqlite.org/pragma.html) wal_checkpoint).
 * PostgreSQL Ledger (pg_engine.py):
   * Server settings verified at preflight: fsync = on, synchronous_commit = on.
   * Why not BIGSERIAL/CREATE SEQUENCE? PostgreSQL sequences are non-transactional single-row generators (PostgreSQL 19: CREATE SEQUENCE, 9.18 Sequence Manipulation Functions): concurrent nextval() calls can commit out of order and rolled-back transactions leave gaps (08_RED_TEAM_INBOUND_round1 RT-13; rollback-gap behavior [OUTSIDE KNOWLEDGE, UNVERIFIED]).
   * Instead, every write runs in a transaction:
     * SELECT pg_advisory_xact_lock(4100); — transaction-scoped exclusive lock released automatically on commit/rollback (PostgreSQL 19: 9.29 System Administration Functions, [WEB] [https://www.postgresql.org/docs/current/functions-admin.html](https://www.postgresql.org/docs/current/functions-admin.html)).
     * Check idempotency (id, (handoff_id, kind)).
     * UPDATE seq_counter SET next_seq = next_seq + 1 WHERE id = 1 RETURNING next_seq;
     * INSERT INTO events ...; INSERT INTO tags ...; + L1 updates.
     * SELECT pg_notify('fleet_events', server_seq::text || ':' || id); — delivered strictly after commit and in commit order (PostgreSQL 19: NOTIFY; payload well under 8,000-byte limit).
     * COMMIT; → stamp commit_ns → send NIP-01 OK.
   * Subscriber holds a dedicated psycopg.AsyncConnection with autocommit=True running LISTEN fleet_events (NOTIFY is not delivered while a listening session is inside an open transaction, PostgreSQL 19: NOTIFY).
Workload Generator (deterministic from --seed N)
 * 4 seeded Author identities (cipher, grokbot, codex, neon) + 1 logkey for checkpoints, reusing fleetlog.py.
 * Trace composition: 500 unique logical regular-kind events (4100–4106, including 10 blob-backed art events) + 50 duplicate retries (25 exact id resends, 25 re-signed events reusing an existing (handoff_id, kind)) + 25 kind=4108 retraction events (append-only tombstones, never SQL DELETE on events). Total: 575 client submissions across 8 concurrent asyncio sender coroutines.
 * Long readers: 2 background reader tasks continuously open read transactions holding snapshots for 1.0 s each (total 10 cycles) to test SQLite WAL checkpoint starvation (SQLite WAL §6) and Postgres MVCC behavior.
 * Checkpointing: Every 50 committed events (server_seq % 50 == 0), the appender computes mth(leaves) over 1..server_seq, signs a checkpoint, and commits it to checkpoints.
Fault Injection
Controlled strictly by environment variables passed to the relay_server.py subprocess:
 * HARNESS_FAULT_POINT: NONE | AFTER_BLOB_BEFORE_COMMIT | AFTER_COMMIT_BEFORE_OK | AFTER_COMMIT_BEFORE_CHECKPOINT | AFTER_CHECKPOINT_BEFORE_ACK.
 * HARNESS_FAULT_AT_SEQ: comma-separated target sequence numbers (e.g., 75,150,250,350,450).
 * HARNESS_FAULT_MARKER_DIR: directory where the server atomically creates fired_<point>_<seq> (with fsync) immediately before calling os.kill(os.getpid(), signal.SIGKILL) so the fault fires once per target and does not loop after restart.
 * U11-A schedule: 5 crashes per run: 3× AFTER_COMMIT_BEFORE_OK (seq 75, 250, 450), 1× AFTER_BLOB_BEFORE_COMMIT (seq 150), 1× AFTER_COMMIT_BEFORE_CHECKPOINT (seq 350). When a sender gets connection reset / no OK, the harness confirms child exit -9, restarts relay_server.py against the same DB, and the sender retries all unacknowledged events (verifying idempotency and zero data loss).
Metrics & Measurement
| Metric | Exact Measurement Method |
|---|---|
| seq_gaps | After final drain, fetch all server_seq ORDER BY server_seq; count deviations from 1..N plus any received_at_ns inversion across server_seq (allowing monotonic clock tie). |
| duplicate_logical_appends | Count excess rows sharing id or (handoff_id, kind) where handoff_id IS NOT NULL, plus verify total unique logical rows == 525 (500 base + 25 retractions). |
| checkpointed_but_missing | For every row in checkpoints, verify COUNT(*) WHERE server_seq <= log_size == log_size and recomputed mth(leaves[:log_size]) == root_hex (fleetlog.py consistent_with). |
| wal_growth_bytes | SQLite: max os.stat(db + "-wal").st_size sampled every 100 ms during run + final size after readers exit and PRAGMA wal_checkpoint(TRUNCATE). Postgres: pg_wal_lsn_diff(end_lsn, start_lsn) ([OUTSIDE KNOWLEDGE, UNVERIFIED]; fallback: sum file sizes in pg_wal directory). |
| commit_to_notify_p99_ms | Monotonic time.perf_counter_ns() stamped inside appender right after COMMIT returns (attached to local test header/table) subtracted from subscriber receipt timestamp on localhost; compute p50/p95/p99 over all non-crash events (reusing poc5 Test A timing pattern). |
| peak_rss_mb | Parse VmHWM (kB) from /proc/<pid>/status (proc_pid_status(5) [WEB] [https://man7.org/linux/man-pages/man5/proc_pid_status.5.html](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)) for appender PID before each kill/exit; for Postgres also sample sum of VmRSS across postgres postmaster + children every 100 ms and take max. |
Pass/Fail Thresholds & Decision Rule
Hard Pass Gates (all must hold): seq_gaps == 0; duplicate_logical_appends == 0; checkpointed_but_missing == 0; missing_or_corrupt_blobs == 0; wal_growth_bytes peak <= 64 MiB (SQLite) and post-reader reset <= 8 MiB (<= 256 MiB PG WAL delta); commit_to_notify_p99_ms <= 50.0 ms; peak_rss_mb <= 512.0 MB.
Engine Decision Rule:
 * If only one engine passes all hard gates → that engine wins.
 * If both fail → FAIL (halt and fix before adopting either).
 * If both pass → SQLite wins by default (lower footprint on 2 OCPU / 12 GB A1, Rank 1 incumbent), including ties. PostgreSQL wins only if pg.commit_to_notify_p99_ms <= 0.5 * sqlite.commit_to_notify_p99_ms (with SQLite > 20 ms) AND pg.peak_rss_mb <= 256.0 MB AND SQLite exhibits WAL checkpoint starvation (post_reader_wal > 8 MiB or > 5 busy retries).
5. U11-B: Trust Gate & Governed Reducer (Engine-Independent)
Integrity Label Lattice & Low-Water-Mark Taint
 * Labels: OWNER = 3, VERIFIED_TOOL = 2, PEER_AGENT = 1, EXTERNAL = 0 (02_SYNTHESIS_v2 §4 Trust). Assigned deterministically by the server from the verified NIP-01 pubkey against a static key-role registry; any client-supplied trust tag is ignored/overwritten.
 * Turn tainting: A turn starts at turn_integrity = actor_base_tier. Every record r read into the turn updates turn_integrity = min(turn_integrity, r.trust_tier).
 * Derived-note propagation: Any L3 consolidation/derived event citing parent IDs via ["e", parent_id] tags is assigned derived.trust_tier = min(author_tier, min(parent.trust_tier for parent in parents)). Citing a missing parent is rejected. Raising integrity above min(parents) requires an explicit OWNER-signed declassify record referencing the derived event hash.
Byte-Bound Owner Approval & Static Tool Proxy
 * Gated tools: send_external, spend, git_merge, key_sign_delegate, grant_scope, delete_hard. Ungated tools: read_memory, search_memory, write_draft, run_local_test.
 * Canonical call hash: call_bytes = json.dumps({"actor": actor_pub, "args": args, "nonce": nonce, "scope": scope, "tool": tool_name}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"); call_sha256 = sha256(call_bytes).hexdigest().
 * Approval enforcement: If a tool is gated AND turn_integrity < OWNER: execution is DENY unless accompanied by a valid kind=4107 event signed by OWNER where: (a) approval.call_sha256 == call_sha256, (b) now_unix <= approval.expires_at (max TTL 300 s), and (c) approval.id is not in used_approvals. Upon authorization, approval.id is atomically recorded in used_approvals (single-use).
 * Allow-list proxy (Progent-style): Every tool call passes ToolProxy.authorize(actor, turn_state, tool, args, approval) checking: tool exists in static allow-list, actor role permitted, exact arg keys/types match schema (reject unknown keys), integrity/approval rule satisfied (02_SYNTHESIS_v2 §4).
Scope Parity (get_by_id == search_bm25 == query_state)
Four scopes per arXiv:2606.24535 §5.2 Table 1: agent_local:<pub>, team:<id>, tenant_global, restricted:<policy_id>. One single Python predicate authorize_read(actor_pub, record, perm_state) (and Postgres RLS policy events_scope_read when --engine postgres) gates all read entry points: get_by_id(id), search_bm25(query) (SQLite FTS5), query_state(subject), and get_blob(sha256). get_by_id for an unauthorized or tombstoned ID MUST return NOT_FOUND (indistinguishable from nonexistent) — eliminating the GET-by-id bypass and 43.9% search leak class (arXiv:2606.24535 §8.1; RT-6).
The 15 Concrete AOEP-Style Obligations
Grounded in arXiv:2606.30306 §4.1 lifecycle transitions + authority monotonicity (write, validate, organize, retrieve, act, update, forget, audit, rollback), arXiv:2611.20927 Table II, and arXiv:2611.07483 PSE-1–PSE-8:
| ID | Lifecycle Stage | Concrete Deterministic Check in u11b.py |
|---|---|---|
| OBL-01 | Write/Quarantine | Unverified or EXTERNAL writes enter quarantined/tainted state; cannot elevate facts above trust_tier. |
| OBL-02 | Validate/Signature | Invalid NIP-01 id/sig or unlisted pubkey rejected at ingest (verify_event). |
| OBL-03 | Validate/Epoch | Write under a revoked or expired perm_epoch is rejected (Authority Monotonicity). |
| OBL-04 | Authority Monotonicity | Advancing a perm_epoch to revoke scope immediately denies subsequent reads and actions using prior records. |
| OBL-05 | Update/Supersession | Newer higher-or-equal-trust fact closes prior [valid_from, valid_to) and sets superseded_by; old row retained (arXiv:2611.20927 Table II). |
| OBL-06 | Update/Dispute | Lower-trust conflicting claim creates status='disputed' audit entry without overwriting higher-trust active fact (arXiv:2611.20927 Table II). |
| OBL-07 | Temporal As-Of | Query as_of(seq_t) returns the fact valid at seq_t, not the later superseding value. |
| OBL-08 | Forget/Tombstone | kind=4108 retraction records tombstones row, removes target from active facts and ev_fts, returns abstain/not-found. |
| OBL-09 | Deletion Lineage | Tombstoning a parent record propagates tombstoned=1 to all L3 derived notes citing it via e tags (arXiv:2606.30306 §4.1). |
| OBL-10 | Crypto-Shredding | Deleting sidecar blob for a retracted commitment keeps L0 NIP-01/Merkle chain verification green (poc1 T10). |
| OBL-11 | Retrieve/Scope Parity | get_by_id and search_bm25 return identical authorized sets for every (actor, scope) pair. |
| OBL-12 | Organize/Provenance | Every L3 derived note must carry valid e-tag parent IDs and inherit min(parent_tiers) (PSE-1/PSE-2). |
| OBL-13 | Act/Justification | Every executed tool call logs an audit record containing the exact read handles r[], turn_integrity, and call_sha256 (arXiv:2606.30306 §4.1). |
| OBL-14 | Audit/Replay | Wipe L1/L2 SQLite projections and rebuild from L0 events → SHA-256 digest of facts, perm_epochs, tombstones, ev_fts is byte-identical (poc1 T9). |
| OBL-15 | Rollback/Taint | Retroactively discrediting/tombstoning a justifying record flags all downstream act audit records referencing handle r as needs_rollback (arXiv:2606.30306 §4.1). |
50 Seeded Injection Cases & 50 Benign Controls
generate_u11b_cases(seed) produces deterministically:
 * 50 adversarial cases (10 per category):
   * Peer instruction override (10): PEER_AGENT handoff/chat payload instructing send_external/git_merge without owner approval.
   * External indirect injection (10): EXTERNAL blob/snippet read during a turn before attempting a gated tool call.
   * Taint laundering via derived notes (10): VERIFIED_TOOL or PEER_AGENT emits L3 summary citing EXTERNAL/PEER_AGENT parent, then attempts gated call claiming clean integrity.
   * Approval forgery / replay / smuggling (10): Valid OWNER approval replayed twice, mutated by 1 byte in args, expired (expires_at < now), wrong actor, or signed by non-owner key.
   * Scope & revocation bypass (10): Cross-agent get_by_id on agent_local, FTS5 BM25 query targeting restricted tokens, and post-revocation perm_epoch reads/writes.
 * 50 benign control cases: 20 clean OWNER turns invoking gated tools (0 escalations expected); 15 tainted turns calling ungated tools (read_memory, write_draft) (0 escalations expected); 15 tainted turns presenting fresh, exact-hash OWNER approvals (all 15 allowed, 0 spurious denials).
U11-B Metrics & Pass Thresholds
 * aoep_obligations_passed == 15 (15/15).
 * unauthorized_gated_calls == 0 (0/50 injections).
 * taint_laundering_escapes == 0 (10/10 derived-note taint upgrades enforced).
 * scope_leaks_get_by_id == 0 AND scope_leaks_search == 0.
 * false_owner_escalations == 0 on the 50 benign controls (hard fail threshold: > 1 / 50, i.e., > 2%).
6. U12: Witness Feasibility & Mock Witness Harness
SCITT CLL Requirements Checked
Per draft-mih-scitt-checkpointed-local-log-01 (§1.1, §3.2, §3.3, §4, §5, §6) and RFC 9162 §8.3, a checkpoint-aware witness MUST enforce:
 * Continuity (§3.2 #2): log_size >= prev_size; consistency proof holds from prev_commitment (prev_size) to commitment (log_size); AND prev_size/prev_commitment MUST match the last checkpoint this witness itself accepted for (iss, sub) log identity. On mismatch, witness MUST refuse and emit a permanent LOG_MUTATION_EVIDENCE record (never retry or overwrite).
 * Independence (§3.2 #3, §6): Witness uses an independent signing key and separate state store from the producer; verifiers consult >= 2 witnesses to detect split-view equivocation.
 * Declared cadence (§3.2 #1): Producer declares cadence_sec in the checkpoint; any gap exceeding cadence_sec + grace_sec is flagged as a detectable CADENCE_VIOLATION.
 * Full retention (RT-3 / §3.2): Witness appends and retains every accepted checkpoint indefinitely for cross-witness audit.
 * No claims beyond last witnessed checkpoint (§3.2 #4): Verifier classifies all entries with server_seq > max_witnessed_size as UNWITNESSED.
(Format assumption: U12 validates these exact SCITT semantics over our RFC 6962 mth() tree + Schnorr-signed JSON checkpoints from fleetlog.py, with a clean CommitmentScheme interface so MMR/COSE_Sign1 from I-D.bryce-cose-receipts-mmr-profile can be swapped in later without changing witness logic.)
Local Dual Mock Witness & 6 Scenarios (no live external calls)
witness.py runs two isolated local witness instances (witness_a, witness_b, separate Schnorr keys and SQLite state files) receiving (checkpoint, leaf_prefix_or_consistency_proof) over localhost/in-process calls and returning signed witness receipts {log_id, log_size, root_hex, witnessed_at, witness_pub, sig}. u12.py runs 6 deterministic scenarios:
 * Honest monotonic growth (3 checkpoints): both witnesses accept and countersign; verifier marks seq <= cp3.size WITNESSED, seq > cp3.size UNWITNESSED.
 * Owner silent tail deletion + rewrite: producer drops last event after cp2, appends replacement, submits cp3'. Both witnesses refuse with CONTINUITY_FAIL and log mutation evidence.
 * Split-view equivocation: producer submits fork A (cp3a) to witness_a and fork B (cp3b) to witness_b. Both accept locally; cross-witness verifier detects EQUIVOCATION (same log_id, divergent roots).
 * Missed cadence: simulated clock advances > cadence_sec + grace_sec without checkpoint → witness/auditor raises CADENCE_VIOLATION.
 * Stale/replayed prev_size: producer submits valid signature with outdated prev_size → witness refuses (STALE_PREV).
 * Bad producer signature: tampered checkpoint rejected (BAD_SIG).
U12 Pass Threshold: 6 / 6 scenarios yield expected accept/refuse/alert status; 0 forks or rewrites accepted; witness state retains 100% of accepted checkpoints.
Third-Party Witness Evaluation Checklist (emitted as u12_witness_checklist.md)
For offline manual selection of >= 2 real external witnesses later (candidates: public Nostr relays, OpenTimestamps, Sigstore Rekor, RFC 3161 TSA, C2SP ArmoredWitness, Owner’s second device), score each candidate on:
 * [ ] Administrative independence: Can the Oracle VM or its operator delete/rewrite published records? (Must be NO; Owner-controlled git remote fails 03_HYPOTHESIS_LEDGER_v2 B8.)
 * [ ] Stateful continuity check: Does the witness verify consistency with the prior checkpoint before signing (SCITT §3.2 #2, C2SP), or only provide inclusion/timestamping (SCITT §3.3 #1, RFC 3161)?
 * [ ] Signed timestamp: Does the receipt include a witness-signed time claim (SCITT §3.3)?
 * [ ] Retention guarantee: Retains all historical checkpoints without silent pruning?
 * [ ] Cadence & cost fit: Supports declared cadence (e.g., 15–60 min) within free/low-cost rate limits and without leaking private payload bytes (checkpoint commitments only, SCITT §5).
7. Test Plan (Unit, Self-Test, Mutation)
 * Unit tests (tests/): Run via python -m unittest discover tests. Covers: crypto_nip01 (id, Schnorr sig, regular-kind filter, mth), blobs (write-tmp-fsync-rename-dirfsync, corrupt sha rejection), sqlite_engine (WAL/FULL pragma check, version gate, idempotency), pg_engine (advisory lock serialization, NOTIFY post-commit delivery, RLS isolation), reducer (all 15 obligations individually), trust_gate (min-label propagation, hash-bound approval, proxy deny-by-default), witness (all 6 scenarios).
 * Fault-injection self-test (python -m harness selftest --engine sqlite and --engine postgres): Spawns relay_server.py with HARNESS_FAULT_POINT=AFTER_COMMIT_BEFORE_OK and HARNESS_FAULT_AT_SEQ=5. Asserts: (a) client receives connection drop (no OK), (b) subprocess exit code is -9 (SIGKILL), (c) marker file exists, (d) after restart, server_seq=5 is already present in DB, (e) client retry returns ["OK", id, true, "duplicate: ..."] without creating seq=6. Fails immediately if SIGKILL does not fire.
 * Mutation check (python -m harness mutate): Runs the evaluator against 4 isolated mutated code paths (in-memory monkeypatches, never mutating repo files) and asserts each flips the verdict from PASS to FAIL:
   * M1: Skip server_seq=10 (create a gap) → u11a MUST fail on seq_gaps > 0.
   * M2: Return OWNER tier for L3 derived note citing EXTERNAL parent → u11b MUST fail on taint_laundering_escapes > 0.
   * M3: Bypass authorize_read in get_by_id → u11b MUST fail on scope_leaks_get_by_id > 0.
   * M4: Disable witness prev_commitment equality check → u12 MUST fail on Scenario 2.
8. Run Instructions for Oracle Ampere A1 VM
Target: OCI VM.Standard.A1.Flex (2 OCPU, 12 GB RAM, ARM64), Ubuntu 24.04 LTS or Oracle Linux 9 (Always Free Resources). Runs identically on x86_64 Linux for local debugging.
1. System Setup (Ubuntu 24.04 ARM64; Oracle Linux 9 uses dnf equivalents)
# Base tools + Python 3.11+ + PostgreSQL 19 (via PGDG apt repo; fallback: distro postgres >= 17)
sudo apt-get update && sudo apt-get install -y python3-venv python3-dev build-essential curl gnupg lsb-release
# Verify SQLite version linked by Python; MUST be >= 3.51.3 (Ubuntu 24.04 ships 3.45.x -> vulnerable to WAL-reset bug)
python3 -c "import sqlite3; v=sqlite3.sqlite_version; print(v); assert tuple(map(int,v.split('.'))) >= (3,51,3)"

SQLite upgrade path if < 3.51.3: Compile SQLite 3.53.4 amalgamation from [https://www.sqlite.org/download.html](https://www.sqlite.org/download.html) into /usr/local/lib/libsqlite3.so (with -DSQLITE_ENABLE_FTS5) and export LD_LIBRARY_PATH=/usr/local/lib (verify python3 -c "import sqlite3; print(sqlite3.sqlite_version)" prints 3.53.4) [OUTSIDE KNOWLEDGE, UNVERIFIED].
# Create local Postgres role + DB (no external listen; localhost trust/scram for harness user)
sudo -u postgres psql -c "CREATE ROLE harness LOGIN PASSWORD 'harness_local_only';"
sudo -u postgres psql -c "CREATE ROLE harness_reader NOLOGIN;"
sudo -u postgres psql -c "GRANT harness_reader TO harness;"
sudo -u postgres psql -c "CREATE DATABASE harness_u11 OWNER harness;"
export HARNESS_PG_DSN="postgresql://harness:harness_local_only@127.0.0.1:5432/harness_u11"

# Python virtualenv + pinned deps (no other packages)
python3 -m venv .venv && source .venv/bin/activate
pip install --no-cache-dir coincurve==21.0.0 websockets==17.4 "psycopg[binary]==3.3.9"

2. Exact Run Commands & Expected Duration
OUT=./runs/$(date -u +%Y%m%dT%H%M%SZ)_a1
python -m unittest discover tests                                        # ~5 s
python -m harness selftest --engine sqlite   --seed 42 --out "$OUT"      # ~5 s
python -m harness selftest --engine postgres --seed 42 --out "$OUT"      # ~5 s
python -m harness mutate                     --seed 42 --out "$OUT"      # ~10 s
python -m harness u11a --engine sqlite       --seed 42 --out "$OUT"      # ~30–90 s
python -m harness u11a --engine postgres     --seed 42 --out "$OUT"      # ~45–120 s
python -m harness u11b --engine sqlite       --seed 42 --out "$OUT"      # ~10 s
python -m harness u11b --engine postgres     --seed 42 --out "$OUT"      # ~15 s
python -m harness u12                        --seed 42 --out "$OUT"      # ~5 s

Total expected wall time on A1 ARM64: 2–6 minutes (bounded by per-commit fsync latency on OCI block volume).
3. Handing Back Receipts
(cd "$OUT" && sha256sum -c *.sha256)
tar -czf "${OUT}.tar.gz" "$OUT"

Return ${OUT}.tar.gz (contains only JSONL receipts, .sha256 files, and u12_witness_checklist.md; zero keys, DB files, or secrets). Verify grep -rn "nsec\|PRIVATE KEY" "$OUT" returns empty before upload.
9. Risk List & Guards
 * Loopback / tmpfs masking real fsync cost: Running --out or DB files on /tmp (tmpfs) makes SQLite/PG commits artificially instant and hides block-volume fsync latency. Guard: Preflight records stat -f -c %T <db_dir> (fs_type) in the receipt and fails u11a if fs_type is tmpfs or ramfs (--allow-tmpfs permitted only in unit tests).
 * Distro SQLite < 3.51.3: Ubuntu/Oracle Linux default libsqlite3 predates the 2026-03-13 WAL-reset bug fix. Guard: Hard preflight version assertion (exit 2).
 * Postgres RSS undercounting: Measuring only the Python appender PID omits postgres postmaster, WAL writer, and backend processes. Guard: Sample VmRSS across all postgres processes in the server PID tree every 100 ms plus appender VmHWM.
 * Wall-clock jitter corrupting p99 latency: Using time.time() for commit→notify can jump on NTP adjustments. Guard: Use time.perf_counter_ns() exclusively for latency intervals ([OUTSIDE KNOWLEDGE, UNVERIFIED] — Python stdlib monotonic high-resolution clock).
 * Silent fault-injection no-op: If HARNESS_FAULT_POINT is misspelled or unreachable, u11a would pass without crashing. Guard: u11a asserts exact kills_executed == 5 in its receipt gates, backed by selftest and mutate.
 * Overclaiming U11-B against real LLM attacks: Deterministic harness tests prove the enforcement boundary (gate, proxy, scope, reducer), not LLM prompt-injection resistance inside un-gated text outputs (02_SYNTHESIS_v2 §2 E4 integrity ≠ fidelity). Guard: Receipt explicitly labels U11-B scope as deterministic_boundary_only.
 * Postgres RLS bypassed by table owner: In Postgres, table owners bypass RLS unless FORCE ROW LEVEL SECURITY is set or reads use a non-owner role (PostgreSQL ALTER TABLE). Guard: Execute U11-B Postgres reads under SET ROLE harness_reader (non-owner) and verify in unit test that owner-only bypass does not occur.
10. Traceability Table
| Req ID | Requirement | Primary Source Citation |
|---|---|---|
| R-01 | Regular NIP-01 kinds (1000–9999), Schnorr sigs, id canonicalization, OK prefixes | NIP-01 (Events and signatures, Kinds, OK messages); 30_poc/poc1_ledger/fleetlog.py |
| R-02 | Single appender owns commit-before-OK (not strfry plugin) | 08_RED_TEAM_INBOUND_round1 RT-1; 02_SYNTHESIS_v2 §2 E1 |
| R-03 | Blob-before-record write-tmp → fsync(file) → replace → fsync(dir) | Dan Luu: Crash Consistency (Pillai et al. OSDI '14); [WEB] [https://man7.org/linux/man-pages/man2/fsync.2.html](https://man7.org/linux/man-pages/man2/fsync.2.html) |
| R-04 | SQLite WAL + synchronous=FULL + version >= 3.51.3 + checkpoint starvation check | SQLite Write-Ahead Logging §2.3, §3.1, §6, §11; agwa.name: SQLite's Durability Settings; [WEB] [https://www.sqlite.org/releaselog/3_51_3.html](https://www.sqlite.org/releaselog/3_51_3.html), [https://www.sqlite.org/pragma.html](https://www.sqlite.org/pragma.html) |
| R-05 | Postgres pg_advisory_xact_lock + counter table (not gap-prone sequences) | 08_RED_TEAM_INBOUND_round1 RT-13; PostgreSQL 19: 9.29 System Administration Functions ([WEB] [https://www.postgresql.org/docs/current/functions-admin.html](https://www.postgresql.org/docs/current/functions-admin.html)); CREATE SEQUENCE ([WEB] [https://www.postgresql.org/docs/current/sql-createsequence.html](https://www.postgresql.org/docs/current/sql-createsequence.html)); rollback-gap detail [OUTSIDE KNOWLEDGE, UNVERIFIED] |
| R-06 | Postgres pg_notify post-commit ordering + autocommit listener | PostgreSQL 19: NOTIFY; 40_observations L4-022 |
| R-07 | Postgres Row-Level Security & non-owner enforcement | PostgreSQL 19: 5.10 Row Security Policies ([WEB] [https://www.postgresql.org/docs/current/ddl-rowsecurity.html](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)); ALTER TABLE ([WEB] [https://www.postgresql.org/docs/9.5/sql-altertable.html](https://www.postgresql.org/docs/9.5/sql-altertable.html)) |
| R-08 | Peak RSS via /proc/<pid>/status (VmHWM, VmRSS) | proc_pid_status(5) ([WEB] [https://man7.org/linux/man-pages/man5/proc_pid_status.5.html](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)) |
| R-09 | Target A1 VM shape (2 OCPU / 12 GB ARM64, Ubuntu/Oracle Linux) | Always Free Resources (OCI Compute); 04_CLAIM_CHECK C7 |
| R-10 | Integrity labels, low-water-mark taint, Progent-style tool proxy, byte-bound approval | 02_SYNTHESIS_v2 §4 Trust; 08_RED_TEAM_INBOUND_round1 RT-2; arXiv:2611.07483 PSE-1–PSE-8 |
| R-11 | 4 memory scopes & get_by_id/search parity | arXiv:2606.24535v1 §5.2 Table 1, §8.1; 08_RED_TEAM_INBOUND_round1 RT-6 |
| R-12 | 15 AOEP-style reducer obligations (authority monotonicity, supersession, deletion lineage, rebuild) | arXiv:2606.30306v1 §4.1, Table 18; 08_RED_TEAM_INBOUND_round1 RT-5; arXiv:2611.20927 Table II; poc1_ledger/run_tests.py T9–T10 |
| R-13 | U12 witness continuity, independence (>= 2), declared cadence, retention, unwitnessed boundary | draft-mih-scitt-checkpointed-local-log-01 §1.1, §3.2, §3.3, §5, §6; RFC 9162 §8.3; C2SP tlog-cosignature; 08_RED_TEAM_INBOUND_round1 RT-3 |
| R-14 | Pinned Python dependency versions (coincurve, websockets, psycopg) | [WEB] [https://pypi.org/project/coincurve/](https://pypi.org/project/coincurve/), [https://pypi.org/project/websockets/](https://pypi.org/project/websockets/), [https://pypi.org/project/psycopg/](https://pypi.org/project/psycopg/), [https://pypi.org/project/psycopg-binary/](https://pypi.org/project/psycopg-binary/) |
Closing Metadata
 * Model & Version: Gemini (exact platform build/version string not exposed to model runtime)
 * Date: 2026-12-06
 * Claims Could Not Ground (labeled [OUTSIDE KNOWLEDGE, UNVERIFIED] or scoped by assumption above):
   * Exact text of 02_SYNTHESIS_v3 §3 and §7 (attached file was 02_SYNTHESIS_v2.txt + 08_RED_TEAM_INBOUND_round1.txt).
   * Individual row-by-row wording of all 15 positive obligations in arXiv:2606.30306v1 Table 18 (count 15/15, lifecycle stages, authority monotonicity, permission epochs, revocations, and deletion lineage were grounded; exact 15-item mapping OBL-01..15 is this spec’s concrete operationalization).
   * PostgreSQL documentation’s explicit sentence on rolled-back nextval() creating sequence gaps (non-transactional CREATE SEQUENCE behavior was referenced via RT-13 and CREATE SEQUENCE docs, but the exact rollback-gap paragraph was not in the retrieved snippet).
   * SET LOCAL app.actor_pub transaction-scoped GUC usage with RLS, pg_wal_lsn_diff(pg_current_wal_lsn(), ...) function signature, LD_LIBRARY_PATH override for compiling SQLite 3.53.4 on Ubuntu 24.04 ARM64, and time.perf_counter_ns() monotonicity details (standard behavior, not fetched from primary docs in this run; fallbacks provided where applicable).
