# Meta-review — what the raw observation logs held that the lane summaries didn't foreground

Method: after all seven lanes finished, every `40_observations/*.jsonl` record of type `eureka-candidate`, `anomaly`
and `refutation` was re-read in one pass (≈60 records from 222), independent of the lane summaries. This is the
"look back at the observations" step: it recovers findings that were logged mid-lane and then compressed out of
the final summaries. Each item below changed the synthesis. [Receipts: record ids.]

| Recovered finding | Where it was logged | Why it was at risk of being lost | What it changed |
|---|---|---|---|
| Grok Build automations run as background CLOUD agents with their own MEMORIES.md, not inside the desktop chat on Justin's machine | L6-012 (anomaly) | Lane summary reported only "webhook auth is Bearer" | The onboarding doc's §11 shim (watcher → webhook → local shell-out) targets the wrong runtime; Grok's adapter is a plain cloud webhook, no local shim needed |
| Custom Claude Code channels are ignored under `-p` and the Agent SDK | L6-005 (anomaly) | Lane summary listed channels as a push-in surface | Laptop SSH stream-json pipe stays the headless path; channels only for an interactive session |
| Caches are per model + per org; a mixed-vendor fleet shares zero KV prefix | L1-024 (anomaly) | Summary stressed B2's confirmation | B2 scoped to "prompt assembly per agent", never a fleet-shared-prefix claim |
| Shuffled, incoherent haystacks were EASIER to search than coherent essays | L1-012 (anomaly, "almost dismissed") | Looked like noise | Supports atomic, independent records over narrative summaries as the injected memory form |
| An owner-controlled git remote is not an independent witness | L3 summary #7 vs LOC-010 (my own earlier suggestion) | My LOC-010 proposed the cipher-home sync PR as witness | Witness set changed to: Justin's devices' cached head + public Nostr relays + OpenTimestamps; git stays a mirror |
| MCP 2026-07-28 removed SSE resumability: a subscription is a doorbell, not a queue | L6-021 (anomaly) | Buried in a spec-diff list | Every push path is treated as lossy; durability lives only in the log + cursor |
| MAST's rarest modes are info-withholding (0.85%) and ignoring input (1.9%); the common ones are repetition, mismatch, no-termination | L5-002 (anomaly) | Contradicts the intuitive "handoffs lose info" story | Envelope priority shifted to `done_when`, budgets, dedup fingerprints, termination — not more prose |
| Readback errors <1% but 37% missed on hearback | L5-024 (anomaly) | Domain far from LLMs | Hash-echo readback is checked by code, never by the receiving LLM |
| Oracle cut Always Free A1 to 2 OCPU / 12 GB (2026-06-15), and idle reclamation targets an event-driven box | L6-002 (anomaly) + L6 §1 | Platform detail, not research | Hub sizing (strfry or a ~150-line relay, SQLite, no JetStream defaults) and the reclamation unknown/kill criterion |
| ChatGPT dots/Work start task runs on MCP Events webhooks | L4-009 (eureka-candidate) | Arrived only in the final L4 log | ChatGPT/Vertex gets a real push-in adapter instead of "through Cipher" |
| The Cipher test nsec is committed in the mirror repo | LOC-008 | Found while reading the repo for other reasons | Security must-fix in the final report |

Method receipt for Justin's own observation ("models find the answer then move on"): in this run the decisive
correction to my own earlier idea (LOC-010 git-as-witness) came from re-reading a logged observation, not from a lane
summary. The external evidence on single-trace answer drift is more modest: oracle early stopping recovers at most
+1.8 to +2.5 pp (prior-pass report citing arXiv 2611.21946, UNVERIFIED here). So the value of eureka logging is
mostly cross-agent and cross-session recovery, which is exactly what an append-only observation ledger gives.
