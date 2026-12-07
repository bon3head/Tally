# Hypothesis Ledger — verdicts with receipts

Frame: `00_frame/RESEARCH_FRAME.md` (H1–H6, B1–B9 fixed before research). B10–B16 were proposed by lane L7 during the
run and are scored here too. Evidence ids point into `40_observations/*.jsonl`; PoC ids into `30_poc/`.
Verdict scale: SUPPORTED · SUPPORTED-CONDITIONAL · MIXED · WEAK · REFUTED · UNTESTED.
Note on numbering: the attached prior-pass report (`a0ca54de-attachment.txt`) used its own H/B numbering and says H5,
B2, B3 were "never defined". In THIS registry they are defined (frame §2). Do not merge the two numberings.

| ID | Hypothesis (short) | Verdict | Load-bearing evidence | What would flip it |
|---|---|---|---|---|
| H1 | Managed memory (Mem0/Zep) is sufficient | REFUTED as source of truth; Zep-style bitemporal layer acceptable as a derived view | Mem0's own paper: full context beats Mem0 on LoCoMo accuracy (L2-007); vendor scores irreconcilable across harnesses (L2-008, L2-009); Mem0 DELETE is lossy (L2 lane); superseded facts served 15–40% by plain RAG vs ~0% with validity tracking (L2 lane, MemStrata) | Fleet held-out eval (assay) where Mem0/Zep beats ledger+fusion by ≥3 pp at matched tokens |
| H2 | Postgres+pgvector is the best single store | WEAK | No study isolates the storage engine (L2); SQLite+FTS5 rebuild proven in PoC-1 T9; JetStream/heavy stores have footprint hazards on a 2 OCPU/12 GB box (L6-025) | Need for concurrent multi-writer SQL or >10M vectors |
| H3 | Vector similarity is the primary retrieval need | REFUTED as "primary" | MemoryAgentBench: BM25 41.5 > dense 29.8–38.2 (L2-005, C4); PoC-2: state questions (latest/open/negation) F1 0.0–0.26 for any top-k, 1.0 for structured; NoLiMa: low lexical overlap breaks models (L1); dense wins some LongMemEval recall (L2) → keep dense as one arm of fusion | A fleet eval where dense-only matches fusion on state questions |
| H4 | Run ledger should be a separate audit sidecar | REFUTED (weakly — see L3-023 event-sourcing pushback) | SOMEM: removing raw Source = largest ablation loss (L2-013); LEDGER: facts-only 41.0% vs facts+raw 74.8% on a 210-Q subset (L2, C3); Fossil/Venti: artifacts are truth, tables are cache (L7-020); outbox pattern exists only because store and bus are split (L4 B1) | Event-sourcing operational cost exceeds benefit in Justin's harness (schema evolution pain) |
| H5 | Nostr public relays + held-open subs = best A2A transport | REFUTED as best; kept as async/fallback and as public witness channel | Transport sub-10 s already; rounds ~5 min from poll cadence ([LOCAL] §8.6); PoC-4: wake, not transport, sets latency+cost; public relay availability/retention at operator discretion (L4 H5) | — |
| H6 | Adopt A2A/MCP wholesale as the inter-agent standard | MIXED | No fleet member hosts an A2A server; MCP 2026-07-28 removed SSE resumability (L6-021); failure modes are semantic not transport (L5); BUT MCP Events webhooks are a real wake path into ChatGPT (L4 H6) | A second fleet member exposing A2A; MCP restoring durable push |
| B1 | Memory and messaging are the same object (one log) | SUPPORTED-CONDITIONAL | Kreps log/table duality, Linda, relay stores+serves same events (L4 B1); PoC-5: one store answered live push (p50 1.3–1.6 ms) and a memory query, zero loss across restart. Condition: shared memory is an injection channel (L5, Agent Smith / Prompt Infection) → trust class by author key, content never authority | Per-consumer cursors cannot be made reliable on the log; or injection through shared log observed in red-team |
| B2 | Memory layout should follow the KV/prompt cache | SUPPORTED for PROMPT ASSEMBLY, REFUTED for STORAGE | Docs: exact prefix, tools→system→messages (L1, L6 §3); PoC-3: append-only 0.21x vs mutable-top 0.46x vs RAG-top 0.86x of uncached cost; against: retrieved memories never cache, growth degrades quality, prefix-only reuse is a serving choice (L1-007/008/017); caches not shared across vendors (L1-024) | Providers ship position-independent caching (CacheBlend-style) on public APIs |
| B3 | NIP-01 event is the memory record; private relay = ledger+bus+subscription | SUPPORTED for plaintext signed fleet events on a private relay; REFUTED for gift wraps as ledger | Signed, content-addressed, kind-typed, tag-indexed (L4 B3); relay has no total order/consistency proofs, `created_at` author-set, gift wraps backdated (L3 #5, L4 B3) → order and checkpoints must be added by a single appender (PoC-1) | strfry plugin cannot be the sequencer (RT-1, verified: accept ≠ stored; future concurrency) → appender must own append-then-OK; flip if that relay cannot keep up on the A1 VM |
| B4 | Reflex is a wake problem, not transport | SUPPORTED (strongest) | [LOCAL] §8.6; PoC-4: 5-min cron = 2018 LLM wakes/wk, 92% empty, p50 158 s vs doorbell(15 s) 203 wakes, 0 empty, p50 7.5 s; L1-018 polling cost inversion; Mogul & Ramakrishnan interrupt→poll (L7-013); per-platform push-in asymmetric (L6-029) | Muse hook minimum cadence ≥ 5 min AND no listener possible (then Cipher is cadence-bound regardless) |
| B5 | Stigmergy beats messaging | WEAK / CONDITIONAL | Shared artifact 48.5% vs talk 12.6% (single-author preprint, L4/L7); density threshold: traces lose below critical density (L7-010); MAS error amplification 17.2x independent vs 4.4x centralized (L5) → use task board for work discovery + single driver that verifies | — |
| B6 | Complementary learning systems: lossless episodic + gated consolidation | SUPPORTED-CONDITIONAL | Raw source load-bearing (L2-013); sleep-time compute ~5x less query compute (L2); nightly rewrite stored plausible poison as fact (L2-019); streaming consolidation collapses utility (L7-004; C15: 52.6% (10/19) at round 10 on a 19-task ARC slice, was 100%); Muse already runs nightly_coherence "dreams" (LOC-005) | Gated consolidation never beats episodic-only on fresh tasks (prior-pass Inverted-U test) |
| B7 | Double-entry / chain-of-custody handoffs | MIXED | Cross-reference reconciliation caught a deletion with no witness (PoC-1 T5c); but double-entry misses omissions (L7-016); readback errors missed 37% on hearback (L5-024); 2612.04274: no handoff-interface contrast held across task sets (prior pass, C20) → pairs detect orphans, not correctness | — |
| B8 | CT-style witnessing makes owner rewrites detectable | SUPPORTED with corrections | Hash chain alone rewritable by owner (PoC-1 T6, L3 #1); witnessed checkpoint caught tail deletion (T5b); one honest witness suffices (L3 #3); correction: an owner-controlled git remote is NOT an independent witness (L3 #7); needs a consistency audit, not just storage (L7 #8) | — |
| B9 | Exchange pointers, not prose | SUPPORTED-CONDITIONAL | Anthropic multi-agent system passes references (L1-021, L5); but bare hashes give attention nothing to match (L1-021) and pointer-only loses implicit decisions (L5-011) → pointer + short literal summary + I-PASS fields | — |
| B10 | Index, don't copy (immutable store + disposable indexes) | SUPPORTED | Fossil, Venti (L7-020); PoC-1 T9 byte-identical rebuild | — |
| B11 | Never rewrite on read | SUPPORTED | Reconsolidation (L7-004); NeurIPS 2026 faulty memory (C15); A-Mem rewrites history by design (L7-005) | — |
| B12 | Doorbell, drain, budget | SUPPORTED by analogy + PoC | OS sources (L7-013); no LLM-specific benchmark (L7-029); PoC-4/5 | — |
| B13 | Claims evaporate (leases), facts don't | SUPPORTED by analogy | Gray & Cheriton leases ↔ pheromone evaporation (L7-011) | — |
| B14 | Integrity ≠ fidelity | SUPPORTED | Signed manifests 79.2%→0.0% in transit (T2a); pre-signing injection raised signed unsafe commits to 37.5% / 63.9% / 97.2% across three models (paper v2 abstract; R2-1 restores 97.2%) | — |
| B15 | Stigmergy needs density | SUPPORTED-WEAK | L7-010 (preprint with internal inconsistencies) | — |
| B16 | Readback beats prose | SUPPORTED-CONDITIONAL | 4-field handoff cut forbidden actions 85.2%→0% (L7); I-PASS −23% errors (L5); counter: 2612.04274 (C20) | — |

## Red-team round 1 (Gemini/Neon via NotebookLM, 2026-12-06) — verdict changes
See `RED_TEAM_INBOUND.md`. Changed: B3 (sequencer moved out of strfry plugin), B8 (needs ≥2 independent witnesses
retaining all checkpoints + declared cadence), B1 (condition now enforced by an integrity-label gate, not asserted),
H4 (strengthened: deterministic reducer required for governance state). Unchanged after checking: B4, H3, T4 memory
design (red-team's "refutations" there targeted positions the synthesis does not hold).

## Red-team round 2 (Gemini 3.1 Pro, 2026-12-06) — verdict changes
- B8: DOWNGRADED to SUPPORTED-IN-PRINCIPLE / UNMET-IN-DESIGN. The proposed witnesses (owner devices, public Nostr
  relays, OpenTimestamps) give replication or inclusion, not continuity from an independent party (SCITT draft §3.2,
  verified). Owner-proof tamper evidence waits on U12.
- B14: strengthened (97.2% restored from the paper's v2 abstract).
- B2: scoped to within-session prompt assembly; cross-wake savings need multi-turn bursts or the 1-h TTL.
- B1 condition: trust labels must propagate the minimum label through derived notes; approvals bind to exact tool bytes.
- H2/storage engine: reopened — Postgres with a serialized counter is a co-equal candidate pending U11-A.
