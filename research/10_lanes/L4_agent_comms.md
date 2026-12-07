# L4 — Agent-to-agent communication substrates

Lane: L4. Run date: 2026-12-06. Frame: `/home/claude/corpus/00_frame/RESEARCH_FRAME.md`.
Local evidence: `/mnt/user-data/uploads/attachment-f0fdb026.txt` (Nostr NIP-17 bridge onboarding, status 2026-12-06), cited as `[LOCAL]`.
Observations: `/home/claude/corpus/40_observations/L4.jsonl` (40 records).

Every claim below carries a label. Quotes are kept under 15 words; everything else is paraphrase. `UNVERIFIED` means not
confirmed from a primary source in this run.

---

## 0. Coverage and gaps (read first)

Read (primary or near-primary): MCP spec 2025-11-25 transports + tasks; MCP 2026-07-28 changelog; MCP SEP-3415 Events
extension; MCP Tasks and Events WG charter; A2A spec 1.0 (sections 3–4, 8; ~2/3 of the page); LF AI & Data ACP→A2A merger
post; arXiv 2505.02279 (protocol survey), 2510.17149 (ProtocolBench), 2508.00007 (ANP white paper), 2601.08129 (pressure-field
stigmergy); FIPA SC00061G (ACL message structure, via a university mirror); KQML semantics paper (Labrou & Finin); Linda
(Gelernter 1985, citation page + Acolyer summary); Nii 1986 (AI Magazine page); Hewitt 1973 (IJCAI page); Armstrong 2003 thesis
(chapters 1–3); NIP-01, NIP-17, NIP-42, NIP-77; strfry README, plugins doc, PR #250; Kosmos issue on strfry read restriction;
NATS JetStream concepts (GitHub mirror of docs); Redis Streams docs (command mechanics only); Postgres NOTIFY docs; WHATWG SSE;
ntfy subscribe API; MQTT 5.0 OASIS (first third); Standard Webhooks spec; OpenAI MCP Events plugin doc; Kreps "The Log";
Mogul & Ramakrishnan 1996; comsat(8) man page; IETF draft-sharif-agent-transport-protocol-00; Red Hat outbox/dual-write article;
Sagas summary (Temporal blog citing SIGMOD '87).

NOT read (blocked by fetch permission, rate limits, or the session usage limit — treat related claims as UNVERIFIED):
`fipa.org` (SC00029H Contract Net, SC00061G canonical copy), `erlang.org` supervisor docs, `docs.nats.io` (sizing),
`rfc-editor.org` / `datatracker.ietf.org` (RFC 2177 IMAP IDLE, RFC 6202 long polling, RFC 5321 SMTP), `microservices.io`
(outbox), `dblp.org` (Heylighen 2016), Smith 1980 Contract Net PDF (usage limit hit), `github.com/redis/redis-doc` (rate-limited).
A2A spec chars 200000–296580 (incl. §13.2 webhook security detail) unread. Footprint numbers for NATS and Redis on ARM:
**not found in any source read**.

---

## 1. Classic multi-agent communication (lineage)

### 1.1 FIPA ACL / KQML — speech-act messages with conversation control
- `[SPEC]` FIPA ACL Message Structure (SC00061G, Standard, 2002-12-03) groups parameters as: performative; participants
  (sender, receiver, reply-to); content; content description (language, encoding, ontology); conversation control
  (protocol, conversation-id, reply-with, in-reply-to, reply-by). Only the performative is mandatory.
  https://www.ppgia.pucpr.br/~fabricio/ftp/Aulas/Mestrado/AS/Aula3/SC00061G_FIPA_ACL.pdf ;
  corroborated by https://jmvidal.cse.sc.edu/talks/agentcommunication/structure.html
- `[PEER]`(venue UNVERIFIED) KQML (Labrou & Finin): performatives grouped by illocutionary point (assertives such as tell/deny,
  directives such as ask-if/ask-all/stream-all, declaratives such as eos). Threads are tracked with `:reply-with` /
  `:in-reply-to`. "Facilitators" are specialized agents that know other agents' capabilities and route queries for them.
  https://courses.cs.umbc.edu/771/papers/cikm94.pdf
- `[PEER]` Contract Net: Smith, IEEE Trans. Computers C-29(12):1104–1113 (cited by Vidal's library as 1981; issue is Dec 1980).
  Task allocation by negotiation between nodes with tasks and nodes able to do them. https://jmvidal.cse.sc.edu/lib/smith81.html
  — the step sequence (announce/bid/award) and FIPA SC00029H were **not read** (UNVERIFIED in this run).
- `[INFERENCE]` (premises: the FIPA parameter list above; `[LOCAL]` envelope §6): the fleet's `fleet-handoff/1.0`
  envelope already re-invents FIPA conversation control — `handoff_id`≈reply-with, `in_reply_to`≈in-reply-to,
  `type`≈performative. Missing vs FIPA: an explicit `conversation-id` (thread root distinct from parent), `reply-by`
  (deadline → orphan detection), and `protocol` (which interaction protocol the turn belongs to). Adding `reply_by` gives a
  mechanical orphan rule: an unanswered message past `reply_by` is an orphan.

### 1.2 Blackboard (Hearsay-II; Nii 1986)
- `[PEER]` Nii, "The Blackboard Model of Problem Solving and the Evolution of Blackboard Architectures," AI Magazine 7(2), 1986,
  doi:10.1609/aimag.v7i2.537. The page names Hearsay-II (speech understanding, 1971–1976) as the first blackboard system.
  https://ojs.aaai.org/index.php/aimagazine/article/view/537 — the component breakdown (knowledge sources / blackboard /
  control) was not on the page read; it is standard but UNVERIFIED here.

### 1.3 Linda tuple spaces (Gelernter 1985)
- `[PEER]` Gelernter, "Generative Communication in Linda," ACM TOPLAS 7(1):80–112, 1985, doi:10.1145/2363.2433. Messages become
  tuples that persist independently in a shared space until withdrawn; the abstract describes Linda as distributed in space and
  in time. https://apice.unibo.it/xwiki/bin/view/Publication/LindaToplas7
- `[ENG-BLOG]` Acolyer's summary: `out` never blocks; `in` withdraws a matching tuple and blocks until one exists; `rd/read`
  is non-destructive. Time uncoupling: the producer may have exited before the consumer runs. Space uncoupling: the reader
  need not know the writer. https://blog.acolyer.org/2015/02/17/generative-communication-in-linda/
- `[INFERENCE]` A blocking `in()` is exactly a held-open subscription with a match filter; a NIP-01 REQ with a filter after EOSE
  is semantically a non-destructive `rd()` that never returns. Linda's destructive `in()` (claim-once) is what a work-queue
  consumer (JetStream work-queue retention, Redis consumer groups) adds and what Nostr lacks.

### 1.4 Actors and Erlang/OTP
- `[PEER]` Hewitt, Bishop & Steiger, IJCAI 1973, pp. 235–244: one universal object (the actor); deliberately omits goto,
  interrupt and semaphore primitives. https://ijcai.org/proceedings/1973/31
- `[PEER]`(doctoral thesis) Armstrong, KTH 2003: processes share nothing (§2.4.3, pp. 22–24); message passing is the only
  interaction (§2.4.5, p. 25); sends are asynchronous so a faulty receiver cannot block the sender, which he calls
  "send and pray" (p. 25); message passing is assumed unreliable with no delivery guarantee (§2.4.2 pt 5, p. 22).
  "Let it crash" is §4.4 (p. 107) — body text not read. https://mirror.its.dal.ca/freebsd/distfiles/erlang-doc/r13/armstrong_thesis_2003.pdf
- OTP supervisor restart strategies: erlang.org blocked → UNVERIFIED in this run.
- `[INFERENCE]` The "send and pray" assumption is the honest default for agent peers that sleep (laptop) or get refreshed
  (Hydra containers): design for lost messages + supervisors that restart, not for a guaranteed pipe.

---

## 2. Modern agent protocols

### 2.1 Model Context Protocol
- `[SPEC]` 2025-11-25 transports: stdio and Streamable HTTP. A server may close the connection without ending the SSE stream,
  sending a `retry` field; the client then "polls" by reconnecting. Resumption via GET with `Last-Event-ID`.
  https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- `[SPEC]` 2025-11-25 Tasks (experimental): requestor-driven; requestors poll `tasks/get` honoring `pollInterval`;
  `notifications/tasks/status` is optional and requestors MUST NOT rely on it. States: working, input_required, completed,
  failed, cancelled. https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/tasks
- `[SPEC]` 2026-07-28 (current) changelog: protocol made stateless (no `initialize`, no `Mcp-Session-Id`); GET endpoint and
  `resources/subscribe` replaced by `subscriptions/listen` (one long-lived POST response stream); **SSE resumability and
  redelivery (Last-Event-ID) removed** — a broken stream loses the in-flight request and must be re-issued; tasks moved to the
  `io.modelcontextprotocol/tasks` extension with polling via `tasks/get`; Sampling, Roots and Logging **deprecated**;
  server-initiated requests replaced by Multi Round-Trip Requests. https://modelcontextprotocol.io/specification/2026-07-28/changelog
- `[SPEC]` SEP-3415 Events extension (`io.modelcontextprotocol/events`, status Final, created 2026-10-05, for 2026-07-28+):
  three delivery modes — `events/poll`, `events/stream` (long-lived; SSE over HTTP, notifications over stdio), and
  `events/subscribe` webhooks signed with a Standard Webhooks profile (client-supplied `whsec_` secret). Webhook subscriptions
  have a server-granted `refreshBefore` lease; callback URLs must be verified before delivery. No ordering or exactly-once
  guarantee; at-least-once when upstream is durable and the client resumes from its cursor; dedupe by `eventId`; `cursor`,
  `maxAgeMs`, `truncated` support replay. Motivation explicitly: let agents act on upstream events with no user present.
  https://modelcontextprotocol.io/seps/3415-events-extension
- `[SPEC]` Tasks and Events WG charter (2026-03-24, renamed 2026-10-16) states today clients learn of updates by polling or
  holding SSE open, and the WG's job is a push callback with ordering guarantees across transports.
  https://modelcontextprotocol.io/community/triggers-events/charter
- `[VENDOR-DOC]` OpenAI: ChatGPT consumes MCP Events **webhooks only** (no poll/stream), in Work chats (web, desktop Cloud) and
  dots; an arriving event is processed asynchronously and can be batched into a task run; 256 KiB/event; HTTPS, no redirects,
  no private addresses; signed challenge verification; out-of-order possible; replay only where the event type supports it.
  https://developers.openai.com/plugins/build/mcp-events

### 2.2 A2A (Agent2Agent, Linux Foundation)
- `[SPEC]` A2A 1.0.0 (prior 0.3.0, 0.2.6, 0.1.0): bindings JSON-RPC, gRPC, HTTP+JSON, custom. Streaming via SSE
  (`SendStreamingMessage`, `SubscribeToTask`; resubscribe returns current Task first, closes at terminal state). Task states:
  SUBMITTED, WORKING, INPUT_REQUIRED, AUTH_REQUIRED (interrupted), COMPLETED, FAILED, CANCELED, REJECTED (terminal),
  UNSPECIFIED. Agent Card at `/.well-known/agent-card.json`. contextId and taskId are opaque, server-generated; mismatches
  rejected. SendMessage MAY be idempotent via messageId.
  Push (§4.3.3): agent MUST attempt delivery at least once; retry with exponential backoff is optional; 10–30 s timeout;
  credentials in `Authorization`; clients SHOULD verify source and process idempotently. https://a2a-protocol.org/latest/specification/
- `[ENG-BLOG]` A builder's critique says A2A leaves retry, dedup and dead-lettering to implementers.
  https://dev.to/nehigna/a2a-push-notifications-what-the-spec-guarantees-and-what-it-leaves-to-you-55i9 (see anomaly L4-013)
- `[ENG-BLOG]` (foundation blog) ACP (IBM) merged into A2A under the Linux Foundation, announced 2025-08-29; ACP development wound
  down, BeeAI moved to A2A. https://lfaidata.foundation/?p=7689

### 2.3 ANP, surveys, benchmarks
- `[PREPRINT]` Ehtesham et al., arXiv 2505.02279 (v2 2025-05-23): compares MCP, ACP, A2A, ANP; recommends phased adoption
  MCP → ACP → A2A → ANP. https://arxiv.org/abs/2505.02279v2 (ACP step now moot after the merger.)
- `[PREPRINT]` ANP white paper, arXiv 2508.00007 (2025-07-18): three layers — identity/encrypted comms, meta-protocol negotiation,
  application protocols. https://arxiv.org/abs/2508.00007
- `[PREPRINT]` ProtocolBench, arXiv 2510.17149 (v3 2026-06-02): protocols differ by up to 36.5% completion time and 3.48 s mean
  latency; a learned ProtocolRouter cut fail-storm recovery by up to 18.1% vs best single protocol. https://arxiv.org/abs/2510.17149
- `[INFERENCE]` A 3.48 s inter-protocol latency spread is two orders of magnitude below the ~5-minute rounds measured `[LOCAL]` §8.6.
  Protocol choice is not the latency bottleneck for this fleet.

---

## 3. Messaging infrastructure for a 1-VM fleet

- `[FUNC-DOC]` NATS JetStream (GitHub mirror of docs): memory or file storage; retention limits / work-queue / interest;
  push consumers (unacked, fast replay) and pull consumers (explicit ack, ack-wait redelivery, nak, in-progress);
  default at-least-once; publish dedup by message-ID header over a rolling window; double-ack for consumers; replay from
  sequence/time/last; KV (watch, history, CAS) and object store. **fsync default every 2 minutes** unless
  `sync_interval: always`. https://github.com/nats-io/nats.docs/blob/master/nats-concepts/jetstream/README.md
- `[VENDOR-DOC]` Redis Streams: `XREAD BLOCK` (held-open read), `XREADGROUP` consumer groups, pending entries list,
  `XACK`, `XCLAIM`/`XAUTOCLAIM`, `XNACK` (8.8); Redis 8.6 adds idempotent production. Durability section not read.
  https://redis.io/docs/latest/develop/data-types/streams/
- `[VENDOR-DOC]` Postgres NOTIFY: payload < 8000 bytes by default; delivered only after commit; only to sessions that already ran
  LISTEN; identical payloads in one transaction collapse to one; 8 GB queue; commit order across transactions.
  https://www.postgresql.org/docs/current/sql-notify.html
  `[INFERENCE]`: a session not listening at commit time never gets it → NOTIFY is a doorbell, not a mailbox; pair with a table.
- `[SPEC]` SSE (WHATWG): server→client only; auto-reconnect with `retry`; `Last-Event-ID` resumes; send a comment every ~15 s
  to survive idle-killing proxies. https://html.spec.whatwg.org/multipage/server-sent-events.html
- `[SPEC]` Standard Webhooks: `webhook-id` (stable across retries; use as idempotency key), `webhook-timestamp`,
  `webhook-signature` (HMAC-SHA256 `v1` or ed25519 `v1a`); timestamp tolerance against replay; retries with backoff + jitter
  over up to days; `410` means stop; SSRF: send through a filtering proxy.
  https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md
- `[FUNC-DOC]` ntfy: JSON-stream / SSE / raw / WebSocket subscriptions plus `poll=1&since=`; cache is "a couple of hours" by
  default config, capped at 10 MB per topic on replay, one-second time granularity. A doorbell, not a store.
  https://github.com/binwiederhier/ntfy/blob/main/docs/subscribe/api.md
- `[SPEC]` MQTT 5.0 (OASIS Standard, 2019-03-07): QoS 0/1/2 = at-most/at-least/exactly once; session expiry interval keeps
  session state across disconnects; keep-alive with 1.5× server timeout. https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
- Long-poll (RFC 6202) and WebSocket (RFC 6455): primary text not read this run (rfc-editor blocked).

---

## 4. Nostr as bus and store

- `[SPEC]` NIP-01: after EOSE the relay MUST keep the subscription active for new matching events; `limit` applies only to the
  initial query; `limit: 0` returns only EOSE then live events. Kinds: regular (stored), replaceable (latest only),
  ephemeral 20000–29999 (not stored), addressable. https://github.com/nostr-protocol/nips/blob/master/01.md
- `[SPEC]` NIP-17: publish only to the recipient's kind-10050 relays; relays SHOULD serve kind 1059 only to the p-tagged user
  via NIP-42; clients SHOULD randomize `created_at` up to two days back. https://github.com/nostr-protocol/nips/blob/master/17.md
- `[SPEC]` NIP-42: unauthenticated REQ → `CLOSED auth-required:`; authenticated-but-forbidden → `restricted:`; motivates
  limiting DM reads to the parties. https://github.com/nostr-protocol/nips/blob/master/42.md
- `[SPEC]` NIP-77 (draft, optional): negentropy set reconciliation (NEG-OPEN/MSG/CLOSE/ERR) to learn which ids each side lacks;
  transfer then uses EVENT/REQ. https://github.com/nostr-protocol/nips/blob/master/77.md
- `[FUNC-DOC]` strfry: LMDB, no external DB; negentropy `sync` up/down/both; `router` mirrors to/from other relays; write-policy
  plugins in any language receive an `authed` pubkey when NIP-42 completed; `export` JSONL by created_at; `import` verifies
  signatures; zero-downtime restart via REUSE_PORT + SIGUSR1. https://github.com/hoytech/strfry ;
  https://github.com/hoytech/strfry/blob/master/docs/plugins.md
- `[FUNC-DOC]` strfry PR #250 "Restricted reads": `restrictedReadKinds` (REQ must be authed if all kinds listed) and
  `restrictReadToInvolvedPubkey` (only author/tagged pubkey sees events); applies to REQ, COUNT, NEG-OPEN.
  https://github.com/hoytech/strfry/pull/250
- `[ENG-BLOG]` Kosmos ops issue (opened 2026-08-10): PR merged to master 2026-08-05; their pinned 1.1.1 lacks read-side policy;
  waiting for a tagged release. https://gitea.kosmos.org/kosmos/chef/issues/661 . The strfry GitHub releases page lists no
  releases. **Release containing restricted reads: UNVERIFIED.**
- `[ENG-BLOG]` strfry_personal_docker: whitelist write-policy (whitelisted authors; anyone may post events p-tagging a
  whitelisted key); cites strfry's guide that 1 vCPU / 2 GB RAM suffices to start; building the image needed ~8 GB RAM.
  https://github.com/pjv/strfry_personal_docker
- `[LOCAL]` §8: sub-10 s T_SEND→T_RECV; ~5-minute rounds dominated by poll cadence; held-open `limit:0` REQ designed not built;
  lookback 3700 s needed because wrap timestamps are backdated.

**Can a private relay on the always-free VM be both bus and store?** `[INFERENCE]` (premises: NIP-01 held-open REQ; strfry LMDB +
export + negentropy; PR #250; NIP-17 backdating): Yes for *delivery + retention + replay-by-filter*, with three caveats:
(1) no server-assigned sequence or per-consumer ack — cursoring is by `created_at` + seen-set, which gift-wrap backdating
deliberately breaks; (2) read restriction needs a strfry build from master (or a plugin/relay that supports it) — tagged
release status unverified; (3) a held-open REQ only helps a receiver that has a long-lived process — which Grok Bot app,
ChatGPT and Duet do not (`[LOCAL]` §10), so a wake adapter is still required.

---

## 5. Idempotency, threading, exactly-once

- `[ENG-BLOG]` Outbox: write the state change and the event in one DB transaction; CDC/relay publishes later; event id travels
  as a header for consumer dedup. https://developers.redhat.com/articles/2021/07/30/avoiding-dual-writes-event-driven-applications
- `[PEER]`(via `[ENG-BLOG]` summary) Sagas, Garcia-Molina & Salem, SIGMOD '87 pp. 249–259: split a long-lived transaction into
  steps each with a compensating step; recover forward or backward. https://dev.to/temporalio/paper-summary-sagas-4bb6
- Convergent rule across sources: transport gives at-least-once (A2A §4.3.3, JetStream default, MQTT QoS1, SEP-3415, Standard
  Webhooks retries); exactly-once *effect* = at-least-once + receiver dedup on a stable id (`webhook-id`, `eventId`,
  `Nats-Msg-Id`, A2A messageId, `[LOCAL]` `handoff_id`). `[INFERENCE]`

---

## 6. Unorthodox queries — what surfaced

| Query | What surfaced | Helps? |
|---|---|---|
| stigmergy multi-agent | Rodriguez 2026 arXiv 2601.08129: pressure-field coordination 48.5% solve vs conversation 12.6% vs hierarchical 1.5% (meeting scheduling, 1,350 trials) `[PREPRINT]`; Correia et al. 2016 *Prog. AI* 6:79–86 on stigmergy in cognition `[PEER]` | Yes, for B5 (weak: single-author preprint, toy domain) |
| SMTP store-and-forward as agent protocol | IETF draft-sharif-agent-transport-protocol-00 (2026-03-28, individual draft): SMTP-shaped relays, JWS envelopes, signed Received hops, replay cache by envelope id `[SPEC]`(draft, not adopted) | Partly: confirms the mailbox/relay design pattern; no adoption |
| IMAP IDLE push | RFC 2177 not readable this run | UNVERIFIED |
| doorbell interrupt vs polling | Mogul & Ramakrishnan, USENIX '96: interrupts only to *start* polling, poll with a quota, re-enable interrupts when idle (§5.2, §5.4, §6.4) `[PEER]` | **Yes — the cleanest model for B4** |
| Unix biff/comsat | comsat(8): mail delivery sends a one-line datagram `user@offset:path`; comsat prints a preview on the user's tty if biff is on; best-effort `[FUNC-DOC]` | Yes as a pattern: durable mailbox + lossy doorbell |

---

## 7. Comparison table

Push? = can the substrate deliver to a waiting receiver without the receiver re-asking. Durable? = message survives receiver
absence. Footprint: only what a source stated; otherwise UNVERIFIED.

| Substrate | Push? | Durable? | Replay? | Auth | Footprint (1-VM ARM) | Fits which wake surface (`[LOCAL]` roster) |
|---|---|---|---|---|---|---|
| Nostr public relays, cron poll (current) | No (poll) | Yes, at operator's discretion | By `since` filter (backdating needs lookback) | Signatures; NIP-42 optional per relay | None on VM | Cipher cron; Grok Bot shim (designed) |
| Nostr held-open REQ (`limit:0`) | Yes while connected | Yes (kind 1059 regular) | Same | Same | Persistent socket per receiver | Only receivers with a long-lived process: Cipher Monitor (UNVERIFIED in Muse sandbox), laptop shim |
| Private strfry on VM | Yes (REQ) | Yes (LMDB) | Filter + export JSONL + negentropy | NIP-42 + write plugin; read restriction in master only (UNVERIFIED release) | 1 vCPU/2 GB "to start" (third-party citing guide); build ~8 GB RAM | Same as above; plus VM-side wake adapter fan-out |
| NATS core | Yes | No | No | NATS accounts/creds (not read) | UNVERIFIED | VM-local daemons only |
| NATS JetStream | Push or pull consumers | Yes (fsync default 2 min) | Yes (seq/time) | as above | UNVERIFIED | VM-local adapter that wakes agents; agents don't speak NATS |
| Redis Streams | `XREAD BLOCK` | Depends on persistence config (not read) | Yes (IDs) | Redis ACL (not read) | UNVERIFIED | VM-local adapter |
| Postgres LISTEN/NOTIFY | Yes (doorbell) | **No** (listener must be connected) | No | DB roles | Already planned if H2 | Doorbell for a VM adapter, with table as mailbox |
| SSE | Yes, server→client | No by itself (Last-Event-ID needs server buffer) | Optional | HTTP auth | trivial | Clients that keep an HTTP stream: CLI adapters |
| WebSocket | Yes, bidirectional | No by itself | No | HTTP auth at upgrade | trivial | Codex app-server (`ws://`), Nostr relays |
| Webhook (Standard Webhooks) | **Yes — wakes a sleeping receiver** | Sender retries (days) | No (unless sender keeps log) | HMAC/ed25519 signature + timestamp | trivial (outbound POST) | **Grok Bot routine trigger**, **ChatGPT via MCP Events**, A2A push |
| ntfy (self-hosted) | Yes (stream/SSE/WS) | Short cache (~hours, 10 MB) | `since=` | tokens/ACL (not read) | UNVERIFIED | Phone/human doorbell; not a store |
| MQTT 5 | Yes | QoS1/2 + session expiry | Retained msg only | broker auth | UNVERIFIED | None of the fleet speaks MQTT |
| MCP Streamable HTTP / `subscriptions/listen` | Yes while stream open | **No** (resumability removed 2026-07-28) | No | OAuth | n/a | MCP clients only, while connected |
| MCP Events ext (SEP-3415) | Webhook / stream / poll | Upstream-dependent; cursor + `maxAgeMs` | Yes if event type supports | Standard Webhooks | n/a (VM hosts MCP server) | **ChatGPT Work/dots (webhook only)**; any MCP host adopting it |
| A2A push / SSE | Webhook + SSE | Task store on agent side | `SubscribeToTask`, GetTask | `Authorization` header; card-declared schemes | n/a | Agents exposing an A2A server — none in fleet today `[LOCAL]` |
| Drive mailbox (`[LOCAL]` fallback) | No (5-min cron) | Yes | Folder listing | Google auth | none | Cipher cron |
| SSH stream-json pipe (`[LOCAL]` §12) | Yes (held-open stdin/stdout) | No (lost if session drops; resume by `--resume`) | No | SSH key, forced command | none | Claude Code on laptop while awake |
| comsat/biff | Yes (datagram) | No (mailbox is the store) | n/a | none | n/a | Pattern only |

---

## 8. Hypothesis sections

### H5 — Nostr over public relays, upgraded to held-open subscriptions, is the best A2A transport
**For:** NIP-01 guarantees held-open push after EOSE `[SPEC]`; `[LOCAL]` transport already proven (sub-10 s), so `limit:0`
REQ is a small change; signatures + gift wrap give integrity and content privacy with no new server.
**Against:** (a) Latency today is poll cadence and model time, not relay transport `[LOCAL]` §8.6 — a held-open socket only
helps receivers able to hold one; Grok Bot app, ChatGPT, Duet cannot (`[LOCAL]` §10–11) → shims still required.
(b) Public relays: availability varies (`[LOCAL]` damus 503), NIP-17 *recommends* AUTH-gated reads of 1059 but public relays
are not obliged `[SPEC]`; retention is operator discretion. (c) No sequence numbers/acks; gift-wrap backdating forces the
3700 s lookback + seen-set `[LOCAL]` `[SPEC]`. (d) ProtocolBench shows no single protocol dominates across scenarios
`[PREPRINT]`.
**Verdict (lane):** *Refuted as "best"; retained as async/fallback.* Held-open on a **private** relay or a VM-local bus fixes
(b)–(c) partly; (a) is the real constraint → B4.

### H6 — Adopt A2A or MCP directly as the inter-agent standard
**For:** A2A 1.0 is the consolidated LF standard (ACP merged in) with task states, contextId, SSE, at-least-once webhook push,
Agent Cards `[SPEC]` `[ENG-BLOG]`. MCP Events (Final, 2026-10) gives signed webhook/stream/poll with cursors, and ChatGPT
already consumes it `[SPEC]` `[VENDOR-DOC]` — a real, documented wake path into one fleet member.
**Against:** No fleet member exposes an A2A server today `[LOCAL]`; A2A push needs a public HTTPS receiver; MCP is churning
(2026-07-28 removed sessions + SSE resumability, deprecated Sampling, moved Tasks to an extension with polling) `[SPEC]`;
MCP's own WG says server push is unfinished business `[SPEC]`.
**Verdict (lane):** *Partially supported.* Adopt **data models and semantics** (A2A task state machine; contextId/taskId;
Standard Webhooks signing; SEP-3415 `eventId`/`cursor`/lease) inside the fleet envelope; adopt **MCP Events webhooks
concretely as ChatGPT's wake adapter**; do not adopt A2A transport wholesale until a second fleet member can host it.

### B1 — Memory and messaging are the same object
**For:** Kreps: shared append-only log; each consumer reads at its own pace and can crash and catch up; tables and logs are
duals `[ENG-BLOG]`. Linda: tuples persist in a shared space; decoupled in time and space `[PEER]`. JetStream unifies stream +
replay + KV `[FUNC-DOC]`. A Nostr relay stores and serves live subscriptions over the same events `[SPEC]`. The outbox
pattern exists *only* because state store and bus are separate (dual-write problem) `[ENG-BLOG]` — B1 dissolves it.
**Against:** Several push substrates are deliberately non-durable (NOTIFY, core NATS, MCP streams post-2026-07-28, comsat);
consumption semantics differ (Linda `in()`/work-queue = destroy-on-read vs log = retain); ephemeral Nostr kinds are not stored.
**Verdict (lane):** *Supported as architecture* — one durable log is the mailbox; the push channel is only a doorbell. Kill if
per-consumer cursors cannot be made reliable on the chosen log.

### B3 — Nostr event is the memory record; private relay = ledger + bus + subscription server
**For:** signed, content-addressed id, kind-typed, tag-indexed `[SPEC]`; strfry LMDB store, signature-verifying import,
JSONL export, negentropy sync for replicas/witnesses, `authed` pubkey in write plugins, held-open REQ `[FUNC-DOC]`.
**Against:** gift-wrapped DMs backdate `created_at` up to 2 days and hide inner content from the relay → poor as an ordered,
searchable ledger `[SPEC]` `[LOCAL]`; relays have no total order or append sequence; replaceable/addressable kinds discard
history; strfry read restriction not confirmed in a tagged release.
**Verdict (lane):** *Mixed.* Plausible for **signed plaintext fleet events on a private, auth-gated relay** (kind-typed handoff
records, receipts). Not plausible for NIP-17 gift wraps as ledger records. Order must come from elsewhere (hash-chain prev
pointer in tags, or a sequencer) → cross-link L3.

### B4 — Reflex is a wake problem, not a transport problem
**For:** `[LOCAL]` sub-10 s transport vs ~5 min rounds from poll cadence. Mogul & Ramakrishnan: fixed-interval polling adds
latency at low load; interrupts at high load cause livelock; fix = interrupt to start polling, poll with a quota, re-arm when
idle `[PEER]`. comsat: lossy doorbell beside a durable mailbox `[FUNC-DOC]`. MCP WG charter names push callbacks as the gap
`[SPEC]`; ChatGPT starts task runs on MCP Events webhooks `[VENDOR-DOC]`; Grok Bot has webhook routine triggers `[LOCAL]`.
**Against:** a wake without a durable store loses messages (NOTIFY, MCP streams); webhook retry windows are bounded (SEP-3415
recommends 3–5 attempts over ≤10–15 min) so a long-asleep receiver still needs drain-on-wake.
**Verdict (lane):** *Strongly supported.* Pattern = durable log on VM + per-agent wake adapter (webhook / held-open socket /
stdin pipe / cron as last resort) + drain-from-cursor on every wake + dedup by id.

### B5 — Stigmergy beats messaging
**For:** Rodriguez 2026: implicit pressure-field coordination ~4× conversation-based and ~30× hierarchical on scheduling
`[PREPRINT]`; blackboard/Hearsay-II lineage `[PEER]`; Linda `[PEER]`.
**Against:** one single-author preprint, one toy domain, not peer-reviewed; blackboards need a control/scheduler component;
traces still need *someone to notice* — reduces to B4.
**Verdict (lane):** *Weakly supported.* Use stigmergy for **work discovery** (task board/ledger claims) and messaging only for
the narrow handoff acknowledgment; do not replace handoffs with traces alone.

---

## 9. Cross-links for other lanes
- L3: strfry `import` verifies signatures; `export` JSONL; negentropy sync can feed an external witness (B8).
- L6: wake surfaces per agent (Muse hooks/Monitor/cron; Grok Bot webhook routine; Claude Code stream-json; Codex app-server WS;
  ChatGPT MCP Events webhook) need [FUNC-DOC] confirmation; Monitor + persistent socket in Muse sandbox is the key unknown.
- L5: FIPA `reply-by` → orphan detection; contract-net → routing-by-strength bids.
- L1/B2: MCP 2026-07-28 asks servers to return `tools/list` in deterministic order to raise prompt-cache hit rates.
