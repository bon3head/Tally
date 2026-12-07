"""PoC-2: does a normalized append format change what agents can retrieve?

Synthetic, seeded fleet history (handoffs, results, reviews, decisions, facts with
supersession). Four retrieval methods answer four query classes that agents actually
ask (current state, open work, by-author/by-type, latest decision):
  M1 prose BM25            free text only (what most chat logs are)
  M2 prose BM25 + newest   M1, then prefer most recent among top-20 hits
  M3 tagged-prose BM25     same prose plus normalized tokens (type:/to:/topic:/subj:)
  M4 structured            SQL over normalized fields (what a normalized append enables)
No LLM and no embeddings are used: this isolates the storage format. Dense retrieval
is NOT tested (no model offline); see 10_lanes/L2 for dense-vs-lexical literature.
"""
import random, sqlite3, json, collections, os

rng = random.Random(7)
AG = ["cipher", "grokbot", "codex", "claudecode", "neon", "duet"]
TOPICS = ["auth-migration", "portfolio-site", "nostr-bridge", "memory-layer", "resume", "airdrop-port",
          "eval-harness", "voice-clone", "math-club-flyer", "pc-wake"]
SUBJ = ["deploy-target", "relay-primary", "budget-cap", "review-model", "build-model", "font", "deadline"]
VAL = {s: [f"{s}-v{i}" for i in range(8)] for s in SUBJ}
VERB_OFFER = ["asked {to} to take", "handed off to {to}:", "requested that {to} handle", "passed {to} the job on",
              "wants {to} to look at", "delegated to {to}"]
VERB_DONE = ["finished", "completed", "wrapped up", "delivered", "shipped"]

ev, t = [], 0
handoffs = {}
for i in range(3000):
    t += rng.randint(30, 900)
    a = rng.choice(AG); kind = rng.choices(["offer", "done", "review", "decision", "fact", "chat"], [18, 12, 8, 8, 10, 44])[0]
    topic = rng.choice(TOPICS)
    if kind == "offer":
        to = rng.choice([x for x in AG if x != a]); hid = f"h{i}"
        handoffs[hid] = {"to": to, "topic": topic, "done": False}
        txt = f"{a} {rng.choice(VERB_OFFER).format(to=to)} the {topic.replace('-', ' ')} work"
        ev.append(dict(i=i, t=t, a=a, type="offer", to=to, topic=topic, hid=hid, text=txt))
    elif kind == "done" and any(not h["done"] for h in handoffs.values()):
        hid = rng.choice([k for k, h in handoffs.items() if not h["done"]]); h = handoffs[hid]; h["done"] = True
        txt = f"{h['to']} {rng.choice(VERB_DONE)} the {h['topic'].replace('-', ' ')} task"
        ev.append(dict(i=i, t=t, a=h["to"], type="done", topic=h["topic"], hid=hid, text=txt))
    elif kind == "review":
        verdict = rng.choice(["PASS", "REVISE", "BLOCK"])
        rv = rng.choice(["codex", "claudecode", "neon"])
        txt = f"{rv} reviewed the {topic.replace('-', ' ')} change and said {verdict.lower()}"
        ev.append(dict(i=i, t=t, a=rv, type="review", topic=topic, verdict=verdict, text=txt))
    elif kind == "decision":
        choice = rng.choice(["ship", "hold", "rewrite", "drop"])
        txt = f"{a} decided to {choice} on {topic.replace('-', ' ')}"
        ev.append(dict(i=i, t=t, a=a, type="decision", topic=topic, choice=choice, text=txt))
    elif kind == "fact":
        s = rng.choice(SUBJ); v = rng.choice(VAL[s])
        txt = f"note from {a}: {s.replace('-', ' ')} is now {v}"
        ev.append(dict(i=i, t=t, a=a, type="fact", subj=s, val=v, text=txt))
    else:
        txt = f"{a} chatting about {topic.replace('-', ' ')} and {rng.choice(TOPICS).replace('-', ' ')} plans, review later, decided nothing"
        ev.append(dict(i=i, t=t, a=a, type="chat", topic=topic, text=txt))

def tagged(e):
    toks = [f"type{e['type']}", f"by{e['a']}"]
    for k in ("to", "topic", "subj", "verdict", "choice"):
        if e.get(k): toks.append(f"{k}{e[k].replace('-', '')}")
    return e["text"] + " " + " ".join(toks)

db = sqlite3.connect(":memory:")
db.execute("create table ev(i int, t int, a, type, to_, topic, hid, verdict, choice, subj, val, text)")
db.execute("create virtual table p using fts5(i unindexed, text)")
db.execute("create virtual table q using fts5(i unindexed, text)")
for e in ev:
    db.execute("insert into ev values(?,?,?,?,?,?,?,?,?,?,?,?)", (e["i"], e["t"], e["a"], e["type"], e.get("to"), e.get("topic"),
               e.get("hid"), e.get("verdict"), e.get("choice"), e.get("subj"), e.get("val"), e["text"]))
    db.execute("insert into p values(?,?)", (e["i"], e["text"]))
    db.execute("insert into q values(?,?)", (e["i"], tagged(e)))
T = {e["i"]: e["t"] for e in ev}

def bm25(table, query, k):
    return [int(r[0]) for r in db.execute(f"select i from {table} where {table} match ? order by bm25({table}) limit ?", (query, k))]

def newest(ids):
    return sorted(ids, key=lambda i: -T[i])

def f1(pred, gold):
    pred, gold = set(pred), set(gold)
    if not pred and not gold: return 1.0
    tp = len(pred & gold); p = tp / len(pred) if pred else 0; r = tp / len(gold) if gold else 0
    return 0 if tp == 0 else 2 * p * r / (p + r)

scores = collections.defaultdict(lambda: collections.defaultdict(list))
byi = {e["i"]: e for e in ev}

# Q1 current value of a fact subject (latest supersedes)
for s in SUBJ:
    gold = [r[0] for r in db.execute("select i from ev where type='fact' and subj=? order by t desc limit 1", (s,))]
    w = s.replace("-", " ")
    scores["Q1_current_fact"]["M1"].append(f1(bm25("p", f'"{w}"', 1), gold))
    scores["Q1_current_fact"]["M2"].append(f1(newest(bm25("p", f'"{w}"', 20))[:1], gold))
    scores["Q1_current_fact"]["M3"].append(f1(newest(bm25("q", f'subj{s.replace("-", "")}', 20))[:1], gold))
    scores["Q1_current_fact"]["M4"].append(f1(gold, gold))

# Q2 open handoffs addressed to agent X (offered, never done) — negation/set difference
for x in AG:
    gold = [r[0] for r in db.execute("""select i from ev o where type='offer' and to_=? and not exists
               (select 1 from ev d where d.type='done' and d.hid=o.hid)""", (x,))]
    k = max(1, len(gold))
    scores["Q2_open_handoffs_to_X"]["M1"].append(f1(bm25("p", f'{x}', k), gold))
    scores["Q2_open_handoffs_to_X"]["M2"].append(f1(newest(bm25("p", f'{x}', 3 * k))[:k], gold))
    scores["Q2_open_handoffs_to_X"]["M3"].append(f1(bm25("q", f'typeoffer AND to{x}', k), gold))
    scores["Q2_open_handoffs_to_X"]["M4"].append(f1(gold, gold))

# Q3 all reviews by reviewer R on topic T
for rv in ["codex", "claudecode", "neon"]:
    for tp in TOPICS:
        gold = [r[0] for r in db.execute("select i from ev where type='review' and a=? and topic=?", (rv, tp))]
        k = max(1, len(gold)); w = tp.replace("-", " ")
        scores["Q3_reviews_by_R_on_T"]["M1"].append(f1(bm25("p", f'{rv} reviewed "{w}"', k), gold))
        scores["Q3_reviews_by_R_on_T"]["M2"].append(f1(newest(bm25("p", f'{rv} reviewed "{w}"', 3 * k))[:k], gold))
        scores["Q3_reviews_by_R_on_T"]["M3"].append(f1(bm25("q", f'typereview AND by{rv} AND topic{tp.replace("-", "")}', k), gold))
        scores["Q3_reviews_by_R_on_T"]["M4"].append(f1(gold, gold))

# Q4 latest decision on topic T (by anyone)
for tp in TOPICS:
    gold = [r[0] for r in db.execute("select i from ev where type='decision' and topic=? order by t desc limit 1", (tp,))]
    w = tp.replace("-", " ")
    scores["Q4_latest_decision_on_T"]["M1"].append(f1(bm25("p", f'decided "{w}"', 1), gold))
    scores["Q4_latest_decision_on_T"]["M2"].append(f1(newest(bm25("p", f'decided "{w}"', 20))[:1], gold))
    scores["Q4_latest_decision_on_T"]["M3"].append(f1(newest(bm25("q", f'typedecision AND topic{tp.replace("-", "")}', 20))[:1], gold))
    scores["Q4_latest_decision_on_T"]["M4"].append(f1(gold, gold))

out = {q: {m: round(sum(v) / len(v), 3) for m, v in ms.items()} for q, ms in scores.items()}
out["_meta"] = {"events": len(ev), "chat_noise_share": round(sum(e['type'] == 'chat' for e in ev) / len(ev), 2), "seed": 7}
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=1)
