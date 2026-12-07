# PoC-2 — Normalized append format vs prose for agent retrieval

Run: `python3 run.py` (stdlib + SQLite FTS5). Seed 7, 3000 synthetic fleet events, 44% chat noise.
Output: `results.json`, `run_output.txt`.

## What it isolates
Storage format only. No LLM, no embeddings. Four methods, four query classes agents ask of a shared memory:

| Query class | Why it matters to the fleet | M1 prose BM25 | M2 prose BM25 + newest-of-top-20 | M3 prose + normalized tokens, BM25 | M4 structured (normalized fields) |
|---|---|---|---|---|---|
| Q1 current value of a fact (latest supersedes older) | "what is the relay primary NOW" | 0.00 | 0.00 | 0.00 | 1.00 |
| Q2 open handoffs to agent X (offered, never done) | orphan detection, "what's on my plate" | 0.00 | 0.01 | 0.26 | 1.00 |
| Q3 all reviews by reviewer R on topic T | provenance lookups | 1.00 | 1.00 | 1.00 | 1.00 |
| Q4 latest decision on topic T | "what did we decide" | 0.00 | 0.00 | 0.20 | 1.00 |

(F1, mean over all instances of the class.)

## Reading the result [POC]
1. Lexical retrieval is perfect when the question is a lookup of distinctive words (Q3). It collapses on the three
   classes that are about STATE: recency/supersession (Q1, Q4) and set difference/negation (Q2). Top-k retrieval
   cannot express "newest" or "never followed by", whatever the ranking function.
2. Adding normalized tokens to prose (M3) helps a little (Q2 0.26, Q4 0.20) but a bounded top-k still cannot
   answer state questions; once you filter on all matches and sort by time you have rebuilt M4.
3. M4 is exact by construction. That is the point, not a trick: only a normalized append (typed record, `to`,
   `topic`, `subject`, `in_reply_to`, timestamps) makes these questions answerable deterministically, by SQL,
   with zero tokens. The LLM is then needed only for fuzzy recall (Q3-type), where lexical/dense retrieval works.
4. Limits: synthetic templates; dense embeddings not tested (they share top-k's inability to express recency and
   negation, an [INFERENCE] from the same argument; L2 lane cites benchmark evidence on temporal questions).
