# L1 — LLM internals → memory design

Lane: L1. Run date: 2026-12-06. Scope: how transformer LLMs hold and use information (weights vs KV cache vs context vs
external store), and what that implies for an external fleet memory (RQ1) and agent-to-agent messaging (RQ2).
All source text is paraphrased. Every claim carries an evidence label and a URL. `UNVERIFIED` marks anything I could
not confirm on a fetched primary page.

Blocked during this run: `https://research.trychroma.com/context-rot` (permission request timed out). The same report
was read at `https://trychroma.com/research/context-rot` instead.

---

## 0. Bottom line for the synthesis (read this first)

1. **An LLM has no memory between API calls.** Each request re-reads the whole supplied context; history persists only
   if the client (or a short-lived server thread) re-supplies it. Server-side "threads" do not change pricing.
   [VENDOR-DOC] https://developers.openai.com/api/docs/guides/conversation-state ;
   https://platform.claude.com/docs/en/build-with-claude/message-threads ;
   https://platform.claude.com/docs/en/build-with-claude/context-windows
2. **The only "working memory" that persists across calls is the provider's prompt cache (KV cache of an exact token
   prefix), and it is ephemeral (5 min default, 1 h optional on Anthropic), per-model, per-org, and exact-prefix.**
   It is a cost/latency optimisation, never a durable store. [VENDOR-DOC]
   https://platform.claude.com/docs/en/build-with-claude/prompt-caching
3. **B2's mechanism is real and documented**: appending keeps the cached prefix; any edit earlier in the prompt
   recomputes everything after it. Production harnesses (Claude Code, Manus) are built around this. But B2 is a
   statement about *how to inject memory into a prompt*, not about *how to store memory*; see §8 for the evidence
   against it as a storage principle.
4. **Long-context quality degrades well before the window limit**, especially for non-literal matches and for tasks that
   aggregate many scattered facts. So "put the whole append-only log in context" is cheap per token but bad for
   accuracy; retrieval of a small focused set wins on quality (Chroma: ~300-token focused prompt beat ~113k full prompt on
   LongMemEval for all model families). [ENG-BLOG] https://trychroma.com/research/context-rot
5. **Transformers are strong at exact/literal lookup of content that is present in context (induction/retrieval
   heads, associative-memory view) and weak when the query and the stored fact share no literal words.** This favours
   memory records that carry explicit, literal keys (names, IDs, field labels) that future queries will reuse.
   [PEER] https://arxiv.org/abs/2502.05167 ; [PEER] https://arxiv.org/abs/2404.15574

---

## 1. KV cache mechanics and prefix caching

### 1.1 Serving-system level (what the provider runs)

- [PEER] PagedAttention / vLLM (Kwon et al., SOSP 2023): the per-request KV cache is large and grows during generation;
  prior systems wasted memory via fragmentation and duplication. vLLM pages KV memory like OS virtual memory, reaching
  near-zero waste and sharing KV within and across requests; ~2–4x throughput vs FasterTransformer/Orca at similar
  latency. https://arxiv.org/abs/2309.06180
- [FUNC-DOC] vLLM automatic prefix caching: each KV block's hash combines its own tokens with the parent block's hash,
  so a block's identity depends on the entire preceding prefix; only full blocks are cached; freed blocks are evicted
  LRU. Consequence: a change at token *i* changes the hash of every later block → no reuse after *i*.
  https://docs.vllm.ai/en/latest/design/prefix_caching.html
- [PEER] SGLang / RadixAttention (Zheng et al., NeurIPS 2024): keeps prompt and generation KV in a radix tree keyed by
  token sequence; evicts least-recently-used leaves first (shared ancestors survive); schedules waiting requests
  longest-shared-prefix-first. Reported hit rates ~50–99% across benchmarks, up to 6.4x throughput; production Chatbot
  Arena hit rates 52.4% (LLaVA-NeXT-34B) and 74.1% (Vicuna-33B); <0.3% overhead when no reuse.
  https://proceedings.neurips.cc/paper_files/paper/2024/file/724be4472168f31ba1c9ac630f15dec8-Paper-Conference.pdf
  (Sec. 3, 6.2, 6.3)
- [PEER] Prompt Cache (modular attention reuse, MLSys 2024) and [PREPRINT] CacheBlend (Yao et al.) show the prefix
  restriction is a property of the serving system, not of attention itself: CacheBlend reuses KV of RAG chunks at
  *any* position by recomputing a small subset of tokens to repair cross-attention, cutting TTFT 2.2–3.3x vs full
  recompute. Venue for CacheBlend UNVERIFIED (arXiv page names none). https://arxiv.org/abs/2405.16444 ;
  https://arxiv.org/abs/2311.04934 (MLSys 2024 per mlsys.org listing found by search; listing not fetched)
- [PREPRINT] CacheGen (Liu et al.) compresses KV caches 3.5–4.3x for network transfer. https://arxiv.org/abs/2310.07240

### 1.2 Vendor API level (what an agent fleet can actually use)

Anthropic [VENDOR-DOC] https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- Cache hierarchy is `tools` → `system` → `messages`; a change at one level invalidates that level and all later ones.
- A hit needs the segments to be 100% identical (text and images) up to and including the `cache_control` block.
- Invalidation table (paraphrased): changing tool definitions invalidates everything; toggling web search/citations or
  speed invalidates system+messages; changing `tool_choice`, adding/removing images anywhere, or changing thinking
  parameters invalidates messages; dropping thinking blocks invalidates messages from that block on.
- Up to 4 breakpoints; reads look back at most 20 block positions per breakpoint. A breakpoint on a block that changes
  every request (e.g. a timestamp) never hits; put it on the last stable block.
- TTL 5 min default, 1 h optional; each hit refreshes the entry at no extra cost; lifetime measured from request start.
- Price multipliers vs base input: 5-min write 1.25x, 1-h write 2x, read 0.1x (0.05x on Opus 5.5 and Sonnet 5.5,
  0.025x on Fable/Mythos 5.1–5.2 per the page).
- Minimum cacheable prefix: 512 tokens (current 5.x models) up to 4,096 (Opus 4.5/4.6, Haiku 4.5). Shorter prompts are
  silently not cached.
- "Automatic caching" (one top-level `cache_control`) moves the breakpoint forward as the conversation grows.

Pricing [VENDOR-DOC] https://platform.claude.com/docs/en/about-claude/pricing (per MTok): Sonnet 5.5 input $2,
5m write $2.50, 1h write $4, cache hit $0.10, output $10; Opus 5.5 input $4, hit $0.20, output $20; Haiku 5.5 (≤100k
prompt) input $0.10, hit $0.01. Batch = 50% off.

Claude Code's own caching doc [VENDOR-DOC] https://code.claude.com/docs/en/prompt-caching
- The model does not remember anything between requests; Claude Code re-sends the full context each turn and new content
  is appended at the end, so most of each request equals the previous one.
- Match is exact; a change anywhere in the prefix recomputes everything after it; no per-file or per-segment caching.
- Request is layered stable→volatile: system prompt + tool defs; project context (CLAUDE.md, auto memory); conversation.
- Invalidating actions: switching model (each model has its own cache), changing effort level (most models), fast mode
  toggle, adding/removing MCP tool definitions (unless deferred via tool search), compaction (rewrites the conversation
  layer), removing old images, upgrading the harness.
- Cache-preserving actions: anything that *appends* (skills, commands, output-style changes delivered as messages,
  `/recap`), editing CLAUDE.md mid-session (it is snapshotted at session start), `/rewind` (truncates back to an
  already-cached prefix), spawning subagents (they have their own cache; parent prefix untouched).
- Cache scope: isolated between organisations (and on some providers workspaces); sessions share a cache only when
  model, speed and prefix match. Per-machine paths in the system prompt break cross-machine sharing.
- [VENDOR-DOC] Agent SDK: `excludeDynamicSections` moves per-user/per-machine content out of the system prompt into the
  first user message so a fleet with identical config shares one cached system prompt; tradeoff stated: text in a user
  message carries marginally less weight than in the system prompt. A `SYSTEM_PROMPT_DYNAMIC_BOUNDARY` marker splits a
  custom prompt into a cached static block and a per-request block. Mid-session instruction changes should be sent as
  messages/hook `additionalContext`, not by editing the system prompt.
  https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts.md
- [ENG-BLOG] Claude Code team (Shihipar, 2026-04-30): they alert on cache hit rate and treat drops as incidents; updates
  go in `<system-reminder>` messages rather than system-prompt edits; plan mode is a tool, not a tool-set swap; MCP tools
  are deferred stubs; compaction reuses the parent's exact prefix. No numbers given.
  https://claude.com/blog/lessons-from-building-claude-code-prompt-caching-is-everything

OpenAI [VENDOR-DOC] https://developers.openai.com/api/docs/guides/prompt-caching
- Exact rendered-prefix match; ≥1,024 tokens (GPT-5.6+); put stable instructions first and dynamic content (timestamps,
  user text) last; in-memory retention ~5–10 min idle (up to 1 h) on earlier models, default ≥30 min (or 12 h) on
  GPT-5.6+; cached reads 0.1x (0.05x some models), "up to 95%" discount. `prompt_cache_key` mostly routes/accounting.
  Note: page is 130k chars; only first 100k read.

Google Gemini [VENDOR-DOC] https://ai.google.dev/gemini-api/docs/caching ; https://ai.google.dev/gemini-api/docs/pricing
- Implicit caching on by default for 2.5+; minimum 2,048–4,096 tokens by model; advice: large common content at the start,
  send similar-prefix requests close in time. Explicit cached content is billed for storage per hour (e.g. Gemini 3.5
  Flash: input $1.50, cached $0.15, storage $1.00 per MTok-hour). Default TTL not stated on the caching page (UNVERIFIED).

Independent measurement [PREPRINT] "Don't Break the Cache" (Lumer et al., Jan 2026): 500+ agent sessions with 10k-token
system prompts across OpenAI/Anthropic/Google; caching cut cost ~41–80% and TTFT 13–31%; strategies that keep dynamic
content at the end and exclude dynamic tool results beat naive full-context caching, which could even raise latency.
https://arxiv.org/abs/2601.06007

[ENG-BLOG] Manus (Ji, 2025-07-18): KV-cache hit rate is the single most important production-agent metric; input:output
≈100:1; keep the prefix stable (no per-second timestamps), make context append-only, serialise deterministically (JSON
key order), mask tools rather than remove them, use the file system as restorable external memory (drop a page but keep
its URL), and "recite" goals via a todo file near the end of context.
https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus

[ENG-BLOG, low weight] Letta forum reply (account "ezra"; staff status UNVERIFIED): editing an in-context memory block
causes a cache miss only on that turn; mitigations are sleep-time agents that edit memory asynchronously, batching memory
writes, and archival memory outside the window. https://forum.letta.com/t/breaking-prompt-caching/149

**Answer to the key question.** Yes — on every major API, an append-only, stable-prefix layout keeps cache hits and an
edit to an earlier block (e.g. a mutable "core memory" block inside the system prompt) recomputes everything after it.
Exact doc wording basis: Anthropic requires 100% identical segments up to the breakpoint and lists the invalidating
changes; Claude Code states there is no per-segment caching. [VENDOR-DOC] (URLs above). Magnitude of the penalty is one
turn at write price (1.25x) instead of read price (0.05–0.1x) for the invalidated suffix, i.e. ~12–25x that turn's
input cost for the invalidated portion. [INFERENCE: from the Anthropic multipliers above]

---

## 2. Long-context degradation

- [PEER] Lost in the Middle (Liu et al., TACL vol. 12, 2024): accuracy is highest when the relevant passage is at the
  start or end, drops when it is in the middle; holds even for long-context models.
  https://aclanthology.org/2024.tacl-1.9/ ; https://arxiv.org/abs/2307.03172
- [PEER] Found in the Middle (Hsieh et al., Findings ACL 2024): ties the effect to an intrinsic U-shaped positional
  attention bias; calibrating it improves RAG by up to 10 points. https://aclanthology.org/2024.findings-acl.890
- [PEER] RULER (Hsieh et al., COLM 2024): of 17 models claiming ≥32K, only about half stay satisfactory at 32K;
  near-perfect vanilla needle-in-haystack scores do not predict multi-hop tracing or aggregation performance.
  https://arxiv.org/abs/2404.06654
- [PEER] NoLiMa (Modarressi et al., ICML 2025): when the needle and question share few literal words, 11 of 13 models
  fall below 50% of their short-context baseline at 32K; GPT-4o 99.3% → 69.7%. Reasoning models/CoT do not fully fix it.
  https://arxiv.org/abs/2502.05167
- [ENG-BLOG] Chroma "Context Rot" (Hong, Troynikov, Huber, 2025-07-14): 18 models; reliability falls with input length
  even on simple tasks; distractors hurt more as length grows; low needle-question similarity degrades faster; shuffled
  haystacks scored *better* than coherent ones; LongMemEval focused (~300 tok) ≫ full (~113k tok) for every family.
  https://trychroma.com/research/context-rot
- [PREPRINT] HoloBench (Maekawa et al.): amount of relevant information matters more than raw length; aggregation over
  many pieces degrades with context; grouping relevant info helps, best position varies by model.
  https://arxiv.org/abs/2410.11996 (venue UNVERIFIED)
- [PREPRINT] Goldman et al. propose "diffusion" (how hard to find) × "scope" (how much is needed) as the real axes of
  long-context difficulty; high-diffusion high-scope tasks are under-explored. https://arxiv.org/abs/2407.00402
  (possible EMNLP 2024 listing seen in search; UNVERIFIED)
- [VENDOR-DOC] Anthropic long-context tips: for 20k+ token inputs put documents at the top and the query at the end
  (up to 30% better in their tests), wrap each document in tagged structure with source metadata, ask the model to quote
  relevant parts first. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/long-context-tips
- [ENG-BLOG] Anthropic context engineering (2025-09-29): treat context as a finite attention budget; recall degrades as
  context grows (n² pairwise attention, fewer long training sequences).
  https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents

Implication: inject few, high-precision memories (order of a few hundred to a few thousand tokens), grouped together,
placed after the stable prefix and before the final instruction/question; never rely on the model to aggregate a large,
scattered dump. [INFERENCE: premises = Chroma LongMemEval gap, HoloBench aggregation result, Lost-in-the-Middle,
Anthropic long-context tips]

---

## 3. In-context retrieval mechanisms

- [PREPRINT] Induction heads (Olsson et al., 2022): heads that complete [A][B]…[A] → [B] by copying what followed an
  earlier occurrence; they appear at the same training point as a jump in in-context learning. Causal evidence only in
  small attention-only models. https://arxiv.org/abs/2209.11895
- [PEER] Retrieval heads (Wu et al., ICLR 2025): <5% of heads; universal across long-context models; already present
  in short-context pretraining; pruning them breaks needle retrieval and causes hallucination; most important for CoT,
  which keeps referring back to context. https://arxiv.org/abs/2404.15574 ;
  https://proceedings.iclr.cc/paper_files/paper/2025/file/9b77f07301b1ef1fe810aae96c12cb7b-Paper-Conference.pdf
- [PREPRINT] Modern Hopfield networks (Ramsauer et al.): the continuous Hopfield update equals transformer attention;
  exponential storage capacity, one-step retrieval; energy minima include single-pattern fixed points *and* metastable
  states that average over subsets of patterns. (ICLR 2021 per common citation; venue UNVERIFIED on fetched page.)
  https://arxiv.org/abs/2008.02217
- [PREPRINT] Repeat After Me (Jelassi et al.): transformers copy and retrieve from context far better than fixed-state
  SSMs; fixed-size state is a fundamental limit. (ICML 2024 UNVERIFIED.) https://arxiv.org/abs/2402.01032
- [PEER] StreamingLLM / attention sinks (Xiao et al., ICLR 2024): first tokens draw large attention regardless of
  meaning; keeping their KV plus a sliding window gives stable streaming to ~4M tokens and 22.2x speedup vs recompute —
  but evicted tokens are gone, so this is *not* memory extension. https://arxiv.org/abs/2309.17453

Implication: the model's native retrieval is content-addressed, attention-based lookup keyed on token overlap (exact
match strongest), with a fallback to "blended" averages when many similar patterns compete (Hopfield metastable states;
Chroma distractor result). An external memory should (a) present facts as discrete, individually keyed records with
literal identifiers, (b) avoid many near-duplicate records in one context (they blend/distract), (c) do the aggregation
outside the model (SQL/count/group-by) and hand the model the result. [INFERENCE: premises = NoLiMa, retrieval heads,
Hopfield metastable states, Chroma distractors, HoloBench]

---

## 4. Format effects

- [PEER] Sclar et al. (ICLR 2024): meaning-preserving format changes swing few-shot accuracy by up to 76 points
  (LLaMA-2-13B); sensitivity persists with size, shots, and instruction tuning; report a range (FormatSpread).
  https://arxiv.org/abs/2310.11324
- [PREPRINT] He et al. 2024: plain text vs Markdown vs JSON vs YAML changed GPT-3.5 by up to 40% on code translation;
  GPT-4 more robust. https://arxiv.org/abs/2411.10541
- [PEER] Table Meets LLM (Sui et al., WSDM 2024): table format, content order, partition marks all change results;
  abstract does not name a winning format. https://arxiv.org/abs/2305.13062
- [PEER] Let Me Speak Freely (Tam et al., EMNLP 2024 Industry): forcing JSON/XML *output* degrades reasoning; stricter
  constraints hurt more. https://aclanthology.org/2024.emnlp-industry.91
- [VENDOR-DOC] Anthropic recommends tagged structure with source metadata for multi-document inputs.
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/long-context-tips
- [ENG-BLOG] Anthropic: reference metadata (paths, names, sizes, timestamps) gives agents relevance signals.
  https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents

Net for RQ1.e: format measurably matters, but **no source establishes that one canonical format is best across models**;
the evidence says sensitivity is large, model-specific and shrinking with scale. Two firmer points: (1) *consistency*
matters for caching (deterministic serialisation, Manus) and for retrieval (literal keys, NoLiMa); (2) structure in the
*input* is helpful/neutral while forcing structure on reasoning *output* can hurt. A normalized record format is
justified mainly by machine-side benefits (dedupe, indexing, hashing, cache stability), with model-reading benefit
plausible but unproven → test in a PoC. [INFERENCE: premises above]

---

## 5. Statelessness and context engineering

- [VENDOR-DOC] OpenAI: each request is independent and stateless; even with `previous_response_id`, all prior input
  tokens in the chain are billed as input. https://developers.openai.com/api/docs/guides/conversation-state
- [VENDOR-DOC] Anthropic: each turn's input is all prior history plus the new message; prompt-cached tokens still count
  toward the window. https://platform.claude.com/docs/en/build-with-claude/context-windows
- [VENDOR-DOC] Anthropic message threads (beta `message-threads-2026-08-12`): server holds the conversation ~5 min
  (≤1 h), in memory only, never durable, no list/read API; client must remain source of truth and resend everything on
  `thread_not_found`; threads do not change pricing; caching still needs `cache_control`.
  https://platform.claude.com/docs/en/build-with-claude/message-threads
- [VENDOR-DOC] Compaction (beta): server-written summary replaces older turns to keep context small "because response
  quality degrades as a conversation grows"; on-demand, threshold, or own-summariser variants; you may need your own
  summarisation prompt when the default drops needed detail.
  https://platform.claude.com/docs/en/build-with-claude/compaction.md
- [VENDOR-DOC] Memory tool: client-side `/memories` file directory (view/create/str_replace/insert/delete/rename);
  Claude checks it before tasks; pairs with compaction so facts survive summarisation.
  https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- [ENG-BLOG] Anthropic context engineering: compaction, tool-result clearing, structured note-taking (NOTES.md),
  sub-agents returning ~1–2k-token summaries, just-in-time retrieval via lightweight references (paths, queries, links);
  JIT retrieval is slower than pre-computed retrieval and needs good tools; hybrid (some up-front, rest on demand) is
  recommended. https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- [ENG-BLOG] Anthropic multi-agent research system: agents use ~4x chat tokens, multi-agent ~15x; token usage explained
  ~80% of BrowseComp variance; subagents write outputs to a filesystem and pass lightweight references to the lead,
  avoiding information loss through copying; plan saved to memory because context >200k is truncated.
  https://www.anthropic.com/engineering/multi-agent-research-system

---

## 6. Token cost of polling (cached vs uncached input)

Premises (all [VENDOR-DOC], Anthropic pricing/caching pages above): Sonnet 5.5 base $2/MTok, 5-min write $2.50, 1-h
write $4, hit $0.10, output $10; hits refresh TTL at no cost; minimum cacheable prefix 512 tokens.

[INFERENCE] Worked example — an agent whose wake turn carries a 30k-token stable prefix (system + tools + memory digest),
one wake = one LLM call that finds an empty inbox, the empty-poll turn is *not* appended to the stored conversation:

| Policy | Per wake | Wakes/day | Input $/day |
|---|---|---|---|
| Uncached every 10 min | 30k×$2 = $0.060 | 144 | $8.64 |
| 5-min TTL, poll every 10 min (always cold → write) | 30k×$2.50 = $0.075 | 144 | $10.80 |
| 5-min TTL, poll every 1 min (always warm) | 30k×$0.10 = $0.003 | 1,440 | $4.32 |
| 1-h TTL, poll every 10 min (warm after first $0.12 write) | $0.003 | 144 | ≈$0.43 |
| External cheap watcher, LLM woken only on non-empty inbox | $0 idle | 0 | $0 idle |

Observations: (a) polling *less* often than the TTL is the worst case — more expensive than polling every minute;
(b) the cheapest LLM-in-the-loop poll is "1-h TTL + interval < 1 h + do not append empty polls"; (c) the cheapest overall
is to keep the LLM out of the idle loop entirely and wake it on an event (supports B4). Output tokens add ~$0.0002 per
20-token "nothing to do" reply. If empty polls *are* appended, each one adds uncached tokens and the prefix keeps
growing. Cache is per model and per org, so a mixed-vendor fleet shares no cache across agents.

---

## 7. Strange queries (deliberately unorthodox)

| Query | What surfaced | Verdict |
|---|---|---|
| "KV cache as a database" | [PREPRINT] SGLANG-LSM: stores KV cache tensors in an LSM-tree KV store with prefix-preserving layout; up to 143% more cache hits, 24% lower TTFT. https://arxiv.org/abs/2511.16138 . Also "An Internet for the KV Cache" (arXiv 2608.01526; not fetched). | Real, but infra-side only: API users cannot persist or address vendor KV caches. Cross-link: append-only LSM storage is the natural layout for prefix caches too. |
| "append-only context agent prompt cache cheaper" | [PREPRINT] "Don't Break the Cache" (arXiv 2601.06007) and [ENG-BLOG] Manus. | Strong confirmation of the cache-side half of B2. |
| "transformer associative memory exact match vs semantic" | [PREPRINT] Repeat After Me (2402.01032); arXiv 2508.19029 "When recalling in-context, Transformers are not SSMs" (not fetched). | Confirms transformers' strength at exact copy/recall from context; complements NoLiMa's literal-overlap dependence. |

---

## Implications for RQ1 (memory)

1. RQ1.a Mechanism: weights are frozen per call; the KV cache is an ephemeral, exact-prefix, vendor-owned accelerator;
   the context window is the only thing the model "reads". Therefore **the durable memory must be external and its job
   is to produce a small, well-placed context slice per call**. [INFERENCE: §1, §5]
2. Separate the store layout from the prompt layout. The *prompt* should be layered stable→volatile: fixed system/tool
   prefix → slowly-changing digest (rebuilt rarely, e.g. at consolidation time) → per-turn retrieved records → new
   events/question last. The *store* can be any shape. [INFERENCE: Anthropic/Claude Code layering, Lost in the Middle,
   long-context tips]
3. Mutable memory blocks inside the system prompt are a cache anti-pattern; updates should arrive as appended messages
   (Claude Code `<system-reminder>`, hook `additionalContext`) and be folded into the digest only at batch/"sleep" time.
   [VENDOR-DOC + ENG-BLOG §1.2; Letta mitigation]
4. Retrieval budget: inject few, focused records; group them; do aggregation (counts, latest-value, joins) in the store,
   not in the model. [INFERENCE: §2, §3]
5. Normalized records: give each record literal, reusable keys (agent name, task ID, file path, entity names) and a
   deterministic serialisation; this helps exact-match attention and cache stability. Whether a specific format beats
   prose for model reading is **unproven** → PoC. [INFERENCE: §3, §4]
6. "Lossless" in the model sense is impossible at injection time — the model only ever sees a selected slice; and
   vendor compaction is explicitly lossy. Losslessness must live in the external log; derived summaries must be
   rebuildable. [VENDOR-DOC compaction + INFERENCE]

## Implications for RQ2 (messaging / reflex)

1. Every wake costs a full context read; cached reads cost 2.5–10% of base input, but cache lifetime (5 min / 1 h) is
   shorter than typical inter-agent idle gaps, so sparse wakes are usually cold. [VENDOR-DOC + §6 INFERENCE]
2. Do not run the idle loop through an LLM: a non-LLM watcher (webhook, subscription, cron script) should check the
   inbox and wake the agent only on work. This is the cost argument for B4. [INFERENCE §6]
3. If an LLM must poll, poll faster than the TTL or pay for the 1-h TTL, and do not append empty polls to the agent's
   conversation. [INFERENCE §6]
4. Inter-agent payloads should be short, keyed, and referential (paths/IDs/hashes) with the minimum literal content
   needed for the receiver's attention to latch on; full artefacts stay in shared storage. Anthropic's multi-agent
   system reports fewer losses when subagents write to a filesystem and pass references. [ENG-BLOG multi-agent; NoLiMa]
5. Peer messages land *after* the cached prefix by construction (they are new), so messaging does not hurt caching —
   unless a harness splices messages into the system prompt. [INFERENCE §1.2]
6. Cross-vendor fleets get zero shared cache; per-agent cost is dominated by each agent's own prefix size × wake count.
   [VENDOR-DOC cache scope]

---

## Evidence against bold hypotheses B2 / B6 / B9 (honest disconfirmation)

### Against B2 ("log format should be shaped by the KV cache")
- **Category error risk.** The KV cache only sees the prompt, not the store. Retrieved memories change per query, so
  they sit in the volatile tail and are never cached anyway; only the static prefix benefits. Shaping the *storage* format
  around the cache buys nothing beyond deterministic serialisation. [INFERENCE: §1.2 layering]
- **Quality pulls the other way.** Append-only growth of in-context history is exactly what degrades accuracy (Lost in
  the Middle, RULER, NoLiMa, Chroma; Anthropic introduced compaction because quality degrades as conversations grow).
  Compaction *breaks* the cache by design. So the optimal prompt is periodically rewritten, not purely append-only.
  [PEER/ENG-BLOG/VENDOR-DOC §2, §5]
- **Penalty is bounded.** One edit = one turn at write price for the suffix; Letta reports caching resumes next turn.
  For a memory digest edited a few times a day, the cost is small. [ENG-BLOG low weight; VENDOR-DOC multipliers]
- **TTL kills it for sparse agents.** With 5-min TTL and wakes minutes-to-hours apart, most wakes are cold regardless of
  layout. [VENDOR-DOC + INFERENCE §6]
- **Prefix-only is a serving choice, not physics.** CacheBlend / Prompt Cache reuse non-prefix KV; vendors could change
  semantics (Anthropic already lists model-dependent exceptions, mid-conversation system messages, and inline tools that
  avoid some invalidations). Building a storage design on today's API semantics is fragile. [PREPRINT/PEER §1.1;
  VENDOR-DOC]
- What survives of B2: "inject memory as appended messages; rebuild any in-prompt digest only at batch time; serialise
  deterministically" — a prompt-assembly rule, well supported.

### Against B6 (CLS: lossless episodic log + sleep consolidation)
- L1 evidence is indirect. Supporting: vendor compaction and memory tool are a de-facto fast/slow split; Hopfield
  metastable states show attention itself "blends" similar patterns, analogous to consolidation. Against: vendor docs
  warn default summaries drop details (own-summariser advice), and consolidation that rewrites an in-prompt digest
  costs a cache rebuild each time; Chroma shows focused raw retrieval (~300 tok) can beat a large context, which argues
  for retrieving raw episodes rather than relying on consolidated notes. Whether consolidated notes beat raw-episode
  retrieval is an L2 question (LongMemEval/LoCoMo results) — not settled here. [VENDOR-DOC, ENG-BLOG, INFERENCE]

### Against B9 (pointers, not prose)
- **Dereference cost.** A pointer forces the receiver to make a tool call (an extra turn, extra latency, extra full
  context read); Anthropic says JIT retrieval is slower than pre-computed retrieval and can waste context on dead ends.
  [ENG-BLOG context engineering]
- **Attention needs literal content.** A bare hash/ID gives the receiver's attention nothing to match on (NoLiMa:
  performance collapses without literal overlap). Pointers must carry a short literal gist/claim, i.e. "pointer +
  minimal prose", not pointer alone. [PEER NoLiMa + INFERENCE]
- **Aggregation burden.** Many pointers dereferenced into one context recreate the scattered-facts aggregation problem
  (HoloBench, RULER). [PREPRINT/PEER]
- Supporting evidence (for balance): Anthropic's multi-agent system uses filesystem outputs + lightweight references to
  avoid copying losses; Manus keeps URLs/paths so dropped content is restorable. [ENG-BLOG]

---

## Source list (fetched this run unless noted)
- https://platform.claude.com/docs/en/build-with-claude/prompt-caching [VENDOR-DOC]
- https://platform.claude.com/docs/en/about-claude/pricing [VENDOR-DOC]
- https://code.claude.com/docs/en/prompt-caching [VENDOR-DOC]
- https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts.md [VENDOR-DOC]
- https://platform.claude.com/docs/en/build-with-claude/message-threads [VENDOR-DOC]
- https://platform.claude.com/docs/en/build-with-claude/context-windows [VENDOR-DOC]
- https://platform.claude.com/docs/en/build-with-claude/compaction.md [VENDOR-DOC]
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool [VENDOR-DOC]
- https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/long-context-tips [VENDOR-DOC]
- https://developers.openai.com/api/docs/guides/prompt-caching [VENDOR-DOC] (first 100k chars)
- https://developers.openai.com/api/docs/guides/conversation-state [VENDOR-DOC]
- https://ai.google.dev/gemini-api/docs/caching ; https://ai.google.dev/gemini-api/docs/pricing [VENDOR-DOC]
- https://docs.vllm.ai/en/latest/design/prefix_caching.html [FUNC-DOC]
- https://arxiv.org/abs/2309.06180 [PEER SOSP'23]
- https://proceedings.neurips.cc/paper_files/paper/2024/file/724be4472168f31ba1c9ac630f15dec8-Paper-Conference.pdf [PEER]
- https://arxiv.org/abs/2405.16444 [PREPRINT]; https://arxiv.org/abs/2310.07240 [PREPRINT]; https://arxiv.org/abs/2311.04934 [PEER per search listing]
- https://aclanthology.org/2024.tacl-1.9/ [PEER]; https://aclanthology.org/2024.findings-acl.890 [PEER]
- https://arxiv.org/abs/2404.06654 [PEER COLM'24]; https://arxiv.org/abs/2502.05167 [PEER ICML'25]
- https://trychroma.com/research/context-rot [ENG-BLOG]
- https://arxiv.org/abs/2410.11996 [PREPRINT]; https://arxiv.org/abs/2407.00402 [PREPRINT]
- https://arxiv.org/abs/2404.15574 [PEER ICLR'25]; https://arxiv.org/abs/2209.11895 [PREPRINT]
- https://arxiv.org/abs/2008.02217 [PREPRINT]; https://arxiv.org/abs/2402.01032 [PREPRINT]; https://arxiv.org/abs/2309.17453 [PEER ICLR'24]
- https://arxiv.org/abs/2310.11324 [PEER ICLR'24]; https://arxiv.org/abs/2411.10541 [PREPRINT]
- https://arxiv.org/abs/2305.13062 [PEER WSDM'24]; https://aclanthology.org/2024.emnlp-industry.91 [PEER]
- https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents [ENG-BLOG]
- https://www.anthropic.com/engineering/multi-agent-research-system [ENG-BLOG]
- https://claude.com/blog/lessons-from-building-claude-code-prompt-caching-is-everything [ENG-BLOG]
- https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus [ENG-BLOG]
- https://forum.letta.com/t/breaking-prompt-caching/149 [ENG-BLOG, low weight]
- https://arxiv.org/abs/2601.06007 [PREPRINT]; https://arxiv.org/abs/2511.16138 [PREPRINT]
