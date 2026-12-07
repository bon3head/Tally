"""PoC-5 tests: one store = bus + memory; held-open push latency; restart with zero loss;
doorbell (listener -> spool -> no-LLM hook) pattern."""
import asyncio, json, os, sys, tempfile, time, subprocess, statistics as st
import websockets
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "poc1_ledger"))
from fleetlog import Author

W = tempfile.mkdtemp(prefix="poc5_"); DB = os.path.join(W, "relay.db"); PORT = 18777
cipher, grok, mallory = Author("cipher", b"c5"), Author("grokbot", b"g5"), Author("m", b"m5")
ALLOW = f"{cipher.pub},{grok.pub}"
R = {}

def start():
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "relay.py"), DB, str(PORT), ALLOW])
    time.sleep(1.2); return p

async def pub(ev):
    async with websockets.connect(f"ws://127.0.0.1:{PORT}") as ws:
        await ws.send(json.dumps(["EVENT", ev])); return json.loads(await ws.recv())

async def main():
    spool = os.path.join(W, "spool.jsonl")
    # --- Test A: held-open subscription push latency (grokbot listener) ---
    lat, got = [], []
    async def listener(stop, since=0):
        async with websockets.connect(f"ws://127.0.0.1:{PORT}") as ws:
            await ws.send(json.dumps(["REQ", "inbox", {"#p": [grok.pub], "since": since}]))
            while not stop.is_set():
                try:
                    m = json.loads(await asyncio.wait_for(ws.recv(), 0.5))
                except asyncio.TimeoutError:
                    continue
                if m[0] == "EVENT":
                    c = json.loads(m[2]["content"]); lat.append(time.perf_counter() - c["t_send"]); got.append(m[2]["id"])
                    with open(spool, "a") as f: f.write(json.dumps(m[2]) + "\n")   # doorbell spool
    stop = asyncio.Event(); task = asyncio.create_task(listener(stop)); await asyncio.sleep(0.3)
    async with websockets.connect(f"ws://127.0.0.1:{PORT}") as ws:
        for i in range(200):
            ev = cipher.sign(14, json.dumps({"n": i, "t_send": time.perf_counter()}), [["p", grok.pub], ["t", "handoff"]])
            await ws.send(json.dumps(["EVENT", ev])); await ws.recv()
    await asyncio.sleep(0.5); stop.set(); await task
    R["A_push_latency_ms"] = {"n": len(lat), "p50": round(st.median(lat) * 1000, 2), "p95": round(sorted(lat)[int(.95 * len(lat))] * 1000, 2)}

    # --- Test B: same store answers a memory query (history, by tag) ---
    for i, fact in enumerate(["relay primary is self-hosted", "review model is gpt-6-astra", "builder is neon"]):
        await pub(cipher.sign(4106, json.dumps({"type": "fact", "fact": fact}), [["t", "memory"], ["s", "fleet"]]))
    async with websockets.connect(f"ws://127.0.0.1:{PORT}") as ws:
        await ws.send(json.dumps(["REQ", "mem", {"#t": ["memory"], "#s": ["fleet"]}])); hist = []
        while True:
            m = json.loads(await ws.recv())
            if m[0] == "EOSE": break
            hist.append(json.loads(m[2]["content"])["fact"])
    R["B_memory_query_from_bus_store"] = {"facts_returned": len(hist), "pass": len(hist) == 3}

    # --- Test C: deny-by-default authorship ---
    ok = await pub(mallory.sign(14, "{}", [["p", grok.pub]]))
    R["C_unlisted_author_refused"] = {"ok_frame": ok[2], "reason": ok[3], "pass": ok[2] is False}
    return got

async def after_restart(missed_ids, since):
    async with websockets.connect(f"ws://127.0.0.1:{PORT}") as ws:
        await ws.send(json.dumps(["REQ", "inbox", {"#p": [grok.pub], "since": since}])); ids = []
        while True:
            m = json.loads(await ws.recv())
            if m[0] == "EOSE": break
            ids.append(m[2]["id"])
    return set(missed_ids) <= set(ids)

p = start()
try:
    asyncio.run(main())
    # --- Test D: listener offline; messages sent; relay restarted; catch-up from cursor with lookback ---
    cursor = int(time.time())
    sent = []
    for i in range(25):
        ev = cipher.sign(14, json.dumps({"n": i, "t_send": 0}), [["p", grok.pub]]); sent.append(ev["id"]); asyncio.run(pub(ev))
    p.terminate(); p.wait(); p = start()                        # VM/relay restart
    R["D_restart_zero_loss"] = {"pass": asyncio.run(after_restart(sent, cursor - 3700)), "sent_while_offline": len(sent)}
finally:
    p.terminate()

# --- Test E: doorbell hook = no-LLM check of a local spool; wake only when non-empty ---
spool = os.path.join(W, "spool.jsonl")
def hook_check(path, offset_file):
    off = int(open(offset_file).read()) if os.path.exists(offset_file) else 0
    size = os.path.getsize(path) if os.path.exists(path) else 0
    if size > off:
        open(offset_file, "w").write(str(size)); return "wake"
    return "silent"
of = os.path.join(W, "spool.off")
t = time.perf_counter(); first = hook_check(spool, of); second = hook_check(spool, of); cost_us = (time.perf_counter() - t) / 2 * 1e6
R["E_doorbell_hook"] = {"first": first, "second": second, "check_cost_us": round(cost_us, 1), "pass": first == "wake" and second == "silent"}

print(json.dumps(R, indent=1))
json.dump(R, open(os.path.join(HERE, "results.json"), "w"), indent=1)
