# L5 — Multi-agent orchestration: what works, what fails

Lane: L5. Run date: 2026-12-06. Frame: `/home/claude/corpus/00_frame/RESEARCH_FRAME.md`.
Labels per frame section 0. All figures were read from the cited page in this run unless marked UNVERIFIED.
Paraphrased throughout; no quotation longer than 15 words. Observation log: `/home/claude/corpus/40_observations/L5.jsonl`.

Blocked / not opened this run: `https://openreview.net/forum?id=VtmBAGCN7o` (MetaGPT OpenReview; permission request timed out).
MetaGPT's ICLR 2024 venue rests on the ICLR proceedings and oral listing returned by search
(`https://proceedings.iclr.cc/paper_files/paper/2024/hash/6507b115562bb0a305f1958ccc87355a-Abstract-Conference.html`,
`https://www.iclr.cc/virtual/2024/oral/19756`), which were not opened. Treat the venue as search-verified, not page-verified.

---

## Source register (what was read)

| # | Source | Label | URL |
|---|---|---|---|
| S1 | Cemri et al., "Why Do Multi-Agent LLM Systems Fail?" (MAST), arXiv v3 Oct 2025; NeurIPS 2025 spotlight poster | [PEER] (NeurIPS listing) / [PREPRINT] (v3 text) | https://arxiv.org/html/2503.13657v3 ; https://neurips.cc/virtual/2025/poster/121528 |
| S2 | Kim et al., "Towards a Science of Scaling Agent Systems", arXiv 2512.08296 (v3 Apr 2026) | [PREPRINT] | https://arxiv.org/html/2512.08296v3 |
| S2b | Google Research blog on S2 (28 Jan 2026) | [ENG-BLOG] | https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/ |
| S3 | Hong et al., MetaGPT (ICLR 2024, see venue note above) | [PEER] | https://arxiv.org/html/2308.00352v7 |
| S4 | Qian et al., ChatDev, ACL 2024 (long 810) | [PEER] | https://arxiv.org/abs/2307.07924 ; https://aclanthology.org/2024.acl-long.810 |
| S5 | Wu et al., AutoGen, COLM 2024 (per Microsoft Research page) | [PEER] | https://arxiv.org/abs/2308.08155 ; https://microsoft.com/en-us/research/publication/autogen-enabling-next-gen-llm-applications-via-multi-agent-conversation-framework |
| S6 | Li et al., CAMEL, NeurIPS 2023 | [PEER] | https://arxiv.org/pdf/2303.17760 |
| S7 | Du et al., Multiagent Debate, ICML 2024 (PMLR 235) | [PEER] | https://proceedings.mlr.press/v235/du24e.html |
| S8 | Zhang et al., "Stop Overvaluing Multi-Agent Debate", arXiv 2502.08788 (position paper) | [PREPRINT] | https://arxiv.org/abs/2502.08788 |
| S9 | Wang et al., "Rethinking the Bounds of LLM Reasoning: Are Multi-Agent Discussions the Key?", ACL 2024 | [PEER] | https://aclanthology.org/2024.acl-long.331 |
| S10 | Anthropic, "How we built our multi-agent research system" (13 Jun 2025) | [ENG-BLOG] | https://www.anthropic.com/engineering/multi-agent-research-system |
| S11 | Anthropic, "Building effective agents" (19 Dec 2024) | [ENG-BLOG] | https://www.anthropic.com/engineering/building-effective-agents |
| S12 | Anthropic, "Effective context engineering for AI agents" (29 Sep 2025) | [ENG-BLOG] | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents |
| S13 | Cognition (Walden Yan), "Don't Build Multi-Agents" (12 Jun 2025) | [ENG-BLOG] | https://cognition.com/blog/dont-build-multi-agents |
| S14 | Claude Code docs, Subagents | [VENDOR-DOC] | https://code.claude.com/docs/en/subagents |
| S15 | Lee & Tiwari, "Prompt Infection", arXiv 2410.07283 | [PREPRINT] | https://arxiv.org/abs/2410.07283 |
| S16 | Gu et al., "Agent Smith", ICML 2024 (PMLR 235) | [PEER] | https://proceedings.mlr.press/v235/gu24e.html |
| S17 | Debenedetti et al., CaMeL "Defeating Prompt Injections by Design", arXiv 2503.18813 | [PREPRINT] | https://arxiv.org/abs/2503.18813 |
| S18 | Willison, on CaMeL + Dual LLM pattern (11 Apr 2025) | [ENG-BLOG] | https://simonwillison.net/2025/Apr/11/camel/ |
| S19 | Willison, "The lethal trifecta" (16 Jun 2025) | [ENG-BLOG] | https://simonwillison.net/2025/jun/16/the-lethal-trifecta/ |
| S20 | Beurer-Kellner et al., "Design Patterns for Securing LLM Agents against Prompt Injections", arXiv 2506.08837; pattern list via Willison 13 Jun 2025 | [PREPRINT] / [ENG-BLOG] | https://arxiv.org/abs/2506.08837v3 ; https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/ |
| S21 | Starmer, Landrigan et al., I-PASS, NEJM 2014;371:1803-12 | [PEER] | https://pubmed.ncbi.nlm.nih.gov/25372088/ ; https://hms.harvard.edu/news/safer-patient-handoffs |
| S22 | Müller et al., SBAR systematic review, BMJ Open 2018;8:e022202 | [PEER] | https://pmc.ncbi.nlm.nih.gov/articles/PMC6112409 |
| S23 | Cardosi, tower controller-pilot voice communications, DOT/FAA/RD-94/15 (1994) | [FUNC-DOC] (government technical report) | https://rosap.ntl.bts.gov/view/dot/8652/dot_8652_DS1.pdf |
| S24 | Prinzo et al., ATC message complexity and readback, DOT/FAA/AM-06/25 (2006) | [FUNC-DOC] | https://www.faa.gov/data_research/research/med_humanfacs/oamtechreports/2000s/2006/200625 |
| S25 | FEMA ICS resource, Transfer of Command | [FUNC-DOC] | https://training.fema.gov/emiweb/is/icsresource/assets/Transfer%20of%20Command.pdf |

---

## 1. When multi-agent pays off

**F1.1 [ENG-BLOG] S10.** Anthropic's orchestrator-worker research system (Opus 4 lead, Sonnet 4 subagents) beat single-agent Opus 4 by 90.2% on an internal research eval. On BrowseComp, three factors explained 95% of performance variance; token usage alone explained 80% (the others: number of tool calls, model choice). Agents use roughly 4x chat tokens; multi-agent roughly 15x.
→ Implication: much of the "multi-agent win" is a token-budget win. Multi-agent is a way to spend more tokens in parallel across separate context windows.

**F1.2 [ENG-BLOG] S10.** Good fit: high-value, heavily parallelizable work, information exceeding one context window, many complex tools. Poor fit: tasks needing shared context or many inter-agent dependencies; Anthropic says most coding tasks fall here.

**F1.3 [PREPRINT] S2 / [ENG-BLOG] S2b.** Controlled study, 260 configurations, 6 benchmarks, 5 architectures (single; independent, centralized, decentralized, hybrid multi-agent), 3 LLM families, same prompts/tools/compute budget.
- Centralized coordination: up to +80.8% (paper) / +80.9% (blog) on decomposable financial reasoning (Finance-Agent).
- Decentralized: +9.2% on dynamic web navigation.
- Every multi-agent variant degraded sequential planning (PlanCraft) by 39–70%.
- Capability saturation: once the single-agent baseline exceeds about 45%, adding agents has negative returns (β = −0.236, p = 0.004).
- Tool-coordination trade-off: overhead rises disproportionately with tool count (e.g. 16-tool workflows).
- Redundancy gives only marginal benefit at scale.
- The paper frames inter-agent messaging as a "coordination tax" because global context is compressed into lossy messages.

**F1.4 [PEER] S1.** Across seven open-source MAS, failure rates ran 41%–86.7%; the authors note MAS gains over single-agent or best-of-N baselines are often minimal.

**F1.5 [PEER] S9.** ACL 2024: a single LLM with strong prompts reaches almost the same best performance as the best multi-agent discussion method; discussion only wins when the prompt has no demonstrations.

**F1.6 [PEER] S7 vs [PREPRINT] S8.** Du et al. (ICML 2024) report multi-round debate improves math/strategic reasoning and factuality. The later position paper (5 MAD methods, 9 benchmarks, 4 models) finds MAD often fails to beat Chain-of-Thought and Self-Consistency despite more inference compute; model heterogeneity is the one consistent improver.

**F1.7 [ENG-BLOG] S11, S12.** Anthropic's own guidance: start with the simplest thing that works; add agentic complexity only when it measurably helps. Context engineering lists multi-agent as the tool for complex research with parallel exploration, compaction for long back-and-forth, note-taking for milestone-driven iterative work.

**F1.8 [ENG-BLOG] S13.** Cognition argues (June 2025) against parallel multi-agent for building tasks: subagents act on unstated assumptions, so their outputs conflict (Flappy Bird example). Recommends a single-threaded linear agent, with a history-compression model for long tasks.

**Synthesis [INFERENCE; premises F1.1–F1.8].** The tension between Anthropic (S10) and Cognition (S13) is mostly a task-shape disagreement, not a contradiction: both agree that read-heavy, parallel, breadth-first work (research) benefits, and write-heavy, sequentially dependent work (coding, planning) does not. S2 quantifies this. For a personal fleet doing mostly sequential build work, the default should be one driving agent per task, with other agents used as parallel readers/verifiers, not as co-authors.

---

## 2. Failure taxonomy mapped to handoff envelope fields

MAST (S1, v3 Section 4 frequencies; share of annotated failures; category totals are sums computed by this lane). 1600+ traces, 7 frameworks (MetaGPT, ChatDev, HyperAgent, AppWorld, AG2, Magentic-One, OpenManus), human inter-annotator kappa 0.88. Numbers are from v3; earlier arXiv versions may differ, so cite the version.

| MAST mode | Freq. | Handoff envelope field that targets it | Supporting evidence for the field |
|---|---|---|---|
| FC1 System design (≈44.2%) | | | |
| FM-1.1 Disobey task spec | 11.8% | `objective` + machine-checkable `acceptance` + `constraints` | S10: subagents need objective, output format, boundaries |
| FM-1.2 Disobey role spec | 1.5% | `role`, `authority_scope`, `allowed_tools` | S14: per-subagent tool allowlists |
| FM-1.3 Step repetition | 15.7% | `idempotency_key`, `attempt`, `prior_steps_ref` (ledger pointer) | INFERENCE: largest single mode is a dedup/state problem |
| FM-1.4 Loss of conversation history | 2.8% | `context_refs[]` (content-addressed pointers) | S10, S12: references not copies |
| FM-1.5 Unaware of termination | 12.4% | `done_when`, `max_turns`, `deadline` | S6: CAMEL needed 5 explicit stop rules |
| FC2 Inter-agent misalignment (≈32.4%) | | | |
| FM-2.1 Conversation reset | 2.2% | `thread_id`, `parent_id` (causal link) | INFERENCE |
| FM-2.2 Fail to ask for clarification | 6.8% | `assumptions[]`, `open_questions[]`, `clarify_via` | S13: implicit decisions conflict |
| FM-2.3 Task derailment | 7.4% | `objective` echoed in receiver `readback` | S21, S23 |
| FM-2.4 Information withholding | 0.85% | `risks[]`, `contingencies[]` (I-PASS "S") | S21 |
| FM-2.5 Ignored other agent's input | 1.9% | receiver `ack.inputs_consumed[]` (hashes) | S21 synthesis-by-receiver |
| FM-2.6 Reasoning-action mismatch | 13.2% | `claims[]` each bound to a `receipt` (tool-call/output ref) | S3 executable feedback |
| FC3 Task verification (≈23.5%) | | | |
| FM-3.1 Premature termination | 6.2% | `acceptance` checked by a party other than producer | S1 |
| FM-3.2 No/incomplete verification | 8.2% | `verification{by, method, evidence_ref}` required to close | S1, S3 |
| FM-3.3 Incorrect verification | 9.1% | verification must be executable where possible, not LLM opinion | S1: verifiers often only check superficially (e.g. compiles) |

**F2.1 [PEER] S1.** MAST intervention results (visible portion): sharper ChatDev role specs gave +9.4% success (GPT-4o); adding a high-level objective-verification step gave +15.6% on ProgramDev. Authors conclude these tactical fixes help but are not enough; structural fixes needed. They explicitly invoke high-reliability-organization research — organizations of capable individuals still fail when structure is flawed.

**F2.2 Anomaly (almost dismissed).** The program brief emphasized "information withholding" and "ignoring other agents' input" as the core inter-agent failures. In MAST v3 these are among the rarest modes (0.85% and 1.9%). The dominant modes are step repetition (15.7%), reasoning-action mismatch (13.2%), unaware of termination (12.4%), and disobeying task spec (11.8%). Envelope design should prioritize idempotency, claim-to-receipt binding, explicit stop conditions and checkable acceptance — not just "share more context".

**F2.3 [PEER] S3.** MetaGPT replaced free chat with role-specific structured documents (PRD, interface designs, sequence diagrams) and attributes LLM chatter to a telephone-game distortion. Result vs ChatDev on SoftwareDev executability: 3.75 vs 2.25 (1–4 scale). Executable feedback (run unit tests, up to 3 retries) added +4.2% HumanEval and +5.4% MBPP pass@1 and cut human revision cost from 2.25 to 0.83.

**F2.4 [PEER] S6.** CAMEL documented role flipping, instruction echoing, "flake replies" (promises without delivery) and infinite pleasantry loops, and needed five termination rules (no-instruction for 3 rounds, role reversal, task-done token, token limit, 40-message cap). "Flake replies" are the chat-era version of MAST FM-2.6 / FM-3.1 — claims of work with no receipt.

---

## 3. Who should drive the loop

**F3.1 [PREPRINT] S2.** Error amplification: independent agents 17.2x, centralized 4.4x (trace level), because a central validation bottleneck catches errors before aggregation. Architectures without centralized verification propagate errors more.

**F3.2 [PEER] S1.** In ChatDev, giving the CEO role the final say was reported as a +9.4% gain (may be the same intervention as role clarification; the paper reports the same figure in two places).

**F3.3 [ENG-BLOG] S10.** Anthropic's lead agent drives; subagents run synchronously in batches. Cost: the lead cannot steer mid-flight and the slowest subagent blocks. Async would add parallelism but complicates state consistency and error propagation. Production lessons: agents are stateful and errors compound; resume from checkpoints rather than restart.

**F3.4 [FUNC-DOC] S25.** ICS: command transfers by explicit procedure, ideally face-to-face with a full briefing, and the effective time of transfer is announced to everyone on the incident. There is exactly one commander at a time.

**F3.5 [VENDOR-DOC] S14.** Claude Code: subagents start fresh (no parent history), return only a final report, can nest up to 3 levels by default, and a report hitting `maxTurns` is marked partial and resumable. Docs advise staying in the main conversation for work with frequent back-and-forth or heavily shared context.

**Synthesis [INFERENCE; premises F3.1–F3.5, F1.3].** One explicit driver per task (unity of command), with the driver also owning the verification gate. Peer agents propose; the driver (or a designated verifier) accepts. Handover of the driver role is itself an event that must be posted to the shared log with an effective time (ICS). Termination is the driver's responsibility and must be declared in the envelope, not inferred. Partial results are first-class (S14 `partial`), so an orphaned task can be resumed rather than redone (reduces FM-1.3).

---

## 4. Security of peer messages

**F4.1 [PREPRINT] S15.** Prompt Infection: malicious prompts self-replicate across interconnected LLM agents like a virus; MAS are highly susceptible even when agents do not share all communications. Proposed "LLM Tagging" (marking agent-originated content) plus existing safeguards substantially reduced spread (magnitude not read this run — UNVERIFIED).

**F4.2 [PEER] S16.** Agent Smith (ICML 2024): one adversarial image placed in one agent's memory spreads an "infectious jailbreak" to almost all agents exponentially fast, simulated with up to one million LLaVA-1.5 agents in random pairwise chat. Memory is the propagation substrate.

**F4.3 [ENG-BLOG] S19.** Lethal trifecta: private data + untrusted content + external communication in one agent enables exfiltration. Only safe user-level move is to avoid combining all three. Willison treats guardrails claiming ~95% catch rates as a failing grade, and notes MCP's mix-and-match encourages assembling the trifecta.

**F4.4 [ENG-BLOG] S18 / [PREPRINT] S17.** Dual LLM (Willison 2023): privileged LLM plans with tools; quarantined LLM reads untrusted text, returns symbolic variables. Flaw: the plan can still route attacker-controlled values (e.g. a recipient address). CaMeL fixes this by having the P-LLM emit code in a restricted Python subset, a custom interpreter attaching capabilities (provenance + readers) to every value, and policies checked at tool-call time. AgentDojo: 77% of tasks solved with provable security vs 84% undefended. Not a full solution: policies must be authored; approval prompts cause fatigue.

**F4.5 [PREPRINT] S20.** Six patterns: Action-Selector, Plan-Then-Execute, LLM Map-Reduce, Dual LLM, Code-Then-Execute, Context-Minimization. Core rule: after an agent ingests untrusted input, constrain it so that input cannot trigger consequential actions.

**F4.6 [VENDOR-DOC] S14.** Claude Code scans subagent reports and labels them as subagent output so their instructions carry no user authority. This is a shipped instance of "peer messages are data, not authority".

**Synthesis [INFERENCE; premises F4.1–F4.6, frame section 5].** In a fleet, every peer is an untrusted-content source for every other peer (S15, S16). Therefore: (a) peer message bodies are parsed into typed envelope fields by code, not obeyed; (b) any field that could drive a consequential action (send, spend, delete, push) carries provenance and is checked against a capability policy (CaMeL), never against model judgment alone; (c) no single agent should hold all three trifecta legs — e.g. the agent that reads inbound peer messages should not also hold outbound send and secrets; (d) shared memory is an infection vector (S16), so memory writes need provenance tags as much as messages do.

---

## 5. Cross-domain handoff protocols → agent envelope

**F5.1 [PEER] S21.** I-PASS (NEJM 2014; Starmer lead author, Landrigan senior): 9 hospitals, 10,740 admissions. Medical errors 24.5 → 18.8 per 100 admissions (−23%, P<0.001); preventable adverse events 4.7 → 3.3 (−30%, P<0.001); nonpreventable unchanged. All 14 prespecified written/oral handoff elements increased; oral handoff time unchanged (2.4 vs 2.5 min/patient). The intervention was a bundle (mnemonic + training + faculty observation + sustainability campaign), not the mnemonic alone. I-PASS = Illness severity, Patient summary, Action list, Situation awareness and contingency planning, Synthesis by receiver.

**F5.2 [PEER] S22.** SBAR (Situation, Background, Assessment, Recommendation) systematic review: 11 studies, only 2 rated moderate/strong; moderate evidence of improved safety, strongest for telephone communication; authors flag a lack of high-quality research. Lesson: a template alone has weaker evidence than a template + closed-loop receiver step + training bundle (I-PASS).

**F5.3 [FUNC-DOC] S23.** Cardosi (FAA 1994), tower tapes: 19 readback errors in 8,444 messages (<1% of readbacks), but controllers failed to catch 7 of 19 (37%) — the hearback, i.e. the verification step, is the weak link. Message complexity had little effect on tower readback errors, unlike an en route study where errors rose with complexity.

**F5.4 [FUNC-DOC] S24.** Prinzo et al. (FAA 2006), 50 h of TRACON traffic: readback errors and pilot requests increased with message complexity; recommendation is shorter, less complex messages and standard phraseology.

**F5.5 [FUNC-DOC] S25.** ICS transfer of command: face-to-face where possible, complete briefing, effective date/time broadcast to all personnel.

**Mapping to an agent handoff envelope [INFERENCE; premises F5.1–F5.5, Section 2 table].**

| Human protocol element | Agent envelope field | MAST mode addressed |
|---|---|---|
| I-PASS Illness severity | `priority`, `risk_level` | FM-1.1 |
| I-PASS Patient summary / SBAR Situation+Background | `objective`, `context_refs[]` (pointers, not pasted prose) | FM-1.4, FM-2.3 |
| I-PASS Action list / SBAR Recommendation | `actions[]` with owner + `done_when` | FM-1.5, FM-3.1 |
| I-PASS Situation awareness & contingency | `risks[]`, `if_then[]`, `known_unknowns[]` | FM-2.4, FM-2.2 |
| I-PASS Synthesis by receiver / aviation readback | receiver `ack` restating objective + acceptance in its own words, plus `inputs_consumed[]` hashes | FM-2.5, FM-2.3 |
| Aviation hearback | sender (or verifier) compares readback to original; mismatch blocks start | FM-3.3 |
| Standard phraseology, short messages (S24) | fixed schema, small required core, kinds/enums over free text | FM-2.6 |
| ICS effective time broadcast | `driver_change` event appended to shared log | FM-2.1, orphan prevention |
| I-PASS bundle incl. training/observation | periodic audit of envelopes against schema (assay-style eval) | — |

Caveat [INFERENCE]: these are analogies. No LLM study found in this lane tests I-PASS-style receiver synthesis directly on agent handoffs. The closest LLM evidence is MetaGPT's structured documents (F2.3) and MAST's objective-verification step (F2.1).

---

## 6. Evidence for / against hypotheses

### B5 — Stigmergy beats messaging
- **For.** MetaGPT's shared message pool + role subscriptions + structured documents beat chat-based ChatDev (3.75 vs 2.25 executability) [PEER S3]. Anthropic subagents write outputs to external storage and pass lightweight references to avoid multi-stage information loss [ENG-BLOG S10]. Context engineering recommends persistent notes outside the context window [ENG-BLOG S12]. S2 calls inter-agent messaging a lossy "coordination tax" [PREPRINT].
- **Against.** The best-performing coordinated architecture in S2 was centralized (hub-driven), and the independent architecture — closest to pure trace-leaving without a checker — amplified errors 17.2x vs 4.4x [PREPRINT S2]. Shared memory is also the propagation substrate for infectious jailbreaks [PEER S16]. Cognition argues that artifacts alone drop the implicit decisions behind them; it wants full traces shared [ENG-BLOG S13].
- **Verdict input [INFERENCE].** Supported only in modified form: shared structured state works when there is a single driver/verifier gating what counts as "done". Stigmergy without verification resembles S2's worst configuration. Note MetaGPT's pool is a pub-sub log, which also supports B1.

### B7 — Double-entry (offered/accepted) handoffs
- **For.** I-PASS's mandatory "synthesis by receiver" is an acceptance entry, and the bundle cut errors 23% [PEER S21]. Aviation readback is a receiver-side entry [FUNC-DOC S23]. ICS broadcasts the effective time of transfer [FUNC-DOC S25]. MAST shows termination and verification gaps (FM-1.5 12.4%, FC3 ≈23.5%) that an unbalanced offer/accept pair would make visible [PEER S1].
- **Against.** Cardosi: 37% of readback errors were not caught by hearback [FUNC-DOC S23] — a balanced pair proves the handoff happened, not that it was understood correctly. MAST finds LLM verifiers often check superficially [PEER S1], so an LLM "accept" entry can be rubber-stamped. No LLM-agent study found that tests offered/accepted pairing directly.
- **Verdict input [INFERENCE].** Supported for orphan detection (liveness); not sufficient for correctness. Pair it with a content check: acceptance must restate objective + acceptance criteria and cite input hashes, and closure needs a separate verification entry with evidence.

### B9 — Pointers, not prose
- **For.** Anthropic: subagents store work externally and pass references, explicitly to avoid information loss in handoffs and cut tokens [ENG-BLOG S10]; just-in-time retrieval via lightweight identifiers [ENG-BLOG S12]. MetaGPT: free chat distorts like a telephone game [PEER S3]. Cognition: 2024-era edit-apply pipelines failed because a small model misread a large model's prose edit descriptions [ENG-BLOG S13]. Aviation: complexity raises readback errors [FUNC-DOC S24].
- **Against.** Cognition: actions carry implicit decisions, and sharing only the artifact or task loses them [ENG-BLOG S13]. I-PASS is largely structured prose (oral + written) and it worked [PEER S21] — the problem is unstructured prose, not prose. A pointer to untrusted content still has to be read by someone, so pointers do not remove injection risk [PREPRINT S15; PEER S16].
- **Verdict input [INFERENCE].** Supported as "pointers + a small structured prose core (objective, assumptions, contingencies)". Pure pointers drop rationale; pure prose drops fidelity.

### H6 — Adopt A2A or MCP directly as the inter-agent standard
- **Evidence in this lane is indirect.** MAST locates failures in specification, coordination and verification semantics, not transport [PEER S1]; a wire protocol alone addresses none of the top four modes [INFERENCE]. Willison flags that MCP's mix-and-match makes assembling the lethal trifecta easy [ENG-BLOG S19]. In favor: structured, typed interfaces beat free chat (MetaGPT) [PEER S3], which any schema-bearing protocol can carry.
- **Verdict input [INFERENCE].** Neither for nor against adoption as transport; strongly against treating adoption as solving handoff reliability. The envelope semantics (Section 5) must be specified on top. Protocol details belong to L4.

### Also bears on
- **B1** (memory = messaging): MetaGPT's global message pool with subscriptions is a working instance of a shared log as bus [PEER S3]; Agent Smith shows that the same unification makes memory an infection channel [PEER S16].
- **H4** (ledger as audit sidecar): Anthropic resumes from checkpoints because errors compound in stateful agents [ENG-BLOG S10] — argues the ledger must be resumable state, not only audit.

---

## 7. Open items / UNVERIFIED
- MAST per-mode percentages differ across arXiv versions (UNVERIFIED which version NeurIPS camera-ready uses).
- S2 R²: abstract v3 says 0.373 (0.413 with task-grounded metric); the Jan 2026 blog says 0.513. Version drift — cite with version.
- Prompt Infection: size of LLM Tagging effect not read (UNVERIFIED).
- MetaGPT ICLR 2024 page-level venue not opened (OpenReview blocked).
- Du et al. agent/round counts not read.
