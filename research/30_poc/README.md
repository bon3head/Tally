# 30_poc — Modular proof-of-concept experiments

Every PoC is self-contained, re-runnable, and writes `results.json` + `run_output.txt`.
Requirements: Python 3.11+, `pip install coincurve websockets` (PoC-1, PoC-5). Nothing here touches a network
beyond 127.0.0.1, holds a production key, or sends anything. All keys are seeded test keys.
Event kinds renumbered to the regular range (4101–4106) after the claim check; PoC-1 and PoC-5 re-run, all pass.
Run date of the recorded results: 2026-12-06, on the Anthropic cloud workspace (x86-64 Linux, SQLite 3.53.1).

| PoC | Hypotheses probed | Result [POC] |
|---|---|---|
| `poc1_ledger/` NIP-01 events + per-author `prev`/`seq` chain + RFC 6962 Merkle checkpoints | RQ1.c unforgeable, RQ1.b lossless, H4, B3, B7, B8 | 13/13 tests pass. In-place edit, impersonation, unknown author: caught locally. Owner tail-deletion: NOT caught by author chain, caught by a witnessed checkpoint and by cross-author reference reconciliation. Hash-chain-only log: owner can rewrite consistently (only an exported head exposes it). Torn write recovered. Projection (SQLite FTS5 + tag index) rebuilt byte-identical. Erasure via off-log payload + on-log commitment keeps the chain valid. 3.3k–4.2k appends/s with fsync, ~25k verifies/s (two runs). |
| `poc2_normalized_retrieval/` prose vs normalized append, 3000 events | RQ1.e, H3 | Lexical top-k: F1 1.0 on lookups, 0.0-0.26 on state questions (latest fact, open handoffs, latest decision). Structured fields: 1.0 on all, zero tokens. |
| `poc3_prefix_cache/` memory layout vs exact-prefix cache | B2, RQ1.a | Cost vs uncached (5-min TTL, 20 seeds): append-only log 0.21, mutable top block 0.46, RAG at top 0.86, RAG at tail 0.37. |
| `poc4_wake_economics/` one agent, one simulated week, ~203 inbound msgs | B4, H5, RQ2.a-b | Cron agent-turn poll 5 min: 2018 LLM wakes, 1850 empty (92%), p50 158 s. Listener+spool+hook(15 s): 203 wakes, 0 empty, p50 7.5 s, ~10x fewer input tokens than the 5-min cron. 3-hop handoff: wake overhead 7.3 min (cron 5m) vs 0.36 min (spool 15 s); work time dominates long tasks, wake time dominates dialogue. |
| `poc5_relay_bus_store/` private relay, one SQLite store | B1, B3, RQ2.b, RQ1.g | Held-open push p50 1.3–1.6 ms local (two runs). Same store answers a tag-filtered memory query. Unlisted author refused. Relay restart with listener offline: 25/25 messages recovered from cursor-3700 s. Doorbell hook: wake then silent, ~0.14 ms per check, no LLM. |

## Derived number: a 12-round agent dialogue (from PoC-4 means, 30 s model time per reply)
24 one-way hops. Cron 5 min: 24 x 150 s + 24 x 30 s = 72 min. Cron 2 min: 36 min. Listener+spool+hook 15 s: 15 min.
Webhook push: 13 min. [POC + arithmetic]

## Known limits
1. PoC-3 and PoC-4 are simulations with stated parameters; the cache model assumes exact-prefix matching per
   provider docs (verified in L1/L6), not a live API measurement.
2. PoC-5 is a stand-in relay, not strfry; it proves the semantics (one store, held-open push, catch-up), not
   production throughput.
3. The Muse hook's minimum cadence is UNKNOWN (onboarding doc §17.3). PoC-4 shows the curve for 60 s and 15 s.

## Round-2 scope notes
- PoC-3's cost ratios apply within a multi-turn session (turns 20–240 s apart). Wakes ~1/hr start cold under a 5-min
  TTL; cross-wake savings need bursts or the 1-h TTL.
- PoC-4 passed PoC-3's 0.21 cost ratio into a parameter named `cached` (a fraction). The comparison between wake
  strategies is driven by wake counts and is unaffected; absolute `input_token_equiv` values are approximate.
- PoC-2's structured method is exact by construction; it measures what top-k retrieval cannot express, not a contest.
