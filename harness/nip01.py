"""NIP-01 events: canonical id, BIP-340 Schnorr signing (deterministic aux randomness), verification.
Reuses research/30_poc/poc1_ledger/fleetlog.py canon()/event_id()/verify_event() (spec §3.2, F25)."""
from __future__ import annotations
import hashlib, json, re
from coincurve import PrivateKey, PublicKeyXOnly
from . import config

_C0 = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # C0 controls except \t (\x09) and \n (\x0a)


def canon(pubkey, created_at, kind, tags, content) -> bytes:
    return json.dumps([0, pubkey, created_at, kind, tags, content],
                      separators=(",", ":"), ensure_ascii=False).encode()


def event_id(ev) -> str:
    return hashlib.sha256(canon(ev["pubkey"], ev["created_at"], ev["kind"], ev["tags"], ev["content"])).hexdigest()


def cjson(obj) -> str:
    """Canonical JSON used for content and bodies (spec §3.2)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def has_c0(ev) -> bool:
    if _C0.search(ev["content"]):
        return True
    return any(_C0.search(x) for t in ev["tags"] for x in t)


def verify_event(ev) -> tuple[bool, str]:
    try:
        if event_id(ev) != ev["id"]:
            return False, "id-mismatch"
        ok = PublicKeyXOnly(bytes.fromhex(ev["pubkey"])).verify(bytes.fromhex(ev["sig"]), bytes.fromhex(ev["id"]))
    except Exception:
        return False, "bad-sig"
    return (ok, "ok" if ok else "bad-sig")


class Key:
    """A seeded identity. Signing is deterministic: aux = sha256(seed_bytes + id_bytes) (spec §3.2)."""

    def __init__(self, name: str, seed: int):
        self.name, self.seed_bytes = name, str(seed).encode()
        self.sk = PrivateKey(hashlib.sha256(self.seed_bytes + b"|" + name.encode()).digest())
        self.pub = self.sk.public_key_xonly.format().hex()

    def sign_digest(self, digest: bytes) -> str:
        return self.sk.sign_schnorr(digest, aux_randomness=hashlib.sha256(self.seed_bytes + digest).digest()).hex()

    def make(self, kind: int, content: dict | str, tags: list, created_at: int) -> dict:
        c = content if isinstance(content, str) else cjson(content)
        ev = {"pubkey": self.pub, "created_at": int(created_at), "kind": kind, "tags": tags, "content": c}
        if has_c0(ev):
            raise ValueError("C0 control character in event")
        ev["id"] = event_id(ev)
        ev["sig"] = self.sign_digest(bytes.fromhex(ev["id"]))
        return ev


class Author(Key):
    """Author with a per-author chain. The head advances ONLY when the caller confirms an OK (spec §3.5, F02)."""

    def __init__(self, name: str, seed: int):
        super().__init__(name, seed)
        self.head_seq, self.head_id = 0, None

    def draft(self, kind, content, scope="tenant_global", extra_tags=None, created_at=None, seq=None, prev=None):
        seq = self.head_seq + 1 if seq is None else seq
        prev = self.head_id if prev is None and seq == self.head_seq + 1 else prev
        tags = [["seq", str(seq)], ["scope", scope]]
        if seq > 1:
            tags.insert(1, ["prev", prev])
        tags += list(extra_tags or [])
        return self.make(kind, content, tags, created_at if created_at is not None else config.T0 + seq)

    def confirm(self, ev):
        """Advance the head to ev (call only on OK true for ev, or a duplicate: reply naming ev)."""
        self.head_seq, self.head_id = int(tag(ev, "seq")), ev["id"]


def tag(ev, k, default=None):
    for t in ev["tags"]:
        if len(t) > 1 and t[0] == k:
            return t[1]
    return default


def tags_all(ev, k):
    return [t[1] for t in ev["tags"] if len(t) > 1 and t[0] == k]


def keyring(seed: int) -> dict:
    names = config.ALLOWLIST_NAMES + ["mallory"]
    return {n: (Author(n, seed)) for n in names}
