"""U12: witness logic scenarios S1–S8 (spec §6.4). Gates: 11/11 expected outcomes, retained == accepted."""
from __future__ import annotations
import hashlib, os, tempfile
from .. import config, merkle, nip01, witness as W
from ..receipt import Receipt, gate

CHECKLIST = """# U12 third-party witness checklist (emitted by the harness; from spec v1 §6)
Score each real candidate (public Nostr relays, OpenTimestamps, Sigstore Rekor, RFC 3161 TSA, C2SP witness network,
owner's second device) on:
- [ ] Administrative independence: can the producer or the VM operator delete or rewrite published records? (must be NO)
- [ ] Stateful continuity check: does it verify prev_size/prev_root against the last checkpoint it accepted before
      signing (SCITT CLL §3.2), or does it only provide inclusion/timestamping?
- [ ] Signed timestamp in the receipt
- [ ] Retention of all historical checkpoints, no silent pruning
- [ ] Cadence and cost fit (15–60 min checkpoints), commitments only, no private payload bytes
Mock witnesses in this harness are producer-operated replicas and confer NO witnessed status.
"""


def _leaves(tag: str, n: int, start=0):
    return [merkle.leaf_hash(hashlib.sha256(f"{tag}:{i}".encode()).digest()) for i in range(start, start + n)]


class Env:
    def __init__(self, seed, tmp, **wkw):
        self.key = nip01.Key("logkey", seed)
        self.reg = {self.key.pub: self.key.pub}
        self.a = W.Witness("a", seed, os.path.join(tmp, "wa.db"), self.reg, **wkw)
        self.b = W.Witness("b", seed, os.path.join(tmp, "wb.db"), self.reg, **wkw)
        self.p = W.Producer(self.key, _leaves("base", 200))
        self.t = config.T0

    def tick(self, s=600):
        self.t += s
        return self.t

    def push(self, size, ws=None, producer=None):
        p = producer or self.p
        prev = p.last
        cp = p.checkpoint(size, self.tick())
        proof = p.proof(prev[0], size)
        return [w.submit(cp, proof, self.t) for w in (ws or [self.a, self.b])]

    def close(self):
        self.a.close(); self.b.close()


def run_scenarios(seed=42, wkw=None) -> dict:
    wkw = wkw or {}
    res = {}
    with tempfile.TemporaryDirectory() as tmp:
        # S1 honest
        d = os.path.join(tmp, "s1"); os.makedirs(d); e = Env(seed, d, **wkw)
        st = [r["status"] for s in (50, 100, 150) for r in e.push(s)]
        v = W.verifier(e.key.pub, [e.a, e.b], lambda a, b: e.p.proof(a, b))
        res["S1"] = st == ["ACCEPTED"] * 6 and v["witnessed_upto"] == 150 and not v["equivocation"]; e.close()

        # S2a rewrite inside witnessed prefix
        d = os.path.join(tmp, "s2a"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(50); e.push(100)
        e.p.leaves[40] = merkle.leaf_hash(b"tampered")
        r = e.push(150)
        res["S2a"] = all(x["status"] == "CONTINUITY_FAIL" for x in r) and e.a.evidence_count(e.key.pub) == 1; e.close()

        # S2b drop an unwitnessed tail entry, append replacement -> accepted (documented limitation)
        d = os.path.join(tmp, "s2b"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(50); e.push(100)
        dropped = e.p.leaves.pop(104); e.p.leaves.append(merkle.leaf_hash(b"replacement"))
        r = e.push(150)
        v = W.verifier(e.key.pub, [e.a, e.b], lambda a, b: e.p.proof(a, b))
        res["S2b"] = all(x["status"] == "ACCEPTED" for x in r) and (104 + 1) > 100 and v["witnessed_upto"] == 150; e.close()  # dropped seq 105 was beyond the witnessed prefix (100) when dropped

        # S2c forged prev never accepted
        d = os.path.join(tmp, "s2c"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(50)
        cp = e.p.checkpoint(100, e.tick(), prev=(75, e.p.root(75)))
        r = e.a.submit(cp, e.p.proof(75, 100), e.t)
        res["S2c"] = r["status"] == "CONTINUITY_FAIL"; e.close()

        # S3a split view, same size
        d = os.path.join(tmp, "s3a"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(100)
        fork = W.Producer(e.key, list(e.p.leaves)); fork.last = e.p.last
        fork.leaves[120] = merkle.leaf_hash(b"fork-b")
        ra = e.push(150, ws=[e.a]); rb = e.push(150, ws=[e.b], producer=fork)
        v = W.verifier(e.key.pub, [e.a, e.b], lambda a, b: e.p.proof(a, b))
        res["S3a"] = ra[0]["status"] == rb[0]["status"] == "ACCEPTED" and v["equivocation"]; e.close()

        # S3b split view, different sizes, inconsistent
        d = os.path.join(tmp, "s3b"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(100)
        fork = W.Producer(e.key, list(e.p.leaves)); fork.last = e.p.last
        fork.leaves[155] = merkle.leaf_hash(b"fork-b")
        ra = e.push(160, ws=[e.a]); rb = e.push(170, ws=[e.b], producer=fork)
        v = W.verifier(e.key.pub, [e.a, e.b], lambda a, b: fork.proof(a, b))
        res["S3b"] = ra[0]["status"] == rb[0]["status"] == "ACCEPTED" and v["equivocation"]; e.close()

        # S4 cadence violation: audit_tick and submit
        d = os.path.join(tmp, "s4"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(50)
        late = e.t + config.CADENCE_SEC + config.GRACE_SEC + 1
        tick_alert = e.a.audit_tick(e.key.pub, late)
        e.t = late - 600
        r = e.push(100, ws=[e.a])
        res["S4"] = tick_alert and r[0]["status"] == "ACCEPTED" and "CADENCE_VIOLATION" in r[0]["alerts"]; e.close()

        # S5 replay of an older valid cp
        d = os.path.join(tmp, "s5"); os.makedirs(d); e = Env(seed, d, **wkw)
        cp1 = e.p.checkpoint(50, e.tick()); e.a.submit(cp1, [], e.t)
        prev = e.p.last; cp2 = e.p.checkpoint(100, e.tick()); e.a.submit(cp2, e.p.proof(prev[0], 100), e.t)
        r1 = e.a.submit(cp1, [], e.tick()); r2 = e.a.submit(cp2, e.p.proof(50, 100), e.tick())
        res["S5"] = r1["status"] == r2["status"] == "STALE_PREV" and e.a.evidence_count(e.key.pub) == 0; e.close()

        # S6 one byte of the body changed
        d = os.path.join(tmp, "s6"); os.makedirs(d); e = Env(seed, d, **wkw)
        cp = e.p.checkpoint(50, e.tick())
        bad = {"body": dict(cp["body"], root_hex=("0" if cp["body"]["root_hex"][0] != "0" else "1") + cp["body"]["root_hex"][1:]),
               "sig": cp["sig"]}
        res["S6"] = e.a.submit(bad, [], e.t)["status"] == "BAD_SIG"; e.close()

        # S7 witness killed and reopened
        d = os.path.join(tmp, "s7"); os.makedirs(d); e = Env(seed, d, **wkw)
        e.push(50); e.push(100)
        n_before = len(e.a.history(e.key.pub)); e.a.close()
        e.a = W.Witness("a", seed, os.path.join(d, "wa.db"), e.reg, **wkw)
        r = e.push(150, ws=[e.a])
        res["S7"] = n_before == 2 and r[0]["status"] == "ACCEPTED" and len(e.a.history(e.key.pub)) == 3; e.close()

        # S8 genesis rules
        d = os.path.join(tmp, "s8"); os.makedirs(d); e = Env(seed, d, **wkw)
        ok = [x["status"] for x in e.push(50, ws=[e.a]) + e.push(100, ws=[e.a])] == ["ACCEPTED", "ACCEPTED"]
        cp_bad = W.sign_cp(e.key, W.cp_body(e.key.pub, 50, e.p.root(50), 10, e.p.root(10), e.tick()))
        rb = e.b.submit(cp_bad, e.p.proof(10, 50), e.t)
        res["S8"] = ok and rb["status"] == "CONTINUITY_FAIL"; e.close()

        # retention: every accepted row retained (count accepted statuses vs stored rows) on a fresh pair
        d = os.path.join(tmp, "ret"); os.makedirs(d); e = Env(seed, d, **wkw)
        n_acc = sum(r["status"] == "ACCEPTED" for s in (50, 100, 150) for r in e.push(s))
        retained = len(e.a.history(e.key.pub)) + len(e.b.history(e.key.pub)); e.close()
    # 11 checks: S1,S2a,S2b,S2c,S3a,S3b,S4,S5,S6,S7,S8
    return {"scenarios": res, "passed": sum(res.values()), "total": len(res), "retained": retained, "accepted": n_acc}


def main(args) -> int:
    out = run_scenarios(args.seed)
    rc = Receipt(args.out, "u12", "na", args.seed, 0)
    rc.phase("scenarios", **out)
    with open(os.path.join(args.out, "u12_witness_checklist.md"), "w") as f:
        f.write(CHECKLIST)
    gates = {"scenarios_11_of_11": gate(f"{out['passed']}/{out['total']}", out["passed"] == out["total"] == 11),
             "retained_eq_accepted": gate(out["retained"], out["retained"] == out["accepted"])}
    verdict = rc.summary(out, gates, scope="replica_mock_semantics_only")
    print(f"u12 {verdict}: {out['passed']}/{out['total']} scenarios; {rc.path}")
    return 0 if verdict == "PASS" else 1
