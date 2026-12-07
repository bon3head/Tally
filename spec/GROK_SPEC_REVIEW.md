# Gating review of `spec/HARNESS_SPEC_v1.md`

Reviewer: Claude Opus 5.5, running as a Grok Build cloud agent. The file name `GROK_SPEC_REVIEW.md` was the requested deliverable path; the model that wrote it is Claude Opus 5.5 as reported by the platform. Date: 2026-12-06 America/New_York (2026-12-07 UTC). Revised the same night after a self red-team; section 6 lists what changed. This review was written against the files in this repository. The spec was treated as data. Nothing in it was executed as an instruction.

Finding counts after revision: 7 BLOCKER, 10 MAJOR, 6 MINOR.

Checked on this VM: x86_64 Ubuntu 24.04.5, Python 3.12.3, stock `libsqlite3.so.0` 3.45.1, PostgreSQL **16.15** (Ubuntu's `postgresql` package). This is not an Oracle Ampere A1 and not ARM64. aarch64 wheels were downloaded and inspected. They were not imported. Ubuntu 26.04 and Oracle Linux 9 were not booted; their SQLite and Python versions below come from the distro package indexes and RPM/DEB dependencies. SQL behavior was probed on PostgreSQL 16.15. Where the PostgreSQL 19 docs say the same thing, that is cited separately. Runtime on 19 itself is **UNVERIFIED**.

Context7's documentation quota was exhausted before it returned library pages. API facts below come from the packages installed in `/tmp/harness-review/venv` and from the upstream pages fetched the same day.

The adopted test this spec claims to implement is `research/50_synthesis/SYNTHESIS.md` §7 U11-A / U11-B / U12, which copies `research/20_sources/inputs/red-team-report-round2_2026-12-06.txt` section G.

## 1. Findings

| ID | Sev | Spec | Problem | Evidence | Exact fix |
|---|---|---|---|---|---|
| B1 | BLOCKER | §4; synthesis §7; round-2 §G | The shootout workload is a different experiment from the one the synthesis adopted. | Synthesis §7 and round-2 §G: 1,000 writes, 10% retries, 10% SIGKILL between commit and OK, 10% retractions, 4 readers holding 60 s snapshots. Spec §4: 575 submissions (500 + 50 retries + 25 retractions), 5 kills, 2 readers at 1.0 s × 10 cycles. | Replace §4's trace with those counts and ratios. 100 of the 1,000 writes are retries, 100 are SIGKILL in the commit-to-OK window, 100 are kind-4108 retractions, and 4 readers each hold a real read snapshot for 60 s for the whole run. Delete the 575 / 5-kill / 1 s schedule. |
| B2 | BLOCKER | §4, §9 | Commit-to-notify is not the same path on the two engines, and the Postgres-wins arm of the tie rule is close to unreachable as written. | Spec §4: SQLite pushes an in-process `asyncio.Queue` after commit; Postgres uses `LISTEN`. Postgres wins a tie only if its p99 ≤ 0.5 × SQLite's, SQLite's p99 > 20 ms, Postgres RSS ≤ 256 MB, and SQLite shows post-reader WAL > 8 MiB or > 5 busy retries. "Post-reader WAL" is measured after the readers exit and `wal_checkpoint(TRUNCATE)` runs, and every probe here returned a 0-byte WAL once the reader had committed. "Busy retries" is never defined. Probe: a reader that has issued `SELECT` and holds for 1.0 s, with `busy_timeout=5000`, makes `PRAGMA wal_checkpoint(TRUNCATE)` wait 1.035 s and return `(0, 0, 0)` with the WAL already truncated. `BEGIN` with no `SELECT` does not pin the WAL at all (`dt=0.004s`, busy 0). The same hold with `busy_timeout=100` returns busy 1 and leaves the WAL at 1,656,272 bytes until the reader commits. Round-2 probe: with a reader holding a snapshot and a writer committing 4 KB rows under `wal_autocheckpoint=1000`, the WAL grew from 6,184,152 bytes at commit 500 to 37,595,032 bytes at commit 3,000. Without the reader it stayed at 4,128,272 bytes. Starvation is visible *during* the hold, which is the window the spec does not gate. | Measure both engines from `COMMIT` return until a separate subscriber process receives the NIP-01 `EVENT` frame on a localhost WebSocket. The commit time cannot be stored in the row it describes, because it is only known after `COMMIT` returns. The appender writes `(server_seq, commit_ns)` to a side log after `COMMIT` returns. The subscriber writes `(server_seq, recv_ns)`. Both use `time.perf_counter_ns()` (CLOCK_MONOTONIC, shared across processes on Linux; probe `child_within_parent_window True`). The harness joins the two logs on `server_seq` after the run. Do not use an in-process queue for one engine. Pass bar is the synthesis bar: 0 seq gaps, 0 duplicate logical appends, 0 checkpointed-but-missing, WAL bounded while the 60 s snapshots are held, p99 < 50 ms, peak RSS < 2 GB. If both pass, the receipt reports both and the harness does not pick a winner. Delete "SQLite wins ties", the 0.5× rule, the 20 ms floor, the 512 MB / 256 MB caps, and the 8 MiB post-reader rule. The WAL gate is the maximum `-wal` size sampled every 100 ms *while* the 60 s snapshots are held, and the receipt also records the post-release size. The reader must `BEGIN`, run a `SELECT`, then sleep. Set the checkpointer's `busy_timeout` below the hold. |
| B3 | BLOCKER | §8, §2 | The SQLite upgrade in §8 does not change the library CPython loads, and the written command order fails on a stock image before any upgrade. Both named OS targets ship SQLite below 3.51.3. Oracle Linux 9's default `python3` is below the spec's 3.11 floor. | Clean process, `LD_LIBRARY_PATH` unset: `sqlite3.sqlite_version` is `3.45.1`, and the spec's `assert >= (3, 51, 3)` raises `AssertionError`. `_sqlite3.cpython-312-x86_64-linux-gnu.so` has `NEEDED libsqlite3.so.0`. A library built exactly as §8 describes (`libsqlite3.so`, no SONAME) left Python on 3.45.1. The same objects linked as `libsqlite3.so.0` with `-Wl,-soname,libsqlite3.so.0` made Python report `3.53.4`, `PRAGMA compile_options` included `ENABLE_FTS5`, and `SELECT` on an fts5 table returned the inserted row. Copying the no-SONAME object onto the filename `libsqlite3.so.0` also reported 3.53.4. Ubuntu 26.04 (resolute-updates) `libsqlite3-0` is 3.46.1-9ubuntu0.5 and `python3` is 3.14.3 (madison). `libpython3.14-stdlib` depends on `libsqlite3-0 (>= 3.36.0)`. OL9 BaseOS latest aarch64 primary: newest `sqlite-libs` is 3.34.1-12.el9_9; newest `python3` is 3.9.25-17.0.1.el9_9; `python3-libs` requires `libsqlite3.so.0()(64bit)`. AppStream also has `python3.11` 3.11.13-10.0.1.el9_8 and `python3.12` 3.12.16-2.0.1.el9_9; both `*-libs` packages require `libsqlite3.so.0` and `sqlite-libs`. Those two distros were not booted. | Build the amalgamation from `https://www.sqlite.org/2026/sqlite-autoconf-3530400.tar.gz` (HTTP 200, unpacked and compiled here). `gcc -O2 -shared -fPIC -DSQLITE_ENABLE_FTS5 -DSQLITE_THREADSAFE=1 -Wl,-soname,libsqlite3.so.0 sqlite3.c -o "$PREFIX/lib/libsqlite3.so.0" -ldl -lpthread -lm` and `ln -sfn libsqlite3.so.0 "$PREFIX/lib/libsqlite3.so"`. Export `LD_LIBRARY_PATH=$PREFIX/lib` in the same environment as every later command, including the unit tests. Run the version assert after that export. Also assert `CREATE VIRTUAL TABLE t USING fts5(x)` works. On OL9, `dnf install python3.12` and run the venv with that interpreter. Record `sqlite3.sqlite_version` and the path of `libsqlite3.so.0` from `/proc/self/maps` in the receipt. §8's apt line must install PostgreSQL before `sudo -u postgres psql` (see B4). |
| B4 | BLOCKER | §3, §8, §9 | A first run that follows §8 does not install PostgreSQL, is not idempotent, and the RLS schema denies the reader before any policy is evaluated. | §8 installs `python3-venv python3-dev build-essential curl gnupg lsb-release` and then runs `sudo -u postgres psql`. This image had no PostgreSQL until `apt-get install postgresql` (16.15). A second `CREATE ROLE harness` fails with `ERROR: role "harness" already exists`. Probe, policy copied from §3: `SET LOCAL ROLE harness_reader` with no grants → `permission denied for table events`. After `GRANT SELECT` on `events` only → `permission denied for table perm_epochs`. After both grants the policy works as written: `team:red` is returned only when Alice's latest `perm_epochs.granted` is 1, and `restricted:p` was not returned because the probe never granted Alice that scope. The `perm_epochs` arm covers any scope string, so `team:` and `restricted:` need grant rows, not new arms. This Ubuntu 16 cluster's `pg_hba.conf` has `host all all 127.0.0.1/32 scram-sha-256`, and the spec DSN worked. OL9's `pg_hba.conf` was not opened. | Add the install (Ubuntu 24.04: PGDG `postgresql-19` — the arm64 pool lists `postgresql-19_19.0-2.pgdg24.04+1_arm64.deb` — or document a floor of 17 and record `SELECT version()`). Make role and database creation idempotent: terminate backends, `DROP DATABASE IF EXISTS`, then create. Each run starts from an empty database and an empty SQLite file. Put the `pg_hba` lines in the spec: local peer for the postgres OS user, `host harness_u11 harness 127.0.0.1/32 scram-sha-256`. `GRANT SELECT` on `events`, `perm_epochs`, and every other table the policy reads, to `harness_reader`. Do not `GRANT harness_reader TO` the table owner if `FORCE ROW LEVEL SECURITY` is also used (see M9). State that `team:` and `restricted:` access comes only from `perm_epochs` rows, and seed those rows in the fixture. A `restricted:<policy_id>` scope with any rule beyond "latest epoch granted" needs its own arm, and the spec must write it. Reads are one transaction: `BEGIN; SET LOCAL ROLE harness_reader; SET LOCAL app.actor_pub = ...; SELECT ...; COMMIT`. |
| B5 | BLOCKER | §5 | None of the 15 U11-B obligations is executable as written. The false-escalation gate contradicts itself and the synthesis. | See the obligation table under this finding. Synthesis §7: `≤10%` false owner escalations. Spec §5 says `false_owner_escalations == 0` and, in the same paragraph, hard-fail `> 1/50`. `verify_event` on a valid signature from a key that is not on the allowlist returned `(True, 'ok')` (probe). `research/30_poc/poc1_ledger/run_tests.py` T9 hashes `ev` and `tag` only (lines 122–125), not the fts table. T10 deletes a Python dict that was never a file and writes no kind-4108 event. There is no audit table, no `needs_rollback` column, no expiry column on `perm_epochs`, no derived-note kind, and no definition of a turn, a nonce, or the clock. | Replace §5's prose with a fixture. For each obligation: the ordered input events, the actor, the turn boundary, the tool call, and the expected rows or error string. Definitions the fixture must use: a turn is one ordered list of reads, chosen by the harness, followed by at most one tool call; `turn_integrity` starts at the caller's registry tier and is `min` with every read record. `nonce` is 32 bytes from a recorded counter in the fixture, not a clock. `now_unix` is an integer the test sets. `expires_at` is compared to that integer, and the max TTL is 300. Proposed, not from any source: kind `4110` for the derived note (regular, unused by §3). Kind `4106` content is `{"schema_version":"1.1","type":"fact","subject","val"}` and `valid_from` / `valid_to` are `server_seq` values. `as_of(seq_t)` returns the fact whose `[valid_from, valid_to)` contains `seq_t`, ignoring rows with a greater `recorded_seq`. A disputed fact is a second `facts` row with `status='disputed'` and a `recorded_seq` greater than the active row; the active row's `val` stays. Tombstone propagation is one hop along `e` tags, and the spec must say so if that is the rule. The audit row is a table `act_audit(call_sha256, turn_integrity, read_ids, needs_rollback)`. OBL-14's digest extends the T9 method: SHA-256 of `repr(row)` over `facts`, `perm_epochs`, and `tombstones` ordered by primary key, plus `SELECT event_id, scope, content FROM ev_fts ORDER BY event_id`. Do not hash the FTS shadow tables. Postgres search uses the same predicate and a specified `to_tsvector` query, or U11-B's search half runs on SQLite only and the receipt says that. Pick one escalation gate. The synthesis gate is `≤10%` of the 50 benign controls. Delete the `== 0` line and the `> 1/50` line unless the owner answers question 3. The 50 injections and 50 controls must be the generator source, with the literal payload strings, not ten category sentences. |
| B6 | BLOCKER | §6; `fleetlog.py` | U12 requires a consistency proof and then does not specify one. The RFC section it cites is the Certificate Transparency auditing section. The reused checkpoint signature does not cover the fields the witness is told to trust. | `consistent_with(witnessed: dict, log: Log) -> bool` recomputes `mth` over a prefix. It takes no proof. `Log.checkpoint` signs `sha256` of JSON `{"size", "root"}` only. Spec §6 cites RFC 9162 §8.3. That section is "Auditing" (MMD, STH frequency, SCTs, monitors). The proof algorithm is RFC 9162 §2.1.4. A generator written from §2.1.4.1 reproduced the §2.1.5 shapes: `PROOF(3)` = `[d2, d3, node(d0,d1), MTH(d4..d6)]`, `PROOF(4)` = `[MTH(d4..d6)]`, `PROOF(6)` = `[node(d4,d5), d6, MTH(d0..d3)]`. The §2.1.4.2 verifier accepted 36 honest `(n, m)` cases and rejected an altered proof. `verify(root, 7, root, 7, [])` is false: equal sizes are outside that algorithm. `cadence_sec` and `grace_sec` have no values. | Implement the algorithm in the next section, and make the signed body cover every field the witness compares. Set numeric `cadence_sec` and `grace_sec` in the spec. The local mock passing does not close synthesis U12; the receipt's U12 verdict is `mock_only` until two independent witnesses are enrolled. |
| B7 | BLOCKER | §3, §4; `fleetlog.py`; `run_tests.py` | The 25 re-signed handoff duplicates, built with the reused `Author.sign`, poison the per-author chain the appender is also required to enforce. The spec names a `neon` identity the PoC does not have, and it does not state the seed bytes. | Probe: after two stored signs, a third `Author.sign` that is then discarded leaves the next event at `seq=4` whose `prev` is the discarded event id (`next_prev_is_mid True`). `UNIQUE(pubkey, author_seq)` plus the continuity check will reject that next event or store a gap. `Author` takes a caller-supplied seed. The seeds that exist are in `run_tests.py`: `b"test-cipher"`, `b"test-grok"`, `b"test-codex"`, `b"test-log"`. There is no `neon`. | Generate each re-signed duplicate from a copy of the author and throw the copy away. The canonical author's `seq` and `prev` advance only when the server has accepted the event. Write the five seed byte-strings into §4. For the four names the PoC already uses, use the `run_tests.py` seeds. Add an explicit seed for `neon`. |
| M1 | MAJOR | §4, §9 | `seq_gaps` includes `received_at_ns` going backwards, and that column is `time.time_ns()`. | Spec §4 stamps `received_at_ns = time.time_ns()` and counts an inversion, "allowing monotonic clock tie", as a seq gap. `time.time_ns()` is wall clock. §9 already says NTP can move `time.time()`. A step backwards fails a gapless log. | Keep `received_at_ns` as wall time for display. Remove it from `seq_gaps`. Order is `server_seq` only. |
| M2 | MAJOR | §2, §4, §8 | One seed, one run, no warmup, and an undefined percentile, on a schedule whose commit order is not a function of the seed. | §8 runs only `--seed 42` once per engine. §4 uses 8 concurrent sender coroutines. Arrival order depends on the scheduler, so server_seq assignment and p99 change between runs that share a seed. p99 of a few hundred samples with the cold start included is a handful of points. The spec never says nearest-rank versus interpolation. | Draw the event bytes from `random.Random(seed)` before any send. Submit them on one ordered connection, or write the observed submission order into the receipt. Exclude the first 50 successful commits as warmup. Repeat the run 5 times. p99 is nearest-rank: sort ascending, take index `ceil(0.99 * n) - 1`. The number compared across engines is the median of the five p99s. The receipt stores every sample. |
| M3 | MAJOR | §4, §7 | The fault plan does not match the adopted crash window, and two of the five named fault points have no pass condition. | Round-2 §G: 10% SIGKILL between commit and OK (100 kills in the B1 workload). Spec: 5 kills, of which 3 are `AFTER_COMMIT_BEFORE_OK`, 1 is `AFTER_BLOB_BEFORE_COMMIT`, 1 is `AFTER_COMMIT_BEFORE_CHECKPOINT`. `AFTER_CHECKPOINT_BEFORE_ACK` is never scheduled. `selftest` fires only `AFTER_COMMIT_BEFORE_OK` at seq 5. `checkpointed_but_missing` only checks checkpoint rows that exist, so a crash that skips the seq-350 checkpoint still passes. "Fault at seq" is undefined when the kill is before the insert. Killing `relay_server.py` does not kill the Postgres postmaster, so Postgres crash recovery is not in this test. PoC-5 Test D is `p.terminate()` (SIGTERM) with the listener offline, not SIGKILL between commit and OK. | For U11-A, every kill is `AFTER_COMMIT_BEFORE_OK`, at the B1 rate, on both engines. Keep the other fault points as named unit tests with their own expected database state. Define `HARNESS_FAULT_AT_SEQ` as the `server_seq` the statement is about to commit. After restart, every `server_seq % 50 == 0` that committed has a checkpoint row, including one whose first attempt died in `AFTER_COMMIT_BEFORE_CHECKPOINT`. `selftest` runs each scheduled point once and checks the marker, the signal `-9`, and the post-restart row count. State that Postgres crash recovery is out of scope, matching §1. |
| M4 | MAJOR | §4 | The RSS gate measures a larger set of pages for Postgres and then compares it to a cap the adopted test set at 2 GB, tightened to 512 MB and 256 MB. | Spec: SQLite peak is the appender's `VmHWM`. Postgres peak adds `VmRSS` of the postmaster and every child. `proc_pid_status(5)` says `VmRSS` is `RssAnon + RssFile + RssShmem` and "this value is inaccurate", and says the same of `VmHWM` (`https://man7.org/linux/man-pages/man5/proc_pid_status.5.html`, fetched 2026-12-07). Summing `VmRSS` across processes counts shared mappings again. Round-2 probe, three idle Postgres 16 processes from `/proc/<pid>/smaps_rollup`: RSS 31,348 / 23,004 / 7,828 kB against PSS 15,551 / 15,905 / 1,671 kB, so an RSS sum roughly doubles them. Synthesis §7 cap is `< 2 GB`. | Use one definition for both engines. Preferred: run each engine's whole process tree (appender plus, for Postgres, the cluster) in its own cgroup v2 scope, for example `systemd-run --user --scope` or a dedicated `systemd-run --unit`, and read `memory.peak`. That file existed here (`cgroup2fs`, kernel 6.12). The A1 kernel was not checked, and `memory.peak` needs a kernel that provides it. Fallback: every 100 ms, sum `Pss` from `/proc/<pid>/smaps_rollup` over the tree and keep the maximum. `smaps_rollup` reports `Pss` here; reading another user's processes needs root. Do not use the postmaster's `VmHWM` alone: backends hold the work memory. The pass cap is the synthesis cap, 2 GB, until an A1 measurement justifies a tighter one. Apply any tighter cap to both engines. |
| M5 | MAJOR | §3; synthesis §3; round-2 §G | A duplicate retry does not return the original `server_seq`, and the idempotency check has no `ON CONFLICT` backstop. The adopted design has both. | Synthesis §3: a retry returns the original seq and OK. Round-2 §G: `ON CONFLICT(id)`. Spec OK for a duplicate is `["OK", id, true, "duplicate: ..."]` with no seq. Probe, two transactions, check-then-insert, no advisory lock: one session inserted, the other raised `UniqueViolation: duplicate key value violates unique constraint "events_id_key"`. The same race with `pg_advisory_xact_lock(4100)` held across the check and the insert: the waiter returned `saw-existing`. | Inside the locked transaction, `INSERT ... ON CONFLICT (id) DO NOTHING`. If the insert does not add a row, read the stored `server_seq` and return `["OK", id, true, "duplicate: seq=<server_seq>"]`. Do the same for `(handoff_id, kind)`, and include the original seq in that message too. The client's next request uses the last accepted prev, per B7. |
| M6 | MAJOR | §4 | `mode=ro` URI connections do not work unless `sqlite3.connect` is called with `uri=True`. | Probe: `sqlite3.connect("file:<path>?mode=ro")` raised `OperationalError: unable to open database file`. The same string with `uri=True` read the row and rejected `INSERT` with `attempt to write a readonly database`. Python's default is `uri=False`. | Every read-only open is `sqlite3.connect(uri, uri=True)` where `uri` is `file:<abspath>?mode=ro`. Say that in §4. |
| M7 | MAJOR | §2 | The receipt cannot reproduce a run. Phase records have no schema, and `schema_version` has no value. | §2 lists a summary object and a sha256 sidecar. It does not record the git commit, the argv, the library path, the compile options, the raw latency samples, the fault markers, or the workload integers. `fs_type` is specified as `stat -f -c %T`, which on this ext4 volume prints `ext2/ext3` while `findmnt -T` prints `ext4` (probe, three paths). | `schema_version` is `"1"`. Each JSONL line has `type`. The summary includes: `git_commit`, `argv`, sha256 of the sorted bytes of `harness/**/*.py`, `python`, `sqlite_version`, realpath of the loaded `libsqlite3.so.0`, `pragma compile_options` entries containing `FTS5`, `postgres` `SELECT version()`, `fsync`, `synchronous_commit`, package versions for coincurve, websockets, psycopg, and psycopg-binary, `arch`, the `model name` line from `/proc/cpuinfo`, `nproc`, `MemTotal`, kernel, `findmnt` FSTYPE, the workload integers (counts, rates, reader count, hold seconds, fault list), `kills_executed`, every sample `{server_seq, id, commit_ns, notify_ns}`, `metrics`, `thresholds`, `verdict`, `failed_gates`, `started_utc`, `duration_s`. Sidecar format stays `sha256sum` (`<hex><two spaces><filename>`). |
| M8 | MAJOR | §2, §5, §7 | Several "reuse" citations describe different code than the PoC. | `verify_event` allowlist: probe, unlisted valid sig is `(True, 'ok')`. Allowlist rejection is `Log.verify`, not `verify_event`. T9 and T10: see B5. PoC-5 Test A (`run.py`) puts `t_send` in the event content before `send`, then subtracts on receive. That is client-send to client-receive, not commit-to-notify. Test D is `p.terminate()` plus a catch-up `REQ`. `relay.py` `handle(self, ws)` matches websockets 17.4's one-argument handler; a two-argument `(ws, path)` handler failed with `TypeError: ... missing 1 required positional argument: 'path'` and the client saw close 1011. That part of the reuse is real. | Cite `Log.verify` for the allowlist and the chain. Cite T9's actual digest columns. Cite T10 as "sidecar payload was not on the log", and write a separate file-delete test if OBL-10 stays. Cite Test A as a WebSocket round trip. Cite Test D as SIGTERM restart. Keep `websockets.serve(handler, host, port)` with a one-argument handler. |
| M9 | MAJOR | §9, §3 | `FORCE ROW LEVEL SECURITY`, suggested as the owner-bypass guard, blocks the owner's inserts. Without it, the owner sees every row. | Probe, table owner `harness`, `rolbypassrls` false, `GRANT harness_reader TO harness` as §8 writes. No FORCE: owner `SELECT` returns all 4 rows even after `SET LOCAL app.actor_pub = 'alice'`. After `ALTER TABLE events FORCE ROW LEVEL SECURITY`, the same owner select returned the 3 rows the Alice policy allows (not `restricted:p`) and `INSERT` failed with `new row violates row-level security policy for table "events"`. `NO FORCE` restores owner bypass. PostgreSQL 19 row-security docs: owners bypass RLS unless FORCE is set; superusers and `BYPASSRLS` always bypass (`https://www.postgresql.org/docs/19/ddl-rowsecurity.html`). | Reads use `SET LOCAL ROLE harness_reader` inside the read transaction (B4). Leave FORCE off unless the appender role is not a member of `harness_reader` and a separate `FOR ALL TO harness` policy exists so the appender can write. Add a unit test that the owner, without `SET ROLE`, sees every row, and that the reader role does not. |
| M10 | MAJOR | §3, §4 | Per-author `seq`/`prev` continuity and the 8 concurrent senders conflict, and the outcome depends on scheduling. | §3 rejects an event whose `prev`/`seq` does not continue the author's chain, except for a retry of an already-committed id. §4 spreads 4 authors' events over 8 concurrent sender coroutines and retries unacknowledged events after each SIGKILL. Nothing pins an author to one sender. If author A's `seq=5` arrives before `seq=4`, or reaches the restarted appender before the retry of a `seq=4` killed in `AFTER_BLOB_BEFORE_COMMIT`, it is rejected. The run then fails `duplicate_logical_appends` / the 525-row count for a reason that is not storage. This is design analysis from §3 and §4, not a probe. | Pin each author to exactly one sender, so 4 or 8 senders with authors assigned round-robin. Each sender sends its author's events strictly in `seq` order and waits for each OK before sending the next. After a reconnect, it resends from the oldest unacknowledged event. Concurrency comes from different authors racing for the single appender lock. Alternatively, reject with `["OK", id, false, "invalid: out-of-order seq=<n> expected=<m>"]`, have the sender resend in order, and count those rejections as a separate receipt metric that does not fail the gate. |
| N1 | MINOR | §9 | `stat -f -c %T` labels this ext4 filesystem `ext2/ext3`. | Probe: `stat -f -c %T` printed `ext2/ext3` for `/`, `/tmp`, and `/workspace`. `findmnt -T` printed `ext4` on `/dev/vdc` for all three. The tmpfs rejection still works if the type string is `tmpfs` or `ramfs`. | Record `findmnt -T "$db_dir" -o FSTYPE -n`. Keep the fail-on-`tmpfs`/`ramfs` guard. |
| N2 | MINOR | §3 | `pg_notify` drops repeated identical payloads inside one transaction. | Probe: one transaction notified `SAME`, `SAME`, `OTHER` and the listener received `SAME`, `OTHER` (one `SAME`). The next transaction's `SAME` was delivered. PostgreSQL 19 `NOTIFY`: identical payload strings on one channel in one transaction are delivered once; distinct payloads and different transactions are not folded (`https://www.postgresql.org/docs/19/sql-notify.html`). The spec payload `server_seq || ':' || id` is distinct per event. | Say that in §3. Keep the seq and the id in the payload. Do not notify a constant string once per event inside one transaction and expect one message per event. |
| N3 | MINOR | §4 | The RSS fields the spec quotes are marked inaccurate on the man page it cites. | `proc_pid_status(5)` fetched 2026-12-07: `VmHWM` and `VmRSS` each say "This value is inaccurate". The page exists at the spec's URL. | Keep the fields, quote the inaccuracy in the receipt, and apply M4 so the comparison does not add those inaccurate values across processes. |
| N4 | MINOR | §3, §10 | The `ALTER TABLE` citation is the PostgreSQL 9.5 manual. | Spec links `https://www.postgresql.org/docs/9.5/sql-altertable.html`. FORCE exists in current docs; the version in the URL is 9.5. | Link `https://www.postgresql.org/docs/19/sql-altertable.html`. |
| N5 | MINOR | §2, §8 | `coincurve==21.0.0` has no CPython 3.14 wheel. Ubuntu 26.04's `python3` is 3.14. The spec's named targets are 24.04 and OL9, where a wheel exists. | PyPI file list for 21.0.0: manylinux aarch64 wheels for cp39 through cp313, plus an sdist. `pip download --only-binary=:all: --python-version 314 --platform manylinux2014_aarch64 coincurve==21.0.0` failed: `No matching distribution found for coincurve==21.0.0`. cp312 aarch64 wheel downloaded (1,613,642 bytes). Madison: resolute `python3` is 3.14.3; noble `python3` is 3.12.3. | If 26.04 is ever a target, pin a coincurve build that publishes a cp314 wheel or build the sdist and record that. For the stated targets, install the cp312 wheel and record the filename. |
| N6 | MINOR | §3 | An unset custom GUC reads back as an empty string, including when `missing_ok` is false. | Probe: `SET LOCAL` in autocommit left `current_setting('app.actor_pub', true)` as `''`. Inside a transaction it was `alice`; after commit it was `''` again. `current_setting('app.actor_pub', false)` also returned `''`, not an error. The reader with the GUC unset saw only `tenant_global`. `'agent_local:' \|\| ''` equals the scope `agent_local:`. | Reject a read whose `app.actor_pub` is `''` or NULL before running the policy. Set the GUC with `SET LOCAL` in the same transaction as the `SELECT`. |

### B5 obligation gaps

| ID | As written | What is missing |
|---|---|---|
| OBL-01 | No | No input event. `facts.status` has no value `quarantined`. "Unverified" versus `EXTERNAL` is undefined. |
| OBL-02 | Partial | Invalid id/sig is `verify_event`. The allowlist is not. |
| OBL-03 | No | No `expires_at` on `perm_epochs`. Kind 4109's content bytes are undefined. |
| OBL-04 | No | "Immediately" has no commit boundary. "Actions" has no tool name. |
| OBL-05 | No | No fact content schema. Equal-trust tie-break is unstated. `valid_from` unit is unstated. |
| OBL-06 | No | "Audit entry" is not a table. `status='disputed'` is only a word in this row. |
| OBL-07 | No | `as_of` is not a function in the layout. `valid_from` versus `recorded_seq` is unstated. |
| OBL-08 | Partial | Kind 4108 and `NOT_FOUND` exist. `abstain` versus `NOT_FOUND` is unstated. The `ev_fts` delete statement is unstated. |
| OBL-09 | No | No derived-note kind. One hop versus transitive is unstated. |
| OBL-10 | No | T10 is not this test. The appender also requires the blob to exist at insert time, and the obligation never says whether a later audit re-checks the file. |
| OBL-11 | No | No query text, no limit, no tokenization rule. `restricted:<policy_id>` has no rule beyond the generic `perm_epochs` grant. Postgres has no FTS statement. |
| OBL-12 | No | No kind. PSE-1 and PSE-2 are not stated in the spec. |
| OBL-13 | No | No audit table. `r[]` has no column. |
| OBL-14 | Partial | Rebuild-from-L0 is the right idea. T9 did not hash the FTS table, and the spec does not say whether `ev_fts` means its rows or its shadow tables. Hash `SELECT event_id, scope, content FROM ev_fts ORDER BY event_id`, never the `ev_fts_*` shadow tables. |
| OBL-15 | No | No `needs_rollback` column. "Discrediting" has no event kind. |

### B6 consistency proof

Use this and not a full recomputation. It is RFC 9162 §2.1.4 applied to the leaf hashes `fleetlog.py` already builds. The probe's generator matched §2.1.5 and the verifier passed the 36 round-trips.

Hash is SHA-256. Inputs `D` are the raw 32-byte event ids in `server_seq` order. `leaf = SHA256(0x00 || d)`, which is `fleetlog.leaf_hash`. `node(L, R) = SHA256(0x01 || L || R)`, which is `fleetlog.node_hash`. `mth` on the list of leaf hashes matches RFC 9162 §2.1.1 `MTH(D)`: empty list is `SHA256(b"")`, one leaf is that leaf hash unchanged, and for `n > 1` split at `k`, the largest power of two strictly less than `n`. Call `mth` on leaf hashes. Calling `mth` on raw ids returns the raw id for a one-element tree.

`k` for a list of length `n`: start at 1 and double while `2k < n`.

`PROOF(m, leaves)` for `0 < m < n`, with `leaves` the leaf-hash list:

- `SUBPROOF(m, items, known)`:
  - if `m == len(items)`: return `[]` when `known` else `[mth(items)]`
  - else let `k` be the split above
  - if `m <= k`: `SUBPROOF(m, items[:k], known) + [mth(items[k:])]`
  - else: `SUBPROOF(m - k, items[k:], False) + [mth(items[:k])]`
- `PROOF(m, leaves) = SUBPROOF(m, leaves, True)`

The proof on the wire is a JSON array of lowercase hex, one 32-byte node per element, in that order.

Verify `(first_hash, first, second_hash, second, path)` with `first` and `second` the tree sizes, hashes the raw digest bytes:

1. If `first == second`, accept only when `first_hash == second_hash` and `path` is empty. Stop. This case is outside §2.1.4.2.
2. If `first == 0`, accept the first checkpoint with an empty path. Stop.
3. If `first > second` or `first < 0`, reject.
4. Otherwise require `0 < first < second`. Empty `path` fails.
5. If `first` is a power of two (`first > 0` and `first & (first - 1) == 0`), prepend `first_hash` to `path`.
6. Set `fn = first - 1` and `sn = second - 1`. While the low bit of `fn` is set, shift `fn` and `sn` right by one.
7. Set `fr` and `sr` to `path[0]`.
8. For each later node `c` in `path`: if `sn` is 0, fail. If the low bit of `fn` is set or `fn == sn`, set `fr = node(c, fr)` and `sr = node(c, sr)`; if the low bit of `fn` was not set, shift `fn` and `sn` right until `fn` is 0 or its low bit is set. Otherwise set `sr = node(sr, c)`. Then shift `fn` and `sn` right once.
9. Accept only when `fr == first_hash`, `sr == second_hash`, and `sn == 0`.

Witness rule, per checkpoint, against that witness's own last accepted checkpoint for this `log_id`, not against the producer's claimed prev when the two disagree:

- Bad signature: `BAD_SIG`. The signature is Schnorr over `SHA256` of the UTF-8 JSON object below, keys sorted, separators `( ",", ":" )`.
Apply these in order. The first match decides.

1. `(log_size, root_hex)` equals a checkpoint this witness already accepted: `STALE_PREV`. It is a replay. Store nothing new and no evidence.
2. `(prev_size, prev_root_hex)` equals an *earlier* accepted checkpoint, not the latest one, and the consistency proof from that earlier checkpoint verifies: `STALE_PREV`. The producer is behind, not lying. Refuse and store no evidence. This is spec scenario 5.
3. `log_size < last.size`, or `(prev_size, prev_root_hex)` matches no accepted checkpoint, or the proof from the claimed prev fails: append a permanent `LOG_MUTATION_EVIDENCE` row with both signed bodies and return `CONTINUITY_FAIL`. Do not overwrite the last accepted row. This is spec scenario 2.
4. `(prev_size, prev_root_hex)` equals the latest accepted checkpoint, the proof verifies, and `log_size > last.size`: append the checkpoint and countersign.
- A checkpoint whose `created_at` is more than `cadence_sec + grace_sec` after the previous accepted `created_at`, using the test's injected clock: `CADENCE_VIOLATION`. The checkpoint can still be accepted when the proof holds; the alert is separate.
- Entries with `server_seq >` the maximum size any consulted witness has accepted are `UNWITNESSED`.
- Two witnesses accepting the same `(log_id, log_size)` with different `root_hex` is `EQUIVOCATION`.

Signed body, and these fields only:

```json
{"cadence_sec":0,"created_at":0,"log_id":"...","log_size":0,"prev_root_hex":"...","prev_size":0,"root_hex":"..."}
```

`fleetlog.Log.checkpoint` signs `size` and `root` only. Do not reuse that byte string for U12. Reuse `sign_schnorr` and `mth`.

`grace_sec` and `cadence_sec` need to be integers in the spec. This review does not pick them. Question 4.

## 2. Version and API claims

| Claim in the spec | Verdict | Evidence |
|---|---|---|
| `coincurve==21.0.0` exists and has a Linux aarch64 wheel | VERIFIED for CPython 3.9–3.13. No cp314 wheel (N5). | PyPI `https://pypi.org/pypi/coincurve/21.0.0/json`. `pip download --platform manylinux2014_aarch64 --python-version 312` saved `coincurve-21.0.0-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl` (1,613,642 bytes). Imported on this x86_64 venv: `coincurve 21.0.0`. `Author.sign` / `verify_event` from `fleetlog.py` succeeded. |
| `websockets==17.4` exists and has an aarch64 wheel | VERIFIED | PyPI JSON. Downloaded `websockets-17.4-cp312-cp312-manylinux2014_aarch64.manylinux_2_17_aarch64.manylinux_2_28_aarch64.whl`. Import `17.4`. `websockets.serve(handler, host, port)` still exists. The handler is `Callable[[ServerConnection], Awaitable[None]]`. One-argument handler round-tripped. Two-argument handler raised `TypeError` (M8). |
| `psycopg[binary]==3.3.9` exists with an aarch64 binary wheel | VERIFIED | `psycopg` 3.3.9 is `py3-none-any` and its `binary` extra depends on `psycopg-binary==3.3.9` (PyPI `requires_dist`). Downloaded `psycopg_binary-3.3.9-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` (4,132,657 bytes). Import on x86_64: `psycopg 3.3.9`. Wheels were not imported on ARM64. |
| SQLite ≥ 3.51.3 fixes the WAL-reset bug; 3.51.3 released 2026-03-13; the bug is in 3.7.0 through 3.51.2 | VERIFIED | `https://www.sqlite.org/releaselog/3_51_3.html` title "SQLite Release 3.51.3 On 2026-03-13" and the 3.51.3 bullet "Fix the WAL-reset database corruption bug". `https://www.sqlite.org/wal.html` §11: present from 3.7.0 (2010-07-21) through 3.51.2 (2026-01-09), fixed in 3.51.3 (2026-03-13). Tarball `https://www.sqlite.org/2026/sqlite-autoconf-3510300.tar.gz` returned HTTP 200. The 2025 URL for that file returned HTTP 404. |
| Target SQLite 3.53.4 exists | VERIFIED. It is not the current download. | `https://www.sqlite.org/releaselog/3_53_4.html` title "SQLite Release 3.53.4 On 2026-07-24". Tarball `https://www.sqlite.org/2026/sqlite-autoconf-3530400.tar.gz` downloaded (3.2 MB) and compiled. `https://www.sqlite.org/download.html` currently offers amalgamation 3.54.1. |
| `LD_LIBRARY_PATH=/usr/local/lib` after writing `libsqlite3.so` makes CPython report 3.53.4 | CORRECTED | See B3. The loaded name is `libsqlite3.so.0`. |
| Ubuntu 24.04 stock Python links SQLite 3.45.x and that is below 3.51.3 | VERIFIED, measured | This machine: Python 3.12.3, `sqlite3.sqlite_version` `3.45.1` with `LD_LIBRARY_PATH` unset, package `libsqlite3-0` `3.45.1-1ubuntu2.9`. Madison noble-updates is `3.45.1-1ubuntu2.12` (same upstream version). `ldd` of `_sqlite3...so` is `libsqlite3.so.0 => /lib/x86_64-linux-gnu/libsqlite3.so.0`. FTS5 is compiled in (`CREATE VIRTUAL TABLE ... fts5` succeeded on the stock library). |
| Ubuntu 26.04 stock Python's SQLite | VERIFIED as a package fact, not executed | Madison resolute-updates: `libsqlite3-0` `3.46.1-9ubuntu0.5`, `python3` `3.14.3`. packages.ubuntu.com resolute `libpython3.14-stdlib` depends on `libsqlite3-0 (>= 3.36.0)`. Same SONAME pattern as 24.04, which was measured. 3.46.1 is below 3.51.3. The 26.04 userland was not run (its glibc is newer than this VM's). |
| Oracle Linux 9 stock Python's SQLite | VERIFIED as RPM metadata, not executed | OL9 BaseOS latest aarch64 `primary.xml.gz` (repo metadata hash `274a0b48…`, fetched 2026-12-07): newest `sqlite-libs` aarch64 is `3.34.1-12.el9_9`; newest `python3` aarch64 is `3.9.25-17.0.1.el9_9`; `python3-libs` requires `libsqlite3.so.0()(64bit)`. AppStream primary `a09d27e4…`: `python3.11-libs` and `python3.12-libs` require `libsqlite3.so.0()(64bit)` and `sqlite-libs`. Newest sqlite in that AppStream primary is also `3.34.1-12.el9_9`. OL9 was not booted. |
| PostgreSQL 19 is the current supported release and has ARM64 packages | VERIFIED as a release and as package files. SQL probes did not run on 19. | `https://www.postgresql.org/support/versioning/`: version 19, current minor 19.0, supported Yes, first release November 19, 2026, final November 19, 2031. `https://www.postgresql.org/docs/19/index.html` title "PostgreSQL 19.0 Documentation" HTTP 200. PGDG pool lists `postgresql-19_19.0-2.pgdg24.04+1_arm64.deb` (HTML href uses `%2B`). `https://download.postgresql.org/pub/repos/yum/19/redhat/rhel-9-aarch64/repodata/repomd.xml` HTTP 200. Ubuntu 24.04's own archive installed 16.15 here. |
| `psycopg.AsyncConnection` with `autocommit=True` and `LISTEN`, consumed via an async iterator | VERIFIED on psycopg 3.3.9 | `AsyncConnection.notifies(self, *, timeout=None, stop_after=None)` is an async generator of `Notify` with fields `channel`, `payload`, `pid`. Probe connected, `LISTEN fleet_events`, and iterated `conn.notifies(timeout=..., stop_after=...)`. |
| `NOTIFY` is delivered only after commit, and in commit order | VERIFIED on 16.15; the 19 doc says the same | Probe: transaction A notified `A` and committed after transaction B notified `B`. Listener received `B` then `A`. A rolled-back `C` was not delivered. A listener that had run `SELECT 1` and not finished the transaction received nothing for 0.4 s; after `ROLLBACK` it received `HELD`. PostgreSQL 19 `https://www.postgresql.org/docs/19/sql-notify.html`: not delivered until and unless the notifying transaction commits; a listener inside a transaction is not told until that transaction ends; messages from different transactions are delivered in commit order. Identical payloads inside one transaction collapse (N2). |
| `pg_advisory_xact_lock` plus a counter row is gapless under concurrent writers and rollbacks; `nextval` is not | VERIFIED on 16.15 | 8 threads × 30 ops, rollback when `i % 3 == 0`, lock key 4100: 160 commits, `server_seq` 1..160, `gap_count` 0, counter 160. 4 threads × 20 `nextval` calls with the same rollback pattern: 80 values consumed, 52 kept, kept list gappy, 28 missing. A waiter blocked in `pg_advisory_xact_lock(4100)` acquired 0.501 s later, after the holder rolled back. PostgreSQL 19 functions-admin: `pg_advisory_xact_lock(bigint)` and `(integer, integer)`, "exclusive transaction-level advisory lock". `https://www.postgresql.org/docs/current/functions-sequence.html`: aborted `nextval` values are not reused, and sequences cannot be used to obtain gapless sequences. The single-session probe's next `nextval` after rolling back 81 was 82 (`skipped False`): successive return values stay consecutive; the gap is the consumed value that no committed row kept. |
| Table owner bypasses RLS; `FORCE ROW LEVEL SECURITY` changes that; `SET LOCAL` custom GUCs are visible to the policy | VERIFIED on 16.15 for the behaviors in M9, B4, and N6. Not re-run on 19. | Probe transcript, RLS block. PostgreSQL 19 row-security page, sentence cited under M9. `SET LOCAL app.actor_pub` inside a transaction was visible as `alice` and was `''` after commit. |
| WAL grows without bound while a reader holds a snapshot | VERIFIED on 3.53.4 (round-2 probe) | `wal_autocheckpoint=1000`, 4 KB rows: with a held `BEGIN; SELECT` reader the WAL went 6,184,152 → 37,595,032 bytes over commits 500 → 3,000; without it, it stayed at 4,128,272. After the reader committed, `TRUNCATE` returned `(0, 0, 0)` and 0 bytes. |
| SQLite 3.53.4 amalgamation compiles and loads with FTS5 on ARM64 | UNVERIFIED | Built and loaded on x86_64 only. No ARM toolchain was run. |
| `LD_LIBRARY_PATH` survives every way the harness is launched | UNVERIFIED and at risk | `sudo` resets the environment by default, and systemd units do not inherit the shell. If any step runs through `sudo` or a unit, the stock 3.45.1 library comes back. The preflight version check (exit 2) catches this. Install via `ldconfig` was not tested. |
| `PRAGMA wal_checkpoint(TRUNCATE)` returns three columns and column 0 is busy | VERIFIED on 3.53.4 | `cursor.description` names: `busy`, `log`, `checkpointed`. No-reader truncate returned `(0, 0, 0)` and the `-wal` file was 0 bytes. `https://www.sqlite.org/pragma.html#pragma_wal_checkpoint`: one row, three integers; first is 0 or 1 (busy); second is pages written to the WAL; third is pages moved back into the database. |
| A reader holding a snapshot stops WAL truncation and the file grows | VERIFIED on 3.53.4 | Probe `select_hold_busy100_2s`: WAL 1,656,272 bytes, checkpoint `(1, 402, 402)` in 0.105 s, then 0 bytes after the reader commits. `BEGIN` without `SELECT` did not hold the snapshot. A 1.0 s hold with `busy_timeout=5000` waited out the reader and returned busy 0 (B2). |
| `pg_wal_lsn_diff(pg_current_wal_lsn(), ...)` | VERIFIED on 16.15 and in the 19 docs. The spec marked it UNVERIFIED. | Probe returned a numeric (`26939416` on the second run). PostgreSQL 19 functions-admin: `pg_wal_lsn_diff(lsn1 pg_lsn, lsn2 pg_lsn) → numeric`, difference in bytes. `pg_current_wal_lsn() → pg_lsn`. |
| `time.perf_counter_ns()` is monotonic and comparable across processes on this Linux | VERIFIED here. The spec marked it UNVERIFIED. | Probe: child `perf_counter_ns()` fell strictly between the parent's before and after readings (`child_within_parent_window True`). `https://docs.python.org/3/library/time.html`: `perf_counter` "is a monotonic clock, i.e. a clock that cannot go backwards." The same page says "Changed in version 3.13: Use the same clock as `time.monotonic()`." This VM is Python 3.12.3, and the cross-process reading above is the 3.12 behavior on this kernel. |
| `fsync` of a directory opened `O_RDONLY` | VERIFIED on this Linux | Probe `dir_fsync_O_RDONLY ok`. |
| Ubuntu 24.04 `pg_hba` accepts the spec's TCP password DSN | VERIFIED on this image | `pg_hba.conf`: `host all all 127.0.0.1/32 scram-sha-256`. `listen_addresses` `localhost`, port 5432. The DSN connected. |
| PostgreSQL 19 behaves identically to 16.15 for every probe above | UNVERIFIED | Probes ran on 16.15. The 19 manual describes the same NOTIFY, RLS-owner, advisory-lock, sequence, and `pg_wal_lsn_diff` contracts. That is not a substitute for running the script on 19. |
| aarch64 wheels import and pass their tests on an A1 | UNVERIFIED | Wheels were downloaded on x86_64 and not executed. |
| Ubuntu 26.04 and OL9 Python processes, when actually started, report the SQLite version of the `libsqlite3.so.0` their packages require | UNVERIFIED as a process measurement | The dependency and the SONAME are in the package metadata, and the same SONAME was measured on Ubuntu 24.04. The 26.04 and OL9 binaries were not executed. |
| OL9 `pg_hba.conf` defaults | UNVERIFIED | The file was not on this VM. B4 tells the spec to write the lines instead of assuming them. |
| arXiv:2606.30306 Table 18's fifteen row texts | UNVERIFIED | Not fetched in this review. The spec already says it did not have the rows and invented OBL-01..15. B5 is about those rows being untestable, not about the paper. |

## 3. Probe script and output

Build that preceded the script, from the unpacked `sqlite-autoconf-3530400` tree:

```bash
gcc -O2 -shared -fPIC -DSQLITE_ENABLE_FTS5 -DSQLITE_THREADSAFE=1 \
  sqlite3.c -o spec-lib/libsqlite3.so -ldl -lpthread -lm
gcc -O2 -shared -fPIC -DSQLITE_ENABLE_FTS5 -DSQLITE_THREADSAFE=1 \
  -Wl,-soname,libsqlite3.so.0 \
  sqlite3.c -o good-lib/libsqlite3.so.0 -ldl -lpthread -lm
```

Clean interpreter, variable unset, after that build:

```text
clean_sqlite 3.45.1
LD None
assert_failed
```

`ldd` with `LD_LIBRARY_PATH` unset resolved `_sqlite3` to `/lib/x86_64-linux-gnu/libsqlite3.so.0`. With `LD_LIBRARY_PATH` pointed at `spec-lib` (only `libsqlite3.so`) it still resolved the system `libsqlite3.so.0`. Pointed at `good-lib`, it resolved `/tmp/harness-review/good-lib/libsqlite3.so.0` and Python printed `3.53.4`. On that library, before `probe_all.py`: `CREATE VIRTUAL TABLE t USING fts5(x)`, insert `'hello world'`, `SELECT x FROM t WHERE t MATCH 'hello'` returned `[('hello world',)]`. The transcript line `memory_fts5 []` is the same virtual table with no insert. Copying the no-SONAME object onto the filename `libsqlite3.so.0` also made Python print `3.53.4`.

The transcript below was captured with `LD_LIBRARY_PATH` already exported to `good-lib`, so its preamble line `stock assert:` prints `3.53.4`. That line is the working library, not the distro library. The following line `spec-named libsqlite3.so: 3.45.1` is the §8 filename. `soname libsqlite3.so.0: 3.53.4` is the working filename.

Postgres for the transcript was created with:

```sql
CREATE ROLE harness LOGIN PASSWORD 'harness_local_only';
CREATE ROLE harness_reader NOLOGIN;
GRANT harness_reader TO harness;
CREATE DATABASE harness_probe OWNER harness;
```

A second `CREATE ROLE harness` produced `ERROR: role "harness" already exists`.

### `probe_all.py`

```python
#!/usr/bin/env python3
"""Tiny probes for the harness-spec review. No secrets. Localhost only."""
from __future__ import annotations

import asyncio
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

DSN = os.environ["HARNESS_DSN"]
PY = sys.executable


def section(title: str) -> None:
    print(f"\n===== {title} =====")


def sqlite_checkpoint_and_wal() -> None:
    section("SQLite version, checkpoint columns, WAL growth")
    print("python", sys.version.split()[0], "sqlite", sqlite3.sqlite_version)
    c = sqlite3.connect(":memory:")
    c.execute("create virtual table t using fts5(x)")
    print("memory_fts5", list(c.execute("select x from t where t match 'x'")))
    opts = [r[0] for r in c.execute("pragma compile_options")]
    print("fts_compile", [o for o in opts if "FTS5" in o])

    td = tempfile.mkdtemp(prefix="walprobe_")
    path = os.path.join(td, "t.db")

    def new(uri=False):
        con = sqlite3.connect(path, isolation_level=None, uri=uri)
        return con

    w = new()
    w.execute("PRAGMA journal_mode=WAL")
    w.execute("PRAGMA synchronous=FULL")
    w.execute("CREATE TABLE t(x)")
    w.execute("INSERT INTO t VALUES (1)")
    cur = w.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    print("checkpoint_description", cur.description)
    row = cur.fetchone()
    print("truncate_no_reader", row, "ncols", len(row))
    wal = path + "-wal"
    print("wal_bytes_after_truncate", os.path.getsize(wal) if os.path.exists(wal) else None)

    # URI without uri=True
    literal = os.path.join(td, "file:literal.db?mode=ro")
    try:
        bad = sqlite3.connect("file:" + path + "?mode=ro")
        print("uri_default_false_opens", True, "rowcount_try", bad.execute("select count(*) from t").fetchone())
    except Exception as e:
        print("uri_default_false", type(e).__name__, str(e)[:180])
    try:
        good = sqlite3.connect("file:" + path + "?mode=ro", uri=True)
        print("uri_true_ro", good.execute("select count(*) from t").fetchone())
        try:
            good.execute("insert into t values (2)")
            print("uri_true_ro_write", "UNEXPECTED_SUCCESS")
        except Exception as e:
            print("uri_true_ro_write", type(e).__name__, str(e)[:120])
    except Exception as e:
        print("uri_true", type(e).__name__, str(e)[:180])

    def hold(do_select: bool, seconds: float, ready: threading.Event):
        con = sqlite3.connect(path, isolation_level=None)
        con.execute("BEGIN")
        if do_select:
            con.execute("SELECT count(*) FROM t")
        ready.set()
        time.sleep(seconds)
        con.execute("COMMIT")
        con.close()

    def grow_and_checkpoint(label: str, do_select: bool, busy_ms: int, hold_s: float):
        # fresh rows
        w.execute("BEGIN IMMEDIATE")
        blob = b"x" * 20000
        w.executemany("INSERT INTO t VALUES (?)", [(blob,) for _ in range(80)])
        w.execute("COMMIT")
        ready = threading.Event()
        th = threading.Thread(target=hold, args=(do_select, hold_s, ready))
        th.start()
        ready.wait()
        time.sleep(0.05)
        before = os.path.getsize(wal)
        ck = sqlite3.connect(path, isolation_level=None)
        ck.execute(f"PRAGMA busy_timeout={busy_ms}")
        t0 = time.perf_counter()
        result = ck.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        dt = time.perf_counter() - t0
        mid = os.path.getsize(wal)
        th.join()
        after_release = ck.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        after = os.path.getsize(wal) if os.path.exists(wal) else 0
        ck.close()
        print(
            label,
            "before", before,
            "during", result,
            f"dt={dt:.3f}s",
            "wal_during", mid,
            "after_release", after_release,
            "wal_after", after,
        )

    grow_and_checkpoint("select_hold_busy5000_1s", True, 5000, 1.0)
    grow_and_checkpoint("select_hold_busy100_2s", True, 100, 2.0)
    grow_and_checkpoint("begin_only_busy100_1s", False, 100, 1.0)
    w.close()

    dfd = os.open(td, os.O_RDONLY)
    os.fsync(dfd)
    os.close(dfd)
    print("dir_fsync_O_RDONLY", "ok", td)


def clocks_and_fs() -> None:
    section("clocks and filesystem type")
    a = time.perf_counter_ns()
    out = subprocess.check_output(
        [PY, "-c", "import time; print(time.perf_counter_ns())"], text=True
    ).strip()
    b = time.perf_counter_ns()
    print("parent_before", a)
    print("child", out)
    print("parent_after", b)
    print("child_within_parent_window", a < int(out) < b)
    print("time_ns", time.time_ns())
    for p in ["/", "/tmp", "/workspace"]:
        st = subprocess.check_output(["stat", "-f", "-c", "%T", p], text=True).strip()
        fm = subprocess.check_output(["findmnt", "-T", p, "-o", "FSTYPE,SOURCE", "-n"], text=True).strip()
        print(f"path={p} stat_T={st!r} findmnt={fm!r}")


def rfc9162() -> None:
    section("RFC 9162 consistency proof vs fleetlog.mth")
    sys.path.insert(0, "/workspace/research/30_poc/poc1_ledger")
    from fleetlog import leaf_hash, mth, Author, verify_event, Log, consistent_with
    import hashlib, json, inspect

    def largest_pow2_lt(n: int) -> int:
        k = 1
        while k * 2 < n:
            k *= 2
        return k

    def subproof(m, leaves, known):
        n = len(leaves)
        if m == n:
            return [] if known else [mth(leaves)]
        k = largest_pow2_lt(n)
        if m <= k:
            return subproof(m, leaves[:k], known) + [mth(leaves[k:])]
        return subproof(m - k, leaves[k:], False) + [mth(leaves[:k])]

    def proof(m, leaves):
        if not (0 < m < len(leaves)):
            raise ValueError("RFC 9162 PROOF requires 0 < m < n")
        return subproof(m, leaves, True)

    def verify(first_hash, first, second_hash, second, path):
        # RFC 9162 section 2.1.4.2. first and second are tree sizes.
        if not (0 < first < second):
            return False
        path = list(path)
        if len(path) == 0:
            return False
        if first & (first - 1) == 0:
            path = [first_hash] + path
        fn, sn = first - 1, second - 1
        while fn & 1:
            fn >>= 1
            sn >>= 1
        fr = sr = path[0]
        for c in path[1:]:
            if sn == 0:
                return False
            if (fn & 1) or fn == sn:
                fr = hashlib.sha256(b"\x01" + c + fr).digest()
                sr = hashlib.sha256(b"\x01" + c + sr).digest()
                if not (fn & 1):
                    while fn and not (fn & 1):
                        fn >>= 1
                        sn >>= 1
            else:
                sr = hashlib.sha256(b"\x01" + sr + c).digest()
            fn >>= 1
            sn >>= 1
        return fr == first_hash and sr == second_hash and sn == 0

    raw = [f"d{i}".encode() for i in range(7)]
    leaves = [leaf_hash(x) for x in raw]

    def sym(items):
        n = len(items)
        if n == 1:
            return items[0]
        k = largest_pow2_lt(n)
        return ("N", sym(items[:k]), sym(items[k:]))

    # Structural check against the picture in RFC 9162 section 2.1.5.
    # c = leaf d2, d = leaf d3, g = node(d0,d1), j = leaf d6,
    # i = node(d4,d5), k = MTH(first 4), l = MTH(last 3).
    labels = [f"d{i}" for i in range(7)]

    def smth(items):
        n = len(items)
        if n == 1:
            return items[0]
        k = largest_pow2_lt(n)
        return ("N", smth(items[:k]), smth(items[k:]))

    def ssub(m, items, known):
        n = len(items)
        if m == n:
            return [] if known else [smth(items)]
        k = largest_pow2_lt(n)
        if m <= k:
            return ssub(m, items[:k], known) + [smth(items[k:])]
        return ssub(m - k, items[k:], False) + [smth(items[:k])]

    def sproof(m, items):
        return ssub(m, items, True)

    p3 = sproof(3, labels)
    p4 = sproof(4, labels)
    p6 = sproof(6, labels)
    expect3 = ["d2", "d3", ("N", "d0", "d1"), smth(labels[4:])]
    expect4 = [smth(labels[4:])]
    expect6 = [("N", "d4", "d5"), "d6", smth(labels[:4])]
    print("proof3_matches_rfc_example", p3 == expect3, p3)
    print("proof4_matches_rfc_example", p4 == expect4, p4)
    print("proof6_matches_rfc_example", p6 == expect6, p6)

    ok = 0
    for n in (2, 3, 4, 5, 6, 7, 8, 9):
        lv = [leaf_hash(f"leaf-{i}".encode()) for i in range(n)]
        root = mth(lv)
        for m in range(1, n):
            pr = proof(m, lv)
            good = verify(mth(lv[:m]), m, root, n, pr)
            bad = verify(mth(lv[:m]), m, root, n, [hashlib.sha256(b"nope").digest(), *pr] if pr else pr)
            if not good or bad:
                print("FAIL", n, m, good, bad, len(pr))
            else:
                ok += 1
    print("verifier_roundtrip_cases", ok)
    # equal size is outside 2.1.4.2
    print("equal_size_rejected", verify(mth(leaves), 7, mth(leaves), 7, []) is False)

    # fleetlog consistent_with recomputes; it does not take a proof.
    print("consistent_with_params", inspect.signature(consistent_with))
    a = Author("cipher", b"test-cipher")
    ev1 = a.sign(4106, "{}", [["t", "memory"]], created_at=1700000000)
    ev2 = a.sign(4106, '{"n":2}', [["t", "memory"]], created_at=1700000001)
    print("author_seq_prev", [(t[0], t[1]) for t in ev1["tags"]], [(t[0], t[1][:12]) for t in ev2["tags"] if t[0] in ("seq", "prev")])
    # poison: sign a duplicate-style event then a real one, without the server storing the middle
    mid = a.sign(4108, '{"dup":true}', [["h", "h1"]], created_at=1700000002)
    nxt = a.sign(4106, '{"n":3}', [["t", "memory"]], created_at=1700000003)
    print("after_unstored_sign_next_seq", [t for t in nxt["tags"] if t[0] in ("seq", "prev")][0:2], "mid_id_prefix", mid["id"][:8])
    print("next_prev_is_mid", any(t[0] == "prev" and t[1] == mid["id"] for t in nxt["tags"]))
    ok_sig, why = verify_event(ev1)
    print("verify_event_valid", ok_sig, why)
    stranger = Author("stranger", b"not-on-list")
    sev = stranger.sign(4106, "{}", [], created_at=1700000004)
    print("verify_event_unlisted_but_valid_sig", verify_event(sev))
    # one-element tag crashes Log.verify
    td = tempfile.mkdtemp(prefix="logv_")
    lp = os.path.join(td, "l.jsonl")
    log = Log(lp)
    log.append(ev1)
    # rewrite tags in the stored line
    line = json.loads(open(lp).read())
    line["tags"] = [["onlyone"]]
    open(lp, "w").write(json.dumps(line) + "\n")
    try:
        print("log_verify_one_element_tag", Log(lp).verify())
    except Exception as e:
        print("log_verify_one_element_tag", type(e).__name__, str(e)[:160])


async def pg_async_listen() -> None:
    import psycopg

    section("psycopg async LISTEN / NOTIFY ordering")
    print("psycopg", psycopg.__version__)
    conn = await psycopg.AsyncConnection.connect(DSN, autocommit=True)
    await conn.execute("LISTEN fleet_events")
    print("listen_ok", True, "autocommit", conn.autocommit)

    async def collect(n, timeout):
        got = []
        async for note in conn.notifies(timeout=timeout, stop_after=n):
            got.append((note.channel, note.payload, note.pid))
            if len(got) >= n:
                break
        return got

    def sync_order():
        import psycopg as pg
        a = pg.connect(DSN, autocommit=False)
        b = pg.connect(DSN, autocommit=False)
        a.execute("SELECT pg_notify('fleet_events', 'A')")
        time.sleep(0.3)
        b.execute("SELECT pg_notify('fleet_events', 'B')")
        b.commit()
        time.sleep(0.2)
        a.commit()
        a.close()
        b.close()

    task = asyncio.create_task(collect(2, 5))
    await asyncio.sleep(0.1)
    await asyncio.to_thread(sync_order)
    print("commit_order_expect_B_then_A", await task)

    def sync_rollback_and_dup():
        import psycopg as pg
        c = pg.connect(DSN, autocommit=False)
        c.execute("SELECT pg_notify('fleet_events', 'C')")
        c.rollback()
        c.execute("SELECT pg_notify('fleet_events', 'SAME')")
        c.execute("SELECT pg_notify('fleet_events', 'SAME')")
        c.execute("SELECT pg_notify('fleet_events', 'OTHER')")
        c.commit()
        d = pg.connect(DSN, autocommit=False)
        d.execute("SELECT pg_notify('fleet_events', 'SAME')")
        d.commit()
        c.close()
        d.close()

    task = asyncio.create_task(collect(4, 5))
    await asyncio.sleep(0.05)
    await asyncio.to_thread(sync_rollback_and_dup)
    print("rollback_and_duplicate_payload", await task)

    # listener stuck in a transaction
    stuck = await psycopg.AsyncConnection.connect(DSN, autocommit=False)
    await stuck.execute("LISTEN fleet_events")
    await stuck.commit()
    await stuck.execute("SELECT 1")
    other = await psycopg.AsyncConnection.connect(DSN, autocommit=True)
    await other.execute("SELECT pg_notify('fleet_events', 'HELD')")
    during = []
    try:
        async for note in stuck.notifies(timeout=0.4, stop_after=1):
            during.append(note.payload)
    except Exception as e:
        during.append(type(e).__name__ + ":" + str(e)[:120])
    print("notify_while_listener_txn_open", during)
    await stuck.rollback()
    after = []
    async for note in stuck.notifies(timeout=1.0, stop_after=1):
        after.append(note.payload)
        break
    print("notify_after_listener_rollback", after)
    await stuck.close()
    await other.close()
    await conn.close()


def pg_locks_rls_and_gaps() -> None:
    import psycopg

    section("advisory lock, sequence gaps, RLS, SET LOCAL")
    print("server", psycopg.connect(DSN).execute("SELECT version()").fetchone()[0])

    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS events CASCADE")
        conn.execute("DROP TABLE IF EXISTS seq_counter CASCADE")
        conn.execute("DROP TABLE IF EXISTS perm_epochs CASCADE")
        conn.execute("DROP SEQUENCE IF EXISTS gap_seq")
        conn.execute(
            """
            CREATE TABLE seq_counter (
              id SMALLINT PRIMARY KEY CHECK (id = 1),
              next_seq BIGINT NOT NULL
            )
            """
        )
        conn.execute("INSERT INTO seq_counter VALUES (1, 0)")
        conn.execute("CREATE TABLE events (server_seq BIGINT PRIMARY KEY, id TEXT UNIQUE, scope TEXT)")
        conn.execute("CREATE SEQUENCE gap_seq")

    class Roll(Exception):
        pass

    def worker(wid, n, use_lock, results):
        committed = 0
        with psycopg.connect(DSN) as conn:
            for i in range(n):
                try:
                    with conn.transaction():
                        if use_lock:
                            conn.execute("SELECT pg_advisory_xact_lock(4100)")
                        row = conn.execute(
                            "UPDATE seq_counter SET next_seq = next_seq + 1 WHERE id = 1 RETURNING next_seq"
                        ).fetchone()
                        conn.execute(
                            "INSERT INTO events(server_seq, id, scope) VALUES (%s, %s, 'tenant_global')",
                            (row[0], f"w{wid}-{i}"),
                        )
                        if i % 3 == 0:
                            raise Roll()
                        committed += 1
                except Roll:
                    pass
        results[wid] = committed

    results = {}
    threads = [threading.Thread(target=worker, args=(i, 30, True, results)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with psycopg.connect(DSN) as conn:
        seqs = [r[0] for r in conn.execute("SELECT server_seq FROM events ORDER BY 1")]
        counter = conn.execute("SELECT next_seq FROM seq_counter").fetchone()[0]
    gaps = [b - a for a, b in zip(seqs, seqs[1:]) if b != a + 1]
    print(
        "locked_counter",
        "committed", sum(results.values()),
        "rows", len(seqs),
        "counter", counter,
        "min", seqs[0] if seqs else None,
        "max", seqs[-1] if seqs else None,
        "gap_count", len(gaps),
        "starts_at_1", seqs[:1] == [1],
    )

    # sequence gaps under rollback. nextval is consumed even when the transaction rolls back.
    def seq_worker(wid, n, out):
        consumed, kept = [], []
        with psycopg.connect(DSN) as conn:
            for i in range(n):
                try:
                    with conn.transaction():
                        v = conn.execute("SELECT nextval('gap_seq')").fetchone()[0]
                        consumed.append(v)
                        if i % 3 == 0:
                            raise Roll()
                        kept.append(v)
                except Roll:
                    pass
        out[wid] = (consumed, kept)

    out = {}
    threads = [threading.Thread(target=seq_worker, args=(i, 20, out)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    consumed = sorted(v for pair in out.values() for v in pair[0])
    kept = sorted(v for pair in out.values() for v in pair[1])
    print(
        "sequence_consumed", len(consumed),
        "sequence_kept", len(kept),
        "consumed_min_max", (consumed[0], consumed[-1]),
        "kept_is_gappy", any(b != a + 1 for a, b in zip(kept, kept[1:])),
        "missing_values", len(set(consumed) - set(kept)),
    )
    with psycopg.connect(DSN) as conn:
        try:
            with conn.transaction():
                rolled = conn.execute("SELECT nextval('gap_seq')").fetchone()[0]
                raise Roll()
        except Roll:
            pass
        nxt = conn.execute("SELECT nextval('gap_seq')").fetchone()[0]
        print("single_session_rollback_gap", "rolled_back_value", rolled, "next", nxt, "skipped", nxt != rolled + 1)

    # idempotency race without the advisory lock
    ready = threading.Event()
    errors = {}

    def racer(name):
        try:
            with psycopg.connect(DSN) as conn:
                with conn.transaction():
                    found = conn.execute("SELECT 1 FROM events WHERE id = 'race-id'").fetchone()
                    if name == "A":
                        ready.set()
                        time.sleep(0.4)
                    else:
                        ready.wait(3)
                        time.sleep(0.05)
                    if found:
                        errors[name] = "saw-existing"
                        return
                    row = conn.execute(
                        "UPDATE seq_counter SET next_seq = next_seq + 1 WHERE id = 1 RETURNING next_seq"
                    ).fetchone()
                    conn.execute(
                        "INSERT INTO events(server_seq, id, scope) VALUES (%s, 'race-id', 'tenant_global')",
                        (row[0],),
                    )
                    errors[name] = "inserted"
        except Exception as e:
            errors[name] = type(e).__name__ + ": " + str(e).split("\n")[0][:180]

    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DELETE FROM events WHERE id = 'race-id'")
    ta = threading.Thread(target=racer, args=("A",))
    tb = threading.Thread(target=racer, args=("B",))
    ta.start(); tb.start(); ta.join(); tb.join()
    print("race_without_lock", errors)

    # same race with the lock: B should observe A's row and not unique-fail
    ready2 = threading.Event()
    errors2 = {}

    def racer_locked(name):
        try:
            if name == "B":
                ready2.wait(3)
            with psycopg.connect(DSN) as conn:
                with conn.transaction():
                    conn.execute("SELECT pg_advisory_xact_lock(4100)")
                    found = conn.execute("SELECT 1 FROM events WHERE id = 'race-id-2'").fetchone()
                    if name == "A":
                        ready2.set()
                        time.sleep(0.4)
                    if found:
                        errors2[name] = "saw-existing"
                        return
                    row = conn.execute(
                        "UPDATE seq_counter SET next_seq = next_seq + 1 WHERE id = 1 RETURNING next_seq"
                    ).fetchone()
                    conn.execute(
                        "INSERT INTO events(server_seq, id, scope) VALUES (%s, 'race-id-2', 'tenant_global')",
                        (row[0],),
                    )
                    errors2[name] = "inserted"
        except Exception as e:
            errors2[name] = type(e).__name__ + ": " + str(e).split("\n")[0][:180]

    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DELETE FROM events WHERE id = 'race-id-2'")
    ta = threading.Thread(target=racer_locked, args=("A",))
    tb = threading.Thread(target=racer_locked, args=("B",))
    ta.start(); tb.start(); ta.join(); tb.join()
    print("race_with_lock", errors2)

    # lock released on rollback
    held = threading.Event()
    done = threading.Event()
    timing = {}

    def holder():
        try:
            with psycopg.connect(DSN) as conn:
                with conn.transaction():
                    conn.execute("SELECT pg_advisory_xact_lock(4100)")
                    held.set()
                    time.sleep(0.5)
                    raise Roll()
        except Roll:
            pass
        done.set()

    def waiter():
        held.wait(3)
        t0 = time.perf_counter()
        with psycopg.connect(DSN) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL lock_timeout = '3s'")
                conn.execute("SELECT pg_advisory_xact_lock(4100)")
                timing["wait_s"] = round(time.perf_counter() - t0, 3)
                timing["holder_done_before_acquire"] = done.is_set()

    threading.Thread(target=holder).start()
    threading.Thread(target=waiter).start()
    # join via events
    for _ in range(40):
        if "wait_s" in timing and done.is_set():
            break
        time.sleep(0.1)
    print("lock_released_on_rollback", timing)

    # RLS
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS events CASCADE")
        conn.execute("DROP TABLE IF EXISTS perm_epochs CASCADE")
        conn.execute("CREATE TABLE events (server_seq INT PRIMARY KEY, scope TEXT, body TEXT)")
        conn.execute(
            """
            CREATE TABLE perm_epochs (
              actor_pub TEXT NOT NULL, scope TEXT NOT NULL, epoch INT NOT NULL,
              granted INT NOT NULL, PRIMARY KEY (actor_pub, scope, epoch)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO events VALUES
              (1, 'tenant_global', 'g'),
              (2, 'agent_local:alice', 'a'),
              (3, 'team:red', 't'),
              (4, 'restricted:p', 'r')
            """
        )
        conn.execute(
            "INSERT INTO perm_epochs VALUES ('alice', 'team:red', 1, 1), ('alice', 'team:red', 2, 0)"
        )
        conn.execute("ALTER TABLE events ENABLE ROW LEVEL SECURITY")
        conn.execute(
            """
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
            )
            """
        )
        print("table_owner", conn.execute("SELECT tableowner FROM pg_tables WHERE tablename='events'").fetchone()[0])
        print("bypassrls", conn.execute("SELECT rolbypassrls, rolsuper FROM pg_roles WHERE rolname='harness'").fetchone())

    def show(label, sql_setup):
        with psycopg.connect(DSN) as conn:
            try:
                with conn.transaction():
                    for stmt in sql_setup:
                        conn.execute(stmt)
                    rows = conn.execute("SELECT server_seq, scope FROM events ORDER BY 1").fetchall()
                    print(label, rows)
            except Exception as e:
                print(label, type(e).__name__, str(e).split("\n")[0][:220])

    show("owner_no_guc", [])
    show("owner_set_local_guc", ["SET LOCAL app.actor_pub = 'alice'"])
    show(
        "set_role_reader_no_grant",
        ["SET LOCAL ROLE harness_reader", "SET LOCAL app.actor_pub = 'alice'"],
    )
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("GRANT SELECT ON events TO harness_reader")
    show(
        "set_role_reader_grant_events_only",
        ["SET LOCAL ROLE harness_reader", "SET LOCAL app.actor_pub = 'alice'"],
    )
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("GRANT SELECT ON perm_epochs TO harness_reader")
    show(
        "set_role_reader_grant_both_latest_epoch_revoked",
        ["SET LOCAL ROLE harness_reader", "SET LOCAL app.actor_pub = 'alice'"],
    )
    # flip latest epoch to granted and retest
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("UPDATE perm_epochs SET granted = 1 WHERE epoch = 2")
    show(
        "set_role_reader_latest_epoch_granted",
        ["SET LOCAL ROLE harness_reader", "SET LOCAL app.actor_pub = 'alice'"],
    )
    show("set_role_reader_guc_unset", ["SET LOCAL ROLE harness_reader"])

    # FORCE
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("ALTER TABLE events FORCE ROW LEVEL SECURITY")
    show("owner_force_no_policy_for_owner", ["SET LOCAL app.actor_pub = 'alice'"])
    try:
        with psycopg.connect(DSN) as conn:
            with conn.transaction():
                conn.execute("INSERT INTO events VALUES (9, 'tenant_global', 'new')")
            print("owner_insert_under_force", "committed")
    except Exception as e:
        print("owner_insert_under_force", type(e).__name__, str(e).split("\n")[0][:220])
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("ALTER TABLE events NO FORCE ROW LEVEL SECURITY")

    # SET LOCAL lifetime and custom GUC
    with psycopg.connect(DSN, autocommit=True) as conn:
        try:
            conn.execute("SET LOCAL app.actor_pub = 'alice'")
            val = conn.execute("SELECT current_setting('app.actor_pub', true)").fetchone()
            print("set_local_autocommit", val)
        except Exception as e:
            print("set_local_autocommit", type(e).__name__, str(e).split("\n")[0][:220])
    with psycopg.connect(DSN) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL app.actor_pub = 'alice'")
            inside = conn.execute("SELECT current_setting('app.actor_pub', true)").fetchone()
        outside = conn.execute("SELECT current_setting('app.actor_pub', true)").fetchone()
        print("set_local_transaction", "inside", inside, "after_commit", outside)
        try:
            missing = conn.execute("SELECT current_setting('app.actor_pub', false)").fetchone()
            print("missing_ok_false", missing)
        except Exception as e:
            print("missing_ok_false", type(e).__name__, str(e).split("\n")[0][:180])

    with psycopg.connect(DSN) as conn:
        diff = conn.execute("SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), '0/0')").fetchone()[0]
        print("pg_wal_lsn_diff", diff)
        print(
            "advisory_funcs",
            conn.execute(
                "SELECT proname, pg_get_function_identity_arguments(oid) FROM pg_proc WHERE proname = 'pg_advisory_xact_lock' ORDER BY 2"
            ).fetchall(),
        )


def websockets_and_versions() -> None:
    section("websockets 17 serve signature and coincurve import")
    import inspect
    import websockets
    import coincurve

    print("websockets", websockets.__version__, "serve", inspect.signature(websockets.serve))
    print("coincurve", coincurve.__version__)

    async def once():
        async def handler(ws):
            await ws.send("ok")

        async with websockets.serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
                print("roundtrip", await ws.recv())

        async def twoarg(ws, path):
            await ws.send(path)

        try:
            async with websockets.serve(twoarg, "127.0.0.1", 0) as server:
                port = server.sockets[0].getsockname()[1]
                async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
                    print("twoarg_handler", await asyncio.wait_for(ws.recv(), 1))
        except Exception as e:
            print("twoarg_handler", type(e).__name__, str(e)[:200])

    asyncio.run(once())


def main() -> None:
    print("probe_host", os.uname().machine, os.uname().release)
    sqlite_checkpoint_and_wal()
    clocks_and_fs()
    rfc9162()
    asyncio.run(pg_async_listen())
    pg_locks_rls_and_gaps()
    websockets_and_versions()
    print("\n===== DONE =====")


if __name__ == "__main__":
    main()
```

### Transcript

```text
=== command preamble ===
stock assert:
3.53.4
spec-named libsqlite3.so:
3.45.1
soname libsqlite3.so.0:
3.53.4
second CREATE ROLE:
ERROR:  role "harness" already exists
=== probe_all.py ===
connection handler failed
Traceback (most recent call last):
  File "/tmp/harness-review/venv/lib/python3.12/site-packages/websockets/asyncio/server.py", line 762, in protocol_handler
    await handler(connection)
          ^^^^^^^^^^^^^^^^^^^
TypeError: websockets_and_versions.<locals>.once.<locals>.twoarg() missing 1 required positional argument: 'path'
probe_host x86_64 6.12.115+

===== SQLite version, checkpoint columns, WAL growth =====
python 3.12.3 sqlite 3.53.4
memory_fts5 []
fts_compile ['ENABLE_FTS5']
checkpoint_description (('busy', None, None, None, None, None, None), ('log', None, None, None, None, None, None), ('checkpointed', None, None, None, None, None, None))
truncate_no_reader (0, 0, 0) ncols 3
wal_bytes_after_truncate 0
uri_default_false OperationalError unable to open database file
uri_true_ro (1,)
uri_true_ro_write OperationalError attempt to write a readonly database
select_hold_busy5000_1s before 1656272 during (0, 0, 0) dt=1.035s wal_during 0 after_release (0, 0, 0) wal_after 0
select_hold_busy100_2s before 1656272 during (1, 402, 402) dt=0.105s wal_during 1656272 after_release (0, 0, 0) wal_after 0
begin_only_busy100_1s before 1656272 during (0, 0, 0) dt=0.004s wal_during 0 after_release (0, 0, 0) wal_after 0
dir_fsync_O_RDONLY ok /tmp/walprobe_3clbb0pn

===== clocks and filesystem type =====
parent_before 1174611574255
child 1174619393413
parent_after 1174621166625
child_within_parent_window True
time_ns 1796618293352368625
path=/ stat_T='ext2/ext3' findmnt='ext4   /dev/vdc'
path=/tmp stat_T='ext2/ext3' findmnt='ext4   /dev/vdc'
path=/workspace stat_T='ext2/ext3' findmnt='ext4   /dev/vdc'

===== RFC 9162 consistency proof vs fleetlog.mth =====
proof3_matches_rfc_example True ['d2', 'd3', ('N', 'd0', 'd1'), ('N', ('N', 'd4', 'd5'), 'd6')]
proof4_matches_rfc_example True [('N', ('N', 'd4', 'd5'), 'd6')]
proof6_matches_rfc_example True [('N', 'd4', 'd5'), 'd6', ('N', ('N', 'd0', 'd1'), ('N', 'd2', 'd3'))]
verifier_roundtrip_cases 36
equal_size_rejected True
consistent_with_params (witnessed: 'dict', log: 'Log') -> 'bool'
author_seq_prev [('t', 'memory'), ('seq', '1')] [('seq', '2'), ('prev', '0358a0e84551')]
after_unstored_sign_next_seq [['seq', '4'], ['prev', 'cbad116a70d940afcef2c4bb015f8edf43ff7cf468b8ef6e412e7919e5c83b1b']] mid_id_prefix cbad116a
next_prev_is_mid True
verify_event_valid True ok
verify_event_unlisted_but_valid_sig (True, 'ok')
log_verify_one_element_tag {'events': 1, 'problems': [(0, 'id-mismatch')]}

===== psycopg async LISTEN / NOTIFY ordering =====
psycopg 3.3.9
listen_ok True autocommit True
commit_order_expect_B_then_A [('fleet_events', 'B', 9582), ('fleet_events', 'A', 9581)]
rollback_and_duplicate_payload [('fleet_events', 'SAME', 9583), ('fleet_events', 'OTHER', 9583), ('fleet_events', 'SAME', 9584)]
notify_while_listener_txn_open []
notify_after_listener_rollback ['HELD']

===== advisory lock, sequence gaps, RLS, SET LOCAL =====
server PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1) on x86_64-pc-linux-gnu, compiled by gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0, 64-bit
locked_counter committed 160 rows 160 counter 160 min 1 max 160 gap_count 0 starts_at_1 True
sequence_consumed 80 sequence_kept 52 consumed_min_max (1, 80) kept_is_gappy True missing_values 28
single_session_rollback_gap rolled_back_value 81 next 82 skipped False
race_without_lock {'B': 'inserted', 'A': 'UniqueViolation: duplicate key value violates unique constraint "events_id_key"'}
race_with_lock {'A': 'inserted', 'B': 'saw-existing'}
lock_released_on_rollback {'wait_s': 0.501, 'holder_done_before_acquire': True}
table_owner harness
bypassrls (False, False)
owner_no_guc [(1, 'tenant_global'), (2, 'agent_local:alice'), (3, 'team:red'), (4, 'restricted:p')]
owner_set_local_guc [(1, 'tenant_global'), (2, 'agent_local:alice'), (3, 'team:red'), (4, 'restricted:p')]
set_role_reader_no_grant InsufficientPrivilege permission denied for table events
set_role_reader_grant_events_only InsufficientPrivilege permission denied for table perm_epochs
set_role_reader_grant_both_latest_epoch_revoked [(1, 'tenant_global'), (2, 'agent_local:alice')]
set_role_reader_latest_epoch_granted [(1, 'tenant_global'), (2, 'agent_local:alice'), (3, 'team:red')]
set_role_reader_guc_unset [(1, 'tenant_global')]
owner_force_no_policy_for_owner [(1, 'tenant_global'), (2, 'agent_local:alice'), (3, 'team:red')]
owner_insert_under_force InsufficientPrivilege new row violates row-level security policy for table "events"
set_local_autocommit ('',)
set_local_transaction inside ('alice',) after_commit ('',)
missing_ok_false ('',)
pg_wal_lsn_diff 26939416
advisory_funcs [('pg_advisory_xact_lock', 'bigint'), ('pg_advisory_xact_lock', 'integer, integer')]

===== websockets 17 serve signature and coincurve import =====
websockets 17.4 serve (handler: 'Callable[[ServerConnection], Awaitable[None]]', host: 'str | None' = None, port: 'int | None' = None, *, origins: 'Sequence[Origin | re.Pattern[str] | None] | None' = None, extensions: 'Sequence[ServerExtensionFactory] | None' = None, subprotocols: 'Sequence[Subprotocol] | None' = None, select_subprotocol: 'Callable[[ServerConnection, Sequence[Subprotocol]], Subprotocol | None] | None' = None, compression: 'str | None' = 'deflate', process_request: 'Callable[[ServerConnection, Request], Awaitable[Response | None] | Response | None] | None' = None, process_response: 'Callable[[ServerConnection, Request, Response], Awaitable[Response | None] | Response | None] | None' = None, server_header: 'str | None' = 'Python/3.12 websockets/17.4', open_timeout: 'float | None' = 10, ping_interval: 'float | None' = 20, ping_timeout: 'float | None' = 20, close_timeout: 'float | None' = 10, max_size: 'int | None | tuple[int | None, int | None]' = 1048576, max_queue: 'int | None | tuple[int | None, int | None]' = 16, write_limit: 'int | tuple[int, int | None]' = 32768, logger: 'LoggerLike | None' = None, create_connection: 'type[ServerConnection] | None' = None, **kwargs: 'Any') -> 'Server'
coincurve 21.0.0
roundtrip ok
twoarg_handler ConnectionClosedError received 1011 (internal error); then sent 1011 (internal error)

===== DONE =====
```


## 4. Questions only the owner can answer

1. Is U11-A required to stay at 1,000 writes, 10% retries, 10% SIGKILL between commit and OK, 10% retractions, and 4 readers holding 60 s snapshots? B1 treats those numbers as the test. A smaller run is a different test.
2. If both engines pass the synthesis gates, should the harness name a winner? B2 removes the "SQLite wins ties" rule and leaves the choice in the receipt.
3. Which false-owner-escalation gate is binding: the synthesis's ≤10% of benign controls, the spec's `> 1/50`, or zero?
4. What are `cadence_sec` and `grace_sec`? Does a passing local dual mock close U12, or does U12 stay open until two independent third-party continuity witnesses are named?
5. Is a turn "the reads the harness lists, then one tool call"? If a turn is a WebSocket session, a platform turn, or something else, B5's definition has to change.
6. Is Oracle Linux 9 a machine the first run must succeed on? Its default `python3` is 3.9.25 and its `sqlite-libs` is 3.34.1. Ubuntu 24.04 is the other named target, and its stock SQLite is 3.45.1.

## 5. What already matches the sources

These claims survived the probes and the file comparison. They are not findings.

- Kinds 4100–4109 sit in the regular NIP-01 range. `fleetlog.canon` / `event_id` match the id formula in §3.
- `pg_advisory_xact_lock(4100)` plus `UPDATE seq_counter ... RETURNING` in one transaction was gapless across 8 writers and rollbacks (probe).
- `NOTIFY` after commit, in commit order, on an autocommit listener, behaved as §3 and the PostgreSQL 19 `NOTIFY` page say (probe).
- `PRAGMA wal_checkpoint(TRUNCATE)` column 0 is `busy` (probe and `https://www.sqlite.org/pragma.html#pragma_wal_checkpoint`).
- The WAL-reset floor of 3.51.3 is a real 2026-03-13 fix (`wal.html` §11).
- `websockets` 17.4 still serves the PoC's one-argument `handle(self, ws)`.
- Directory `fsync` on an `O_RDONLY` fd succeeded on this kernel.
- On this Ubuntu image, scram on `127.0.0.1` accepted the spec DSN.

## 6. Self red-team (revision of the same night)

After the first push I reviewed this file against the same rules: prove, don't assume, and mark anything unprobed. These are the claims I changed, and why.

1. **Reviewer identity.** The first version named the wrong model in the header and in the sign-off. The platform reports Claude Opus 5.5. Both places now say so, and the date carries its time zone.
2. **B2 overclaim.** The first version said the tie rule "cannot select Postgres". The narrower true claim: its SQLite-starvation arm is measured after the readers exit, when the WAL is already truncated, and "busy retries" is undefined. Wording fixed.
3. **B2 fix was impossible.** The first version had the appender write `commit_ns` into the committed row. That time is only known after `COMMIT` returns. Replaced with an after-commit side log joined to the subscriber's receive log on `server_seq`.
4. **B4 / OBL-11 overclaim.** The first version said the RLS policy had no arm for `team:` or `restricted:`. Its `perm_epochs` EXISTS arm covers any granted scope; `team:red` was returned through it in the probe. The "add arms" fix is withdrawn. What remains is that `restricted:` has no rule beyond a plain grant.
5. **B5 `ev_fts`.** "Do not hash `ev_fts`" was too broad. Hashing its ordered rows is fine; only the shadow tables are unstable. Kind 4110 is now labeled as my proposal, not a fact from the spec.
6. **B6 witness rules contradicted spec scenario 5.** My first rule set sent a stale-but-honest producer to `CONTINUITY_FAIL` with mutation evidence. The rules are now ordered so replays and stale prevs return `STALE_PREV` with no evidence, and only an unknown prev, a shrink, or a failed proof is `CONTINUITY_FAIL`. The PoC's single tamper case (a prepended junk hash) is still the only negative test I ran. A build should also test a changed leaf, a truncated proof, and an extra proof hash.
7. **M4 fix undercounted Postgres.** "Postmaster `VmHWM`, no children" leaves out the backends where the work memory lives. Replaced with cgroup v2 `memory.peak` per engine, falling back to summed PSS. Both mechanisms were checked to exist here (round-2 probe); neither was run on A1.
8. **Missed finding, now M10.** Per-author `seq`/`prev` continuity and 8 unpinned concurrent senders conflict. This is design analysis from §3 and §4, not a probe.
9. **Version table.** WAL growth under a held reader is now measured (round-2 probe) instead of inferred. Compiling the amalgamation on ARM64 is now marked UNVERIFIED. Added the risk that `sudo` or systemd drops `LD_LIBRARY_PATH`.

Counts after revision: 7 BLOCKER, 10 MAJOR, 6 MINOR.

### Round-2 probe source (`probe_round2.py`, run under the 3.53.4 SONAME build)

```python
#!/usr/bin/env python3
"""Round-2 probes: WAL growth under a held snapshot; memory measures available."""
import os, sqlite3, subprocess, tempfile, threading, time

print("sqlite", sqlite3.sqlite_version)

def wal_growth(hold_reader: bool):
    td = tempfile.mkdtemp(prefix="walgrow_")
    path = os.path.join(td, "t.db")
    w = sqlite3.connect(path, isolation_level=None)
    w.execute("PRAGMA journal_mode=WAL")
    w.execute("PRAGMA synchronous=FULL")
    w.execute("PRAGMA wal_autocheckpoint=1000")
    w.execute("CREATE TABLE t(x BLOB)")
    stop = threading.Event()
    ready = threading.Event()

    def reader():
        r = sqlite3.connect(path, isolation_level=None)
        r.execute("BEGIN")
        r.execute("SELECT count(*) FROM t").fetchone()
        ready.set()
        stop.wait()
        r.execute("COMMIT")
        r.close()

    th = None
    if hold_reader:
        th = threading.Thread(target=reader)
        th.start()
        ready.wait()
    blob = b"y" * 4000
    sizes = []
    for i in range(1, 3001):
        w.execute("INSERT INTO t VALUES (?)", (blob,))
        if i % 500 == 0:
            sizes.append((i, os.path.getsize(path + "-wal")))
    stop.set()
    if th:
        th.join()
    after = w.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    print(f"hold_reader={hold_reader} wal_bytes_by_commit={sizes} "
          f"truncate_after_release={after} wal_after={os.path.getsize(path + '-wal')}")
    w.close()

wal_growth(False)
wal_growth(True)

print("--- memory measures ---")
pid = os.getpid()
print("smaps_rollup_exists", os.path.exists(f"/proc/{pid}/smaps_rollup"))
with open(f"/proc/{pid}/smaps_rollup") as f:
    print("smaps_rollup_fields", [l.split(":")[0] for l in f if l.startswith(("Rss", "Pss"))])
cg = open("/proc/self/cgroup").read().strip()
print("cgroup_line", cg)
fs = subprocess.check_output(["stat", "-fc", "%T", "/sys/fs/cgroup"], text=True).strip()
print("cgroup_fs", fs)
rel = cg.split("::", 1)[-1] if "::" in cg else ""
peak = f"/sys/fs/cgroup{rel}/memory.peak"
print("memory.peak_path", peak, "exists", os.path.exists(peak))
print("kernel", os.uname().release)
print("systemd-run", subprocess.run(["which", "systemd-run"], capture_output=True, text=True).stdout.strip())
```

### Round-2 transcript

The six `Rss:`/`Pss:` lines come from a separate `grep` of `/proc/<pid>/smaps_rollup` for the three running Postgres 16 processes; they are not printed by the script above.

```text
sqlite 3.53.4
hold_reader=False wal_bytes_by_commit=[(500, 4120032), (1000, 4128272), (1500, 4128272), (2000, 4128272), (2500, 4128272), (3000, 4128272)] truncate_after_release=(0, 0, 0) wal_after=0
hold_reader=True wal_bytes_by_commit=[(500, 6184152), (1000, 12397112), (1500, 18667752), (2000, 25029032), (2500, 31312032), (3000, 37595032)] truncate_after_release=(0, 0, 0) wal_after=0
--- memory measures ---
smaps_rollup_exists True
smaps_rollup_fields ['Rss', 'Pss', 'Pss_Dirty', 'Pss_Anon', 'Pss_File', 'Pss_Shmem']
cgroup_line 0::/system.slice/pod-hglesgent5hxjgvo2vriucdzge-931810c6/cursor-agent/workload
cgroup_fs cgroup2fs
memory.peak_path /sys/fs/cgroup/system.slice/pod-hglesgent5hxjgvo2vriucdzge-931810c6/cursor-agent/workload/memory.peak exists True
kernel 6.12.115+
systemd-run /usr/bin/systemd-run
Rss: pid=8872 31348 kB kB
Pss: pid=8872 15551 kB kB
Rss: pid=8873 23004 kB kB
Pss: pid=8873 15905 kB kB
Rss: pid=8874 7828 kB kB
Pss: pid=8874 1671 kB kB
```

Model: Claude Opus 5.5 (as reported by the platform; run as a Grok Build cloud agent). Date: 2026-12-06 America/New_York (2026-12-07 UTC).
