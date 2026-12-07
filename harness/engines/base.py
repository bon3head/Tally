"""Engine-neutral appender (spec §3.3–§3.8). One logical write = Store.append(). Subclasses provide the
connection, the transaction primitives and the server_seq allocation; everything else is shared so both engines
run the identical algorithm."""
from __future__ import annotations
import hashlib, json, os, re, threading, time
from .. import config, merkle, nip01, reducer
from ..witness import cp_body, sign_cp

SCOPE_RE = re.compile(r"^(tenant_global|agent_local:[0-9a-f]{64}|team:[a-z0-9_-]{1,64}|restricted:[a-z0-9_-]{1,64})$")
MAX_EVENT_BYTES = 65536                          # ARBITRARY size limit (spec §3.4 step 1)
CHECKPOINT_TABLES = ("checkpoints",)


class Result(tuple):
    """(ok, message, server_seq)."""
    def __new__(cls, ok, msg, seq=None):
        return super().__new__(cls, (ok, msg, seq))
    ok = property(lambda s: s[0]); msg = property(lambda s: s[1]); seq = property(lambda s: s[2])


class FaultKill(BaseException):
    """Raised by in-process fault hooks (mutation tests); the relay converts real faults into SIGKILL."""


class Store:
    engine = "base"

    def __init__(self, seed: int, data_dir: str, fault=None, clock=None):
        self.seed, self.data_dir = seed, data_dir
        self.keys = nip01.keyring(seed)
        self.registry = {k.pub: config.ROLE_TIER[n] for n, k in self.keys.items() if n in config.ROLE_TIER}
        self.role = {k.pub: n for n, k in self.keys.items()}
        self.owner_pubs = {self.keys["owner"].pub}
        self.gate_pubs = {self.keys["gate"].pub}
        self.logkey = self.keys["logkey"]
        self.blob_dir = os.path.join(data_dir, "artifacts", "sha256")
        os.makedirs(self.blob_dir, exist_ok=True)
        self.fault = fault or (lambda point, ev=None, seq=None: False)
        self.clock = clock or (lambda: int(time.time()))
        self.cp_lock = threading.Lock()
        self.checkpoint_lag_max = 0
        self.patches = set()                    # mutation switches (spec §7.3)

    # ---- engine primitives (subclass) ----
    def q(self, sql, params=()):                # returns list of tuples
        raise NotImplementedError
    def begin_write(self): raise NotImplementedError
    def commit(self): raise NotImplementedError
    def rollback(self): raise NotImplementedError
    def next_seq(self) -> int: raise NotImplementedError
    def close(self): pass

    # ---- validation (step 1) ----
    def validate(self, ev):
        raw = nip01.cjson(ev)
        if len(raw.encode()) > MAX_EVENT_BYTES:
            return "invalid: event too large"
        for f in ("id", "pubkey", "created_at", "kind", "tags", "content", "sig"):
            if f not in ev:
                return f"invalid: missing field {f}"
        if not isinstance(ev["tags"], list) or not all(isinstance(t, list) and all(isinstance(x, str) for x in t) for t in ev["tags"]):
            return "invalid: malformed tags"
        if not isinstance(ev["content"], str) or nip01.has_c0(ev):
            return "invalid: content or tags contain C0 control characters"
        ok, why = nip01.verify_event(ev)
        if not ok and "skip_sig" not in self.patches:
            return f"invalid: {why}"
        if ev["pubkey"] not in self.registry and "skip_allowlist" not in self.patches:
            return "restricted: pubkey not on allowlist"
        k = ev["kind"]
        if not isinstance(k, int) or not (config.REGULAR_MIN <= k < config.REGULAR_MAX):
            return "invalid: non-regular kind"
        seq = nip01.tag(ev, "seq")
        if seq is None or not seq.isdigit() or int(seq) < 1:
            return "invalid: missing or bad seq tag"
        if int(seq) > 1 and not nip01.tag(ev, "prev"):
            return "invalid: missing prev tag"
        if int(seq) == 1 and nip01.tag(ev, "prev"):
            return "invalid: prev present at seq 1"
        sc = nip01.tag(ev, "scope")
        if sc is None or not SCOPE_RE.match(sc):
            return "invalid: missing or malformed scope"
        c = reducer.ev_content(ev)
        h = c.get("handoff_id")
        if h is not None and (not isinstance(h, str) or len(h) > 128):
            return "invalid: bad handoff_id"
        if k == config.KINDS["owner.approval"] and ev["pubkey"] not in self.owner_pubs and "skip_owner_check" not in self.patches:
            return "restricted: owner.approval must be owner-signed"
        if c.get("type") == "declassify" and ev["pubkey"] not in self.owner_pubs:
            return "restricted: declassify must be owner-signed"
        return None

    def blob_ok(self, sha: str) -> bool:
        p = os.path.join(self.blob_dir, sha)
        if not re.fullmatch(r"[0-9a-f]{64}", sha or "") or not os.path.exists(p):
            return False
        return hashlib.sha256(open(p, "rb").read()).hexdigest() == sha

    # ---- the appender (steps 2–7) ----
    def append(self, ev) -> Result:
        bad = self.validate(ev)
        if bad:
            return Result(False, bad)
        c = reducer.ev_content(ev)
        handoff = c.get("handoff_id")
        aseq, prev = int(nip01.tag(ev, "seq")), nip01.tag(ev, "prev")
        self.begin_write()
        try:
            if self.q("SELECT 1 FROM events WHERE id=?", (ev["id"],)):
                self.rollback()
                return Result(True, "duplicate: already have this event")
            if handoff is not None and "skip_handoff_dedupe" not in self.patches:
                r = self.q("SELECT id, server_seq FROM events WHERE pubkey=? AND handoff_id=?", (ev["pubkey"], handoff))
                if r:
                    self.rollback()
                    return Result(True, f"duplicate: handoff_id committed as {r[0][0]} seq={r[0][1]}")
            head = self.q("SELECT head_seq, head_id FROM author_heads WHERE pubkey=?", (ev["pubkey"],))
            if "skip_continuity" not in self.patches:
                if not head:
                    if aseq != 1:
                        self.rollback()
                        return Result(False, "invalid: author seq gap")
                else:
                    hs, hid = head[0]
                    if aseq <= hs:
                        stored = self.q("SELECT id FROM events WHERE pubkey=? AND author_seq=?", (ev["pubkey"], aseq))
                        self.q("INSERT INTO equivocation_evidence VALUES(?,?,?,?,?)",
                               (ev["pubkey"], aseq, stored[0][0] if stored else None, nip01.cjson(ev), None))
                        self.commit()
                        return Result(False, "invalid: author seq conflict")
                    if aseq > hs + 1:
                        self.rollback()
                        return Result(False, "invalid: author seq gap")
                    if prev != hid:
                        self.rollback()
                        return Result(False, "invalid: prev does not match author head")
            art = nip01.tag(ev, "art")
            if art is not None and not self.blob_ok(art):
                self.rollback()
                return Result(False, "invalid: missing or corrupt artifact")
            try:
                tier = reducer.compute_tier(self.q, ev, self.registry.get(ev["pubkey"], config.EXTERNAL))
            except reducer.Reject as e:
                self.rollback()
                return Result(False, str(e))
            if "no_min_label" in self.patches:
                tier = self.registry.get(ev["pubkey"], config.EXTERNAL)
            seq = self.next_seq()
            self._insert(ev, seq, tier, aseq, prev, handoff, art)
            try:
                reducer.apply(self.q, ev, seq, tier, self.owner_pubs, self.gate_pubs, self.patches)
            except reducer.Reject as e:
                self.rollback()
                return Result(False, str(e))
            if head:
                self.q("UPDATE author_heads SET head_seq=?, head_id=? WHERE pubkey=?", (aseq, ev["id"], ev["pubkey"]))
            else:
                self.q("INSERT INTO author_heads VALUES(?,?,?)", (ev["pubkey"], aseq, ev["id"]))
            self.pre_commit(ev, seq)
            self.fault("MID_TXN", ev, seq)
            self.commit()
        except BaseException:
            self.rollback()
            raise
        self.t_commit_mono_ns = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        self.after_commit(ev, seq)
        return Result(True, "", seq)

    def pre_commit(self, ev, seq):
        """Engine hook inside the transaction (Postgres: pg_notify)."""

    def after_commit(self, ev, seq):
        """Hook for the relay (fanout, AFTER_COMMIT faults) before checkpoints; then catch up checkpoints."""
        self.fault("AFTER_COMMIT_BEFORE_OK", ev, seq)
        if seq % config.CHECKPOINT_EVERY == 0:
            self.fault("AFTER_COMMIT_BEFORE_CHECKPOINT", ev, seq)
        self.catch_up_checkpoints()

    def _insert(self, ev, seq, tier, aseq, prev, handoff, art):
        now_ns, mono_ns = time.time_ns(), time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        self.q("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (seq, ev["id"], ev["pubkey"], aseq, prev, ev["kind"], ev["created_at"], now_ns, mono_ns,
                nip01.tag(ev, "scope"), nip01.tag(ev, "h"), handoff, art, tier, nip01.cjson(ev)))
        for t in ev["tags"]:
            if len(t) > 1:
                self.q("INSERT INTO tags VALUES(?,?,?)", (seq, t[0], t[1]))

    # ---- checkpoints (§3.8) ----
    def max_seq(self) -> int:
        r = self.q("SELECT max(server_seq) FROM events")
        return r[0][0] or 0

    def leaves(self, upto: int):
        return [merkle.leaf_hash(bytes.fromhex(r[0])) for r in
                self.q("SELECT id FROM events WHERE server_seq<=? ORDER BY server_seq", (upto,))]

    def catch_up_checkpoints(self):
        """Create every missing multiple-of-50 checkpoint, in order, in one write transaction (§3.8, F13)."""
        with self.cp_lock:
            self.begin_write()
            try:
                n = self.max_seq()
                have = {r[0] for r in self.q("SELECT log_size FROM checkpoints")}
                missing = [s for s in range(config.CHECKPOINT_EVERY, n + 1, config.CHECKPOINT_EVERY) if s not in have]
                if missing:
                    self.checkpoint_lag_max = max(self.checkpoint_lag_max, n - missing[0])
                for size in missing:
                    last = self.q("SELECT log_size, root_hex FROM checkpoints WHERE log_size<? ORDER BY log_size DESC LIMIT 1", (size,))
                    prev = tuple(last[0]) if last else (0, "")
                    root = merkle.mth(self.leaves(size)).hex()
                    body = cp_body(self.logkey.pub, size, root, prev[0], prev[1], self.clock())
                    if self.fault("CHECKPOINT_SIGN_FAIL", None, size):
                        break                    # signing failed: no row; retried at the next commit
                    cp = sign_cp(self.logkey, body)
                    self.q("INSERT INTO checkpoints VALUES(?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                           (size, root, prev[0], prev[1], body["issued_at"], body["cadence_sec"], nip01.cjson(body), cp["sig"]))
                self.commit()
            except BaseException:
                self.rollback()
                raise

    # ---- rebuild and digest (§5.5 OBL-15) ----
    def wipe_l1(self):
        self.begin_write()
        for t in list(reducer.L1_TABLES) + ["ev_fts"]:
            self.q(f"DELETE FROM {t}")
        self.commit()

    def rebuild(self):
        """Wipe L1/L2 and replay events in server_seq order through the same reducer."""
        self.wipe_l1()
        rows = self.q("SELECT server_seq, raw_json, trust_tier FROM events ORDER BY server_seq")
        self.begin_write()
        for seq, raw, tier in rows:
            ev = json.loads(raw) if isinstance(raw, str) else raw
            reducer.apply(self.q, ev, seq, tier, self.owner_pubs, self.gate_pubs, self.patches)
        self.commit()

    def raw_search(self, term: str) -> list:
        """Unfiltered match set for `term` (owner/raw path), ids sorted."""
        raise NotImplementedError

    def digest(self, queries) -> str:
        h = hashlib.sha256()
        pk = {"facts": "subject, recorded_seq", "perm_epochs": "actor_pub, scope, epoch", "tombstones": "target_id",
              "derived_parents": "child_id, parent_id", "used_approvals": "approval_id", "act_audit": "audit_id"}
        for t, order in pk.items():
            for r in self.q(f"SELECT * FROM {t} ORDER BY {order}"):
                h.update((t + nip01.cjson(list(r)) + "\n").encode())
        h.update(nip01.cjson(sorted(r[0] for r in self.q("SELECT event_id FROM ev_fts"))).encode())
        for term in queries:
            h.update(nip01.cjson([term, self.raw_search(term)]).encode())
        return h.hexdigest()

    # ---- verification helpers (§4.6) ----
    def verify_checkpoints(self) -> int:
        """checkpointed_but_missing: count of checkpoints that fail size, root or signature checks."""
        from ..witness import verify_cp
        bad = 0
        for size, root, body_json, sig in self.q("SELECT log_size, root_hex, body_json, sig_hex FROM checkpoints ORDER BY log_size"):
            n = self.q("SELECT count(*) FROM events WHERE server_seq<=?", (size,))[0][0]
            body = json.loads(body_json)
            if n != size or merkle.mth(self.leaves(size)).hex() != root or not verify_cp({"body": body, "sig": sig}, self.logkey.pub):
                bad += 1
        return bad

    def chain_violations(self) -> int:
        bad = 0
        last = {}
        for pub, aseq, prev, eid in self.q("SELECT pubkey, author_seq, prev_id, id FROM events ORDER BY pubkey, author_seq"):
            p = last.get(pub)
            if (p is None and (aseq != 1 or prev)) or (p is not None and (aseq != p[0] + 1 or prev != p[1])):
                bad += 1
            last[pub] = (aseq, eid)
        return bad
