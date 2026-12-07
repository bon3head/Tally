"""PoC-4: reflex = wake latency + wake cost, not transport latency.

Monte Carlo over one simulated week of inbound peer messages for ONE agent, under
four wake strategies. Transport latency is fixed at 2 s for all (measured sub-10 s
in the 2026-10-12 vouch loop, onboarding doc sec 8.6). What differs is how the agent
finds out.
  S1 cron_turn_5m      every 5 min an LLM agent turn checks the inbox (current Drive mailbox shape)
  S2 cron_turn_2m      same at 2 min (current nostr-inbox-poll cron shape)
  S3 hook_poll_net_2m  a no-LLM hook polls the relay every 2 min, wakes the agent only when non-empty
  S4 listener_spool_hook(h)  a systemd listener holds the subscription open (push) and writes a local
                             spool file; a no-LLM hook checks the spool every h seconds and wakes on non-empty
  S5 webhook_push      the platform accepts an inbound trigger (Cursor/Grok automations shape): wake ~immediately
Each LLM wake costs CTX tokens of input (default 15k, at the cached fraction from PoC-3).
Messages that arrive before a wake are coalesced into that wake (interrupt coalescing).
"""
import random, json, os, statistics as st

WEEK = 7 * 24 * 3600
def arrivals(rng, per_day=40):
    # bursty: conversations start as Poisson, each has 1-6 messages a few minutes apart, daytime-weighted
    out, t = [], 0.0
    while t < WEEK:
        t += rng.expovariate(per_day / 3.5 / 86400)
        hour = (t % 86400) / 3600
        if 1 <= hour < 8 and rng.random() < 0.8:
            continue
        x = t
        for _ in range(rng.randint(1, 6)):
            out.append(x); x += rng.uniform(60, 600)
    return sorted(a for a in out if a < WEEK)

def simulate(strategy, h=60, seed=0, ctx=15000, cached=0.21):
    rng = random.Random(seed)
    arr = [a + 2.0 for a in arrivals(rng)]                  # + transport
    lat, wakes, empty = [], 0, 0
    if strategy in ("cron_turn_5m", "cron_turn_2m"):
        period = 300 if strategy.endswith("5m") else 120
        phase = rng.uniform(0, period); ticks = [phase + i * period for i in range(int(WEEK / period) + 2)]
        j = 0
        for tk in ticks:
            got = 0
            while j < len(arr) and arr[j] <= tk:
                lat.append(tk - arr[j]); j += 1; got += 1
            wakes += 1; empty += got == 0
    elif strategy in ("hook_poll_net_2m", "listener_spool_hook"):
        period = 120 if strategy == "hook_poll_net_2m" else h
        phase = rng.uniform(0, period); j = 0; tk = phase
        while tk < WEEK + period:
            got = 0
            while j < len(arr) and arr[j] <= tk:
                lat.append(tk - arr[j]); j += 1; got += 1
            if got: wakes += 1
            tk += period
    else:  # webhook push: each arrival wakes, coalesce within a 5 s debounce
        last = -1e9
        for a in arr:
            if a - last > 5:
                wakes += 1; last = a
            lat.append(rng.uniform(1, 5))
    tokens = wakes * ctx * (cached * 0.1 + (1 - cached) * 1.25)  # PoC-3 cost model
    return {"msgs": len(arr), "llm_wakes": wakes, "empty_llm_wakes": empty,
            "p50_s": round(st.median(lat), 1), "p95_s": round(sorted(lat)[int(0.95 * len(lat))], 1),
            "input_token_equiv_per_week": int(tokens)}

S = [("cron_turn_5m", 0), ("cron_turn_2m", 0), ("hook_poll_net_2m", 0),
     ("listener_spool_hook", 60), ("listener_spool_hook", 15), ("webhook_push", 0)]
res = {}
for name, h in S:
    runs = [simulate(name, h, seed=s) for s in range(10)]
    key = name + (f"_h{h}s" if name == "listener_spool_hook" else "")
    res[key] = {k: round(st.mean(r[k] for r in runs), 1) for k in runs[0]}

# Three-agent handoff chain: cipher -> grokbot -> codex -> cipher (3 hops), work time per hop 3-10 min.
def chain(per_hop, seed):
    rng = random.Random(seed); tot = 0
    for _ in range(3):
        tot += per_hop(rng) + rng.uniform(180, 600)
    return tot / 60
hop = {"cron_turn_5m": lambda r: r.uniform(0, 300), "cron_turn_2m": lambda r: r.uniform(0, 120),
       "listener_spool_hook_h15s": lambda r: r.uniform(0, 15), "webhook_push": lambda r: r.uniform(1, 5)}
res["three_hop_handoff_minutes_mean"] = {k: round(st.mean(chain(f, s) for s in range(2000)), 2) for k, f in hop.items()}
res["three_hop_wake_overhead_minutes_mean"] = {k: round(st.mean(sum(f(random.Random(s)) for _ in range(3)) for s in range(2000)) / 60, 2) for k, f in hop.items()}
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=1)
