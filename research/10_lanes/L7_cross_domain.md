# L7 — Deliberately unorthodox cross-domain search

Lane: L7. Run date: 2026-12-06. Frame: `00_frame/RESEARCH_FRAME.md` (RQ1 memory, RQ2 reach/reflex, H1-H6, B1-B9).
Method: one query per field pair or mechanism (not product names), then WebFetch of the primary or nearest-primary source.
All text is paraphrased. Anything not checked against a fetched page is marked UNVERIFIED.
Observations are in `40_observations/L7.jsonl` (L7-001 … L7-029).

New hypotheses this lane proposes (for the hypothesis ledger):
- **B10 Index, don't copy.** Memory is an immutable content store plus one or more *rebuildable* indexes. Retrieval
  keys can be thrown away and regenerated; content cannot.
- **B11 Never rewrite on read.** Recall or consolidation must never change the episodic record. Derived notes are new
  records that point back to their sources, can be thrown away, and are made only when a gate allows it.
- **B12 Doorbell + drain + budget.** The wake signal carries no content. It says only "your queue is non-empty". The
  woken agent drains the log from its own cursor until nothing is left, under a per-turn quota, and re-arms only after
  draining. A lost doorbell costs latency, never data.
- **B13 Claims evaporate, facts don't.** There are two classes of record: durable facts (lossless, never decay) and
  coordination signals (claims, locks, "in progress"), which carry a lease or TTL and expire unless renewed.
- **B14 Integrity is not fidelity.** Hashes, signatures and balanced entries prove bytes were not changed *after*
  capture. They do not prove the capture was correct or complete. Extraction is the trust boundary.
- **B15 Stigmergy has a density threshold.** Coordination through traces beats direct signalling only above a
  critical activity density. A small, bursty fleet is likely below it.
- **B16 Readback beats prose.** Handoffs survive when they are short, have fixed fields, and are acknowledged by an
  entry that echoes the key fields and the hash (readback/hearback).

---

## Thread 1 — Neuroscience: CLS, hippocampal indexing, replay, reconsolidation

### 1a. Hippocampal indexing theory → content store + index
- **Source.** Teyler & DiScenna (1986) proposed that the hippocampus holds an index giving fast access to content
  stored in neocortex. A partial cue reactivates the index, which then reinstates the cortical pattern
  ([Tanaka & McHugh 2018, J. Exp. Neurosci.](https://pmc.ncbi.nlm.nih.gov/articles/PMC6287299) [PEER]). Goode et al. 2020
  (*Neuron*) restate the theory: the hippocampus binds distributed cortical patterns rather than storing the episode.
  Dentate gyrus does pattern separation and CA3 does pattern completion. The index may shift to cortex over time, but
  stays needed for precise remote detail (contested) ([PMC7486247](https://pmc.ncbi.nlm.nih.gov/articles/PMC7486247)
  [PEER]). Teyler & Rudy 2007, *Hippocampus* 17(12):1158-69, doi 10.1002/hipo.20350: only the metadata was verified
  ([CU Experts](https://experts.colorado.edu/display/pubid_53637)). Its abstract content is **UNVERIFIED** here.
- **Second source, from a different field.** Gershman, Fiete & Irie, "Key-value memory in the brain" (2025): keys are
  tuned for discriminability and values for fidelity. They put keys in the hippocampus and values in neocortex, and tie
  this to transformer self-attention. They argue that much forgetting is retrieval failure, not storage loss: memories
  become hard to reach without losing precision
  ([arXiv 2501.02950](https://arxiv.org/html/2501.02950v2) [PREPRINT]).
- **Mapped mechanism.** Index ≠ content. Git, Fossil and Venti make the same split (Thread 5): an immutable
  content-addressed store plus rebuildable indexes.
- **Design implication.** Store event bodies once, losslessly, keyed by content hash. Build the retrieval layers
  (FTS5, vectors, graph, temporal) as **derived, disposable indexes** over those hashes. Spend the engineering effort on
  *keys* (several retrieval keys per record), because the failure mode is "can't find it", not "lost it". Pattern
  separation maps to near-duplicate records needing distinct keys (e.g. per-agent, per-thread tags). Pattern
  completion maps to a partial cue (a hash prefix or a tag) that recovers the full record.
- **Bears on.** Supports **B6, B9, B10**. Weakens H3: vector similarity is one key type among several, not the store.

### 1b. CLS update → gated, prioritized "sleep" consolidation
- **Source.** Kumaran, Hassabis & McClelland 2016 (*TiCS* 20:512-534): the hippocampus stores specifics quickly and
  the neocortex learns structure slowly, because fast weight changes cause catastrophic interference. Replay, often
  time-compressed and interleaved, drives integration. New result: information that fits an existing schema can be
  consolidated quickly, so cortical learning depends on prior knowledge rather than being slow as such. Replay may be
  weighted toward surprising or rewarding events; the paper calls this a proposal. DQN's experience replay is the AI
  analogue ([PDF](https://web.stanford.edu/~jlmcc/papers/KumaranHassabisMcClelland16FinalMS.pdf) [PEER]).
  McClelland, McNaughton & O'Reilly 1995 is the original. It is cited, not re-fetched.
- **AI-side evidence.** Sleep-time compute (Lin et al., Letta/UC Berkeley, 2025): pre-processing context offline cut
  test-time compute about 5× at equal accuracy on stateful GSM/AIME, and gave up to 2.5× lower cost per query when
  amortized over 10 queries. Gains shrink when queries are hard to predict from the context
  ([arXiv 2504.13171](https://arxiv.org/html/2504.13171v1) [PREPRINT]).
- **Design implication.** An always-on VM can run a scheduled "sleep" job that turns the raw log into derived notes.
  It pays off for *predictable* queries such as standing projects and recurring handoffs. Rank replay by surprise or
  failure, not recency. Records that fit an existing schema can be consolidated at once; records that don't should wait
  for more evidence.
- **Bears on.** Supports **B6**, with the caveat in 1c.

### 1c. Reconsolidation → warning against "rewrite on read"
- **Source.** Nader, Schafe & LeDoux 2000 (*Nature*, doi 10.1038/35021052): retrieving a consolidated fear memory makes
  it labile again. A protein-synthesis inhibitor given soon after reactivation caused amnesia; without reactivation, or
  6 hours later, it did not ([PubMed 10963596](https://pubmed.ncbi.nlm.nih.gov/10963596/) [PEER]; authors per DOI).
- **AI-side confirmation (strong).** "Useful Memories Become Faulty When Continuously Updated by LLMs" (Zhang et al.,
  NeurIPS 2026): when an LLM keeps rewriting a consolidated memory bank, its usefulness rises and then falls, sometimes
  below a no-memory baseline. Even consolidating from ground-truth solutions, GPT-5.4 scored 52.6% on ARC-AGI problems
  it had solved without memory. Keeping only the raw episodes stayed competitive. Recommendation: treat raw episodes as
  primary evidence and gate consolidation ([NeurIPS poster](https://neurips.cc/virtual/2026/poster/148715) [PEER]).
  The SSGM framework (Lam et al. 2026) argues that errors in evolving memory accumulate and persist. It recommends a
  mutable active graph realigned periodically against an append-only episodic log. Its drift bound is theory only, with
  no experiments ([arXiv 2603.11768](https://arxiv.org/html/2603.11768) [PREPRINT]).
- **Contrast.** A-Mem (NeurIPS 2025) lets a new memory update the context and attributes of *existing* notes
  ([NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html)
  [PEER]). This is reconsolidation by design, so it carries the hazard above.
- **Design implication.** Neither retrieval nor consolidation may mutate an episodic record. A "memory update" is an
  append that supersedes an earlier record and cites the hashes it was derived from. The derived layer must be
  rebuildable from the log, and rebuilding it must be a tested operation. Consolidation runs only when a gate allows it
  (enough new evidence, a contradiction found), never after every turn.
- **Bears on.** Strongly supports **B6** and **B11**. Supports H4/B1 only in that the log must be the source of
  truth, not a sidecar. Weakens the case for Letta/A-Mem-style editable memory blocks as the *primary* store (relevant
  to H1).

---

## Thread 2 — Biology/swarm: stigmergy, quorum sensing, evaporation

### 2a. Stigmergy
- **Source.** Grassé 1959 (*Insectes Sociaux* 6:41-81) defined stigmergy as workers being stimulated by the work they
  have already done. Dorigo, Bonabeau & Theraulaz 2000 (*FGCS* 16:851-871) describe termite building: each worker
  responds to the current state of the structure, not to other workers. Below a critical builder density, pheromone
  decays before it can amplify, and no coordination appears
  ([PDF](https://lia.disi.unibo.it/Courses/AI/fundamentalsAI2008-09/papers/stigmergy.pdf) [PEER]). Heylighen
  generalizes stigmergy to human collaboration such as Wikipedia: a trace in a medium triggers the next action, with no
  need for planning or mutual awareness (abstract only, via the
  [P2P Foundation wiki](https://wiki.p2pfoundation.net/Stigmergy_as_a_Universal_Coordination_Mechanism); full text
  not read). Theraulaz & Bonabeau 1999, "A Brief History of Stigmergy" (*Artificial Life* 5) was located
  ([listing](https://apice.unibo.it/xwiki/bin/view/Publication/StigmergyhistoryArtificiallife5)) but not read:
  **UNVERIFIED**.
- **LLM-era evidence.** Rodriguez 2026, "pressure fields + temporal decay": agents act on a shared artifact guided by
  quality gradients and exchange no messages. Over 270 trials each on meeting-room scheduling, solve rates were 48.5%
  versus 11.1% for a conversation-based baseline and 1.5% for a hierarchical one. With decay vs. without: 96.7% vs.
  86.7%, not significant at n=30. The O(1)-vs-O(n²) messaging cost is a theoretical claim, not a measurement
  ([arXiv 2601.08129](https://arxiv.org/html/2601.08129v3) [PREPRINT], single independent author).
- **Anomaly / counter-evidence.** Khushiyant 2025 (grid-world simulation): traces without individual memory did no
  better than having no memory at all. Traces beat individual memory only above a critical density of about
  0.20-0.23 agents per cell. The paper's own tables are slightly inconsistent with its text
  ([arXiv 2512.10166](https://arxiv.org/pdf/2512.10166) [PREPRINT]).
- **Is a shared task board a stigmergic medium?** Yes, in the specific sense that a board state ("claimed", "blocked",
  "needs review") is the trace that triggers the next agent's action. Two conditions are needed. (1) Agents must
  actually *sense* the board; in a sleeping fleet that requires a wake signal (Thread 3), unlike ants that are always
  sensing. (2) Activity density must be high enough. For a fleet of about 5 agents with bursty activity, the evidence
  suggests stigmergy alone is **not sufficient**. It must be paired with a doorbell and with persistent per-agent
  memory.
- **Bears on.** Partially supports **B5** (traces beat conversation in Rodriguez). Qualifies B5 with **B15**: there is
  a density threshold, and individual memory remains necessary. Supports **B1** (the board/log is both the medium and
  the memory).

### 2b. Pheromone evaporation = TTL; leases
- **Source.** MAX-MIN Ant System (Stützle & Hoos, preprint 1999; *FGCS* 2000): pheromone on unused arcs decays
  exponentially, so the algorithm forgets bad choices and avoids unbounded build-up. Trail limits stop stagnation, where
  every ant builds the same solution ([PDF](https://www.cs.ubc.ca/~hoos/Publ/fgcs00.pdf) [PEER]). Gray & Cheriton 1989
  (SOSP), from distributed systems: a lease is a time-limited grant. If the holder fails, the server waits for expiry
  and then proceeds, so failures cost performance, not consistency. Short terms recover faster; long terms cut renewal
  traffic. About 10 s was the balance in their setting. Clocks need bounded drift
  ([PDF](https://courses.cs.duke.edu/spring15/cps210/readings/leases-sosp89.pdf) [PEER]).
- **Mapped mechanism.** Evaporation and leases are the same primitive: a signal that is only valid while renewed.
- **Design implication.** Every claim, lock or "in progress" marker on the board carries `lease_expires_at` and must
  be renewed by a heartbeat. An agent that vanishes (laptop sleep, VM restart) leaves no orphan lock. Facts (events,
  results, receipts) never expire; that is the losslessness requirement. Expiry is itself appended as an event (the
  claim lapsed at time T), so nothing is deleted. Use the board's clock, not the agent's.
- **Bears on.** New **B13**. Supports RQ2.c (orphans) and RQ2.f (laptop sleep).

### 2c. Quorum sensing
- **Source.** Papenfort & Bassler 2016 (*Nat. Rev. Microbiol.* 14:576-588): autoinducers build up with cell density,
  and the group switches behaviour together once the concentration is high enough. Autoinduction, a positive-feedback
  loop, synchronizes the switch. Several mechanisms prevent premature activation, for example rapid degradation of
  unbound receptors. Negative feedback (LuxR repressing itself) prevents runaway production. Signals can be enzymatically
  degraded ([PMC5056591](https://pmc.ncbi.nlm.nih.gov/articles/PMC5056591) [PEER]).
- **Mapped mechanism.** Threshold-gated collective action, with a positive-feedback loop that needs a brake.
- **Design implication.** (i) For non-urgent work, a wake can be quorum-gated: fire the LLM turn when the accumulated
  weight of queued items crosses a threshold *or* a maximum delay passes. This is the same pattern as NAPI's
  `gro_flush_timeout` and `napi_defer_hard_irqs` (Thread 3). (ii) Agents that wake each other form an autoinduction
  loop. Without negative feedback (per-agent budget, refractory period, hop limit) this becomes a runaway storm. Banu
  2026 maps a similar biology-to-agent table: quorum as threshold voting, telomeres as operation budgets, immune memory
  as a threat-signature store. It is a single-author preprint with mostly synthetic evaluation
  ([arXiv 2607.04240](https://arxiv.org/pdf/2607.04240) [PREPRINT]).
- **Bears on.** Supports **B4** and **B12**. Adds a loop-storm failure mode to RQ2.f.

---

## Thread 3 — OS/hardware: interrupts vs polling, NAPI, doorbells, epoll

- **Sources.**
  - Mogul & Ramakrishnan, USENIX ATC 1996 (journal version TOCS 1997), "Eliminating receive livelock". In a purely
    interrupt-driven system under overload, all time goes to interrupt handling and no useful work completes. Their
    design rules: use interrupts only to start polling; leave interrupts off while a polling thread drains, round-robin
    across sources; give each source a quota. A quota of 10-20 packets was stable on their hardware; with no quota,
    throughput collapsed. Re-enable interrupts only when no work is pending, to keep low-load latency low. Fixed-interval
    polling alone added unacceptable latency
    ([USENIX abstract](https://www.usenix.org/conference/usenix-1996-annual-technical-conference/eliminating-receive-livelock-interrupt-driven);
    [full text](https://static.usenix.org/publications/library/proceedings/sd96/full_papers/mogul.txt) [PEER]).
  - Linux NAPI ([kernel docs 6.14](https://docs.kernel.org/6.14/networking/napi.html) [FUNC-DOC]): the IRQ is masked
    while a poll is scheduled. Each poll is capped by a `budget`. The driver unmasks only after `napi_complete_done()`
    succeeds. A documented re-arm race: if exactly `budget` items were processed, the driver cannot tell whether the
    queue is empty, so it must poll again. Software coalescing (`gro_flush_timeout`, `napi_defer_hard_irqs`) delays the
    return to interrupts. Busy-poll and IRQ-suspend modes trade CPU for latency.
  - epoll(7) ([man7](https://man7.org/linux/man-pages/man7/epoll.7.html) [FUNC-DOC]): edge-triggered mode reports
    *changes*. A reader that does not drain until EAGAIN may block forever even though data is waiting. That is a
    lost-wakeup hazard. Draining one busy descriptor can starve the others, so the page suggests a ready list with
    round-robin.
  - NVMe ([OSDev wiki](https://wiki.osdev.org/NVMe) [FUNC-DOC]): commands go into a ring buffer, and the host writes a
    *tail doorbell* register. The device posts completions and toggles a phase bit; the host consumes them and writes a
    *head doorbell*. The doorbell carries a position, not content.
  - Unix comsat/biff ([comsat(8)](https://manpages.debian.org/jessie/biff/comsat.8.en.html) [FUNC-DOC]): each datagram
    says only "user@offset". comsat then reads the mailbox from that offset itself. This is a 1980s doorbell + cursor.
  - PostgreSQL NOTIFY ([docs](https://www.postgresql.org/docs/current/interactive/sql-notify.html) [VENDOR-DOC]):
    delivered only to sessions listening right now, and only on commit. The payload must be under 8000 bytes by default.
    The docs recommend keeping data in a table and sending the record's key. If the queue fills, NOTIFY fails at commit.
- **Mapped mechanism.** In every one of these systems: a **cheap, content-free doorbell** wakes the consumer; the
  **queue is the truth**; the consumer **drains to empty** under a **budget**; then it **re-arms**. Missed doorbells
  are tolerated because the consumer keeps a cursor (head pointer / mailbox offset / NVMe head).
- **Design implication for agent wake.** A non-LLM watcher on the VM (a few lines of shell or Python on the log or
  relay subscription) acts as the doorbell. It invokes an LLM turn only when `log.head > agent.cursor`. The woken turn
  reads from its cursor until empty (EAGAIN), processes at most N items (quota), appends results, advances the cursor,
  and exits. If it hit exactly N, it schedules itself again (NAPI re-arm rule). An idle fleet then costs zero LLM
  tokens. Overload degrades into batching instead of livelock. Laptop sleep loses latency but no data. Do not put
  content in the doorbell. That also matches the rule that peer message bodies are data and never authority: the wake
  says only "look", and the agent reads the signed record itself.
- **Bears on.** Strong support for **B4**. Gives the mechanism for **B12**. Supports **B1** (the log is the queue) and
  **B9** (the doorbell carries a pointer).

---

## Thread 4 — Accounting/law: double/triple entry, reconciliation, custody, timestamps

- **Double entry's blind spots.** A trial balance does not catch errors that leave debits equal to credits: omissions
  (both sides missing), errors of principle, compensating errors, and correct amounts posted to the wrong account
  ([AccountingTools](https://www.accountingtools.com/articles/trial-balance-errors.html?no_redirect=true) [FUNC-DOC],
  practitioner reference). **Implication for B7:** an offered/accepted pair that balances proves the two sides agree.
  It does not prove the content was right, and a handoff that was never offered leaves no trace at all. Orphan
  detection needs an *external* expectation (a lease or a deadline), not just balance.
- **Triple entry.** Ibañez et al. (2021 working paper) describe Grigg-style triple entry as one shared receipt signed
  three times (drafter, counterparty, validating ledger). It gives "intrinsic reconciliation" in place of two books
  that must be reconciled. They also note the term is often left undefined and is not tied to blockchain
  ([arXiv 2101.02632](https://arxiv.org/pdf/2101.02632) [PREPRINT]). Grigg 2005 itself was not fetched:
  **UNVERIFIED**.
  **Implication.** A handoff is *one* record with three attestations: the offerer signs, the accepter countersigns the
  same hash, and the ledger sequences it. Not two mirrored records.
- **Linked timestamping.** Haber & Stornetta 1991 (*J. Cryptology* 3(2):99-111) chain each timestamp to the previous
  one, so earlier stamps cannot be moved, and publish the head in widely witnessed media such as a newspaper
  ([secondary: Wikipedia](https://en.wikipedia.org/wiki/Linked_timestamping); primary not fetched, **UNVERIFIED** at
  the primary level). This is B8's idea, 30+ years older. Crosby & Wallach (USENIX Security 2009) replace the linear
  chain with a Merkle history tree. Membership and incremental (consistency) proofs take O(log n), against an untrusted
  logger. A logger that forks history is caught only if commitments are actually audited against each other
  ([slides](https://static.usenix.org/events/sec09/tech/slides/crosby.pdf) [PEER]).
  **Implication.** Publishing the root to a witness (git remote, public relay) is not enough. Someone has to *verify
  consistency* between successive published roots, or a fork goes unnoticed.
- **Chain of custody meets LLM handoffs (eureka candidate).** "Signed but Not Safe" (Chen et al. 2026): signing a
  handoff manifest cut unsafe commits under attack from 69.4% to 9.0% (Qwen3-8B) and eliminated in-transit tampering.
  But injection *before* signing raised unsafe commits to 37.5-97.2%, depending on the model. A deterministic verifier
  caught 78.7% of violations versus 59.0% for an LLM judge. The authors place the trust boundary at extraction, not
  transport. Readback-like human confirmation is proposed but not evaluated
  ([arXiv 2611.07483](https://arxiv.org/pdf/2611.07483) [PREPRINT]). The chain-of-custody standard ISO/IEC 27037 was
  located only ([ISO](https://www.iso.org/standard/44381.html)); its content is not read here.
- **Bears on.** Refines **B7**: use a triple-signed single entry plus a lease for orphan detection, because balance
  alone does not catch omissions. Supports **B8** with an audit requirement. New **B14**: unforgeable ≠ correct.
  Relevant to RQ1.c (adversary model must include the pre-signing extractor).

---

## Thread 5 — Version control: git, Fossil, Venti

- **Git** is a content-addressable key-value store. Blobs are keyed by SHA-1 of header plus content; trees and commits
  point to hashes, forming a Merkle DAG
  ([Pro Git, Internals](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects) [FUNC-DOC]).
- **Fossil** keeps an unordered set of immutable, hash-named artifacts as SQLite BLOBs. Every check-in, wiki edit and
  ticket change is a *new* artifact. The relational tables (timeline, event, mlink) are explicitly a cache that
  `fossil rebuild` regenerates from the artifacts. The artifact format defines the repo; the schema can change
  ([theory1](https://fossil-scm.org/home/doc/trunk/www/theory1.wiki),
  [data model](https://fossil-scm.org/home/doc/trunk/www/fossil-is-not-relational.md) [FUNC-DOC]).
- **Venti** (Quinlan & Dorward, FAST 2002) is write-once block storage addressed by SHA-1. Duplicate writes collapse,
  saving 27.8-31.3% on Plan 9 servers. Hash trees reduce a file to one root fingerprint, and client or server can check
  integrity by rehashing. It is an append-only log in sealed arenas plus an index that **can be regenerated from the
  log**. Caveats: write-once is a server *policy*, not enforced by hardware. **Anyone who knows a fingerprint can read
  the block**, so there is no access control. SHA-1 was assumed sufficient
  ([USENIX HTML](https://www.usenix.org/legacy/events/fast02/quinlan/quinlan_html/index.html) [PEER]).
- **"Git as a database" failure stories.** Cargo, Homebrew, CocoaPods and Go all moved off git-clone-as-index to
  sparse HTTP, JSON or CDN lookups. Problems were whole-index clones, slow delta resolution, expensive shallow clones
  that triggered GitHub CPU rate limits, and a poor fit for read-mostly key lookups. Grab reported 18 min → 12 s after
  adopting a Go proxy ([Nesbitt 2025](https://nesbitt.io/2025/12/24/package-managers-keep-using-git-as-a-database.html)
  [ENG-BLOG]).
- **Mapped mechanism.** Fossil is close to an existence proof of the RQ1 design: an immutable hash-addressed artifact
  set as source of truth, a single SQLite file, derived tables rebuilt on demand, and tickets stored as append-only
  artifacts.
- **Design implication.** (1) Source of truth = append-only table of `(hash, bytes)` artifacts. Every other table is a
  rebuildable cache, so `rebuild` is a first-class test. (2) Do *not* make agents clone or pull git to query memory.
  Serve point lookups over HTTP/MCP. Use git (or a public relay) as the **witness and backup** of roots, not as the
  query engine. (3) Content addressing is not access control (Venti): a private or sensitive record needs separate
  read authorization, or encryption before hashing. (4) Dedup is free once records are addressed by hash.
- **Bears on.** Strong support for **B10**, **B1** (the log is the store) and **B8** (git remote as witness, not
  database). Supports H2 indirectly: SQLite or Postgres can hold the artifact table. A novel *storage* engine is not
  needed (RQ1.h).

---

## Thread 6 — Libraries/archives: OAIS, Zettelkasten

- **OAIS** (CCSDS 650.0-M-2, June 2012 = ISO 14721:2012; Issue 3 = ISO 14721:2025). Preservation Description
  Information has five parts. *Fixity*: mechanisms showing content was not changed in an undocumented way, e.g. a CRC.
  *Provenance*: origin, later changes, custody. *Reference*: unambiguous identifiers. *Context*: why the content
  exists and how it relates to other content. *Access rights*. Separately, *Representation Information* turns bits
  into meaning, and the *Designated Community* is who must be able to understand it
  ([CCSDS PDF](https://dldc.lib.uchicago.edu/dl/OAIS_2012-06.pdf) [SPEC];
  [Wikipedia](https://en.wikipedia.org/wiki/Open_Archival_Information_System) for edition years).
  **Implication.** "Lossless" needs two parts: fixity (hash) *and* representation information (schema version, event
  kind registry, model or tool version). Without the second, the bytes survive but nobody can interpret them. For an
  agent fleet, the "designated community" is future LLM agents. So the normalized append format (RQ1.e) works as
  representation information, and every record should carry `schema_version`. A useful per-record checklist:
  fixity=hash; provenance=agent, session, parent hashes; reference=id; context=thread/task; rights=visibility.
- **Zettelkasten** (Schmidt 2018, *Sociologica* 12(1):53-60). About 90,000 cards. Each card has a **fixed number**
  that never moves; new ideas branch by suffix (1/1 → 1/1a → 1/1a1). There are roughly 50,000 cross-references by
  number. The keyword register lists only 1-4 entry cards per term, and readers follow links from there. Poorly linked
  notes become isolated and fall out of use ([article page](https://sociologica.unibo.it/article/view/8350),
  [PDF](https://sociologica.unibo.it/article/download/8350/8272) [PEER]). Whether Luhmann rewrote card *content* in
  place: **UNVERIFIED**.
  **Implication.** Stable, never-reassigned IDs plus explicit links work better than a taxonomy. The keyword index is a
  sparse *entry point*, not a full index, which matches hippocampal indexing (sparse keys, pattern completion by
  following links). Orphan (unlinked) records should be detected and surfaced. A-Mem's Zettelkasten-inspired design
  keeps the links but adds in-place evolution of old notes. That is where it departs from fixed cards and inherits the
  Thread 1c hazard.
- **Bears on.** Supports **B10**, **B11**, **B9**. Gives RQ1.b and RQ1.e a precise vocabulary: fixity vs.
  representation information.

---

## Thread 7 — Wildcards (field-combining queries) and what surfaced

| Query (field A × field B) | What surfaced | Verdict |
|---|---|---|
| hippocampal index × content-addressable / key-value | Gershman/Fiete/Irie key-value memory (keys=hippocampus, values=cortex; forgetting = retrieval failure) | Hit → B10 |
| stigmergy × LLM multi-agent | Rodriguez 2026 pressure fields (48.5% vs 11.1%); Khushiyant 2025 density threshold | Hit + anomaly → B5/B15 |
| readback/hearback × LLM handoff | "Must→Maybe" constraint erosion; "Signed but Not Safe" | Hit → B14/B16 |
| interrupt/wakeup coalescing × LLM agent | Only blogs/Medium/patents; no peer-reviewed agent work | Dead end (gap) |
| quorum threshold × LLM agents | Consensus/voting papers; Banu 2026 bio-motif map | Partial; quorum maps to voting, not wake |
| LLM memory × rewrite drift (reconsolidation analogue) | NeurIPS 2026 "Useful Memories Become Faulty"; SSGM | Strong hit → B11 |
| computer immunology × agent trust | Somayaji/Hofmeyr/Forrest 1997 principles | Hit → provenance gating |
| aviation ATC × message length | Cardosi et al. 1998 FAA ASRS analysis | Hit → B16 |
| surgical/medical handoff × structured mnemonic | I-PASS NEJM 2014 | Hit → B16 |

- **Aviation readback (Cardosi, Falzarano & Han 1998, DOT/FAA/AR-98/17).** Readback/hearback failures were 47% of 407
  reported errors. Tape studies found readback errors in under 1% of transmissions, but controllers caught only about
  66% of them, because they *expect* a correct readback. Clearances with 5+ items had about 8% miscommunication
  versus 1-3% for 1-4 items; they were 4% of messages but 26% of readback errors
  ([DTIC PDF](https://apps.dtic.mil/sti/pdfs/ADA356655.pdf) [FUNC-DOC], government technical report, not
  peer-reviewed).
  **Implication.** A human-style readback check by an LLM will also miss errors through expectation bias. The
  hearback should be a *deterministic* comparison (hash + field equality), not "does this look right". Keep each
  handoff under about 5 obligation items.
- **Medical handoffs (I-PASS-type program, NEJM 2014, 9 hospitals).** Medical errors fell 23% (24.5 → 18.8 per 100
  admissions). Preventable adverse events fell 30%. Oral handoff time did not change (2.4 vs 2.5 min/patient)
  ([PubMed 25372088](https://pubmed.ncbi.nlm.nih.gov/25372088/) [PEER]; authors per search listing: Starmer et al.).
- **LLM handoff constraint erosion (Sun et al., "When Must Becomes Maybe").** A blocker that survived a light summary
  (25% deactivated, 0% forbidden actions) was 100% deactivated after 2+ hops, with 54-83% forbidden actions. Restoring
  a fixed four-field artifact (stop status, prerequisite, authority, fallback) raised blocker recognition from 6.2% to
  99.2% and cut forbidden actions from 85.2% to 0%. Authorization prompts made the final action safe while the handoff
  itself stayed degraded ([arXiv 2608.24569](https://arxiv.org/pdf/2608.24569) [PREPRINT]).
  **Implication.** Carry obligations as typed fields copied *verbatim* from the source record (by hash pointer), never
  re-summarized. Check the artifact, not only the final action.
- **Computer immunology (Somayaji, Hofmeyr & Forrest, NSPW'97 submission).** Principles: distributed local detectors,
  "self" defined by normal behaviour, anomaly detection, diversity, disposability, imperfect detection
  ([PDF](https://www.cs.unm.edu/~forrest/publications/nspw-97.pdf) [PREPRINT]).
  **Implication.** Each agent profiles normal peer traffic (kinds, rates, sizes) and quarantines outliers. Combined
  with Banu's trust-by-ingress-channel result, peer content is ranked by *where it entered*, never by what it claims
  about itself.

---

## Cross-thread synthesis (the convergent pattern)

Six unrelated fields arrive at the same architecture independently:

1. **Immutable content + rebuildable index.** Hippocampus/cortex, Fossil blob/cache tables, Venti arenas/index,
   Zettelkasten cards/register, OAIS content/PDI.
2. **Never mutate on read; derive new records.** Reconsolidation, "Useful Memories Become Faulty", Fossil artifacts,
   triple-entry receipts.
3. **Content-free doorbell → drain queue from cursor → budget → re-arm.** Mogul/NAPI, NVMe, epoll ET, comsat,
   PG NOTIFY.
4. **Signals that must evaporate vs. facts that must not.** Pheromone/MMAS, leases, quorum signal degradation.
5. **Integrity ≠ fidelity; witnesses must audit.** Trial-balance blind spots, Signed-but-Not-Safe, Crosby-Wallach
   forks, ATC hearback expectation bias.

**Net effect on the frame's hypotheses:** B1, B4, B6, B9 strengthened. B5 qualified (density threshold). B7 refined
(triple entry plus leases). B8 refined (needs an auditor, not just publication). B2 not touched by this lane. H3
weakened (vector is one key among many). H1 weakened for editable-block designs as primary store. New B10-B16
proposed.

---

## Dead ends and caveats

- **Interrupt/wakeup coalescing for LLM agents:** only blogs, Medium posts and patents surfaced. No peer-reviewed or
  vendor documentation. Treat B12 as an [INFERENCE] from OS sources (Mogul, NAPI, epoll, NVMe, PG NOTIFY) that still
  needs a PoC.
- **Quorum sensing → agent wake:** no source applies quorum thresholds to *waking*. Existing work maps quorum to
  majority voting or self-consistency. The wake mapping in 2c is [INFERENCE].
- **Mogul & Ramakrishnan abstract** does not mention polling. Only the full text confirmed the interrupt-then-poll
  hybrid. Secondary summaries are risky here.
- **Heylighen stigmergy:** only the wiki abstract stub was available. Claims about medium and scaling are not verified.
- **Theraulaz & Bonabeau 1999 "A Brief History of Stigmergy":** located, not read (UNVERIFIED). Thread 2a uses
  Dorigo/Bonabeau/Theraulaz 2000 instead.
- **Teyler & Rudy 2007:** abstract not retrievable; only metadata verified. Content comes from Goode 2020 and Tanaka &
  McHugh 2018 reviews. Tanaka & McHugh describe the index as *access to* cortical content rather than "not content".
  The distinction is subtle and is kept as stated.
- **Grigg 2005 triple-entry paper and Haber-Stornetta 1991:** primaries not fetched; secondary sources used and labeled.
- **OAIS Wikipedia page** does not define fixity. The CCSDS primary was needed.
- **comsat(8):** the page does not state UDP or name the mail delivery agent as sender; those details are left out.
- **dev.to "stigmergy pattern, 80% token reduction":** blog with unverified numbers; excluded.
- **ISO/IEC 27037 chain of custody:** paywalled; only located.
- **Khushiyant 2025** has internal numeric inconsistencies, and **Rodriguez 2026** is single-author with a
  non-significant decay ablation. Both are low-confidence evidence.
- **Sources dated 2026 (NeurIPS 2026 poster, several 2026 arXiv preprints):** fetched as stored copies. Venue labels
  are as the pages show them.
