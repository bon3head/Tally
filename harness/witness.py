"""U12 witness logic (spec §3.8, §6.2–6.3). Mock witnesses are producer-operated replicas: every receipt
carries status "replica_mock" and confers no witnessed status under SCITT CLL §3.2(3)."""
from __future__ import annotations
import hashlib, json, os
from . import config, merkle, nip01, sqlitedb


def cp_body(log_id, log_size, root_hex, prev_size, prev_root_hex, issued_at, cadence_sec=config.CADENCE_SEC):
    return {"kind": "cll-sim-checkpoint", "log_id": log_id, "log_size": log_size, "root_hex": root_hex,
            "prev_size": prev_size, "prev_root_hex": prev_root_hex, "issued_at": issued_at, "cadence_sec": cadence_sec}


def sign_cp(key: nip01.Key, body: dict) -> dict:
    return {"body": body, "sig": key.sign_digest(hashlib.sha256(nip01.cjson(body).encode()).digest())}


def verify_cp(cp: dict, pub: str) -> bool:
    from coincurve import PublicKeyXOnly
    try:
        return PublicKeyXOnly(bytes.fromhex(pub)).verify(
            bytes.fromhex(cp["sig"]), hashlib.sha256(nip01.cjson(cp["body"]).encode()).digest())
    except Exception:
        return False


class Producer:
    """Holds a leaf list and issues checkpoints chained by (prev_size, prev_root)."""

    def __init__(self, key: nip01.Key, leaves=None):
        self.key, self.leaves = key, list(leaves or [])
        self.last = (0, "")

    def root(self, size=None):
        return merkle.mth(self.leaves[: len(self.leaves) if size is None else size]).hex()

    def checkpoint(self, size, issued_at, prev=None):
        prev = self.last if prev is None else prev
        cp = sign_cp(self.key, cp_body(self.key.pub, size, self.root(size), prev[0], prev[1], issued_at))
        self.last = (size, cp["body"]["root_hex"])
        return cp

    def proof(self, from_size, to_size):
        if from_size == 0 or from_size == to_size:
            return []
        return [h.hex() for h in merkle.consistency_proof(from_size, self.leaves[:to_size])]


class Witness:
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS accepted(log_id TEXT, log_size INTEGER, root_hex TEXT, prev_size INTEGER,
      prev_root_hex TEXT, issued_at INTEGER, received_at INTEGER, cp_sha256 TEXT, receipt_sig TEXT);
    CREATE TABLE IF NOT EXISTS evidence(log_id TEXT, kind TEXT, cp_json TEXT, reason TEXT, at INTEGER);
    CREATE TABLE IF NOT EXISTS alerts(log_id TEXT, kind TEXT, at INTEGER)"""

    def __init__(self, name: str, seed: int, path: str, registry: dict, grace=config.GRACE_SEC, skip_prev_check=False,
                 skip_proof_check=False):
        self.name, self.key, self.path, self.registry, self.grace = name, nip01.Key("witness_" + name, seed), path, registry, grace
        self.skip_prev_check, self.skip_proof_check = skip_prev_check, skip_proof_check
        self.db = sqlitedb.DB(path)
        self.db.executescript(self.SCHEMA)

    def close(self):
        self.db.close()

    def history(self, log_id):
        return self.db.execute("SELECT log_size, root_hex, prev_size, prev_root_hex, issued_at, received_at, receipt_sig "
                               "FROM accepted WHERE log_id=? ORDER BY rowid", (log_id,))

    def _last(self, log_id):
        r = self.db.one("SELECT log_size, root_hex, issued_at, received_at FROM accepted WHERE log_id=? ORDER BY rowid DESC LIMIT 1", (log_id,))
        return r if r else (0, "", None, None)

    def _alert(self, log_id, kind, at):
        self.db.execute("INSERT INTO alerts VALUES(?,?,?)", (log_id, kind, at))

    def _evidence(self, cp, reason, at):
        self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?)", (cp["body"]["log_id"], "LOG_MUTATION_EVIDENCE",
                                                                    nip01.cjson(cp), reason, at))

    def submit(self, cp: dict, proof_hex: list, now: int) -> dict:
        b, log_id = cp["body"], cp["body"]["log_id"]
        pub = self.registry.get(log_id)
        if not pub or not verify_cp(cp, pub):
            return {"status": "BAD_SIG"}
        last_size, last_root, last_issued, _ = self._last(log_id)
        prev = (b["prev_size"], b["prev_root_hex"])
        if not self.skip_prev_check and prev != (last_size, last_root):
            older = prev == (0, "") or self.db.one(
                "SELECT 1 FROM accepted WHERE log_id=? AND log_size=? AND root_hex=?", (log_id, prev[0], prev[1]))
            if older:
                return {"status": "STALE_PREV"}
            self._evidence(cp, "prev does not match last accepted checkpoint", now)
            return {"status": "CONTINUITY_FAIL", "reason": "prev_mismatch"}
        if b["log_size"] < b["prev_size"]:
            self._evidence(cp, "log_size < prev_size", now)
            return {"status": "CONTINUITY_FAIL", "reason": "shrink"}
        if b["log_size"] == b["prev_size"]:
            if b["root_hex"] != b["prev_root_hex"]:
                self._evidence(cp, "same size, different root", now)
                return {"status": "CONTINUITY_FAIL", "reason": "root_changed"}
        elif b["prev_size"] > 0 and not self.skip_proof_check:
            ok = merkle.verify_consistency(b["prev_size"], b["log_size"], bytes.fromhex(b["prev_root_hex"]),
                                           bytes.fromhex(b["root_hex"]), [bytes.fromhex(h) for h in proof_hex])
            if not ok:
                self._evidence(cp, "consistency proof failed", now)
                return {"status": "CONTINUITY_FAIL", "reason": "proof"}
        alerts = []
        if last_issued is not None and b["issued_at"] - last_issued > b["cadence_sec"] + self.grace:
            self._alert(log_id, "CADENCE_VIOLATION", now)
            alerts.append("CADENCE_VIOLATION")
        receipt = {"log_id": log_id, "log_size": b["log_size"], "root_hex": b["root_hex"], "witnessed_at": now,
                   "witness_pub": self.key.pub, "status": "replica_mock"}
        rsig = self.key.sign_digest(hashlib.sha256(nip01.cjson(receipt).encode()).digest())
        self.db.execute("INSERT INTO accepted VALUES(?,?,?,?,?,?,?,?,?)",
                        (log_id, b["log_size"], b["root_hex"], b["prev_size"], b["prev_root_hex"], b["issued_at"], now,
                         hashlib.sha256(nip01.cjson(cp).encode()).hexdigest(), rsig))
        return {"status": "ACCEPTED", "receipt": receipt, "receipt_sig": rsig, "alerts": alerts}

    def audit_tick(self, log_id, now: int, cadence_sec=config.CADENCE_SEC) -> bool:
        _, _, _, recv = self._last(log_id)
        if recv is not None and now - recv > cadence_sec + self.grace:
            self._alert(log_id, "CADENCE_VIOLATION", now)
            return True
        return False

    def alerts(self, log_id):
        return [r[0] for r in self.db.execute("SELECT kind FROM alerts WHERE log_id=?", (log_id,))]

    def evidence_count(self, log_id):
        return self.db.one("SELECT count(*) FROM evidence WHERE log_id=?", (log_id,))[0]


def verify_receipt(rec: dict, sig: str) -> bool:
    from coincurve import PublicKeyXOnly
    try:
        return PublicKeyXOnly(bytes.fromhex(rec["witness_pub"])).verify(
            bytes.fromhex(sig), hashlib.sha256(nip01.cjson(rec).encode()).digest())
    except Exception:
        return False


def verifier(log_id, witnesses: list, proof_fn) -> dict:
    """§6.3: cross-check witness histories. proof_fn(a_size, b_size) -> (proof_hex list) from the producer, or None."""
    heads, by_size, bad_receipts = [], {}, 0
    for w in witnesses:
        hist = w.history(log_id)
        for size, root, _ps, _pr, _iss, recv, rsig in hist:
            rec = {"log_id": log_id, "log_size": size, "root_hex": root, "witnessed_at": recv,
                   "witness_pub": w.key.pub, "status": "replica_mock"}
            if not verify_receipt(rec, rsig):
                bad_receipts += 1
            by_size.setdefault(size, set()).add(root)
        heads.append((hist[-1][0], hist[-1][1]) if hist else (0, ""))
    equivocation = any(len(roots) > 1 for roots in by_size.values())
    if not equivocation and len(heads) == 2 and heads[0][0] and heads[1][0] and heads[0][0] != heads[1][0]:
        (a_size, a_root), (b_size, b_root) = sorted(heads)
        proof = proof_fn(a_size, b_size)
        if proof is None or not merkle.verify_consistency(a_size, b_size, bytes.fromhex(a_root), bytes.fromhex(b_root),
                                                          [bytes.fromhex(h) for h in proof]):
            equivocation = True
    witnessed_upto = min(h[0] for h in heads) if heads else 0
    return {"equivocation": equivocation, "witnessed_upto": witnessed_upto, "bad_receipts": bad_receipts}
