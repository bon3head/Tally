# L2 — Agent memory systems: peer-reviewed and SOTA

Lane: L2. Run date: 2026-12-06. Method: WebSearch → WebFetch of primary sources (arXiv abs/HTML/PDF, conference
proceedings pages, vendor docs/blogs). Every claim carries an evidence label from the frame. Numbers are copied from
the opened source; anything not opened is marked UNVERIFIED. Self-reported vendor benchmark numbers are flagged.

Blocked/unread: MemGPT full text (ar5iv fetch was blocked by a permission timeout:
https://ar5iv.labs.arxiv.org/html/2310.08560) — MemGPT internals below come from the abstract plus secondary
mentions and are marked accordingly. Several long papers were read only in their first ~100k characters (noted inline).

---

## 1. Foundational systems

### 1.1 MemGPT / Letta
- [PREPRINT] MemGPT (Packer, Wooders, Lin, Fang, Patil, Stoica, Gonzalez; arXiv 2310.08560, Oct 2023, v2 Feb 2024)
  frames memory as OS-style "virtual context management": tiers of fast (in-context) and slow (external) memory, with
  interrupts for control flow; evaluated on document analysis beyond the window and multi-session chat.
  https://arxiv.org/abs/2310.08560v2
- UNVERIFIED (full text not opened): the main-context / recall-storage / archival-storage split, self-editing via
  function calls, and recall storage holding the complete message history. Treat as background knowledge only.
- [PREPRINT] MemGPT's Deep Memory Retrieval (DMR) score with gpt-4-turbo is 93.4% as quoted by the Zep paper
  (Table 1), versus a full-conversation baseline of 94.4% — i.e. on DMR, memory management did not beat just
  putting everything in context. https://arxiv.org/html/2501.13956
- [ENG-BLOG] Letta sleep-time agents (Apr 21 2025): enabling sleep-time creates two agents; the primary agent has no
  tools to edit its core memory blocks, a separate sleep-time agent holds those tools and rewrites the primary's
  in-context memory asynchronously ("anytime"). Memory-quality benefits are stated as authors' expectation, not
  measured. https://letta.com/blog/sleep-time-compute
- [PREPRINT] Sleep-time Compute (Lin, Snell, Wang, Packer, Wooders, Stoica, Gonzalez; arXiv 2504.13171, Apr 2025):
  precomputing over a context before the query arrives reaches equal accuracy with ~5x less test-time compute on
  Stateful GSM-Symbolic / Stateful AIME; scaling sleep-time compute adds up to +13% / +18% accuracy; amortizing over
  related queries cuts average cost per query ~2.5x. Benefit correlates with how predictable the query is.
  https://arxiv.org/abs/2504.13171
- [ENG-BLOG] Letta Context Repositories (Feb 12 2026): Letta Code moved agent memory from MemGPT-style memory
  tools/blocks to a **git-backed filesystem (MemFS)**. Every memory change is a commit; the file tree is always in the
  system prompt with frontmatter descriptions; files under `system/` are fully loaded. Subagents write concurrently in
  isolated git worktrees and merge back; reflection (sleep-time) runs in its own worktree. No benchmark evidence
  given. https://www.letta.com/blog/context-repositories
- [VENDOR-DOC] Letta shared memory is now a git repo attached to multiple agents (commit/push, others pull); legacy
  shared in-context blocks still exist but migration is recommended; conflict resolution for divergent edits is not
  documented. https://docs.letta.com/concepts/shared-memory
- [VENDOR-DOC] Letta "Dreaming": background subagents review recent conversations and update memory, triggered after
  N steps or on compaction; memory view shows commit history and diffs.
  https://docs.letta.com/guides/agents/sleep-time-agents
- [ENG-BLOG] Letta "Is a filesystem all you need?" (Aug 12 2025): LoCoMo history placed in a file; a gpt-4o-mini agent
  with only `grep`/`search_files`/`open`/`close` scored **74.0%**, above Mem0's best reported 68.5%. Letta concludes
  memory quality depends more on agentic context management/tool use than the retrieval mechanism, and that LoCoMo
  may not be meaningful. https://www.letta.com/blog/benchmarking-ai-agent-memory

### 1.2 Generative Agents (Park et al., UIST 2023) — [PEER]
- Memory stream = natural-language records with creation and last-access timestamps. Retrieval score = recency
  (exponential decay, factor 0.995 per game hour) + importance (LLM-rated 1–10 at write) + relevance (embedding
  cosine), each min-max normalized, weights all 1.
- Reflection fires when summed importance of recent events exceeds 150; reflections are stored **with pointers to the
  memories they cite** (provenance), and can cite other reflections (trees).
- Ablation (TrueSkill μ): full 29.89; no reflection 26.88; no reflection/planning 25.64; human crowdworker 22.95;
  no memory/planning/reflection 21.21.
  https://ar5iv.labs.arxiv.org/html/2304.03442

### 1.3 Reflexion (Shinn et al., NeurIPS 2023) — [PEER]
- Verbal self-reflection stored in an episodic memory buffer replaces weight updates; reports 91% pass@1 HumanEval vs
  80% for GPT-4. Buffer-size details not on the abstract page (UNVERIFIED).
  https://arxiv.org/abs/2303.11366 ;
  https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract.html

### 1.4 MemoryBank (Zhong et al., AAAI 2024) — [PEER]
- Three layers: raw timestamped conversations, daily → global event summaries, user portrait. Dense retrieval
  (FAISS). Ebbinghaus-style strength S increments on recall (reset t); the paper does not clearly say forgotten items
  are deleted. Evaluation is small: 15 simulated users × 10 days, 194 human-scored probing questions.
  https://ar5iv.labs.arxiv.org/html/2305.10250 ; https://ojs.aaai.org/index.php/AAAI/article/view/29946

### 1.5 A-MEM (Xu et al., NeurIPS 2025) — [PEER]
- Zettelkasten-style notes with LLM-generated context, keywords, tags; links created to similar historical notes;
  "memory evolution" lets a new note **rewrite the attributes of existing notes** (mutation of prior memory; whether
  originals are retained is not stated on the abstract page).
  https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html
- In third-party runs it scores low: Mem0 paper LoCoMo J = 48.38 (Table 2); MemoryAgentBench lists it among agentic
  memory baselines. https://arxiv.org/html/2504.19413v1

### 1.6 HippoRAG (NeurIPS 2024) and HippoRAG 2 (ICML 2025) — [PEER]
- HippoRAG: hippocampal-indexing-theory inspired; LLM OpenIE → KG + Personalized PageRank. Up to 20% better on
  multi-hop QA; single-step retrieval matching IRCoT while 10–30x cheaper and 6–13x faster.
  https://arxiv.org/abs/2405.14831
- HippoRAG 2 adds passage nodes, query-to-triple matching and LLM "recognition memory" filtering. F1 average 59.8 vs
  57.0 for NV-Embed-v2 dense; gains small on factual (NQ 63.3 vs 61.9) and largest on associative (2Wiki 71.0 vs
  61.5). HippoRAG 1 **underperformed plain dense retrieval** on simple QA (NQ 55.3 vs 61.9) — graph structure costs
  on simple lookups. https://arxiv.org/html/2502.14802 ; https://proceedings.mlr.press/v267/gutierrez25a.html

### 1.7 Zep / Graphiti (arXiv 2501.13956, Jan 2025) — [PREPRINT]
- Three subgraphs: **episodes (raw input retained)**, semantic entities/facts, communities.
- **Bitemporal**: every fact edge has t_valid/t_invalid (world time) and t'_created/t'_expired (ingestion time).
  Contradicted edges are invalidated (t_invalid set), not deleted — described as non-lossy.
- **Provenance**: bidirectional index between episodes and derived facts, so a fact can be traced to its source
  episode (not evaluated in the experiments).
- Retrieval: cosine + BM25 (Lucene) + BFS graph walk; rerank via RRF, MMR, episode-mentions, node-distance,
  cross-encoder.
- DMR (gpt-4-turbo): Zep 94.8, MemGPT 93.4, full-conversation 94.4, summaries 78.6. Authors call DMR weak.
- LongMemEval_S: gpt-4o Zep 71.2% vs full-context 60.2%; gpt-4o-mini 63.8% vs 55.4%; latency ~2.6–3.2 s vs ~29–31 s;
  ~1.6k vs 115k context tokens. Zep regressed on single-session-assistant questions.
  https://arxiv.org/html/2501.13956

### 1.8 Mem0 (arXiv 2504.19413, Apr 2025) — [PREPRINT] + dispute
- LLM extraction then an LLM-chosen op per candidate: ADD / UPDATE / DELETE / NOOP. **DELETE removes memories
  contradicted by new info** (lossy). The graph variant Mem0g instead marks conflicting relations invalid.
- LoCoMo overall J (Table 2, gpt-4o-mini): **full-context 72.90**, Mem0g 68.44, Mem0 66.88, Zep 65.99, best RAG
  60.97, LangMem 58.10, OpenAI 52.90, A-Mem 48.38. p95 total latency: full-context 17.117 s vs Mem0 1.440 s.
  Note: Mem0's own table shows **full-context beats Mem0** on accuracy; Mem0's claim is latency/token cost.
  https://arxiv.org/html/2504.19413v1
- [ENG-BLOG] Zep rebuttal (May 6 2025): Mem0 misconfigured Zep (both speakers given user role, timestamps put in
  message text rather than created_at, sequential searches). Corrected Zep J = 75.14% ± 0.17. Also lists LoCoMo flaws:
  conversations (~16–26k tokens) fit in context, no knowledge-update questions, category 5 lacks ground truth,
  speaker misattribution, ambiguous questions.
  https://www.getzep.com/blog/lies-damn-lies-statistics-is-mem0-really-sota-in-agent-memory/
- [ENG-BLOG] Mem0's later self-report (Apr 2026 algorithm): LoCoMo 92.5%, LongMemEval 94.4% (self-reported, not
  independently reproduced). https://mem0.ai/blog/ai-memory-benchmarks
- [ENG-BLOG] Penfield Labs LoCoMo audit: 99/1,540 (6.4%) answer-key errors → ceiling ~93.6%; gpt-4o-mini judge
  accepted 62.81% of deliberately wrong but topic-adjacent answers. Vendor with COI.
  https://dev.to/penfieldlabs/we-audited-locomo-64-of-the-answer-key-is-wrong-and-the-judge-accepts-up-to-63-of-intentionally-33lg

---

## 2. Benchmarks — what they show

### 2.1 LongMemEval (Wu et al., ICLR 2025) — [PEER]
- 500 questions; 5 abilities (information extraction, multi-session reasoning, temporal reasoning, knowledge
  updates, abstention). LongMemEval_S ~115k tokens / ~50 sessions; _M ~500 sessions / ~1.5M tokens.
- Long-context reading collapses: GPT-4o 0.870 oracle → 0.606 full history (−30%); open models drop 30–60%.
  ChatGPT (GPT-4o) as a product scored 0.5773 vs 0.9184 offline reading.
- Design choices (framework = indexing → retrieval → reading over a key-value store):
  - **Value granularity**: decompose sessions into rounds; summaries/facts as *values* generally hurt QA (except
    multi-session reasoning).
  - **Fact-augmented keys** (key = raw value + extracted user facts): avg +9.4% recall@k, +5.4% accuracy; e.g. _M
    Recall@5 0.582 → 0.644. The extracted facts index the raw value; they do not replace it.
  - **Time-aware query expansion**: +11.3% recall (rounds), +6.8% (sessions) with GPT-4o extracting time ranges;
    weak with Llama 3.1 8B.
  - **Reading**: Chain-of-Note + JSON-structured context best; poor reading costs up to 10 points even at oracle
    retrieval.
  - **Retriever (App. E.2, Table 9)**: dense > BM25. Session R@5 (K=V): BM25 0.634, Contriever 0.723, Stella 0.720;
    round R@5: BM25 0.472, Stella 0.660. Fact-augmented keys raise BM25 too (session R@5 0.683).
  https://arxiv.org/html/2410.10813v2 ;
  https://proceedings.iclr.cc/paper_files/paper/2025/file/d813d324dbf0598bbdc9c8e79740ed01-Paper-Conference.pdf

### 2.2 LoCoMo (Maharana et al., ACL 2024) — [PEER]
- 50 conversations, ~300 turns, ~9.2k tokens, up to 35 sessions. Humans 87.9 F1 vs best model ~32.
- Best RAG storage format was **observations** (speaker assertions): top-5 41.4 vs raw dialog 31.7 vs session
  summaries 32.5; on temporal, observations ~42 vs raw dialog ~21. Summaries had high recall but did not help.
  https://ar5iv.labs.arxiv.org/html/2402.17753 ; https://aclanthology.org/2024.acl-long.747

### 2.3 MemoryAgentBench (Hu, Wang, McAuley; ICLR 2026 poster) — [PEER]
- Four competencies: accurate retrieval (AR), test-time learning (TTL), long-range understanding (LRU), selective
  forgetting (SF).
- **BM25 overall 41.5 vs Qwen3-Embedding-4B 38.2 vs text-embed-3-large 38.0**; BM25 AR avg 60.5 beats both dense;
  dense wins on LongMemEval subset (50.3 vs 45.3). HippoRAG-v2 best RAG on AR (65.1).
- Long-context models best on TTL and LRU (Claude-3.7-Sonnet LRU 62.2 vs MemGPT 22.4, MIRIX 25.4).
- **Selective forgetting multi-hop: every method ≤ 7%.**
  https://arxiv.org/html/2507.05257v3 ; https://iclr.cc/virtual/2026/poster/10010781

### 2.4 ConvoMem (Salesforce, arXiv 2511.10523, Nov 2025) — [PREPRINT]
- 75,336 QA pairs. Full context beats Mem0 for short histories: user facts 94.7% vs 77.5%; preferences 77–90% vs
  30–45%. Full-context accuracy drifts ~82% → ~65% by 300 conversations, latency to ~23 s.
- Recommendation: full context for first ~30 conversations, viable to ~150, then hybrid/RAG.
  https://arxiv.org/html/2511.10523v1

---

## 3. 2025–2026 follow-ups relevant to lossless / provenance / temporal

- [PREPRINT] **SOMEM — "Can LLM Agents Organize Their Own Memory?"** (CityU HK + Tencent; arXiv 2611.11929): raw
  interactions archived as **immutable Source records**; agent-authored Markdown Topic docs must link back to sources;
  runtime validates structure/evidence links and rebuilds derived views (graph, timeline, recent). LoCoMo 88.96% vs
  E-mem 86.30 vs full context 84.22; LongMemEval-S 76.50 vs full context 65.80. **Ablation: removing Source → 80.32
  (largest drop)**; removing Graph/Timeline/Core/Recent changes ≤ ~1.3 pts. On a 100-q subset, plain BM25 64%, dense
  52%, full context 89%, SOMEM 94%. Model "GPT-6 Luna" named as Writer/Reader (cannot verify).
  https://arxiv.org/pdf/2611.11929
- [PREPRINT] **MemMachine** (MemVerge, Mar 2026; arXiv 2604.04853): "ground-truth-preserving" — stores raw episodes,
  minimizes LLM extraction; sentence-level embeddings + neighbor-episode expansion; Postgres+pgvector / SQLite /
  Neo4j backends. LoCoMo 0.9169 (gpt-4.1-mini), LongMemEval_S 93.0% (gpt-5-mini, k=100). Ablation gains come from
  retrieval depth (+4.2), formatting (+2.0), prompts — not storage engine. Argues extraction causes drift (asserted,
  not tested). Internal inconsistency (+9.7 vs ~11.7 pt lead). https://arxiv.org/pdf/2604.04853
- [PREPRINT] **Engram bi-temporal engine** (single independent author; arXiv 2606.09900, Jun 2026): fast write path
  stores raw episodes with no LLM call; async extraction; contradicted facts invalidated + supersedes pointer, never
  hard-deleted; hybrid dense+BM25+graph+recency with RRF and as-of filter. LongMemEval_S 83.6% at ~9.6k tokens vs
  full context 73.2% at ~79k (McNemar p<1e-6). https://arxiv.org/pdf/2606.09900
- [PREPRINT] **MemStrata / Temporal Validity** (arXiv 2606.26511): deterministic (subject, relation) supersession
  into a bitemporal ledger; cosine cannot separate contradiction from duplicate (AUROC 0.59); forced-answer plain RAG
  serves stale values 15–40% vs ~0% with validity filtering. Small benchmarks (20–50 items), 7B model.
  https://arxiv.org/pdf/2606.26511
- [PREPRINT] **LEDGER: Auditable Agent Memory Under Change** (Tampere; arXiv 2611.20927): per-slot entries with
  validity interval, source kind, trust level, and source event IDs; rule-based supersession; deletion = erase +
  tombstone (raw-turn store also scrubbed). Coding held-out: LEDGER+EP 91.8% vs full replay 83.3 vs transcript RAG
  78.5 vs Mem0 66.2. LongMemEval subset: LEDGER+EP 74.8% at ~1.1k tokens = full replay 74.8% at ~108k; LEDGER
  facts-only 41.0% (raw turns needed). Authors built both workload and system. https://arxiv.org/pdf/2611.20927
- [PREPRINT] **Hindsight** (Vectorize/WaPo/VT; arXiv 2512.12818): 4 memory networks; retrieval = semantic + BM25 +
  graph + temporal fused by RRF + cross-encoder. LongMemEval_S up to 91.4%; LoCoMo up to 89.61%. Does not describe
  links back to source sessions. https://arxiv.org/pdf/2512.12818
- [PREPRINT] **FadeMem** (Alibaba/PKU; arXiv 2601.18642): dual-layer decay, LLM conflict resolution, fusion; pruned
  memories deleted; ~45% storage reduction; LoCoMo multi-hop F1 29.43 vs Mem0 28.37. https://arxiv.org/html/2601.18642v2

## 4. Multi-agent shared memory
- [PREPRINT] **Governed Shared Memory** (Caura.ai/BGU; arXiv 2606.24535): failure modes = leakage, stale
  propagation, contradiction persistence, **provenance collapse**. Per-memory writer identity, source, derivation
  lineage, supersession refs. Measured: semantic search leaked 72/164 cross-scope rows before fix; a synchronous dedup
  gate rejected 206/400 writes **before** the async contradiction detector saw them (contradiction detection 98/200);
  provenance chains depth-4 reconstructed 50/50. Self-evaluated, no baseline. https://arxiv.org/pdf/2606.24535
- [PREPRINT] **LbMAS blackboard** (CAS; arXiv 2507.01701): agents communicate only via a shared blackboard with an
  LLM control unit; avg accuracy 81.68 vs CoT 80.09 vs Chateval 80.56; removing control unit raised tokens ~5.1M →
  18.8M at similar accuracy. https://arxiv.org/html/2507.01701v1
- [PREPRINT] Surveys flag shared memory as open: role-based access over a shared store "unexplored"
  (https://arxiv.org/html/2603.07670); shared substrates a frontier (https://arxiv.org/pdf/2512.13564).

## 5. Surveys
- [PREPRINT] Always-On Agents survey (arXiv 2606.30306, Jun 2026): 435 coded works; retrieve 269, provenance 153,
  audit 88, forget 66, **rollback 27**; none report recovery success/cost after corruption. Lossy consolidation
  flattens provenance. https://arxiv.org/pdf/2606.30306
- [PREPRINT] Memory for Autonomous LLM Agents (arXiv 2603.07670): recommends logging every memory read/write/update/
  delete, memory diffs, reflection grounding with cited episodic evidence; "summarization drift" (illustrative, not
  measured). https://arxiv.org/html/2603.07670
- [PREPRINT] Memory in the Age of AI Agents (arXiv 2512.13564, v2 Jan 2026): forms (token/parametric/latent) ×
  functions × dynamics (formation, evolution incl. consolidation/forgetting, retrieval). https://arxiv.org/pdf/2512.13564

## 6. Unorthodox queries — what surfaced
- "sleep consolidation" → **Human-Inspired Memory Architecture** (Microsoft authors; arXiv 2605.08538): sleep-phase
  consolidation, interference forgetting, reconsolidation; dedup consolidation 58% store reduction at 97.2% retention
  precision; on LongMemEval-style data **matched raw retrieval (70.1% vs 71.2%, overlapping CIs)** — consolidation
  compresses but did not beat raw. https://microsoft.com/en-us/research/publication/human-inspired-memory-architecture-for-llm-agents
- "sleep consolidation" → **SCM** (single author, arXiv 2604.20943): NREM/REM-style phases, toy evaluation (22 facts),
  forgetting removes concepts. Low weight. https://arxiv.org/pdf/2604.20943
- "dreaming" → **Can an LLM dream?** (Waterloo; arXiv 2611.21648): nightly memory rewrite from transcripts raised
  recall 14% → 76%; injected plausible wrong details were often stored as fact (corrupted-vs-intact conflicts answered
  40% vs 75%), random noise was filtered. Consolidation is a poisoning surface. https://arxiv.org/pdf/2611.21648
- "complementary learning systems" → mostly brain-inspired framings (HippoRAG, HEMA, BMAM); no rigorous CLS test on
  agent memory found beyond the above.
- "bitemporal agent memory" → Zep/Graphiti, Engram, MemStrata, LEDGER — a 2026 cluster converging on
  invalidate-don't-delete + as-of queries.
- "forgetting is a feature" → FadeMem, SCM, MemoryBank argue for decay; MemoryAgentBench shows nobody does
  selective forgetting well (≤7% multi-hop). Forgetting as *retrieval-time filtering* (validity) has stronger
  evidence than forgetting as *deletion*.

---

## 7. Comparison table

| System | Storage model | Retrieval | Update semantics | Provenance | Benchmark result (source) |
|---|---|---|---|---|---|
| Full context (baseline) | raw transcript in prompt | none (attention) | lossless | trivial | LoCoMo J 72.90 (Mem0 paper); LME_S gpt-4o 60.2% (Zep paper); ConvoMem 70–82% under 150 convs |
| MemGPT / Letta (2023–25) | in-context blocks + recall + archival (UNVERIFIED detail) | agent tool calls, vector | blocks overwritten in place | not described | DMR 93.4 (as quoted in Zep paper); not runnable on LME per Zep |
| Letta MemFS (2026) | git-backed Markdown files | agent file tools / grep | every change a commit (versioned) | git history | none published; filesystem agent LoCoMo 74.0% (Letta blog, 2025) |
| Generative Agents | memory stream of NL records | recency+importance+relevance | append; reflections added | reflections cite source memories | TrueSkill ablation 29.89 vs 21.21 no-memory (UIST'23) |
| Reflexion | episodic buffer of reflections | in-context | append (bounded, UNVERIFIED) | none | HumanEval 91% (NeurIPS'23) |
| MemoryBank | raw + summaries + portrait | dense FAISS | decay strength; deletion unclear | none | 194 probing Qs, human-rated (AAAI'24) |
| A-MEM | linked notes | dense + links | **mutates old notes** (evolution) | links only | LoCoMo J 48.38 (third-party, Mem0 paper) |
| HippoRAG 2 | OpenIE KG + passages | PPR over KG | append | passage nodes | F1 avg 59.8 vs dense 57.0 (ICML'25) |
| Zep/Graphiti | episodes + entity/fact graph + communities | cosine+BM25+BFS, RRF/MMR/cross-enc | **bitemporal invalidate, not delete** | episode↔fact bidirectional | LME_S 71.2% vs FC 60.2% (own paper); LoCoMo 75.14% (own rebuttal) vs 65.99 (Mem0 paper) |
| Mem0 | extracted facts (vector) | dense | **ADD/UPDATE/DELETE (lossy)** | not described | LoCoMo J 66.88 (own paper, < FC 72.90); 92.5% self-reported 2026 |
| Mem0g | facts + graph | dense+graph | marks invalid | not described | LoCoMo J 68.44 (own paper) |
| SOMEM | immutable Source + editable Topic docs | BM25/dense + agent read/list | sources immutable; derived views rebuilt | Topic→Source links validated | LoCoMo 88.96; Source ablation −8.6 pts (preprint) |
| MemMachine | raw episodes + profile | sentence embeddings + neighbor expansion | raw kept; profile updated | episodes retained | LoCoMo 0.9169, LME_S 93.0 (vendor preprint) |
| Engram | raw episodes + bitemporal facts | dense+BM25+graph+recency, RRF, as-of | invalidate + supersedes | yes | LME_S 83.6 vs FC 73.2 (preprint) |
| LEDGER | slot entries + raw turns (EP) | rules + BM25 | supersession; tombstone deletion | source event IDs, trust | LME subset 74.8 = full replay at 1% tokens (preprint) |
| Hindsight | 4 fact networks | semantic+BM25+graph+temporal, RRF | opinion confidence updates | not described | LME_S 91.4, LoCoMo 89.61 (vendor preprint) |
| FadeMem | 2-layer decaying store | dense | **prunes/deletes** | none | LoCoMo multi-hop F1 29.43 (preprint) |

Caveat on all LoCoMo/LME numbers: different answer models, judges, and harnesses; 2026 vendor self-reports sit near
the LoCoMo audited ceiling (~93.6%) and are not comparable across papers.

---

## Implications for RQ1

- RQ1.b (lossless w.r.t. what): The strongest recent results keep **raw episodes** and build extracted facts/notes as
  an *index or overlay* (LongMemEval fact-augmented keys; Zep episodes; SOMEM Source; MemMachine; Engram; LEDGER+EP).
  Systems that *replace* raw text with extracted facts (Mem0 DELETE, LEDGER facts-only 41.0%, LoCoMo summaries) lose
  accuracy. [INFERENCE from the cited results] → "lossless" should mean raw event bytes; semantic layers are derived.
- RQ1.f (retrieval): No single winner. Dense beats BM25 on LongMemEval retrieval; BM25 beats dense overall on
  MemoryAgentBench; graph helps associative/multi-hop but hurts simple lookup (HippoRAG 1); top 2026 systems all
  fuse dense + BM25 (+ graph/temporal) with RRF. Temporal validity filtering is the clearest single win for
  knowledge-update questions (MemStrata, Engram, Zep). Agentic iterative search over files (Letta 74.0; SOMEM
  access comparison) rivals specialized retrievers.
- RQ1.h (build vs buy) / full-context: For short histories (LoCoMo-scale, <~150 conversations per ConvoMem), full
  context is at least as accurate as managed memory; memory layers earn their keep on latency/cost and on
  LongMemEval-scale (>100k tokens) histories where full-context accuracy drops ~30%.
- RQ1.e (normalized append): Indirect support — LoCoMo "observations" format beat raw dialog and summaries;
  LongMemEval key expansion (facts, time) improves recall; JSON-structured reading context helps. A normalized record
  with extracted facts/time as *keys* alongside raw text is evidence-aligned. [INFERENCE]
- Benchmarks are weak instruments: LoCoMo fits in context, has answer-key errors and a lenient judge; vendor numbers
  conflict by >25 points for the same system. Any fleet decision should rest on its own held-out eval, not
  leaderboards.

## Evidence for/against hypotheses

**H1 (Mem0/Zep managed memory is sufficient; hand-rolling not worth it)**
- For: Zep provides bitemporal, non-lossy invalidation and provenance out of the box; Zep beats full context on
  LongMemEval_S (71.2 vs 60.2).
- Against: Mem0's own paper shows it below full context on LoCoMo (66.88 vs 72.90); Mem0 DELETE is lossy;
  third-party LEDGER runs put Mem0 at 66.2–66.8% vs full replay 82–83%; a plain filesystem agent beat Mem0g on
  LoCoMo (74.0 vs 68.5); vendor numbers are disputed and self-reported. Neither Mem0 nor Zep exposes
  tamper-evidence. Verdict lean: managed memory is not *sufficient* for lossless+auditable; Zep/Graphiti is the
  closest off-the-shelf fit as a *derived* layer. Confidence: med.

**H2 (Postgres+pgvector is the best single store)**
- For: MemMachine (strong reported scores) runs on Postgres+pgvector/SQLite; ablations attribute gains to retrieval
  depth, formatting and prompts, not storage engine — so a commodity store is not a handicap.
- Against/neutral: No benchmark isolates the storage engine. Top systems need BM25 + temporal + graph as well as
  vectors; pgvector alone covers only one channel. Letta moved to git files, Zep uses Neo4j. Evidence is silent on
  "best"; supports "adequate". Confidence: low.

**H3 (vector similarity is the primary retrieval method)**
- Against: BM25 beats dense overall on MemoryAgentBench (41.5 vs 38.2); cosine cannot distinguish contradiction from
  duplicate (AUROC 0.59); stale-fact errors 15–40% for plain RAG; grep-based agent beat Mem0 on LoCoMo; best systems
  are hybrid with temporal filters.
- For: dense beats BM25 on LongMemEval retrieval (session R@5 ~0.72 vs 0.634; round 0.660 vs 0.472).
- Verdict lean: refuted as "primary"; vector is one channel among lexical, temporal and graph. Confidence: med-high.

**H4 (run ledger should be an audit sidecar, separate from memory)**
- Against: In the best-supported designs the raw episode log is *inside* the memory and is the thing derived facts
  point back to (Zep episodes; SOMEM Source — removing it is the largest ablation loss; LEDGER+EP raw turns lift facts-
  only 41.0 → 74.8; Engram fast raw write + async extraction = event-sourcing shape). Always-On survey: lossy
  consolidation flattens provenance; rollback almost never implemented.
- For: governance papers keep audit metadata as a separate envelope (Always-On; Governed Shared Memory); Letta keeps
  history in git, separate from the active file view.
- Verdict lean: evidence favors raw log as **source of truth** with memory views derived from it, rather than a
  sidecar. [INFERENCE] Confidence: med.

**B6 (CLS: lossless episodic log + periodic sleep consolidation into derived, rebuildable notes)**
- For: SOMEM is nearly this design (immutable sources + rebuilt derived views) and wins with Source as the load-
  bearing component; Sleep-time compute gives ~5x test-time compute reduction and up to +18%; Letta ships sleep-time
  reflection in git worktrees; nightly rewrite lifts recall 14→76% (Waterloo); Zep keeps episodes under derived graph.
- Against/caveats: consolidation alone matched but did not beat raw retrieval (70.1 vs 71.2, Microsoft); plausible
  injected errors survive consolidation (40% vs 75%) → derived notes must stay rebuildable and source-linked;
  MemoryBank/FadeMem/SCM consolidate *with deletion*, contradicting the lossless half; selective forgetting remains
  unsolved (≤7%).
- Verdict lean: supported, with the condition that consolidation never deletes the episodic layer and every derived
  note cites source records. Confidence: med.
