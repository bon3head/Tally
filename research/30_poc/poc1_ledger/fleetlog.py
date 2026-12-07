"""fleetlog: PoC of one append-only log that is memory store and message bus at once.

Records are real NIP-01 events (BIP-340 Schnorr over secp256k1, id = sha256 of the
canonical array). On top of NIP-01 we add, inside signed tags only:
  ["prev", <id>]      per-author hash chain (an author cannot silently drop its own past)
  ["seq", "<n>"]      per-author sequence number
The log file adds an RFC 6962-style Merkle tree over append order, and signed
checkpoints {size, root} that can be handed to an external witness (git remote,
public relay). PoC only: no networking here, no key custody beyond test keys.
"""
from __future__ import annotations
import hashlib, json, os, time
from coincurve import PrivateKey, PublicKeyXOnly

# ---------- NIP-01 events ----------

def canon(pubkey, created_at, kind, tags, content) -> bytes:
    # NIP-01: [0,pubkey,created_at,kind,tags,content], UTF-8, no whitespace.
    return json.dumps([0, pubkey, created_at, kind, tags, content],
                      separators=(",", ":"), ensure_ascii=False).encode()

def event_id(ev) -> str:
    return hashlib.sha256(canon(ev["pubkey"], ev["created_at"], ev["kind"],
                                ev["tags"], ev["content"])).hexdigest()

class Author:
    def __init__(self, name: str, seed: bytes | None = None):
        self.name = name
        self.sk = PrivateKey(hashlib.sha256(seed).digest()) if seed else PrivateKey()
        self.pub = self.sk.public_key_xonly.format().hex()
        self.prev, self.seq = None, 0

    def sign(self, kind: int, content: str, tags=None, created_at=None) -> dict:
        tags = list(tags or [])
        self.seq += 1
        tags.append(["seq", str(self.seq)])
        if self.prev:
            tags.append(["prev", self.prev])
        ev = {"pubkey": self.pub, "created_at": created_at or int(time.time()),
              "kind": kind, "tags": tags, "content": content}
        ev["id"] = event_id(ev)
        ev["sig"] = self.sk.sign_schnorr(bytes.fromhex(ev["id"])).hex()
        self.prev = ev["id"]
        return ev

def verify_event(ev) -> tuple[bool, str]:
    if event_id(ev) != ev["id"]:
        return False, "id-mismatch"
    try:
        ok = PublicKeyXOnly(bytes.fromhex(ev["pubkey"])).verify(
            bytes.fromhex(ev["sig"]), bytes.fromhex(ev["id"]))
    except Exception:
        ok = False
    return (ok, "ok" if ok else "bad-sig")

# ---------- RFC 6962 Merkle tree hash ----------

def leaf_hash(b: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + b).digest()

def node_hash(l: bytes, r: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + l + r).digest()

def mth(leaves: list[bytes]) -> bytes:
    """Merkle Tree Hash per RFC 6962 sec 2.1 over pre-hashed leaves."""
    n = len(leaves)
    if n == 0:
        return hashlib.sha256(b"").digest()
    if n == 1:
        return leaves[0]
    k = 1
    while k * 2 < n:
        k *= 2
    return node_hash(mth(leaves[:k]), mth(leaves[k:]))

# ---------- the log ----------

class Log:
    def __init__(self, path: str, fsync: bool = True):
        self.path, self.fsync = path, fsync
        open(path, "a").close()

    def append(self, ev: dict):
        line = json.dumps(ev, separators=(",", ":"), ensure_ascii=False) + "\n"
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            if self.fsync:
                os.fsync(f.fileno())

    def recover(self) -> int:
        """Drop a torn trailing line (crash mid-write). Returns bytes removed."""
        with open(self.path, "rb") as f:
            data = f.read()
        if not data or data.endswith(b"\n"):
            return 0
        cut = data.rfind(b"\n") + 1
        with open(self.path, "r+b") as f:
            f.truncate(cut)
        return len(data) - cut

    def events(self):
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)

    def leaves(self):
        return [leaf_hash(bytes.fromhex(e["id"])) for e in self.events()]

    def checkpoint(self, log_key: Author) -> dict:
        lv = self.leaves()
        body = {"size": len(lv), "root": mth(lv).hex()}
        sig = log_key.sk.sign_schnorr(hashlib.sha256(
            json.dumps(body, sort_keys=True).encode()).digest()).hex()
        return {**body, "log_pub": log_key.pub, "sig": sig}

    def verify(self, allow_pubs: set[str] | None = None) -> dict:
        """Full audit: per-event id+sig, author allowlist, per-author chain continuity."""
        last, seqs, problems, n = {}, {}, [], 0
        known_ids = set()
        for i, ev in enumerate(self.events()):
            n += 1
            ok, why = verify_event(ev)
            if not ok:
                problems.append((i, why)); continue
            if allow_pubs is not None and ev["pubkey"] not in allow_pubs:
                problems.append((i, "unknown-author")); continue
            t = {k: v for k, v, *_ in ev["tags"] if k in ("prev", "seq")}
            if t.get("prev") != last.get(ev["pubkey"]):
                problems.append((i, "chain-break"))
            if int(t.get("seq", 0)) != seqs.get(ev["pubkey"], 0) + 1:
                problems.append((i, "seq-gap"))
            last[ev["pubkey"]] = ev["id"]
            seqs[ev["pubkey"]] = int(t.get("seq", 0))
            known_ids.add(ev["id"])
        return {"events": n, "problems": problems}

def consistent_with(witnessed: dict, log: Log) -> bool:
    """Does the current log extend the witnessed checkpoint without rewriting it?
    (Full recomputation of the prefix root; RFC 6962 consistency proofs make this
    O(log n) for a remote verifier, same guarantee.)"""
    lv = log.leaves()
    if len(lv) < witnessed["size"]:
        return False
    return mth(lv[: witnessed["size"]]).hex() == witnessed["root"]
