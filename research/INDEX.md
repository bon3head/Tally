# INDEX — Fleet memory + agent reflex research corpus (2026-12-06)

Purpose: agent-legible corpus answering RQ1 (always-on, lossless, unforgeable fleet memory) and RQ2 (agents reaching
each other and reacting reflexively). Recommendation only; nothing built, sent, or keyed.
Status: lanes 7/7 complete · 222 observations · 5 PoCs re-runnable · 20 load-bearing claims checked (12 confirmed,
8 corrected, 2 figures cut).
Read first: `50_synthesis/SYNTHESIS.md` §0–§2, then `HYPOTHESIS_LEDGER.md`.

## Route by task
| If you need… | Open |
|---|---|
| The answer, eureka findings, rankings, worked example, unknowns, kill criteria | `50_synthesis/SYNTHESIS.md` |
| Verdict + evidence for one hypothesis (H1–H6, B1–B16) | `50_synthesis/HYPOTHESIS_LEDGER.md` |
| What the round-1 red team found and what changed | `50_synthesis/RED_TEAM_INBOUND.md` |
| Whether a cited number is trustworthy | `50_synthesis/CLAIM_CHECK.md` (C1–C20, must-fix / must-cut) |
| The questions, hypotheses, labels and schema as fixed before research | `00_frame/RESEARCH_FRAME.md` |
| How transformers/caching shape memory | `10_lanes/L1_llm_internals.md` |
| Agent-memory papers and benchmarks | `10_lanes/L2_agent_memory.md` |
| Tamper-evident logs, witnesses, erasure | `10_lanes/L3_tamper_evident_storage.md` |
| Transports, protocols, Nostr/strfry, MCP/A2A | `10_lanes/L4_agent_comms.md` |
| Multi-agent failure, scaling, handoff science, injection | `10_lanes/L5_orchestration.md` |
| Platform docs: wake surfaces, limits (Oracle, Claude Code, Grok Build, Codex, Duet, Muse, MCP) | `20_sources/L6_platform_func_docs.md` |
| Cross-domain mappings (neuro, OS, accounting, archives, swarm) | `10_lanes/L7_cross_domain.md` |
| What Cipher's repo already provides; security finding | `20_sources/LOCAL_cipher_home_findings.md` |
| Atomic findings, anomalies, eureka candidates (JSONL, frame schema) | `40_observations/*.jsonl` |
| What re-reading the raw observations recovered | `40_observations/META_REVIEW.md` |
| Experiments and their results | `30_poc/README.md` and each `poc*/results.json` |
| Original inputs (onboarding doc, Duet brief, prior-pass report) | `20_sources/inputs/` |

## Label key
`[PEER]` peer-reviewed · `[PREPRINT]` · `[SPEC]` · `[VENDOR-DOC]` · `[FUNC-DOC]` system functionality doc ·
`[ENG-BLOG]` · `[LOCAL]` Justin's files · `[POC]` produced here · `[INFERENCE]` derived, premises named.
Observation ids: `L1-…`–`L7-…`, `LOC-…`. Claim ids: `C1–C20`. Unknown ids: `U1–U10` (SYNTHESIS §7).

## Re-run
`pip install coincurve websockets`, then `python3 run_tests.py` (poc1) or `python3 run.py` (poc2–5) in each folder.
