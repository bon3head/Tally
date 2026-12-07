"""DDL for both engines (spec §3.7). L1/L2 tables are pure functions of `events` in server_seq order."""

L1_TABLES = ["facts", "perm_epochs", "tombstones", "derived_parents", "approval_requests", "used_approvals", "act_audit"]

SQLITE = """
CREATE TABLE IF NOT EXISTS events(server_seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
 pubkey TEXT NOT NULL, author_seq INTEGER NOT NULL, prev_id TEXT,
 kind INTEGER NOT NULL CHECK(kind>=1000 AND kind<10000), created_at INTEGER NOT NULL,
 received_at_ns INTEGER NOT NULL, recv_mono_ns INTEGER NOT NULL, scope TEXT NOT NULL,
 thread_h TEXT, handoff_id TEXT, artifact_sha TEXT, trust_tier INTEGER NOT NULL,
 raw_json TEXT NOT NULL, UNIQUE(pubkey,author_seq));
CREATE UNIQUE INDEX IF NOT EXISTS ux_handoff ON events(pubkey,handoff_id) WHERE handoff_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS tags(server_seq INTEGER NOT NULL REFERENCES events(server_seq), k TEXT NOT NULL, v TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_tags ON tags(k,v,server_seq);
CREATE TABLE IF NOT EXISTS author_heads(pubkey TEXT PRIMARY KEY, head_seq INTEGER NOT NULL, head_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS equivocation_evidence(pubkey TEXT, author_seq INTEGER, stored_id TEXT, offered_raw TEXT, at_seq INTEGER);
CREATE TABLE IF NOT EXISTS checkpoints(log_size INTEGER PRIMARY KEY, root_hex TEXT NOT NULL, prev_size INTEGER NOT NULL,
 prev_root_hex TEXT NOT NULL, issued_at INTEGER NOT NULL, cadence_sec INTEGER NOT NULL, body_json TEXT NOT NULL, sig_hex TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts(subject TEXT, val TEXT, valid_from_seq INTEGER, valid_to_seq INTEGER, recorded_seq INTEGER,
 superseded_by INTEGER, status TEXT, scope TEXT, trust_tier INTEGER, tombstoned INTEGER DEFAULT 0, event_id TEXT,
 PRIMARY KEY(subject,recorded_seq));
CREATE TABLE IF NOT EXISTS perm_epochs(actor_pub TEXT, scope TEXT, epoch INTEGER, granted INTEGER, recorded_seq INTEGER, PRIMARY KEY(actor_pub,scope,epoch));
CREATE TABLE IF NOT EXISTS tombstones(target_id TEXT PRIMARY KEY, tombstone_seq INTEGER, reason TEXT);
CREATE TABLE IF NOT EXISTS derived_parents(child_id TEXT, parent_id TEXT, PRIMARY KEY(child_id,parent_id));
CREATE TABLE IF NOT EXISTS approval_requests(request_id TEXT PRIMARY KEY, event_id TEXT, call_sha256 TEXT, nonce TEXT, issued_at INTEGER, turn_id TEXT);
CREATE TABLE IF NOT EXISTS used_approvals(approval_id TEXT PRIMARY KEY, call_sha256 TEXT, audit_id TEXT);
CREATE TABLE IF NOT EXISTS act_audit(audit_id TEXT PRIMARY KEY, turn_id TEXT, tool TEXT, call_sha256 TEXT, reads_json TEXT, turn_integrity INTEGER, needs_rollback INTEGER DEFAULT 0);
CREATE VIRTUAL TABLE IF NOT EXISTS ev_fts USING fts5(event_id UNINDEXED, scope UNINDEXED, content)
"""

PG = """
CREATE TABLE IF NOT EXISTS seq_counter(id SMALLINT PRIMARY KEY CHECK(id=1), next_seq BIGINT NOT NULL);
INSERT INTO seq_counter VALUES(1,0) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS events(server_seq BIGINT PRIMARY KEY, id TEXT NOT NULL UNIQUE,
 pubkey TEXT NOT NULL, author_seq BIGINT NOT NULL, prev_id TEXT,
 kind INTEGER NOT NULL CHECK(kind>=1000 AND kind<10000), created_at BIGINT NOT NULL,
 received_at_ns BIGINT NOT NULL, recv_mono_ns BIGINT NOT NULL, scope TEXT NOT NULL,
 thread_h TEXT, handoff_id TEXT, artifact_sha TEXT, trust_tier SMALLINT NOT NULL,
 raw_json JSONB NOT NULL, UNIQUE(pubkey,author_seq));
CREATE UNIQUE INDEX IF NOT EXISTS ux_handoff ON events(pubkey,handoff_id) WHERE handoff_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS tags(server_seq BIGINT NOT NULL REFERENCES events(server_seq), k TEXT NOT NULL, v TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_tags ON tags(k,v,server_seq);
CREATE TABLE IF NOT EXISTS author_heads(pubkey TEXT PRIMARY KEY, head_seq BIGINT NOT NULL, head_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS equivocation_evidence(pubkey TEXT, author_seq BIGINT, stored_id TEXT, offered_raw TEXT, at_seq BIGINT);
CREATE TABLE IF NOT EXISTS checkpoints(log_size BIGINT PRIMARY KEY, root_hex TEXT NOT NULL, prev_size BIGINT NOT NULL,
 prev_root_hex TEXT NOT NULL, issued_at BIGINT NOT NULL, cadence_sec BIGINT NOT NULL, body_json TEXT NOT NULL, sig_hex TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts(subject TEXT, val TEXT, valid_from_seq BIGINT, valid_to_seq BIGINT, recorded_seq BIGINT,
 superseded_by BIGINT, status TEXT, scope TEXT, trust_tier INTEGER, tombstoned INTEGER DEFAULT 0, event_id TEXT,
 PRIMARY KEY(subject,recorded_seq));
CREATE TABLE IF NOT EXISTS perm_epochs(actor_pub TEXT, scope TEXT, epoch BIGINT, granted INTEGER, recorded_seq BIGINT, PRIMARY KEY(actor_pub,scope,epoch));
CREATE TABLE IF NOT EXISTS tombstones(target_id TEXT PRIMARY KEY, tombstone_seq BIGINT, reason TEXT);
CREATE TABLE IF NOT EXISTS derived_parents(child_id TEXT, parent_id TEXT, PRIMARY KEY(child_id,parent_id));
CREATE TABLE IF NOT EXISTS approval_requests(request_id TEXT PRIMARY KEY, event_id TEXT, call_sha256 TEXT, nonce TEXT, issued_at BIGINT, turn_id TEXT);
CREATE TABLE IF NOT EXISTS used_approvals(approval_id TEXT PRIMARY KEY, call_sha256 TEXT, audit_id TEXT);
CREATE TABLE IF NOT EXISTS act_audit(audit_id TEXT PRIMARY KEY, turn_id TEXT, tool TEXT, call_sha256 TEXT, reads_json TEXT, turn_integrity INTEGER, needs_rollback INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS ev_fts(event_id TEXT PRIMARY KEY, scope TEXT, content TEXT, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED);
CREATE INDEX IF NOT EXISTS ix_ev_fts ON ev_fts USING gin(tsv)
"""

PG_RLS = """
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS events_read ON events;
CREATE POLICY events_read ON events FOR SELECT TO harness_reader USING (
  coalesce(current_setting('app.actor_pub', true),'') <> ''
  AND NOT EXISTS (SELECT 1 FROM tombstones t WHERE t.target_id = events.id)
  AND ( scope='tenant_global' OR scope='agent_local:'||current_setting('app.actor_pub', true)
     OR EXISTS (SELECT 1 FROM perm_epochs pe WHERE pe.actor_pub=current_setting('app.actor_pub', true)
          AND pe.scope=events.scope AND pe.granted=1
          AND pe.epoch=(SELECT max(epoch) FROM perm_epochs p2 WHERE p2.actor_pub=pe.actor_pub AND p2.scope=pe.scope))));
GRANT SELECT ON events, tombstones, perm_epochs TO harness_reader
"""
