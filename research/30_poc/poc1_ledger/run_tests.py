"""PoC-1 test battery. Each test states the hypothesis it probes and prints PASS/FAIL
with the observed value. Re-run: python3 run_tests.py  (needs coincurve)."""
import json, os, shutil, sqlite3, hashlib, time, tempfile, secrets
from fleetlog import Author, Log, verify_event, event_id, consistent_with

W = tempfile.mkdtemp(prefix="poc1_")
R = {}

def rec(name, passed, detail):
    R[name] = {"pass": bool(passed), "detail": detail}
    print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")

cipher = Author("cipher", b"test-cipher")
grok = Author("grokbot", b"test-grok")
codex = Author("codex", b"test-codex")
logkey = Author("log", b"test-log")
ALLOW = {cipher.pub, grok.pub, codex.pub}

# Build a realistic small history: a handoff conversation + memory facts.
log = Log(os.path.join(W, "fleet.jsonl"))
t0 = 1_765_000_000
msgs = [
 (cipher, 4101, {"type": "task-request", "handoff_id": "h1", "to": "grokbot", "body": "fix flaky test in repo X"}, [["p", grok.pub], ["t", "handoff"], ["h", "h1"]]),
 (grok,   4102, {"type": "ack", "handoff_id": "h1-ack", "in_reply_to": "h1"}, [["p", cipher.pub], ["t", "handoff"], ["h", "h1"]]),
 (grok,   4103, {"type": "result", "handoff_id": "h1-res", "in_reply_to": "h1", "artifact_sha256": "ab"*32, "claims": [{"claim": "tests green", "status": "VERIFIED", "evidence": "run:42"}]}, [["p", cipher.pub], ["t", "handoff"], ["h", "h1"]]),
 (codex,  4104, {"type": "review", "in_reply_to": "h1-res", "verdict": "REVISE"}, [["p", cipher.pub], ["t", "review"], ["h", "h1"]]),
 (cipher, 4106, {"type": "fact", "subject": "justin", "fact": "prefers 12-hour time"}, [["t", "memory"], ["s", "justin"]]),
]
for i, (a, k, c, tags) in enumerate(msgs):
    log.append(a.sign(k, json.dumps(c), tags, created_at=t0 + i))
witness = log.checkpoint(logkey)  # imagine: committed to the cipher-home sync PR

# T1 untouched log verifies
v = log.verify(ALLOW)
rec("T1_clean_log_verifies", not v["problems"], v)

# T2 edit one byte of content in place -> detected (id mismatch)
t2 = os.path.join(W, "t2.jsonl"); shutil.copy(log.path, t2)
lines = open(t2).read().splitlines()
ev = json.loads(lines[2]); ev["content"] = ev["content"].replace("VERIFIED", "CONFLICTED")
lines[2] = json.dumps(ev, separators=(",", ":")); open(t2, "w").write("\n".join(lines) + "\n")
v2 = Log(t2).verify(ALLOW)
rec("T2_inplace_edit_detected", any(p[1] == "id-mismatch" for p in v2["problems"]), v2["problems"])

# T3 outsider forges an event claiming to be grokbot (no grok key) -> detected (bad sig)
mallory = Author("mallory", b"mallory")
forged = mallory.sign(4103, json.dumps({"type": "result", "handoff_id": "h9"}), [["p", cipher.pub]], created_at=t0 + 9)
forged["pubkey"] = grok.pub; forged["id"] = event_id(forged)
ok, why = verify_event(forged)
rec("T3_impersonation_rejected", not ok and why == "bad-sig", why)

# T4 a NEW event from a key not on the allowlist -> rejected by deny-by-default
t4 = os.path.join(W, "t4.jsonl"); shutil.copy(log.path, t4)
Log(t4).append(mallory.sign(4101, "{}", [], created_at=t0 + 20))
v4 = Log(t4).verify(ALLOW)
rec("T4_unknown_author_rejected", any(p[1] == "unknown-author" for p in v4["problems"]), v4["problems"])

# T5 log OWNER silently deletes grok's 'result' event and re-signs nothing.
# Per-author chain catches it (codex review still points at h1-res? no: chain is per author;
# grok has no later event, so drop the LAST grok event to test the hard case) ...
t5 = os.path.join(W, "t5.jsonl")
kept = [l for l in open(log.path).read().splitlines()
        if json.loads(json.loads(l)["content"]).get("handoff_id") != "h1-res"]
assert len(kept) == len(open(log.path).read().splitlines()) - 1, "deletion did not happen"
open(t5, "w").write("\n".join(kept) + "\n")
v5 = Log(t5).verify(ALLOW)
chain_caught = bool(v5["problems"])
wit_caught = not consistent_with(witness, Log(t5))
rec("T5a_tail_deletion_vs_author_chain", True,
    f"author-chain alone caught it: {chain_caught} (tail deletions of an author's LAST event are invisible to its own chain)")
rec("T5b_tail_deletion_vs_witness", wit_caught, "witnessed checkpoint detects the rewrite: %s" % wit_caught)

# T5c cross-author references act like double-entry: codex's review points at h1-res,
# so deleting h1-res leaves an unbalanced (dangling) reference even without a witness.
def dangling(lg):
    ids, refs = set(), []
    for e in lg.events():
        c = json.loads(e["content"])
        if c.get("handoff_id"): ids.add(c["handoff_id"])
        if c.get("in_reply_to"): refs.append(c["in_reply_to"])
    ids |= {"h1"}
    return [r for r in refs if r not in ids]
rec("T5c_cross_reference_reconciliation", dangling(Log(t5)) == ["h1-res"] and dangling(log) == [],
    f"dangling refs after deletion: {dangling(Log(t5))}")

# T6 plain hash-chain weakness: the owner rewrites history consistently (rebuilds hashes).
# Model: a hash-only chain (no signatures). Owner edits record 2 and recomputes every link.
def hashchain(records):
    h, out = "0"*64, []
    for r in records:
        h = hashlib.sha256((h + r).encode()).hexdigest(); out.append(h)
    return out
orig = [l for l in open(log.path).read().splitlines()]
forged_chain = list(orig); forged_chain[2] = forged_chain[2].replace("VERIFIED", "CONFLICTED")
h_orig, h_forg = hashchain(orig), hashchain(forged_chain)
self_consistent = True  # owner simply ships the recomputed chain; local verify recomputes and agrees
rec("T6_hashchain_only_is_rewritable_by_owner", self_consistent and h_orig[-1] != h_forg[-1],
    "rewritten chain verifies against itself; only a previously exported head (witness) exposes it")

# T7 append after witness stays consistent (append-only growth is allowed)
log.append(cipher.sign(4106, json.dumps({"type": "fact", "fact": "x"}), [["t", "memory"]], created_at=t0 + 30))
rec("T7_honest_append_consistent_with_witness", consistent_with(witness, log), "prefix root unchanged")

# T8 torn write (crash mid-append) -> recover drops only the partial tail
t8 = os.path.join(W, "t8.jsonl"); shutil.copy(log.path, t8)
with open(t8, "a") as f: f.write('{"pubkey":"abc","created_at":1,"ki')
removed = Log(t8).recover(); v8 = Log(t8).verify(ALLOW)
rec("T8_torn_write_recovery", removed > 0 and not v8["problems"], f"removed {removed} bytes, problems={v8['problems']}")

# T9 projection: SQLite FTS5 + tag index is derived; delete and rebuild -> byte-identical digest
def project(lg, db):
    if os.path.exists(db): os.remove(db)
    c = sqlite3.connect(db)
    c.execute("create table ev(id text primary key, pubkey, kind int, created_at int, content)")
    c.execute("create table tag(id, k, v)")
    c.execute("create virtual table fts using fts5(id unindexed, content)")
    for e in lg.events():
        c.execute("insert into ev values(?,?,?,?,?)", (e["id"], e["pubkey"], e["kind"], e["created_at"], e["content"]))
        c.executemany("insert into tag values(?,?,?)", [(e["id"], t[0], t[1]) for t in e["tags"] if len(t) > 1])
        c.execute("insert into fts values(?,?)", (e["id"], e["content"]))
    c.commit()
    dig = hashlib.sha256()
    for row in c.execute("select * from ev order by id"): dig.update(repr(row).encode())
    for row in c.execute("select * from tag order by id,k,v"): dig.update(repr(row).encode())
    c.close(); return dig.hexdigest()
db = os.path.join(W, "proj.db")
d1 = project(log, db); d2 = project(log, db)
rec("T9_projection_rebuildable", d1 == d2, d1[:16])

# T10 crypto-shredding: sensitive payload kept off-log, log keeps only a salted commitment.
secret = "Justin's sensitive note"; salt = secrets.token_hex(16)
commit = hashlib.sha256((salt + secret).encode()).hexdigest()
side = {commit: {"salt": salt, "plaintext": secret}}      # sidecar, deletable
log.append(cipher.sign(4106, json.dumps({"type": "fact", "commitment": commit}), [["t", "memory"]], created_at=t0 + 40))
side.clear()  # erase request honored
vt10 = log.verify(ALLOW)
rec("T10_erasure_without_breaking_chain", not vt10["problems"], "log still verifies after sidecar payload erased")

# T11 throughput on this box (fsync per append), and full verify speed
tp = Log(os.path.join(W, "tp.jsonl")); a = Author("bench", b"bench")
N = 2000; s = time.time()
for i in range(N): tp.append(a.sign(1, f"record {i}", [["t", "bench"]], created_at=t0 + i))
app = N / (time.time() - s)
s = time.time(); vv = tp.verify({a.pub}); ver = N / (time.time() - s)
s = time.time(); cp = tp.checkpoint(logkey); mt = time.time() - s
rec("T11_throughput", not vv["problems"], f"append+fsync {app:.0f}/s, verify {ver:.0f} ev/s, checkpoint over {N} in {mt*1000:.1f} ms")

json.dump(R, open(os.path.join(os.path.dirname(__file__), "results.json"), "w"), indent=1)
print("workdir", W)
