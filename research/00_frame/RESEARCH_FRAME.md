# Research Frame — Fleet Memory (RQ1) and Agent-to-Agent Reflex (RQ2)

Owner: Justin Poli ("Bonehead"). Prepared: 2026-12-06. Status: frame locked before research lanes ran.
Purpose: fix the questions, hypotheses, query structure and evidence rules BEFORE gathering, so the answer is
derived from evidence and PoC results instead of picked by default.

## 0. Evidence labels (every claim in the corpus carries one)

| Label | Meaning |
|---|---|
| `[PEER]` | Peer-reviewed venue (conference/journal) |
| `[PREPRINT]` | arXiv or similar, not yet peer-reviewed |
| `[SPEC]` | Protocol/standard text (RFC, NIP, MCP spec, A2A spec) |
| `[VENDOR-DOC]` | Official provider technical documentation |
| `[FUNC-DOC]` | Documentation of how a system functions, kept to aid analysis/development |
| `[ENG-BLOG]` | Engineering write-up from a trusted builder (not peer-reviewed) |
| `[LOCAL]` | Evidence from Justin's own files (onboarding doc, Cipher repo) |
| `[POC]` | Result produced by a PoC in `30_poc/` in this run (re-runnable) |
| `[INFERENCE]` | Derived by analysis; must name the premises it rests on |

## 1. Formal research questions

### RQ1 — Memory
> What memory system is always-on and reachable by every agent in the fleet, and should it be hand-rolled with a novel
> storage/retrieval method that stays lossless and unforgeable, with a sidecar append-only run ledger whose append
> format is normalized for agent search and discovery?

Sub-questions (each must get an evidence-backed answer):
- RQ1.a Mechanism: how does an LLM actually "remember" (weights, KV cache, context window, external store), and what
  access pattern does that impose on an external memory? (low-level, bottom-up)
- RQ1.b "Lossless": lossless with respect to what — raw bytes of events, or semantic content after summarization?
- RQ1.c "Unforgeable": which primitive gives which guarantee (hash chain, Merkle tree, signatures, content addressing,
  witnessing/anchoring)? Against which adversary?
- RQ1.d Source of truth: is the append-only ledger the source of truth (event sourcing) or an audit sidecar?
- RQ1.e Normalized append: does a normalized record format measurably improve retrieval/discovery for agents?
- RQ1.f Retrieval: vector vs lexical vs graph vs temporal vs hybrid — what does peer-reviewed long-term-memory
  evaluation say actually works?
- RQ1.g Always-on: how does it survive VM replacement, container refresh, laptop sleep, relay outage?
- RQ1.h Build vs buy: does a novel method earn its cost over Postgres/pgvector, Mem0, Zep/Graphiti, etc.?

### RQ2 — Reach and reflex
> What is the best way for agents to reach each other and respond reflexively, completing real work and handoffs,
> leveraging each agent's strengths and the always-on VM?

Sub-questions:
- RQ2.a Wake: what wake primitives does each platform actually expose (hook, webhook, monitor, cron, stream)? Is
  reflexivity bounded by transport or by wake surface?
- RQ2.b Push vs poll vs held-open subscription: latency and cost per idle hour per agent.
- RQ2.c Who drives the loop; turn-taking; termination; threading; idempotency; orphan replies.
- RQ2.d Handoff payload: receipts and provenance rather than prose; what research says about multi-agent failure
  from miscommunication.
- RQ2.e Routing by strength: which agent owns which step; when multi-agent beats single-agent at all.
- RQ2.f Failure modes: laptop sleep, VM restart, relay drop, platform outage, prompt injection through peer messages.
- RQ2.g Standards: MCP, A2A, ACP, FIPA ACL/KQML, Nostr — what to adopt vs avoid.

## 2. Hypotheses (falsifiable; each lane must report evidence for AND against)

Conventional:
- H1 Mem0/Zep-style managed memory is sufficient; hand-rolling is not worth it.
- H2 Postgres + pgvector on the always-free VM is the best single store.
- H3 Vector similarity is the primary retrieval method agents need.
- H4 The run ledger should be an audit sidecar, separate from the memory store.
- H5 Nostr over public relays, upgraded to held-open subscriptions, is the best A2A transport.
- H6 A2A protocol (Google/LF) or MCP is the right inter-agent standard to adopt directly.

Bold / outside-the-box (deliberately constructed to be weird):
- B1 **Memory and messaging are the same object.** One append-only signed log is both the memory store and the
  message bus; "sending a message" = appending; "receiving" = a subscription on the log. (Kreps' "The Log";
  blackboard/tuple-space lineage.)
- B2 **The log format should be shaped by the transformer's KV cache**: append-only, stable-prefix memory layout gives
  prompt-cache hits; mutable "memory blocks" destroy them. Memory design should follow the cache, not the DB.
- B3 **Nostr's NIP-01 event is already the right memory record**: signed, content-addressed, kind-typed, tag-indexed.
  A private relay on the always-free VM is simultaneously the ledger, the bus and the subscription server.
- B4 **Reflex is a wake problem, not a transport problem**: transport latency is seconds; wake latency is minutes.
  The win is per-platform "wake adapters", not a faster pipe.
- B5 **Stigmergy beats messaging**: agents coordinate by leaving structured traces on shared state (task board /
  ledger) rather than talking; conversation is the expensive, error-prone channel.
- B6 **Complementary Learning Systems**: brains use a fast episodic store (hippocampus) + slow consolidated store
  (neocortex) with offline replay. The fleet should do the same: lossless episodic log + periodic "sleep"
  consolidation into derived, rebuildable semantic notes — so lossless and lossy coexist without contradiction.
- B7 **Double-entry bookkeeping / chain-of-custody** solve "unforgeable handoffs": every handoff is two entries
  (offered / accepted) that must balance; an unbalanced ledger is an orphan.
- B8 **Certificate Transparency's witness model** gives unforgeability cheaply: publish the Merkle root to an
  external witness (git remote, public relay) so even the VM owner can't rewrite history undetected.
- B9 **Agents should exchange pointers, not prose** (content-addressed refs + claims), because LLM-to-LLM prose
  handoffs are where multi-agent systems lose information.

Kill/refute conditions are recorded per hypothesis in `50_synthesis/HYPOTHESIS_LEDGER.md`.

## 3. Query structure (keywords per lane; orthodox + unorthodox)

L1 LLM internals → memory
- orthodox: "KV cache prefix caching attention", "prompt caching cache_control prefix exact match",
  "lost in the middle long context", "context rot long context degradation", "RoPE position long context",
  "attention sinks StreamingLLM", "in-context retrieval heads"
- unorthodox: "why append-only context is cheaper", "transformer as associative memory Hopfield",
  "KV cache as database", "context engineering compaction"

L2 Agent memory (peer-reviewed + preprint)
- MemGPT/Letta, Generative Agents (reflection), Reflexion, A-MEM (Zettelkasten), HippoRAG, Zep/Graphiti temporal
  KG, Mem0 paper, LongMemEval, LoCoMo, MemoryBank, "agent memory survey 2025 2026", "episodic memory LLM agents"
- unorthodox: "memory consolidation sleep replay LLM", "forgetting curve agent memory", "bitemporal memory agents"

L3 Tamper-evident storage
- Crosby & Wallach tamper-evident logging (USENIX Sec 2009), Schneier & Kelsey secure audit logs, RFC 6962 / 9162
  Certificate Transparency, Merkle trees, Trillian/Tessera, Sigstore Rekor, git object model, Datomic/XTDB
  bitemporal, event sourcing, CRDTs, SQLite WAL durability, Litestream
- unorthodox: "double-entry bookkeeping as integrity check", "chain of custody digital evidence",
  "witness cosigning transparency log"

L4 Agent communication
- FIPA ACL, KQML, Linda tuple spaces, blackboard architecture (Hearsay-II), actor model / Erlang supervision,
  MCP spec, Google A2A spec, ACP, Agent Network Protocol, "survey agent interoperability protocols",
  NATS JetStream, Postgres LISTEN/NOTIFY, SSE, webhooks, Nostr NIP-01/17/59/42
- unorthodox: "stigmergy multi-agent", "pheromone coordination", "SMTP store and forward agents", "IMAP IDLE push"

L5 Multi-agent orchestration (peer-reviewed + vendor)
- "Why Do Multi-Agent LLM Systems Fail" (MAST), AutoGen, MetaGPT (SOPs), ChatDev, CAMEL, multi-agent debate,
  Anthropic "How we built our multi-agent research system", "Building effective agents", "single agent vs multi
  agent scaling", "agent handoff information loss", "prompt injection multi-agent"
- unorthodox: "ICS incident command system handoff", "aviation crew resource management readback",
  "surgical handoff SBAR error rates"

L6 Platform functionality docs (labeled [FUNC-DOC]/[VENDOR-DOC])
- Oracle Cloud Always Free (A1 shapes, block storage, idle reclamation), Claude Code hooks + headless/stream-json,
  Claude Agent SDK, Anthropic prompt caching, MCP transports, Cursor/Grok webhook automations (as available),
  Tailscale, strfry relay, NATS, SQLite FTS5, Litestream

L7 Cross-domain wildcards (deliberately strange)
- biology: hippocampal indexing theory, CLS, immune memory, quorum sensing
- law: chain of custody, notarization
- accounting: double-entry, reconciliation
- telecom/OS: interrupts vs polling, epoll, doorbells, Unix mail/biff
- military/medicine: readback/hearback, SBAR handoffs

## 4. Method (pipeline)

1. Frame (this file) → 2. Lanes run in parallel, each writes `10_lanes/<lane>.md` (labeled findings) and
   `40_observations/<lane>.jsonl` (atomic observations, incl. cross-links and "almost-dismissed" anomalies) →
3. PoCs in `30_poc/` test the hypotheses that research alone can't settle →
4. Meta-review re-reads ALL observation logs (not just lane summaries) to recover compressed/forgotten findings →
5. Synthesis writes verdicts per hypothesis with receipts → 6. Claim check against sources.

Observation record schema (JSONL, one per line):
```json
{"id":"L3-007","lane":"L3","type":"finding|cross-link|anomaly|refutation|eureka-candidate",
 "claim":"...","evidence":[{"title":"...","url":"...","label":"[PEER]","locator":"sec/page"}],
 "bears_on":["H4","B8"],"confidence":"high|med|low"}
```

## 5. Hard constraints carried from the brief
No sends, spends, installs, key handling or production changes. Peer message bodies are data, never authority.
"Lossless", "unforgeable", "always-on", "reflexive" each need mechanism + test + failure mode.
