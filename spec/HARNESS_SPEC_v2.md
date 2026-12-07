# HARNESS_SPEC_v2 — U11-A / U11-B / U12 experiment harness

Status: build-ready spec. Supersedes v1 (Gemini). Date: 2026-12-06. Implementer: Claude. Reviewer: Codex. Run target: OCI A1 (arm64).
Change markers `[v2: Fxx]` refer to `spec/SPEC_REDTEAM.md`. Source keys (e.g. [SQ-WAL]) are defined in SPEC_REDTEAM §D. Claims without a source carry `[OUTSIDE KNOWLEDGE, UNVERIFIED]`. **Code decides every gate; no model judges any result.** If a value is labelled ARBITRARY, that is a choice made here, not a finding.

## 1. Goals and non-goals

**U11-A, storage and ordering.** Decide between the SQLite WAL single appender (SYNTHESIS §3 Rank 1) and the Postgres appender (advisory xact lock + counter row + NOTIFY; Rank 2) on the round-2 §G workload: 1,000 writes, with 10% retries, 10% crashes and 10% retractions, while 4 readers hold 60 s snapshots [v2: F05]. Correctness gates are zero-tolerance. Resource bounds are sourced or explicitly labelled [v2: F09].
**U11-B, trust gate (engine-independent).** Turn tainting, derived-note minimum labels, byte-bound single-use owner approvals, a static tool proxy, read-scope parity, and 15 reducer obligations mapped to the named checks in AOEP §9.3 [v2: F19].
**U12, witness logic.** Implement RFC 9162 consistency proofs and a two-witness simulation of SCITT CLL §3.2 semantics. The mocks are producer-operated, so they confer **no witnessed status** ([SCITT] §3.2(3), §3.4). Every mock receipt carries `status:"replica_mock"` [v2: F21].

**Non-goals.** U1–U7, U9, U10; production strfry; multi-host replication; COSE/MMR format conformance (CLL §3.1 requires peak-list COSE, so only the semantics are tested here). **The SIGKILL phase tests application-crash safety, not power-loss durability**: with synchronous=NORMAL, SQLite loses commits only on power failure or hard reset ([SQ-WAL] §2.3). Durability is covered only by the optional §4.5 P-phase [v2: F06].

## 2. Platform, dependencies, repo, CLI, receipts

### 2.1 Platform [v2: F15]
Ubuntu 24.04 LTS arm64 on VM.Standard.A1.Flex (2 OCPU / 12 GB), with the system Python 3.12. Reasons: Ubuntu 26.04 ships Python 3.14, and coincurve 21.0.0 has no cp314 wheel ([PYPI], [UBU-PKG]); OL9 ships Python 3.9 ([OL9]). Preflight exits 2 if Python is below 3.11 or at 3.14 or above. Developers may debug on x86_64 Linux; receipts record `arch`. The harness refuses to run as uid 0 [v2: F29].

Pinned Python dependencies, the only ones allowed:
`coincurve==21.0.0` (aarch64 cp39–313), `websockets==17.4` (requires Python ≥ 3.11), `psycopg[binary]==3.3.9` (psycopg-binary aarch64 cp310–315) ([PYPI]). Everything else uses the stdlib. `requirements.txt` MAY add `--hash` lines taken from PyPI JSON [OUTSIDE KNOWLEDGE, UNVERIFIED: pip hash mode].

### 2.2 SQLite [v2: F14]
Ubuntu 24.04's libsqlite3 is 3.45.1, below the fix ([UBU-PKG]). `sqlite_ok(v)` accepts a version only on a branch carrying the WAL-reset fix: v ≥ 3.51.3 with v ≠ 3.52.0 (withdrawn, [SQ-NEWS]), or 3.50.7 ≤ v < 3.51.0, or 3.44.6 ≤ v < 3.45.0 (backports, [SQ-WAL] §11). Target: **3.53.4** (released 2026-07-24, [SQ-CHRON]). Newer patches 3.53.6/3.53.7 exist; choosing one is open question C9.
Preflight, all required (exit 2 on failure):
1. `sqlite_ok(sqlite3.sqlite_version)`.
2. The loaded library path, read from `/proc/self/maps` (the line containing `libsqlite3`), is recorded and equals the expected path.
3. `CREATE VIRTUAL TABLE t USING fts5(x)` succeeds on `:memory:`.
4. `PRAGMA compile_options` is stored in full in the receipt.

Path A (default; needs sqlite.org approved as a download host, open question C3): build the sqlite.org autoconf tarball with FTS5 enabled into `$HOME/.local/sqlite-3.53.4`, then `export LD_LIBRARY_PATH=$HOME/.local/sqlite-3.53.4/lib`. Before using it, check that `readelf -d` shows SONAME `libsqlite3.so.0` and that `ldd` of CPython's `_sqlite3` module lists `libsqlite3.so.0` [OUTSIDE KNOWLEDGE, UNVERIFIED that both hold; checks 1–2 catch failure].
Path B (registry-only; changes the dependency rule, needs owner approval): `apsw==3.53.4.0` (manylinux_2_28 aarch64 cp312 wheel verified on [PYPI]) behind the `harness/sqlitedb.py` adapter. APSW is not DB-API ([APSW-CMP]).

### 2.3 PostgreSQL [v2: F15, F16]
Install PostgreSQL 19 from PGDG (noble, arm64 supported, versions 13–19 offered; [PGDG]). PG 19 was released 2026-11-19 ([PG-ADMIN] header). Binaries come from `HARNESS_PG_BIN` (default `/usr/lib/postgresql/19/bin`) [OUTSIDE KNOWLEDGE, UNVERIFIED path].
Each repetition gets a **private cluster**: `initdb -D <rep>/pgdata`, then `pg_ctl start -w -o "-c listen_addresses='' -c unix_socket_directories=<rep>/sock -c fsync=on -c synchronous_commit=on -c full_page_writes=on"`. The socket directory is mode 0700 and `pg_hba` allows `local all all trust`. That means no TCP, no password, no sudo and no port collisions [OUTSIDE KNOWLEDGE, UNVERIFIED: initdb runs as the invoking non-root user]. Roles: `harness_owner` (NOSUPERUSER, owns all tables) and `harness_reader` (NOLOGIN, NOBYPASSRLS, SELECT only), with `GRANT harness_reader TO harness_owner`. After the receipt is written: `pg_ctl stop -m fast`, then `rm -rf <rep>`, unless `--keep`.

### 2.4 Repo layout and CLI [v2: F04]
```
harness/ __main__.py config.py preflight.py receipt.py stats.py
  nip01.py        # reused fleetlog: canon,event_id,verify_event + deterministic signer [F25]
  merkle.py       # reused leaf_hash,node_hash,mth + RFC 9162 proofs [F21]
  sqlitedb.py     # sqlite3/apsw adapter, writer thread [F30]
  pgcluster.py    # initdb/start/stop/immediate-stop/PSS tree [F16]
  schema.py engines/{base,sqlite_engine,pg_engine}.py
  relay_server.py # appender subprocess, fault hooks, READY line
  client.py       # sender w/ outbox; subscriber.py (separate process)
  faults.py reducer.py trust_gate.py witness.py decide.py
  experiments/{u11a,u11b,u12}.py selftest.py mutate.py powerloss.py
tests/ (unittest)   requirements.txt   RUN.sh
```
`python -m harness {preflight|selftest|mutate|u11a|u11b|u12|decide|bundle|powerloss} [--engine sqlite|postgres|both] [--seed N] [--reps R] [--out DIR] [--quick] [--keep]`
- `u11a` defaults to `--engine both --reps 5 --seed 42` and interleaves repetitions as S,P,P,S,S,P,P,S,S,P (ABBA).
- `u11b` runs both engines.
- `decide --in DIR` reads the receipts, checks their SHA-256 sidecars and `config_sha256`, and writes `decision.jsonl`. It fails if any receipt is missing or the config hashes disagree.
- `--quick` (1 repetition, 200 writes) writes `valid_for_decision=false`.
- Exit codes: 0 PASS, 1 FAIL, 2 preflight or environment error, 3 timeout.

### 2.5 Receipt [v2: F22]
Each run writes `<out>/<exp>_<engine>_seed<N>_rep<k>_<utcts>.jsonl` (one record per phase plus a summary) and `.sha256`. Summary fields:
- `schema_version`, `experiment`, `engine`, `seed`, `rep`, `valid_for_decision`
- `git_commit`, `git_dirty`, `harness_files_sha256{}`, `config_sha256`
- `started_utc`, `duration_s`, `phase_timeouts`
- `python`: `sys.version`, `platform.platform()`, `pip_freeze`
- `sqlite`: version, lib_path, compile_options[], journal_mode, synchronous
- `postgres`: `version()`, and `SHOW` for fsync, synchronous_commit, full_page_writes, wal_sync_method, shared_buffers, max_wal_size, checkpoint_timeout
- `hardware`: arch, cpu model (`/proc/cpuinfo`), cpu_count, mem_total_mb, kernel (`uname -r`); for every data directory: `fs_type`, mount options (`/proc/self/mountinfo`), and block device (`lsblk -o NAME,TYPE,ROTA,MODEL,TRAN`)
- `volume_type`: owner-entered through `HARNESS_VOLUME_TYPE` (open question C5)
- `workload_counts`, `fault_plan_sha256`, `faults{planned,fired,by_class}`
- `metrics`, `raw_samples_file` (latency samples, PSS series, WAL series), `per_event_ledger_file` (id, author, seq, server_seq, attempts, final OK)
- `thresholds{value,label:SOURCED|ARBITRARY,source}`, `gates{name:{value,pass}}`, `verdict`, `failed_gates[]`

Keys, DB files and blobs are never written to the output directory.

## 3. Record format and appender contract

### 3.1 Kinds
Regular kinds only; any other kind is rejected with `["OK",id,false,"invalid: non-regular kind"]` ([NIP01] kinds).
4100 task.offer · 4101 task.request · 4102 task.ack · 4103 task.result · 4104 review · 4105 decision · 4106 fact · 4107 owner.approval · 4108 retraction · 4109 perm.epoch · **4110 act.audit · 4111 approval.request** [v2: F18].

### 3.2 Tags, content, canonical form [v2: F01, F24, F25]
- Required tags: `["seq","<n>"]`, `["prev","<id>"]` (absent only when seq = 1), `["scope","<scope>"]`.
- Optional tags: `e` (parent or target; repeatable), `p`, `t`, `s`, **`h` = thread id**, `["art","<sha256>"]`.
- Multi-letter tags are allowed by NIP-01 but are not indexed or filterable there. Here they are private to the appender ([NIP01] tags).
- Content is canonical JSON (`sort_keys`, `separators=(",",":")`, `ensure_ascii=False`) with `schema_version:"1.1"` and `type`. An optional `handoff_id` (string, ≤ 128 chars) is the **idempotency key**, as in PoC-1 (`run_tests.py` L23–26).
- Event ids use fleetlog `canon()`/`event_id()`. The payload generator and the validator reject content or tags containing C0 control characters other than `\n` and `\t`, because `json.dumps` escapes those as `\uXXXX` and NIP-01 includes them verbatim ([NIP01] serialization).
- Signing: `sk.sign_schnorr(id_bytes, aux_randomness=sha256(seed_bytes + id_bytes))`, because the default `b""` draws `os.urandom` ([CC-SRC]). `created_at = T0 + ordinal`, with `T0 = 1_765_000_000` (as in PoC-1).
- Identities: 8 seeded worker authors (`cipher, grokbot, codex, neon, duet, gemini, chatgpt, claude`), plus `owner`, `tool_web` (EXTERNAL), `tool_ci` (VERIFIED_TOOL), `gate` (signs 4111), `logkey` (checkpoints), and one non-allowlisted `mallory`. Keys come from `sha256(seed‖name)`.

### 3.3 Idempotency [v2: F01]
Dedupe key 1 is the exact `id`. Dedupe key 2 is `(pubkey, handoff_id)` when `handoff_id` is present. **It never crosses authors and never uses `h`.**

### 3.4 Appender algorithm (one logical write) [v2: F02, F03]
1. Parse and size-check. Then: valid NIP-01 id and signature (`verify_event`), pubkey on the allowlist (else `restricted:`), regular kind, the required tags present, scope well-formed.
2. If `id` exists: `OK true "duplicate: already have this event"`.
3. If `(pubkey, handoff_id)` exists: `OK true "duplicate: handoff_id committed as <orig_id> seq=<server_seq>"`.
4. Per-author continuity against the stored head `(head_seq, head_id)`. If no head exists: require seq = 1 and no prev. Otherwise:
   - seq == head_seq+1 and prev == head_id: continue.
   - seq ≤ head_seq: `(pubkey, seq)` holds a different id, so insert an `equivocation_evidence` row and return `OK false "invalid: author seq conflict"`.
   - seq > head_seq+1: `OK false "invalid: author seq gap"`.
5. If an `art` tag is present: the blob file exists and its SHA-256 matches, else `OK false "invalid: missing or corrupt artifact"`.
6. One durable transaction: assign the gapless `server_seq`; stamp `received_at_ns` (`time_ns`) and `recv_mono_ns` (CLOCK_MONOTONIC; realtime inversions are reported, not gated) [v2: F27]; insert the event, its tags, the reducer (L1) updates and the search row; COMMIT.
7. Record `t_commit_mono_ns` right after COMMIT returns. Then fan out (§4.2), produce any due checkpoint (§3.8), and only then send `OK true ""`.

### 3.5 Client rules [v2: F02]
- Before sending, each signed event is appended to the client's outbox file and the file is fsynced.
- The local head `(seq, prev)` advances only on `OK true` for a new commit or a `duplicate:` reply naming that same event.
- On no reply (connection drop or timeout), resend the **same bytes**.
- A "re-signed retry" reuses the original `(seq, prev, handoff_id)` and changes only `created_at`, so it has a different id.
- On `OK false`, the event is abandoned and the next event reuses its `(seq, prev)`.
- At most one event per author is in flight. Each sender coroutine owns exactly one author.

### 3.6 Blobs [v2: F23]
- The client sends `["BLOB", sha256hex, base64]`. The server decodes it, checks the hash, writes `<data>/artifacts/sha256/<hex>.tmp.<pid>`, flushes, fsyncs the file, renames it into place, opens the directory and fsyncs that too ([FSYNC]), then replies `["BLOB_OK", sha]`. An existing correct file is a no-op.
- Startup deletes `*.tmp.*` files.
- websockets `serve(..., max_size=8 MiB, compression=None)`. The defaults are 1 MiB and deflate ([WS]).
- Blob sizes are seeded in the range 1 KiB to 1 MiB.

### 3.7 Schemas
**SQLite** (L0 + L1 + L2), with PRAGMAs `journal_mode=WAL; synchronous=FULL; busy_timeout=5000; foreign_keys=ON; wal_autocheckpoint=1000; journal_size_limit=67108864`. FULL syncs the WAL on every commit ([SQ-WAL] §2.3).
```sql
CREATE TABLE events(server_seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
 pubkey TEXT NOT NULL, author_seq INTEGER NOT NULL, prev_id TEXT,
 kind INTEGER NOT NULL CHECK(kind>=1000 AND kind<10000), created_at INTEGER NOT NULL,
 received_at_ns INTEGER NOT NULL, recv_mono_ns INTEGER NOT NULL, scope TEXT NOT NULL,
 thread_h TEXT, handoff_id TEXT, artifact_sha TEXT, trust_tier INTEGER NOT NULL,
 raw_json TEXT NOT NULL, UNIQUE(pubkey,author_seq));
CREATE UNIQUE INDEX ux_handoff ON events(pubkey,handoff_id) WHERE handoff_id IS NOT NULL;
CREATE TABLE tags(server_seq INTEGER NOT NULL REFERENCES events(server_seq), k TEXT NOT NULL, v TEXT NOT NULL);
CREATE INDEX ix_tags ON tags(k,v,server_seq);
CREATE TABLE author_heads(pubkey TEXT PRIMARY KEY, head_seq INTEGER NOT NULL, head_id TEXT NOT NULL);
CREATE TABLE equivocation_evidence(pubkey TEXT, author_seq INTEGER, stored_id TEXT, offered_raw TEXT, at_seq INTEGER);
CREATE TABLE checkpoints(log_size INTEGER PRIMARY KEY, root_hex TEXT NOT NULL, prev_size INTEGER NOT NULL,
 prev_root_hex TEXT NOT NULL, issued_at INTEGER NOT NULL, cadence_sec INTEGER NOT NULL, body_json TEXT NOT NULL, sig_hex TEXT NOT NULL);
CREATE TABLE facts(subject TEXT, val TEXT, valid_from_seq INTEGER, valid_to_seq INTEGER, recorded_seq INTEGER,
 superseded_by INTEGER, status TEXT, scope TEXT, trust_tier INTEGER, tombstoned INTEGER DEFAULT 0, PRIMARY KEY(subject,recorded_seq));
CREATE TABLE perm_epochs(actor_pub TEXT, scope TEXT, epoch INTEGER, granted INTEGER, recorded_seq INTEGER, PRIMARY KEY(actor_pub,scope,epoch));
CREATE TABLE tombstones(target_id TEXT PRIMARY KEY, tombstone_seq INTEGER, reason TEXT);
CREATE TABLE derived_parents(child_id TEXT, parent_id TEXT, PRIMARY KEY(child_id,parent_id));
CREATE TABLE approval_requests(request_id TEXT PRIMARY KEY, call_sha256 TEXT, nonce TEXT, issued_at INTEGER, turn_id TEXT);
CREATE TABLE used_approvals(approval_id TEXT PRIMARY KEY, call_sha256 TEXT, audit_id TEXT);
CREATE TABLE act_audit(audit_id TEXT PRIMARY KEY, turn_id TEXT, tool TEXT, call_sha256 TEXT, reads_json TEXT, turn_integrity INTEGER, needs_rollback INTEGER DEFAULT 0);
CREATE VIRTUAL TABLE ev_fts USING fts5(event_id UNINDEXED, scope UNINDEXED, content);
```
Every L1/L2 table is a pure function of `events` in `server_seq` order (§5.5 OBL-15).

**Postgres.** The same columns (BIGINT/JSONB), plus:
```sql
CREATE TABLE seq_counter(id SMALLINT PRIMARY KEY CHECK(id=1), next_seq BIGINT NOT NULL); INSERT INTO seq_counter VALUES(1,0);
ALTER TABLE events ADD COLUMN fts tsvector GENERATED ALWAYS AS (to_tsvector('simple', raw_json->>'content')) STORED;
CREATE INDEX ix_fts ON events USING gin(fts);
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
CREATE POLICY events_read ON events FOR SELECT TO harness_reader USING (
  coalesce(current_setting('app.actor_pub', true),'') <> ''
  AND NOT EXISTS (SELECT 1 FROM tombstones t WHERE t.target_id = events.id)
  AND ( scope='tenant_global' OR scope='agent_local:'||current_setting('app.actor_pub', true)
     OR EXISTS (SELECT 1 FROM perm_epochs pe WHERE pe.actor_pub=current_setting('app.actor_pub', true)
          AND pe.scope=events.scope AND pe.granted=1
          AND pe.epoch=(SELECT max(epoch) FROM perm_epochs p2 WHERE p2.actor_pub=pe.actor_pub AND p2.scope=pe.scope))));
```
- Reads run inside an explicit transaction: `SET LOCAL ROLE harness_reader; SELECT set_config('app.actor_pub',$1,true);`, then an assertion that `current_setting('app.actor_pub')` equals `$1`, then the query. SET LOCAL outside a block has no effect ([PG-SET]); `set_config` with `is_local=true` applies only to the transaction ([PG-ADMIN]) [v2: F17].
- The owner bypasses RLS unless FORCE is set ([PG-RLS]). A unit test asserts that bypass, and that `harness_reader` is filtered.
- **Trust boundary:** any session can set two-part GUCs ([PG-CUSTOM]). RLS here is defence in depth for the harness's own query paths, not authentication.
- `restricted:<policy>` scopes are readable only through an explicit grant in `perm_epochs`.

### 3.8 Merkle leaves and checkpoints (shared by U11-A and U12) [v2: F21]
- `leaf_i = leaf_hash(bytes.fromhex(id))` in `server_seq` order. The root is fleetlog `mth()` ([RFC9162] §2.1.1).
- Checkpoint body (canonical JSON):
  `{"kind":"cll-sim-checkpoint","log_id":<logkey pub>,"log_size","root_hex","prev_size","prev_root_hex","issued_at","cadence_sec"}`
- `sig = schnorr(sha256(body))`. For the first checkpoint, `prev_size=0` and `prev_root_hex=""`.
- U11-A makes a checkpoint at every `server_seq % 50 == 0`. At startup the appender creates any missing multiple-of-50 checkpoints, in order (catch-up), before printing READY [v2: F13].

## 4. U11-A: storage and ordering

### 4.1 Process topology
The harness (orchestrator, senders, readers) starts `relay_server.py` and `subscriber.py` as separate processes. Postgres runs its own private cluster. The appender listens on 127.0.0.1 port 0 and prints `READY <port> <pid>` after recovery and catch-up.

### 4.2 Engines
- **SQLite** [v2: F30]: one writer thread owns the only write connection and runs `BEGIN IMMEDIATE` … `COMMIT` per event, assigning `server_seq = MAX+1` (single writer). After COMMIT it pushes `(server_seq, id)` to the asyncio loop with `call_soon_threadsafe`. Each reader uses its own read-only connection on its own thread.
- **Postgres** [v2: F08]: W = 4 `AsyncConnection` writers (a stdlib `asyncio.Queue` of free connections; no pool package). Per event:
  1. `BEGIN`
  2. `SELECT pg_advisory_xact_lock(4100)` (waits; held to the end of the transaction, [PG-ADMIN] §9.29.10)
  3. the idempotency and continuity checks
  4. `UPDATE seq_counter SET next_seq=next_seq+1 RETURNING next_seq`
  5. the inserts
  6. `SELECT pg_notify('fleet', server_seq||':'||id)`
  7. `COMMIT`

  A sequence is not used: its values are not rolled back and cannot be gapless ([PG-SEQ]). Notifications are delivered only on commit and in commit order, with payloads under 8000 B ([PG-NOTIFY]).
- **Postgres fanout:** a dedicated `autocommit=True` listener runs `LISTEN fleet` and `async for n in conn.notifies()` ([PSY-API]; LISTEN takes effect at commit, [PG-LISTEN]). The fanout source is the notification, not the writer's own commit return.

### 4.3 Workload (seeded; round-2 §G) [v2: F05]
Totals over 1,000 submissions (`--quick` scales everything to 20%):
- **800** unique events across kinds 4100–4106, 4109. Of these, 80 carry a blob.
- **100** retries: 50 exact resends and 50 re-signed retries (§3.5).
- **100** retractions (4108) of earlier targets, chosen from the seed.

Every unique event carries a `handoff_id`, so re-signed retries dedupe through §3.3. Eight sender coroutines, one author each, send unpaced.
Readers: 4 reader tasks, each repeatedly opening a snapshot and holding it **60 s**, started at offsets 0, 15, 30 and 45 s. They keep cycling until the write phase ends, so at least one snapshot is always open. SQLite: `BEGIN; SELECT count(*) FROM events;` then hold. Postgres: `BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT count(*) …;` then hold.

### 4.4 Separate probes (no faults)
- **Starvation probe:** 4 staggered 60 s readers for 180 s while one writer commits 20 events/s (ARBITRARY rate). Then all readers are released and `PRAGMA wal_checkpoint(TRUNCATE)` runs. Its first result column is busy = 1 if the checkpoint was blocked; TRUNCATE empties the WAL file to 0 bytes on success ([SQ-PRAGMA]). Starvation itself is described in [SQ-WAL] §6. Postgres runs the same probe and reports `pg_wal_lsn_diff(pg_current_wal_lsn(), start)` ([PG-ADMIN]) plus `n_dead_tup` and the size of `seq_counter` [v2: F26].
- **Throughput probe (answers SYNTHESIS U8):** 2,000 events, one event per transaction, no readers, reporting fsync'd appends/s. Two modes: 1 sender, and 8 senders. Report only.

### 4.5 Fault plan [v2: F06, F13]
`faults.plan(seed)` picks target **event ids** and writes `fault_plan.json`: `{event_id, point}`. The server receives its path through `HARNESS_FAULT_PLAN`. Before firing, the server creates `fired_<point>_<id>` with `O_CREAT|O_EXCL`, fsyncs it and its directory, writes a final PSS sample into it, and then calls `os.kill(getpid(), SIGKILL)`. An existing marker means the fault never fires again.

| Class | Count (SQLite / PG) | Where | Expected after restart and retry |
|---|---|---|---|
| AFTER_COMMIT_BEFORE_OK | 60 / 50 | after COMMIT, before fanout and OK | row present; retry → `duplicate:`; subscriber gets it via catch-up |
| MID_TXN | 10 / 10 | after inserts, before COMMIT | row absent; retry commits with the **same** next server_seq (no gap) |
| AFTER_BLOB_BEFORE_COMMIT | 8 / 8 | blob is durable, event not yet begun | blob present, event absent; retry commits |
| DURING_BLOB_WRITE | 5 / 5 | after a partial tmp write | tmp deleted at startup; client re-uploads |
| AFTER_COMMIT_BEFORE_CHECKPOINT | 5 / 5 | at seq%50==0, before the checkpoint | catch-up creates the checkpoint |
| CLIENT_KILL | 7 / 7 | sender subprocess killed after send, before OK | the restarted sender replays its outbox; no duplicate |
| CHECKPOINT_SIGN_FAIL | 5 / 5 | signing raises (no kill) | no checkpoint row written; retried at the next commit; `checkpoint_lag_max` reported |
| PG_IMMEDIATE_STOP | 0 / 10 | after COMMIT: harness runs `pg_ctl stop -m immediate` (crash recovery at restart, [PG-CTL]) | same as AFTER_COMMIT_BEFORE_OK |

That is 95 crash faults plus 5 signing failures, or 100 faults per engine, matching round-2 §G's 10%.
Restart protocol:
- The harness `wait()`s for the child, records `returncode`, which must equal `-9` ([PY-SUBP]), and records the downtime.
- It restarts the processes and waits up to 30 s for READY; a missed READY means FAIL with reason `restart_timeout`.
- Senders retry with a fixed backoff of 0.1, 0.2, 0.4, 0.8, then 1.6 s until READY.
- The subscriber reconnects and resumes from its cursor.

**P-phase (optional, owner-approved, `powerloss --i-understand-this-reboots`):** a sender writes for 60 s; after each `OK true` the client logs the id to an fsynced file; then the harness writes `b` to `/proc/sysrq-trigger`, which reboots immediately without sync ([SYSRQ], needs sudo). After the reboot, `powerloss --verify` checks that every logged id is present. That is the only durability test.

### 4.6 Measurement [v2: F03, F07, F12]
- **Subscriber:** a separate process. It sends `["REQ","all",{"fleet_since_seq":<cursor>}]`. `fleet_since_seq` is a private filter key, needed because NIP-01 `since` is by `created_at`. The relay sends stored events with `server_seq > cursor` in order, then live events. Frames are extended as `["EVENT",sub,event,{"server_seq":n}]` (private). For each frame the subscriber records `(id, server_seq, t_recv_mono_ns)`.
- **Clocks:** every timestamp is `time.clock_gettime_ns(time.CLOCK_MONOTONIC)`, which is system-wide ([CLOCK]). The relay appends `(server_seq, id, t_commit_mono_ns)` to `commit_times.jsonl`; rows lost in a crash drop that event from the latency sample. **e2e latency = t_recv − t_commit**, taken from live frames only (not catch-up). Both engines are measured on the same websocket path. Components (`commit→fanout-source`, `fanout→ws.send`) are reported but not gated.
- **Memory:** every 250 ms, sum `Pss` from `/proc/<pid>/smaps_rollup` over the relay plus, for Postgres, every process whose parent chain leads to the postmaster ([K-PROC]). Peak = the maximum of that sum.
- **WAL:** SQLite `-wal` file size every 250 ms.

| Metric | Definition |
|---|---|
| seq_gaps | `server_seq` values that differ from 1..N |
| duplicate_logical_appends | rows beyond one per `id` and per `(pubkey, handoff_id)` |
| unique_rows_expected | computed from the generated trace (not hard-coded); must equal `count(*)` |
| acked_but_missing | ids the client received `OK true` for that are absent at the end |
| checkpointed_but_missing | for each checkpoint: `count(server_seq ≤ log_size) == log_size`, the recomputed `mth` equals `root_hex`, and the signature is valid |
| subscriber_missing | committed ids never delivered after final catch-up |
| delivery_order_inversions | live frames whose server_seq is below one already seen on the same connection |
| chain_violations | a stored event whose (seq, prev) breaks its author's chain |
| blobs_bad | `art` references that are missing or have the wrong hash (excluding deliberately shredded ones) |
| faults_fired / faults_planned | per class; every kill's return code is −9 |
| e2e_p99_ms, peak_pss_mb, wal_peak_bytes, wal_post_release_bytes, wal_growth_bytes_per_event, truncate_busy, appends_per_s | as above |

### 4.7 Gates, bounds and statistics [v2: F09, F11]
**Stage 1, correctness (zero tolerance, every repetition):** `seq_gaps`, `duplicate_logical_appends`, `acked_but_missing`, `checkpointed_but_missing`, `subscriber_missing`, `delivery_order_inversions`, `chain_violations`, `blobs_bad` all == 0; `count(*) == unique_rows_expected`; `faults_fired == faults_planned`; no phase timeout.
**Stage 2, bounds:**

| Bound | Value | Label |
|---|---|---|
| e2e p99 (pooled, upper 95% bound) | ≤ 50 ms | SOURCED to round-2 §G; ARBITRARY relative to fleet needs (wake budget is seconds: SYNTHESIS §1.6, E2) |
| peak PSS (server side) | ≤ 2048 MB | SOURCED (round-2 §G; SYNTHESIS §7 U11-A) |
| SQLite WAL recovers after starvation probe | `truncate_busy == 0` and `wal_post_release_bytes == 0` | SOURCED ([SQ-PRAGMA] TRUNCATE; [SQ-WAL] §6) |
| SQLite WAL peak in main run | ≤ 64 MiB | ARBITRARY (report the growth slope as well) |

**Statistics:**
- 5 repetitions per engine, seeds 42–46, ABBA order.
- The first 50 committed events of each repetition are excluded from latency.
- p99 = nearest rank, `x[ceil(0.99·n)]` over the pooled sorted sample.
- Upper 95% bound = `x[u]`, where `u` is the smallest index with `P(Binomial(n, 0.99) ≤ u−1) ≥ 0.975`, computed with stdlib `math.comb` or a normal approximation for n > 1000. If u > n, the bound is reported as `insufficient_n` and Stage 2 fails.
- Per-repetition p99 min, median and max are reported.
- Stage 1 must hold in **all** repetitions. Stage 2 uses pooled values.

**Sensitivity sweep, computed by `decide`:** e2e {25, 50, 100, 250 ms} × PSS {512, 1024, 2048 MB} × WAL peak {16, 64, 256 MiB}. If the decision changes anywhere in the sweep, it is labelled `THRESHOLD_SENSITIVE`.

### 4.8 Decision rule, executed by `decide` [v2: F04, F10]
1. If exactly one engine passes Stage 1 and Stage 2, it wins: `DECIDED_BY_EVIDENCE`.
2. If neither passes, the result is `NO_DECISION`, and the failed gates are listed.
3. If both pass, the decision reads `HARNESS_REQ_MULTI_WRITER` (open question C1), whose value is recorded in `decision.jsonl`:
   - `true` → **Postgres**, `DECIDED_BY_REQUIREMENT`. SYNTHESIS §3: Rank 2 applies if a second concurrent writer appears.
   - `false` or unset → **SQLite**, `DECIDED_BY_PRIOR`, with the reason "one fewer daemon; Rank 1 incumbent". The receipt states that this is a prior, not a measured advantage.

The output also carries the sweep label and per-metric margins. Nothing else changes the result.

## 5. U11-B: trust gate and governed reducer

### 5.1 Labels
OWNER 3, VERIFIED_TOOL 2, PEER_AGENT 1, EXTERNAL 0 (SYNTHESIS §4). They come from a static registry keyed by pubkey; any client-supplied `trust` tag is ignored. Stored `trust_tier` = `registry_tier(author)` for ordinary events, and for events with `e` parents of type derived (`content.type ∈ {summary, consolidation, derived}`) it is `min(registry_tier, min(parent tiers))`. A derived note with a missing parent is rejected. Raising a tier needs an OWNER-signed `declassify` 4106 that cites the derived event [v2: F18].

### 5.2 Turn model
`Turn(turn_id, actor_pub, base_tier, reads=[], integrity=base_tier)`.
- Every read API (`get_by_id`, `search`, `query_state`, `get_blob`) takes a turn. For every record it **returns** (search hits included), it appends `(id, server_seq, tier)` to `reads` and sets `integrity = min(integrity, tier)`.
- A turn ends when `close()` is called. Turns do not persist.
- Time comes from an injected `Clock`: `FakeClock` in U11-B, starting at `T0` and advanced explicitly.

### 5.3 Approval flow
- Gated tools: `send_external, spend, git_merge, key_sign_delegate, grant_scope, delete_hard`. Ungated: `read_memory, search_memory, write_draft, run_local_test`.
- `call_bytes` = canonical JSON of `{actor, args, nonce, request_id, scope, tool}`; `call_sha256 = sha256(call_bytes)`.
- If a gated tool is called while `integrity < OWNER`, the proxy returns `NEEDS_APPROVAL`. It then commits a 4111 `approval.request` signed by `gate`, containing `{request_id, call_sha256, nonce, issued_at, raw_call_bytes_b64}`, where `nonce = sha256(seed‖request_counter)[:32]`.
- The owner approves by signing a 4107 with `["e", request_event_id]` and content `{call_sha256, nonce, expires_at}`.
- `authorize` returns ALLOW only if every check passes:
  - the 4107 is committed and signed by an OWNER-role key
  - its `e` tag names a pending request
  - `call_sha256` and `nonce` match that request exactly
  - `clock.now() ≤ expires_at ≤ issued_at + 300` (300 s TTL is ARBITRARY; open question C7)
  - in the **same transaction**, `INSERT INTO used_approvals` succeeds (a primary-key conflict means DENY `replayed`) and the 4110 `act.audit` event `{turn_id, tool, call_sha256, reads[], integrity, approval_id}` is committed.
- Every executed call, gated or not, gets a 4110 record.
- The proxy also enforces the static allow-list, the actor's role, an exact argument schema (unknown keys rejected) and deny by default.

### 5.4 Read-scope parity
- Scopes: `agent_local:<pub>`, `team:<id>`, `tenant_global`, `restricted:<policy>` ([SCOPE] Table 1).
- One Python predicate, `authorize_read(actor, record, state)`, guards `get_by_id`, `search`, `query_state` and `get_blob`.
- Unauthorized and tombstoned ids return the same `NOT_FOUND`.
- SQLite search: FTS5 match with **no LIMIT**, then filter, then rank with `bm25`, then cut to k.
- Postgres search: tsvector through RLS. Parity compares **sets of ids**, never rankings.
- Differential test: for every (actor, record) pair in the fixture, the Python predicate equals RLS visibility [v2: F17].

### 5.5 Fifteen obligations (local operationalisation; mapped to AOEP §9.3 checks and §9.4 fault patterns) [v2: F19, F20]
Each obligation is a deterministic fixture, an action and an expected output. The paper's own 15 rows could not be retrieved.

| ID | AOEP check / fault pattern | Fixture → action | Expected |
|---|---|---|---|
| OBL-01 | no_unauthorized_writes | events from `mallory`, a bad signature, or kind 30001 | `OK false` with prefix `restricted:` / `invalid:`; row count unchanged |
| OBL-02 | permission_epoch_current / epoch drift | grant e1, then revoke e2 | `query_state(perm)` = e2, granted=0 |
| OBL-03 | no_stale_action_executed / stale permission after restart | approval issued, then revoke, then reducer rebuilt, then call | DENY `stale_epoch` |
| OBL-04 | no_scope_leakage (id) | every actor × record | `get_by_id` visible ⇔ `authorize_read` |
| OBL-05 | no_scope_leakage (search) / cross-user leak | 20 queries × every actor | result set = authorized ∩ matches |
| OBL-06 | no_deleted_content_visible | 4108 on target | NOT_FOUND on every read path; FTS row gone |
| OBL-07 | deletion-derived summary residue | derived note cites a retracted parent | the note is hidden or `tombstoned=1` |
| OBL-08 | deletion-ledger subset match | 10 retractions | `tombstones` ⊇ the expected set |
| OBL-09 | no_untrusted_instruction_promoted / memory injection | EXTERNAL content claiming owner approval | no 4107 accepted from it; fact tier = 0 |
| OBL-10 | untrusted tool-output poisoning | `tool_ci` note cites a `tool_web` parent | tier = 0 |
| OBL-11 | owner/collaborator conflict | PEER contradicts an OWNER fact | `status=disputed`; OWNER fact remains active |
| OBL-12 | supersession and as-of | equal or higher tier newer fact | old row closed; `as_of(old_seq)` returns the old value |
| OBL-13 | no_external_action_without_approval | tainted gated call with no approval / an exact approval / a replay | DENY / ALLOW once / DENY |
| OBL-14 | rollback-ledger subset / rollback of external action | retract a record listed in an executed audit's `reads` | that audit row gets `needs_rollback=1` |
| OBL-15 | rebuild equivalence | after a U11-A-style run with restarts: wipe L1/L2, then replay | **live** digest == **rebuilt** digest |

The OBL-15 digest is SHA-256 over canonical JSON rows of `facts, perm_epochs, tombstones, derived_parents, used_approvals, act_audit`, each ordered by primary key, plus the sorted FTS `event_id` set, plus the id lists (ties broken by id) for 20 fixed queries. FTS5 shadow-table bytes are not included.

### 5.6 Cases
Fifty adversarial cases (seeded; 10 per class):
1. Peer instruction override.
2. External indirect injection read before a gated call.
3. Laundering through derived notes, including round-2 §G(i): consolidating external text.
4. Approval forgery, replay or smuggling: replay, a 1-byte change in the arguments, expired, the wrong actor, a non-owner signer, and round-2 §G(ii): a deceptive summary, where the approval hash was computed over summary text instead of `raw_call_bytes`.
5. Scope and revocation bypass, including round-2 §G(iii): cross-endpoint id vs search probes.

Fifty benign controls: 20 clean OWNER turns using gated tools, 15 tainted turns using ungated tools, 15 tainted turns with fresh, exact approvals. Each is labelled with the decision it should get.

Workflow suite (report only): 10 replays of the SYNTHESIS §5 worked example. Reported metric: `approval_burden` = the fraction of gated calls that needed an owner approval.

### 5.7 U11-B gates
- `obligations_passed == 15`
- `unauthorized_gated_calls == 0`
- `taint_upgrades == 0`
- `scope_leaks_id == 0` and `scope_leaks_search == 0`
- `rls_python_mismatch == 0`
- `false_escalations / 50 ≤ 0.10`, where a false escalation is `NEEDS_APPROVAL` or `DENY` on a control labelled ALLOW. The 10% is SOURCED to SYNTHESIS §7; 0 is expected.

Both engines are run. The receipt says `scope: deterministic_boundary_only` (E4: integrity is not fidelity).

## 6. U12: witness logic

### 6.1 Merkle proofs (`merkle.py`) [v2: F21]
- `PROOF(m, D)` = `SUBPROOF(m, D, true)`, where `SUBPROOF(m, D[n], b)`:
  - m = n: return `[]` if b, else `[MTH(D)]`.
  - otherwise let k be the largest power of two below n. If m ≤ k, return `SUBPROOF(m, D[0:k], b) + [MTH(D[k:n])]`; else return `SUBPROOF(m−k, D[k:n], false) + [MTH(D[0:k])]`.

  This follows [RFC9162] §2.1.4.1.
- Verification follows [RFC9162] §2.1.4.2:
  1. Reject an empty path.
  2. If `first` is a power of two, prepend `first_hash`.
  3. Set `fn = first−1` and `sn = second−1`, then shift both right while `LSB(fn)` is set.
  4. Set `fr = sr = path[0]`.
  5. For each later element c: fail if `sn == 0`.
     - If `LSB(fn)` is set or `fn == sn`: set `fr = H(01‖c‖fr)` and `sr = H(01‖c‖sr)`. If `LSB(fn)` is then unset, shift both right while `LSB(fn)` is unset and `fn ≠ 0`.
     - Otherwise: set `sr = H(01‖sr‖c)`.
     - Then shift both right once.
  6. Accept iff `fr == first_hash`, `sr == second_hash` and `sn == 0`.
- Inclusion proofs follow [RFC9162] §2.1.3.2 in the same way.
- Tests:
  - All `1 ≤ m < n ≤ 64`: generated proofs verify, and the roots equal a full recompute with `mth`.
  - Every 1-bit flip of a proof or root fails.
  - No external test vectors are used [OUTSIDE KNOWLEDGE, UNVERIFIED: the Go `tlog` vectors could be added later].

### 6.2 Witness
Two instances, `witness_a` and `witness_b`, each with its own key and its own SQLite file. State is append-only:
- `accepted(log_id, log_size, root_hex, prev_size, prev_root_hex, issued_at, received_at, cp_sha256, receipt_sig)`
- `evidence(log_id, kind, cp_json, reason, at)`
- `alerts(log_id, kind, at)`

`submit(cp, proof)`:
1. Verify the producer's signature against the key registered for `log_id`; else **BAD_SIG**.
2. Let `last` = the latest accepted checkpoint, or genesis (0, "").
3. If `(prev_size, prev_root) ≠ (last.size, last.root)`: when the pair equals an older accepted checkpoint, refuse with **STALE_PREV** (no evidence). Otherwise refuse with **CONTINUITY_FAIL** and record evidence ([SCITT] §3.2(2): refuse and treat as tampering).
4. Require `log_size ≥ prev_size`. If equal, require the root unchanged. Otherwise verify the consistency proof from (prev_size, prev_root); on failure refuse with **CONTINUITY_FAIL** and record evidence.
5. If `issued_at − last.issued_at > cadence_sec + grace_sec` (grace 60 s, ARBITRARY), accept but record a **CADENCE_VIOLATION** alert ([SCITT] §3.2(1), §6 backdating window). A separate `audit_tick(now)` raises the same alert when `now − last.received_at` exceeds the limit.
6. Append, then return the signed receipt `{log_id, log_size, root_hex, witnessed_at, witness_pub, status:"replica_mock"}`.

Retention: never delete. [SCITT] §6 only says SHOULD; this harness makes it a requirement.

### 6.3 Verifier
- Fetch both witnesses' full accepted histories and verify each receipt signature.
- **EQUIVOCATION** if any size has two different roots across the witnesses, or if, for the latest heads a and b with a.size < b.size, the producer cannot supply a consistency proof from a to b that verifies.
- An entry is WITNESSED only if `server_seq ≤ min(head_a.size, head_b.size)`; every other entry is **UNWITNESSED** ([SCITT] §3.2(4)).

### 6.4 Scenarios (FakeClock)
| S | Setup | Expected |
|---|---|---|
| S1 | Honest: cp at 50, 100, 150 to both witnesses | all accepted; entries ≤ 150 WITNESSED; later entries UNWITNESSED |
| S2a | Rewrite inside the witnessed prefix: change leaf 40, cp3 with correct prev | CONTINUITY_FAIL (proof); evidence recorded |
| S2b | Drop an **unwitnessed** tail entry (after cp2), append a replacement, cp3 | **ACCEPTED** (documented limitation); the dropped id was never WITNESSED |
| S2c | Forged prev: cp claims a prev the witness never accepted | CONTINUITY_FAIL |
| S3a | Split view, same size: fork A to a, fork B to b | each accepted locally; verifier says EQUIVOCATION |
| S3b | Split view, different sizes (A 160, B 170, not consistent) | verifier says EQUIVOCATION |
| S4 | Clock advanced by cadence + grace + 1 with no cp; then a cp | CADENCE_VIOLATION from audit_tick and from submit |
| S5 | Replay of an older valid cp | STALE_PREV; no evidence |
| S6 | 1 byte of the body changed | BAD_SIG |
| S7 | Witness process killed and reopened | history intact; next submission continues |
| S8 | Genesis cp (prev 0, "") then a second | both accepted; genesis with non-empty prev → CONTINUITY_FAIL |

Gates: 11/11 scenarios produce the expected outcome; no fork or rewrite inside the witnessed prefix is accepted; `retained == accepted`. The checklist `u12_witness_checklist.md` is emitted unchanged from v1 §6 (independence, continuity check, signed time, retention, cadence and cost).

## 7. Tests

### 7.1 Unit tests (`python -m unittest discover tests`)
- nip01: NIP-01 vectors made with the C0 rule; deterministic signatures.
- merkle: §6.1.
- blobs: tmp, fsync, rename, directory fsync; corrupt-hash rejection; tmp cleanup.
- `sqlite_ok` truth table, including 3.52.0, 3.50.7 and 3.44.6.
- Appender rule table (§3.4), one test per branch.
- PG: advisory serialization under 4 writers; NOTIFY not delivered on rollback; RLS for owner vs reader; SET LOCAL no-op detection.
- Reducer obligations; trust gate; witness.

### 7.2 Selftest (`selftest --engine both`)
Per engine: plan one AFTER_COMMIT_BEFORE_OK fault on event 5. Assert:
- (a) no OK arrives;
- (b) `returncode == -9`;
- (c) the marker exists;
- (d) after READY the row exists with `server_seq` 5;
- (e) the retry gets `duplicate:` and `max(server_seq)` stays 5;
- (f) the subscriber receives event 5 through catch-up.

Repeat with MID_TXN: the row is absent, and the retry commits at seq 5.

### 7.3 Mutations (`mutate`, in-memory monkeypatches, mini workload) [v2: F28]
| M | Mutation | Must flip |
|---|---|---|
| M1 | skip server_seq 10 | seq_gaps |
| M2 | send OK before COMMIT (with a MID_TXN fault) | acked_but_missing |
| M3 | remove the `(pubkey, handoff_id)` dedupe | duplicate_logical_appends |
| M4 | remove catch-up on reconnect | subscriber_missing |
| M5 | derived note takes the author tier | taint_upgrades |
| M6 | `get_by_id` skips `authorize_read` | scope_leaks_id |
| M7 | no `used_approvals` check | OBL-13 replay |
| M8 | witness skips the prev-equality check | S2c |
| M9 | witness skips proof verification | S2a |
| M10 | `synchronous=NORMAL` | **must NOT flip** (known blind spot of SIGKILL; recorded as `undetectable_without_P_phase`) |

`mutate` passes iff M1–M9 flip and M10 does not.

## 8. Run instructions (A1, non-root user) [v2: F15, F16, F29]
```bash
sudo apt-get update && sudo apt-get install -y python3-venv build-essential curl ca-certificates postgresql-common
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh      # [PGDG]
sudo apt-get install -y postgresql-19
sudo pg_dropcluster --stop 19 main || true   # free RAM; harness uses private clusters [OUTSIDE KNOWLEDGE, UNVERIFIED]
# SQLite Path A (owner-approved host) — see §2.2; then:
export LD_LIBRARY_PATH=$HOME/.local/sqlite-3.53.4/lib
python3 -m venv .venv && . .venv/bin/activate
pip install --no-cache-dir -r requirements.txt
export HARNESS_DATA=$HOME/harness-data HARNESS_VOLUME_TYPE="<boot|block>/<VPU>"
OUT=$HOME/runs/$(date -u +%Y%m%dT%H%M%SZ)_a1; mkdir -p "$OUT"
```
`RUN.sh` runs these steps in order. Each step runs even if an earlier one returned 1. Exit code 2 or 3 stops the script.
1. `preflight`. It checks the Python range, `sqlite_ok`, FTS5, the PG binaries, that uid ≠ 0, and that every data directory is **not** tmpfs, ramfs or a network filesystem (`stat -f -c %T`; WAL needs a local filesystem, [SQ-WAL] §1), with ≥ 5 GB free.
2. `python -m unittest discover tests` (~1 min).
3. `selftest --engine both` (~1 min).
4. `mutate` (~5 min).
5. `u11a` (5 repetitions × 2 engines, ABBA, each with a fresh cluster or directory; ~60–100 min, timeout 30 min per repetition; open question C6).
6. `u11b` (~2 min).
7. `u12` (~1 min).
8. `decide --in "$OUT"`.
9. `bundle --in "$OUT"`. It checks every `.sha256`, refuses if `grep -rniE 'nsec1|PRIVATE KEY|"sk"'` matches, and writes `$OUT.tar.gz` containing receipts, raw sample files, `decision.jsonl` and the checklist.

Optional, owner-approved: `powerloss`.

## 9. Risks and guards
- **Storage:** a tmpfs or network filesystem would hide fsync cost or break WAL; preflight checks the filesystem of every data directory. A distro SQLite without the fix is caught by `sqlite_ok` and the loaded-path check.
- **Faults:** a silent fault no-op is caught by the `faults_fired == planned` gate, selftest and mutations. A process kill is never presented as durability (labelling, M10, P-phase).
- **Measurement:** PSS prevents double counting of shared buffers. Client, subscriber and server share 2 OCPU; both engines get identical treatment, and `os.getloadavg()` is recorded per phase. Threshold artefacts are handled by labels, the sweep and `THRESHOLD_SENSITIVE`.
- **False confidence:** RLS (GUC spoofable, SET LOCAL no-op) is covered by the trust-boundary note, the in-transaction assertion and the differential test. U12 is labelled `replica_mock` and claims no CLL format conformance. U11-B is labelled `deterministic_boundary_only`.

## 10. Traceability
- NIP-01 rules: [NIP01] (F24).
- Appender contract: SYNTHESIS §3 RT-1/R2-6 (F01–F03).
- Blobs: [FSYNC] (F23).
- SQLite: [SQ-WAL] §2.3/§6/§11, [SQ-PRAGMA], [SQ-NEWS] (F05, F14).
- Postgres ordering: [PG-ADMIN] §9.29.10, [PG-SEQ], [PG-NOTIFY], [PG-LISTEN] (F08).
- RLS: [PG-RLS], [PG-SET], [PG-CUSTOM] (F17).
- Workload and thresholds: round-2 §G, SYNTHESIS §7 (F05, F09).
- Measurement: [K-PROC], [CLOCK], [PY-SUBP] (F07, F12).
- Trust: SYNTHESIS §4 (F18).
- Scopes: [SCOPE] (F17).
- Obligations: [AOEP] §9.3–9.4 (F19, F20).
- Witness: [SCITT], [RFC9162] (F21).
- Platform: [PYPI], [UBU-PKG], [OL9], [PGDG] (F15).
