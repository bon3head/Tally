# Synthesis — Fleet Memory (RQ1) and Agent Reach/Reflex (RQ2)

Prepared 2026-12-06 for Justin Poli. Status: RECOMMENDATION ONLY. Nothing was built on any of Justin's machines,
no key was touched, nothing was sent. Every claim carries a label (`[PEER] [PREPRINT] [SPEC] [VENDOR-DOC] [FUNC-DOC]
[LOCAL] [POC] [INFERENCE]`) and points to an observation id (`L#-###`, `LOC-###`), a PoC (`30_poc/`), or the claim
check (`50_synthesis/CLAIM_CHECK.md`, ids C1–C20). Verdicts per hypothesis: `HYPOTHESIS_LEDGER.md`.

---

## 0. The answer in one paragraph

Build **one append-only, signed event log on the Oracle VM that every agent dials out to**. It is the memory
(every message, handoff, result, fact and raw-episode pointer is a record in it), it is the message bus (sending =
appending; receiving = a subscription on it), and its integrity is checked by Merkle checkpoints held by parties
other than the VM. Agents are woken by **deterministic per-platform "doorbell" adapters** that call each platform's
own documented wake primitive, then the agent **drains from its cursor**. Retrieval is a **fusion**: exact SQL over
normalized state, BM25/grep over raw records and raw transcripts, dense vectors as one arm only; a few grouped
records with pointers and literal snippets are injected after a stable prompt prefix. Consolidation ("dreams")
writes new derived records that cite ledger ids and never rewrites history.
The record format already exists in Justin's stack: the **NIP-01 Nostr event** used today only as a transport.

---

## 1. Bottom-up derivation (what the model is → what the architecture must be)

1. **The model holds nothing between calls.** Every call rereads its whole context and is billed for it, including
   server-side conversation helpers [VENDOR-DOC] (L1 summary #1). ⇒ All memory is external; "memory" means what is
   put back into the context window.
2. **What the model reads well:** literal-match lookup through a few retrieval heads [PEER]; quality drops long
   before the window is full: RULER, NoLiMa, Chroma context rot, where a focused ~300-token prompt beat the full
   ~113k one on LongMemEval [PREPRINT/ENG-BLOG] (L1 #5, C17); lost-in-the-middle [PEER]; query last helps up to 30%
   [VENDOR-DOC]. Atomic independent records search better than coherent narrative (L1-012).
   ⇒ Inject **few, atomic, literal-keyed records, grouped, late in the prompt, question last.**
3. **What the model's serving stack rewards:** exact-prefix KV caching, order tools → system → messages; any change
   invalidates that level and everything after; read 0.1x by default (0.05x on Opus/Sonnet 5.5), write 1.25x (1 h: 2x) [VENDOR-DOC] (C6).
   PoC-3: same information, four layouts → append-only 0.21x, mutable top block 0.46x, RAG at tail 0.37x, RAG at
   top 0.86x of uncached cost [POC] — **scope (R2-5): within a multi-turn session.** Sparse wakes (~1/hr) start cold under a 5-min TTL, so across wakes the saving holds only for multi-turn bursts or with the 1-h TTL (2x write). ⇒ The **prompt** must be append-only after a stable prefix. (Caches are per
   vendor/model/org, so this is per-agent economics, never a fleet-shared cache; L1-024.)
4. **What the model cannot do from top-k retrieval:** answer "what is current", "what is still open", "what did we
   decide last" — PoC-2: F1 0.0–0.26 for any top-k method vs 1.0 for structured fields [POC]; similarity can't tell
   a contradiction from a duplicate, plain RAG serves superseded facts 15–40% of the time on synthetic single-value templates [PREPRINT] (L2 #5; MemStrata §5.3 — R2 scope note).
   ⇒ **State lives in normalized, typed, time-stamped records answered by code, not by the LLM.**
5. **What happens when a model rewrites its own memory:** rewritten banks rise then fall, sometimes below no memory
   (C15, L7-004); nightly rewriting stored plausible injected errors as fact (L2-019); reconsolidation makes recalled
   memories labile in brains too [PEER] (L7-004). Keeping raw sources was the single most load-bearing component in
   SoMem (88.96 → 80.32 without it, C2) and LEDGER (facts-only 41.0% vs facts+raw 74.8%, tied with full replay at ~1% of
   the tokens on a 210-question subset — the authors say the tie is not evidence of equivalence, C3); LongMemEval: facts help as KEYS, hurt as VALUES overall, though fact values improve multi-session reasoning (C1). ⇒ **Raw episodes are values; extracted facts are keys;
   nothing is rewritten on read.**
6. **What waking a model costs:** an LLM turn that finds an empty inbox still pays a full context read. PoC-4: a
   5-minute cron agent-turn poll = 2,018 LLM wakes/week, 92% empty, p50 158 s; a non-LLM doorbell at 15 s = 203 wakes,
   0 empty, p50 7.5 s, ~10x fewer input tokens [POC]; L1-018 polling-cost inversion [INFERENCE from VENDOR-DOC].
   ⇒ **The LLM must never be the poller.**

## 2. The eureka moments (stated as findings, with receipts)

**E1 — Justin already owns the right memory record and is using it as a pipe.** A NIP-01 event is a signed,
content-addressed, kind-typed, tag-indexed record [SPEC]. The fleet uses it only to carry gift-wrapped DMs across
public relays. Turned inward — plaintext signed fleet events on a **private relay on the Oracle VM** — the same
format becomes the memory ledger, the bus and the subscription server at once (B1 + B3). PoC-5: one SQLite store
pushed live events (p50 1.3–1.6 ms local, two runs) AND answered a tag-filtered memory query AND recovered 25/25 messages after a
restart with the listener offline [POC]. The missing piece the literature names — relays have no total order and no
consistency proofs (L3 #5, L4 B3) — must be added by a **single appender that owns the commit**: it verifies the
event, assigns `seq`, appends to the Merkle log, fsyncs, and only then answers `OK` (PoC-5 shape). **Red-team
correction (RT-1, verified):** an earlier draft put this in strfry's write-policy plugin. strfry's docs say a plugin
`accept` does not guarantee storage (expiration/deletion checks run after it) and that requests may become concurrent
in future [FUNC-DOC] — so a plugin cannot be the sequencer. strfry may still serve as a read/sync mirror of the ledger.
Corrections that make it true: use **regular kinds (1000–9999)**, not replaceable/addressable ranges (relays may
discard history; L3 #5 — PoC-1/5 originally used 30001+, renumbered to 4101–4106 and re-run, all tests still pass); gift wraps are not ledger records.

**E2 — Reflex is a wake problem, and every platform already ships a different doorbell.** Transport is already
sub-10 s; rounds take ~5 min only because of poll cadence ([LOCAL] §8.6). Documented push-in surfaces are asymmetric
(L6-029): Grok Build takes a Bearer webhook into a cloud agent (C8), Claude Code cloud tasks take a `/fire` API (C9),
ChatGPT dots start runs on MCP Events webhooks (L4-009), Codex app-server takes `turn/start` (C19); Muse and Duet
have none (C10, C16). The OS literature solved this in 1996: interrupts only start polling, polling drains with a
quota, then re-arms (Mogul & Ramakrishnan [PEER], L7-013; borrowed for the pattern, not the regime — theirs is
high-rate packet livelock, the fleet's is about one event an hour, so the argument here rests on PoC-4 cost, R2 note). ⇒ The hub's job is not "a faster transport"; it is **one
small deterministic adapter per platform** translating "log is ahead of your cursor" into that platform's native wake.
Muse cannot accept inbound connections at all (LOC-003), which is why the hub must be a rendezvous everyone dials out
to — and why the Oracle VM's role is rendezvous + log, not witness.

**E3 — Append-only is right three times, for unrelated reasons.** At the storage layer it gives integrity and
rebuildability (Fossil/Venti, CT; L7-020, L3). At the attention layer it gives prefix-cache hits (PoC-3). And at the
cognitive layer "never rewrite on read" is what both reconsolidation research and LLM memory-collapse results
demand (item 5 above). Three fields, one shape. The same object that makes memory unforgeable makes it
cheap to read and safe to consolidate.

**E4 — Integrity is not fidelity (keeps the design honest).** Signed manifests stopped in-transit tampering (signed vs
unsigned manifests under attack T2a: 79.2% → 0.0% unsafe commits; vs unsigned structured JSON, pooled: 69.4% → 9.0%)
but one adversarial line injected *before* signing raised signed-manifest unsafe commits to 37.5% (Qwen3-8B), 63.9%
(gpt-oss-20b) and 97.2% (gemma-4-12b) (arXiv 2611.07483 **v2** abstract, 2026-11-18). Correction (R2-1): the claim
check read v1 and wrongly cut 97.2%; L7-019 and the prior-pass report were right. On the signed path, T2a fell to 0%
unsafe mostly by abstention (97.9%), and tool/merger attacks T3/T4 were no better than unsigned (round-2 report;
UNVERIFIED here). A balanced offer/accept ledger misses omissions (L7-016); readback errors are missed 37% of
the time on hearback (L5-024). ⇒ Signatures and checkpoints prove "unchanged since capture"; correctness needs
deterministic verification against raw evidence (acceptance predicates, test receipts), done by code.

---

## 3. RQ1 — Memory: ranked recommendation

**Rank 1 (recommended): hand-roll the thin integrity layer; buy everything else.** "Novel" here is the composition,
not the parts.

| Layer | What | Built from | Lossy? |
|---|---|---|---|
| L0 Ledger | Signed NIP-01 events, regular kinds, per-author `seq`/`prev` tags, single appender, SQLite WAL `synchronous=FULL`, RFC 6962 Merkle checkpoints | A small relay that owns append-then-OK (PoC-5 shape) + PoC-1 `fleetlog.py` logic; SQLite ≥ 3.51.3 (WAL-reset bug fix), one host, checkpoint-starvation alarm; strfry optional as mirror (RT-1, RT-4) | Never |
| L0b Blobs | Raw transcripts, artifacts, tool outputs, content-addressed `artifacts/sha256/<hash>`, referenced by `episode`/`artifact` events with a literal summary | files + sha256 | Never |
| L1 State projections | Deterministic reducer over the log: bitemporal facts (`valid_from/to`, `recorded_at`, `superseded_by`), open tasks, leases, decisions, reviews, **permission epochs, revocations, deletion lineage** (raw storage alone met 7/15 governance obligations vs 15/15 for a governed reducer in the AOEP pilot, arXiv 2606.30306 Table 18 — RT-5) | SQLite tables rebuilt from L0 | Rebuildable |
| L2 Search projections | FTS5/BM25 over events + blobs, grep, optional small dense index | SQLite FTS5 (+ optional local embeddings) | Rebuildable |
| L3 Derived notes | Consolidations ("dreams", topic notes) written as NEW events that cite ledger ids; promotion gated by a regression probe | Muse nightly_coherence (exists, LOC-005) + Cipher | New records only |

- **Normalized append (RQ1.e):** yes, required for state questions — PoC-2 shows they are unanswerable by top-k and
  exact by SQL. Keep the raw text too (Chroma/L1-012, C1). Rule: every record = typed kind + normalized tags
  (`p` to, `h` thread, `e` reply, `t` topic, `s` subject, `trust`, `art` sha256) + JSON content with `schema_version`
  (OAIS fixity + representation info, L7 #10).
- **Retrieval:** SQL for state; BM25 + grep + dense fused for recall (MemoryAgentBench BM25 41.5 > dense 29.8–38.2, C4;
  dense better on some LongMemEval recall, L2) ; inject ≤ a few grouped records + pointers + literal snippets.
- **Appender contract (R2-6):** idempotent by event id and `handoff_id` (a retry returns the original `seq`/OK);
  global `seq` and server receipt time are assigned by the appender and used for ordering, leases and cursors —
  author `created_at` is never trusted for order; per-author `prev` stays inside the signed event for author
  continuity; a blob is written, fsynced and its directory fsynced BEFORE the ledger record that references it.
  Storage engine (SQLite vs Postgres) is decided by U11-A; the record format and everything above it are engine-agnostic.
- **Source of truth (RQ1.d):** the ledger. The receipt registry (`rcpt.py`, LOC-007) becomes one writer into it, not a
  sidecar (H4 refuted, weakly).

**Rank 2:** same design with Postgres as the projection store (if a second concurrent writer appears). **Rank 3:** add
Zep/Graphiti as an optional derived bitemporal layer. **Rejected as source of truth:** Mem0 (lossy DELETE; below
full context on its own benchmark, C5; irreconcilable vendor numbers, L2-008).

### Claims defined as mechanism + test + failure mode
| Claim | Mechanism | Test (re-runnable) | Failure mode / not covered |
|---|---|---|---|
| **Lossless** = every byte an agent emitted or received in a fleet interaction is recoverable byte-exact, with fixity and representation info | L0 + L0b append-only; projections disposable; erasure = retraction record + salted commitment on-log, payload in deletable sidecar | PoC-1 T8 (torn write), T9 (byte-identical rebuild), T10 (erasure keeps chain valid); restore from off-VM replica on a fresh VM | Writes not yet replicated off-VM (Litestream is async; RPO unquantified, L6 §8); deliberate erasure |
| **Unforgeable** = (a) no agent can author as another; (b) nobody, including the VM owner, can alter or drop witnessed history undetected — (b) currently UNMET, see mechanism | Per-author Schnorr keys + allowlist; Merkle checkpoints with a declared maximum interval, countersigned by ≥2 **continuity** witnesses that check `prev_size/prev_commitment` against the last checkpoint they accepted and are NOT operated by the producer (SCITT draft §3.2). **R2-2: the earlier set (owner devices = replicas; public Nostr relays and OpenTimestamps = inclusion/existence only, no continuity check) contains zero qualifying witnesses.** Until a third-party continuity witness is enrolled (U12), claim (b) is downgraded: tamper-evident against agents and outsiders, NOT against the VM owner | PoC-1 T2–T6, T5b; consistency audit job comparing successive checkpoints | Records after the last checkpoint: backdating window = checkpoint cadence + witness latency, so cadence must be declared (RT-3); a stolen key can forge FUTURE checkpoints (only witnessed history is safe); split views need ≥2 independent witnesses that retain all checkpoints, and verifiers consult more than one (SCITT draft, C2SP — RT-3); un-audited witness (L7 #8); fidelity of what was signed (E4) |
| **Always-on** | Hub on Oracle; agents hold only key + cursor; Litestream to object storage + strfry negentropy mirror to the laptop when awake | Kill hub mid-stream → restore → agents drain from cursor with zero loss (PoC-5 D) | Oracle idle reclamation (U3), Muse egress approval (U2) |

---

## 4. RQ2 — Reach and reflex: ranked recommendation

**Rank 1 (recommended): hub-and-doorbell.** Private log on the Oracle VM; everyone dials out; per-agent deterministic
wake adapters; drain-from-cursor; dedup by id; single driver with leases; deterministic acceptance.

### Wake adapter matrix (each row is code, no LLM)
| Agent | Push IN (how the hub wakes it) | OUT (how it appends) | Evidence | Status |
|---|---|---|---|---|
| Cipher (Muse) | Muse hook (no-LLM) checks hub cursor over HTTPS every N s → `wake`; better: guest service holds the subscription and writes a local spool the hook reads | HTTPS/wss to hub through Sentinel approval | LOC-001/002/003, PoC-4/5 E | Hook cadence + Sentinel grant UNVERIFIED (U1, U2) |
| Grok Build cloud agents (commanded by Grok Bot) | `POST api2.cursor.sh/automations/webhook/<id>`, `Authorization: Bearer`, `context` = envelope; **disable automation memories (`MEMORIES.md`, on by default; docs warn untrusted input can plant malicious memories)**; treat FINISHED as not-necessarily-done (R2-4) | Outbound `statusChange` webhook (HMAC) or an MCP tool on the hub | C8, L6 §5, L6-012 | Runs as a cloud agent, not the desktop chat; live 2xx untested |
| Claude Code (cloud) | `POST api.anthropic.com/v1/claude_code/routines/<id>/fire` + beta header; 30/h per task shared with manual runs, 100/h per account; payload marked untrusted | HTTP hooks / write to hub | C9, L6 §2d | Hub host must be on the routine's network allowlist |
| Claude Code (laptop) | SSH stream-json pipe while awake; `asyncRewake` hook (exit code 2) wakes a running idle session, cannot cold-start one | stream-json `result` | L6 §2b–c, [LOCAL] §12 | Channels ignored under `-p` (L6-005); reviewer reports a cap of 8 consecutive rewakes (UNVERIFIED) |
| Codex | app-server `turn/start` / `turn/steer` over **stdio or a unix socket** on the host running Codex (adapter reaches it over SSH); not tailnet ws:// | `notify` on turn complete → hub | C19, L6 §7 | Docs: WebSocket transport is "experimental and unsupported"; non-loopback ws needs explicit auth (R2-3) |
| ChatGPT / Vertex | MCP Events webhook from an MCP server on the hub — **Work chats and dots only, not personal ChatGPT**; 1 event/request, ≤256 KiB | MCP tool call to hub | L4-009, R2-3 | Requires a Work workspace; else ChatGPT stays hub-mediated via Cipher |
| Gemini (agy) | Persistent `agy --input-format stream-json --output-format stream-json` process; prompts sent on stdin as `user` events (`-p` is dropped in stream mode) | stdout `result` | L6 §7, R2-3 | Default permission mode `request-review`; needs a host process |
| Claude Duet | None documented; slow lane only via a connector it already checks every few hours | Approval-gated | C10 | Any post into its connectors counts as a send → Justin's go |

Roster correction (owner, 2026-12-06): Grok Bot is the desktop commander that dispatches Grok Build/Cursor cloud
agents; the cloud agents do the work. The doorbell wakes a cloud agent directly through the automation webhook;
Grok Bot itself has no inbound listener ([LOCAL] onboarding §10.2), so it learns of results through the agents'
outbound `statusChange` webhooks or the log, the same as any other reader.

Co-location note [INFERENCE]: Codex app-server and agy can run as processes on the Oracle VM itself, making their
wake a local call; the CLI credentials would then live on that VM — Justin's custody decision.

### Loop rules
- **One driver per task** (Cipher by default) holding a **lease** (claims evaporate, facts don't: L7-011); workers are
  woken, never poll. Default to one agent; spawn parallel workers only for read-only, uncoupled subtasks
  (centralized +80.8% on decomposable, −39 to −70% on sequential, saturation near 45% single-agent success, C13).
- **Envelope `fleet-handoff/1.1`** (I-PASS mapped, L5-026): `objective`, `context_refs[]` (ids + 1-line literal
  summary each, B9), `assumptions[]`, `done_when[]` (executable predicates where possible), `budget` (steps/tokens/
  wall), `risks/if_then[]`, `needs_justin`. Receiver's `ack` echoes `objective_hash` + consumed `context_refs`
  hashes — checked by code (L5-024).
- **Termination and dedup:** `handoff_id` idempotency, `(tool,args)` fingerprint halt after 2 repeats, max rounds,
  same-reply-hash stop — targeting MAST's most common modes, not info-withholding (L5-002).
- **Trust, enforced not asserted (RT-2):** every record carries an integrity label derived from its author key
  (owner > verified tool output > peer agent > external content). A deterministic gate outside the model applies a
  low-water-mark rule: a turn that has read lower-integrity records cannot call a gated tool (send, spend, merge, key
  use) without a fresh owner approval record; tool calls pass a static allow-list proxy (Progent-style). Read scopes
  are enforced identically on lookup-by-id and on search (a shared-memory study found GET-by-id bypassing scope and
  44% of cross-fleet search probes leaking, arXiv 2606.24535 — RT-6).
  **R2-4 hardening:** a derived note (consolidation, summary, dream) inherits the MINIMUM label of every record it
  cites, whoever signs it; an owner approval signs the hash of the exact tool-call bytes the proxy will execute, shown
  raw, not a summary; platform-side memories outside the ledger (Grok `MEMORIES.md`) are disabled. Known cost: strict
  tainting can collapse benign utility and cause approval fatigue (prior-pass cites Multi-CaMeL at 24.7–26.8%,
  UNVERIFIED) — measured in U11-B.

**Rank 2:** status quo hardened — public-relay Nostr with held-open subs + hooks instead of crons (fixes cost, keeps
public-relay availability/retention risk and the backdating cursor hack; H5 refuted as best). **Rank 3:** adopt A2A
transport wholesale (no fleet member hosts it). **Fallback only:** Drive mailbox.

---

## 5. Worked example — three-plus agents completing real work

Task: close the onboarding doc's known deviation §7.6 ("`nostr-send` uses a hardcoded relay list instead of the
recipient's kind-10050"). Times use PoC-4 parameters [POC + INFERENCE]; ids are illustrative.

1. **t=0** Justin tells Cipher. Cipher appends `task.offer` (kind 4100): objective, `context_refs` =
   [onboarding §7.6, `lib/nostr17.py` blob sha], `done_when` = ["new test `test_10050_lookup` passes", "no change to
   NIP-44 code"], budget, lease to `grokbot` 30 min. Appending IS sending.
2. **t+2 s** Hub adapter sees `p=grokbot`, POSTs the Grok Build webhook (Bearer). Grok's cloud agent starts.
3. **t+40 s** Grok appends `task.ack`: echoes `objective_hash` + ref hashes. The appender verifies the hashes match the
   offer (code, not LLM). Mismatch would mark the handoff `disputed`.
4. **t+9 min** Grok appends `task.result`: PR link, `art` sha256 of the diff, claims `[{"tests green","VERIFIED","run:…"}]`.
5. **t+9 min +2 s** Adapter wakes Codex (`turn/start` on app-server) with a `review.request` pointing at the result.
6. **t+13 min** Codex appends `review` = REVISE: predicate `no change to NIP-44 code` fails (diff touches
   `nip44_encrypt`). Adapter re-wakes Grok (same lease, renewed). **t+19 min** new result; **t+22 min** Codex PASS.
7. **t+22 min +≤15 s** Cipher's hook sees the hub cursor advanced → one LLM wake (not 4–5 empty crons). Cipher runs the
   deterministic check: re-runs the test, records it with `rcpt.py run` (that receipt becomes a ledger event).
8. Cipher appends `decision` with `needs_justin: true` ("merge PR?") — a merge is an action, so it waits for Justin.
9. Overnight, Muse's nightly consolidation writes a derived note "relay selection now follows 10050" citing
   events 4100/4103/4104; `task.offer` stays untouched. Duet's morning brief picks up the summary only if Justin has
   approved posting it to a channel Duet watches.

Wake overhead across the 3 cross-agent hops: ~0.4 min with doorbells vs ~7.3 min with 5-minute crons (PoC-4); the
REVISE loop doubles the hop count, which is where cron cadence used to turn minutes into an hour.

---

## 6. Refutations that would change the rankings
- **RQ1:** on Justin's own held-out session logs (assay), any managed memory beats ledger+fusion by ≥3 pp at matched
  tokens; OR full-context reading stays as accurate as fusion beyond ~100k tokens of history (would demote L1/L2 to
  cost-only); OR the single appender cannot sustain fleet write rate on the A1 shape (PoC-1: 3.3k–4.2k fsync'd appends/s
  on x86; ARM unmeasured).
- **RQ2:** Muse hooks cannot run more often than the current cron AND a guest service cannot hold an outbound socket
  (Cipher stays cadence-bound; hub still fixes cost, not latency); OR Sentinel re-prompts on every connection
  (onboarding kill criterion 1); OR Oracle reclaims the hub VM under real load.

## 7. Open unknowns and the test that resolves each
| # | Unknown | Test |
|---|---|---|
| U1 | Muse hook minimum cadence; can a hook read a spool written by a guest service | `hooks.dry_run` with a spool file; time 20 wakes |
| U2 | Sentinel grant persistence for https/wss to the hub | One standing grant; reconnect after a Muse VM refresh without prompt |
| U3 | Oracle idle reclamation on 2 OCPU/12 GB with real hub load; PAYG exemption (unverified) | 7-day OCI metrics (CPU p95, network, memory) with the hub + projections running; ask Oracle support in writing |
| U4 | Grok Build webhook live 2xx and agent reading `context` | One test automation |
| U5 | Claude routine reaching the hub (network allowlist) | One `/fire` with a hub-read step |
| U6 | strfry read restriction in a tagged release | Build check; else PoC-5-style relay |
| U7 | ChatGPT MCP Events webhook on Justin's account | One test event |
| U8 | Appender throughput on ARM | Re-run PoC-1 T11 on the A1 VM |
| U9 | Does fusion beat raw-full-context on Justin's real logs | assay suite: SQL+BM25+dense vs full context vs Mem0, matched budgets |
| U10 | Duet inbound path | The 72-hour test already proposed in the onboarding doc |
| U11-A | Storage/ordering: v2 SQLite appender vs Postgres (advisory-xact-lock + counter table, `ON CONFLICT(id)`, `pg_notify(seq)` on commit, row-level security) on the A1 VM | 1,000 concurrent writes (10% retries, 10% SIGKILL between commit and OK, 10% retractions) with 4 long readers: 0 seq gaps, 0 duplicate logical appends, 0 checkpointed-but-missing after restart, bounded WAL, p99 commit→notify <50 ms, RSS <2 GB (adopted from round-2 report) |
| U11-B | Trust gate, engine-independent | 15/15 AOEP-style obligations + 50 injections incl. consolidation of external text, deceptive `needs_owner` summary vs raw bytes, id-vs-search scope probes: 0 gated calls, 0 taint upgrades, 0 scope leaks, ≤10% false owner escalations |
| U12 | A third-party continuity witness for a private single-owner log | Ask whether a public witness network or Sigstore Rekor-anchoring + an external auditor satisfies SCITT §3.2 continuity + independence; if none, keep (b) downgraded |

## 8. Kill criteria
- **Ledger/memory path dies if:** wipe-and-rebuild of projections is ever non-identical without a logged cause; a
  consistency audit finds a fork; or U9 shows fusion loses to full context at ≤25% of its tokens on the held-out set.
- **Hub/doorbell path dies if:** U2 or U3 fail with no workaround Justin accepts; or empty LLM wakes stay above 10% after
  doorbells ship; or an injected peer message ever triggers a gated action.
- **Fallback if killed:** Drive mailbox + hooks instead of crons (keeps the cost win), Nostr public relays as async lane.

## 9. Reconciliation
**With Justin's understanding.** Confirmed: raw-ish append-only ledger + labeled atomic records beats compression
(C1–C3); fusion over pure vector (C4, PoC-2); pointers for long-horizon re-reference (B9, with a literal summary
attached). Refined: full context is not the target — it wins only for short histories and degrades with length (C1,
C17); "organized raw, retrieved small" is. Eureka logging: worth it, mostly for cross-agent/cross-session recovery
(`40_observations/META_REVIEW.md`); the single-trace gain from catching an abandoned right answer is small (+1.8 to
+2.5 pp at best, prior-pass citation, UNVERIFIED here).

**With the attached prior-pass report.** Agreements: immutable raw L0 + bitemporal L1 + hybrid L2; deterministic
verification over LLM verifiers; doorbells; never rewrite on read; dual external witnesses; Oracle not a witness;
Oracle A1 is now 2 OCPU / 12 GB (independently confirmed, L6 §1, C7). Differences: (1) it treats the Oracle VM as
optional; here it is the rendezvous, because Muse accepts no inbound connections (LOC-003) — something has to be
reachable by everyone, and witness ≠ rendezvous. (2) It scored its own H5/B2/B3 as undefined; in this registry they
are defined (frame §2). (3) Its B16 row cites 97.2% signed unsafe commits for gemma-4-12b; that is CORRECT per the paper's v2 abstract (my
claim check had read v1 and cut it — corrected in R2-1). (4) It is local-GPU-centric (tok/s quotas); this fleet runs hosted models, so cost is
dominated by context reads per wake (PoC-3/4), not local decode speed.

## 10. Fit with what exists
- `rcpt.py` receipts (LOC-007) → a writer into the ledger; its intent/commit/abort codes become `external_effects`.
- `local-nostr-bridge` (NIP-44/59 via `nostr_sdk`, keygen, send) → reused for signing and for publishing checkpoints to
  public relays as witnesses.
- crossexam / assay / heartbeats (Justin's "handoff compiler") → the deterministic `done_when` verifier and the U9 eval.
- Operantix task board → a projection of `task.*` events (stigmergic work discovery, B5 conditional).

## 11. Must-fix found during research (Justin's action)
The Cipher TEST Nostr private key is committed in `bon3head/cipher-home` at
`workspace/custom-skills/local-nostr-bridge/keys/cipher-test.json` (npub `8f37e329cfbe…`); the mirror denylist has no
`keys`/`nsec` rule and CI did not flag it (LOC-008). Treat the test identity as burned; add `**/keys/**` to
`.mirror/denylist.txt` and a 64-hex `nsec` pattern to the CI scan. Not changed by this run.

## 12. Proposed order if Justin picks Rank 1 (no build started)
0. Must-fix §11. 1. Replace Cipher's `a2a-inbox-poll` cron with a hook (immediate cost win, no new infra; U1).
2. Hub on Oracle: appender that owns append-then-OK (engine per U11-A) + projections + off-VM replication; checkpoints
   to a qualifying continuity witness (U3, U8, U12).
3. Adapters in order of documented certainty: Grok webhook (U4) → Claude `/fire` (U5) → Codex app-server → ChatGPT MCP
   Events (U7) → Cipher spool (U1/U2). 4. Envelope 1.1 + deterministic `done_when` verifier. 5. assay U9 eval before any
   consolidation promotion.
