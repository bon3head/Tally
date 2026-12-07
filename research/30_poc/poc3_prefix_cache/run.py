"""PoC-3: does memory LAYOUT change prompt-cache economics?

Simulates one day of an agent's turns against a provider prefix cache with
exact-prefix matching (the documented behaviour of Anthropic prompt caching and
vLLM/SGLang prefix caching; see 10_lanes/L1). Prompts are lists of segments
(hash, tokens). A request's cached part = longest common segment prefix with a
cache entry still inside its TTL. Everything after it is a cache write.
Price multipliers are parameters (defaults: read 0.1x, 5-min write 1.25x,
1-hour write 2.0x of base input), checked against vendor docs in L1/L6.

Layouts compared (same information, different placement):
  A_append_log   [system][memory log frozen at session start][conversation...][new memories appended as turns]
  B_mutable_top  [system][core-memory block, rewritten when memory changes][conversation...]
  C_rag_top      [system][top-k retrieved memories, query-dependent][conversation...]
  D_rag_tail     [system][conversation...][top-k retrieved memories for this turn]
"""
import random, json, os, hashlib

def run(layout, ttl, write_mult, read_mult=0.1, seed=1, days=1):
    rng = random.Random(seed)
    SYS, MEM0, TURN_IN, TURN_OUT, MEM_ADD, K = 8000, 20000, 600, 900, 250, 3000
    mem_log = [("m0", MEM0)]          # chronological memory segments
    cache = {}                         # prefix-key -> expiry time
    t, cost, base, tot = 0.0, 0.0, 0.0, 0
    hits = 0
    for sess in range(int(12 * days)):           # ~12 sessions/day
        t += rng.uniform(0.3, 4.0) * 3600         # idle gap between sessions
        snapshot = list(mem_log)                  # frozen memory for layout A
        conv = []
        for turn in range(rng.randint(6, 20)):
            t += rng.uniform(20, 240)             # seconds between turns in a session
            conv.append((f"in{sess}.{turn}", TURN_IN))
            if layout == "A_append_log":
                prompt = [("sys", SYS)] + snapshot + conv
            elif layout == "B_mutable_top":
                h = hashlib.sha1(repr(mem_log).encode()).hexdigest()[:8]
                prompt = [("sys", SYS), (f"core{h}", sum(n for _, n in mem_log))] + conv
            elif layout == "C_rag_top":
                prompt = [("sys", SYS), (f"rag{sess}.{turn}", K)] + conv
            else:
                prompt = [("sys", SYS)] + conv + [(f"rag{sess}.{turn}", K)]
            # longest cached prefix
            keys, acc, best = [], 0, 0
            for seg in prompt:
                keys.append(seg[0]); acc += seg[1]
                k = "|".join(keys)
                if cache.get(k, -1) >= t:
                    best = acc
            n = sum(s[1] for s in prompt)
            cost += best * read_mult + (n - best) * write_mult
            base += n; tot += 1; hits += best / n
            # write/refresh cache entries for every prefix boundary (breakpoint per segment, simplification)
            keys = []
            for seg in prompt:
                keys.append(seg[0]); cache["|".join(keys)] = t + ttl
            conv.append((f"out{sess}.{turn}", TURN_OUT))
            if rng.random() < 0.3:                # a new memory is learned this turn
                mem_log.append((f"m{sess}.{turn}", MEM_ADD))
                if layout == "A_append_log":
                    conv.append((f"memnote{sess}.{turn}", MEM_ADD))  # appended, never rewritten
    return {"cost_vs_uncached": round(cost / base, 3), "mean_cached_fraction": round(hits / tot, 3), "turns": tot}

res = {}
for ttl, wm, name in [(300, 1.25, "ttl_5m"), (3600, 2.0, "ttl_1h")]:
    res[name] = {L: run(L, ttl, wm) for L in ["A_append_log", "B_mutable_top", "C_rag_top", "D_rag_tail"]}
# robustness: 20 seeds, 5-minute TTL
agg = {}
for L in ["A_append_log", "B_mutable_top", "C_rag_top", "D_rag_tail"]:
    xs = [run(L, 300, 1.25, seed=s)["cost_vs_uncached"] for s in range(20)]
    agg[L] = {"mean": round(sum(xs) / len(xs), 3), "min": min(xs), "max": max(xs)}
res["ttl_5m_20_seeds_cost_vs_uncached"] = agg
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=1)
