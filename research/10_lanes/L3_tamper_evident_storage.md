# L3 — Lossless + Unforgeable Storage (tamper-evident logs)

Lane: L3. Prepared 2026-12-06. Frame: `00_frame/RESEARCH_FRAME.md` (labels, H1-H6, B1-B9).
Method: WebSearch → WebFetch of primary sources. All text is paraphrase; no quote exceeds 15 words.
Atomic observations: `40_observations/L3.jsonl`.

Blocked / not read (reported, not fabricated):
- Go checksum DB design doc `https://go.dev/design/25530-sumdb` and its googlesource mirror — fetch refused (provenance). Go sumdb facts below come from the `golang.org/x/mod/sumdb/tlog` package doc and Russ Cox's "Transparent Logs for Skeptical Clients" instead.
- `https://www.rfc-editor.org/rfc/rfc3161.html` refused; the same RFC was read at datatracker.ietf.org.
- A Claude Code issue mirror about JSONL session corruption (claudeissues.com) could not be fetched (robots). Not used as evidence.
- NIP-09 (deletion requests) was **not fetched**. Any statement about it is labeled UNVERIFIED.

---

## 1. Labeled findings

### 1.1 Forward integrity and the limits of a single-writer chain

- **F1 [PEER]** Schneier & Kelsey (1999) design a log on an *untrusted* machine U. Each entry gets a MAC under a key A_j, and A_j is replaced by its hash and erased after every entry. An attacker who takes U at time t cannot forge or alter entries from before t without detection. Each entry also extends a hash chain Y_j, so one valid MAC vouches for the whole prefix. Source: paper PDF §3.1 https://www.cs.unc.edu/~fabian/courses/CS600.624/paper-secure-logs.pdf ; abstract https://www.schneier.com/academic/archives/1999/05/secure_audit_logs_to.html
- **F2 [PEER]** The same paper limits its claims. The attacker **can delete or truncate** the log, and this is detected only at the next contact with the trusted machine T. **Everything written after compromise is untrusted**, and the attacker can append whatever it likes. The scheme prevents nothing; it only detects, and only if someone outside holds the earlier state. (same PDF, §1 "Limits on Useful Solutions", §5)
- **F3 [PEER]** Crosby & Wallach (USENIX Security 2009) assume an untrusted logger that is the *sole author* of the log. Hash-chain logs need proofs that grow linearly: auditors must see every intermediate event. Their example is an ~800 MB trace to prove one event in an 80M-event log. The history tree, a versioned Merkle tree, gives membership proofs and incremental (consistency) proofs of about log2(n) hashes each. https://static.usenix.org/event/sec09/tech/full_papers/crosby.pdf (§1, §3)
- **F4 [PEER]** Crosby & Wallach state that **a commitment no auditor ever checks can be rewritten undetected**. Clients must hand commitments to auditors by gossip or publication, so auditing is mandatory (§2.2, §3.4, §8). This is the core argument for B8.
- **F5 [PEER]** Measured costs (2009 hardware, SHA-1/DSA): about 1,750 inserts/s with per-commit signing, ~10,500/s with signing offloaded, and ~17,000/s if one signature covers 16 commitments. The tree took 13.6 GB on top of 14.0 GB of syslog data, roughly doubling small-record storage. Membership proofs averaged about 2.4 KB. (§5, §6.3)
- **F6 [PEER]** "Safe deletion" with Merkle aggregation lets a logger purge events that match a stable predicate. It keeps stubs so auditors can check the purge was authorized. However, **audits that touch deleted ranges become impossible, so they must happen first**. (§4.3, §5.3) This is the academic precedent for redaction that keeps the log verifiable.

### 1.2 Certificate Transparency and deployed transparency logs

- **F7 [SPEC]** RFC 9162 (CT v2.0) defines a Signed Tree Head over (tree_size, root_hash, timestamp). It also defines inclusion proofs and consistency proofs; a consistency proof has at most ceil(log2 n)+1 nodes (§2.1.4.1, §4.10). https://www.rfc-editor.org/rfc/rfc9162.html
- **F8 [SPEC]** RFC 9162 says a log can show **different, conflicting views** to different clients, so logs must still be treated as trusted third parties (§1). Detecting this requires sharing log responses between parties (§8.3). Gossip is called **an active area of research, not defined here** (§11.3). Auditing checks the append-only property, MMD and **consistency of the view across all clients** (§8.3). A failed audit leaves signed evidence of misbehavior.
- **F9 [SPEC]** C2SP tlog-cosignature: a witness cosigns a checkpoint only after checking that it is consistent with every earlier checkpoint it saw. Its later cosignatures must not cover a smaller tree. Clients check a quorum of cosignatures to block split views before they trust an inclusion proof. The spec sets no quorum size. https://github.com/C2SP/C2SP/blob/main/tlog-cosignature.md
- **F10 [ENG-BLOG]** transparency.dev says **one honest witness is enough to prove a log append-only**. The public witness network runs on 15 ArmoredWitness hardware devices held by custodians. https://blog.transparency.dev/can-i-get-a-witness-network . The witnesses page lists a dev witness (may reset), a staging witness, and production witnesses that are "in the process of" being set up. Logs request witnessing through witness-network.org/participate. https://transparency.dev/witnesses
- **F11 [FUNC-DOC]** Tessera (Trillian successor) is a Go library, not a service. It has GCP, AWS and **POSIX filesystem** drivers; the POSIX driver writes static tile files any HTTP file server can serve. It supports the C2SP witness protocol: **if the witness policy can't be met, no checkpoint is published**. https://github.com/transparency-dev/tessera
- **F12 [ENG-BLOG]** Russ Cox's "skeptical client" model, the design behind Go's checksum DB: the client caches the latest (size, root) it has verified. Before it accepts any record, it checks a tree proof that the cached tree is a prefix of the new one. The server therefore **cannot drop anything it has shown this client** undetected. A split view is caught when a victim compares with another client or uses a proxy. Storage is about 2N hashes, ~1.06N with compaction. https://research.swtch.com/tlog
- **F13 [FUNC-DOC]** `golang.org/x/mod/sumdb/tlog` is a small Go package implementing CT-compatible record proofs (ProveRecord/CheckRecord), tree proofs (ProveTree/CheckTree) and tiles. It is a reusable, deployed building block. https://pkg.go.dev/golang.org/x/mod/sumdb/tlog
- **F14 [FUNC-DOC]** Sigstore Rekor is a transparency log for signed supply-chain metadata, built on a verifiable data structure. Auditors can check it stays append-only; omniwitness and rekor-monitor exist for that. https://docs.sigstore.dev/rekor/overview/
- **F15 [FUNC-DOC]** Sigsum logs only *signed checksums*, never data. Its threat model assumes the attacker may control the log. Verifiers accept a tree head only with enough witness cosignatures, at a cost of about 5–10 min latency. It drops crypto agility on purpose (Ed25519 + SHA-256 only). https://git.sigsum.org/sigsum/tree/doc/design.md
- **F16 [PEER]** CONIKS (USENIX Sec 2015) puts **commitments with a random nonce** in tree leaves, not the data itself. Each epoch's signed tree root includes the hash of the previous root, so a fork has to be maintained forever. Providers gossip roots to auditors, and clients compare. With 5 checks each, detection of an equivocating provider is about 99.9%. https://www.cs.princeton.edu/~mfreed/docs/coniks-sec15.pdf (§3.1, §3.3, §4.1.4, App. B)
- **F17 [SPEC / individual I-D]** draft-mih-scitt-checkpointed-local-log-01 (Sep 2026; single author; not shown as WG-adopted). The producer keeps a private append-only local log of signed records, and only signed checkpoints over a Merkle Mountain Range leave the machine. Each checkpoint carries prev_size/prev_commitment and a declared cadence, and is countersigned by named independent witnesses. It states it **cannot rule out a parallel, uncommitted log** and proves nothing about whether content is true. https://www.ietf.org/archive/id/draft-mih-scitt-checkpointed-local-log-01.html — this matches the single-owner agent-fleet case almost exactly.

### 1.3 Signatures vs hashes vs anchoring

- **F18 [INFERENCE]** (premises: F2, F3, F4, F12) A hash chain or Merkle root computed by the writer proves only **internal consistency**. Whoever holds the storage can recompute a whole alternative chain, and nobody can tell unless an earlier head is held elsewhere. Adding per-author signatures proves *who* wrote each record: forging one needs that author's key. Signatures do not stop the key holder (or the log operator) from **omitting, reordering or truncating** records, or from signing a fresh alternative history. Only external anchoring/witnessing of heads (F4, F9, F10) turns "the writer says so" into "the writer can't take it back".
- **F19 [SPEC]** RFC 3161 TSA tokens prove a hash existed before genTime. The requester sends only the hash; the TSA must not inspect it or include the requester's identity (§2.1). Trust rests entirely on the TSA and its key; after key compromise, tokens can be backdated (§4). https://datatracker.ietf.org/doc/html/rfc3161
- **F20 [ENG-BLOG]** OpenTimestamps: calendars aggregate submitted hashes into Merkle trees about once a second and commit them to Bitcoin. Proofs start "pending" and become complete once confirmed, at least ~10 min and often longer. Calendars are trusted **only for availability**, because validity comes from the block header. Time precision is coarse, within hours. Stamping is free. https://petertodd.org/2016/opentimestamps-announcement ; https://opentimestamps.org/

### 1.4 Content addressing

- **F21 [FUNC-DOC]** Git names every object by hash. SHAttered (2017) produced a practical SHA-1 collision; Git ≥2.13 uses a hardened SHA-1 by default, and Git chose SHA-256 in 2018. SHA-256 repos (`extensions.objectFormat=sha256`) keep a SHA-1↔SHA-256 mapping for interoperability. Signed commits get a `gpgsig-sha256` field. https://git-scm.com/docs/hash-function-transition
- **F22 [FUNC-DOC]** IPFS CIDv1 = multibase + version + content-type multicodec + **multihash**. Because the hash names its own algorithm, an outdated hash can be replaced without changing the scheme. A CID says *what the bytes are*, not who made them. https://github.com/multiformats/cid (archived; maintained spec at specs.ipfs.tech/cid)
- **F23 [SPEC]** NIP-01: event id = SHA-256 of the compact UTF-8 JSON array `[0,pubkey,created_at,kind,tags,content]`, with a fixed escaping rule set; sig = Schnorr/secp256k1 (link to BIP-340) over the id. Kinds: regular (1, 2, 4–44, 1000–9999) are stored; **replaceable** (0, 3, 10000–19999) and **addressable** (30000–39999) keep only the latest per key, and older versions "MAY be discarded"; **ephemeral** (20000–29999) are not stored. Single-letter tags are indexed for filters. https://nips.4rs.nl/nips/1 (rendered copy of nostr-protocol/nips 01.md); cross-checked with https://scrapbox.io/nostr/NIP-01

### 1.5 Log as source of truth

- **F24 [ENG-BLOG]** Kreps (LinkedIn, 2013): a log is an append-only sequence totally ordered by offset. Deterministic replicas fed the same log end in the same state. Tables and logs are dual, and derived stores (caches, indexes, Hadoop) can be rebuilt by replay. A central log replaces N² point-to-point pipelines and works as the integration bus. Kafka **compaction** keeps only the latest value per key, which loses history. https://engineering.linkedin.com/distributed-systems/log-what-every-software-engineer-should-know-about-real-time-datas-unifying
- **F25 [ENG-BLOG]** Fowler: event sourcing gives complete rebuild, temporal query and event replay. Corrections are made by **reversal events**, not deletion. Snapshots are caches of derived state. Replays have to suppress external side effects with gateways. https://martinfowler.com/eaaDev/EventSourcing.html
- **F26 [FUNC-DOC]** Kafka compaction keeps at least the last value per key. Offsets never change, and ordering is preserved. Tombstones are removed after `delete.retention.ms` (default 24 h), so **consumers that lag behind can miss deletes**, and intermediate values are gone. https://docs.confluent.io/kafka/design/log_compaction.html
- **F27 [PREPRINT]** Overeem et al., an industry study of event-sourced systems, list five challenges: event schema evolution, learning curve, immature tooling, **projection rebuild time**, and **data privacy**. Recommended schema tactics are versioned events and weak schema first, then upcasting, then copy-and-transform. https://ar5iv.labs.arxiv.org/html/2104.01146
- **F28 [FUNC-DOC]** XTDB: system time is immutable and maintained by the DB; valid time is editable by users. Bitemporal queries can ask "what was known as of T". https://docs.xtdb.com/about/time-in-xtdb.html . Datomic **excision** physically removes matching datoms from the indexes and the log, but leaves a permanent record of the excision. Datomic recommends **retraction, not excision, for error correction**. https://docs.datomic.com/operation/excision.html

### 1.6 Single-VM durability

- **F29 [PEER]** Pillai et al. (OSDI 2014) found 60 crash vulnerabilities across 11 widely used applications (DBs, KV stores, VCS incl. git) running on 6 Linux filesystems, whose persistence properties vary widely. https://research.cs.wisc.edu/adsl/Publications/alice-osdi14.html
- **F30 [ENG-BLOG]** Dan Luu, "Files are hard": LevelDB, Mercurial and HSQLDB corrupted data because they **assumed appends were atomic**. A crash mid-write can leave a mix of old and new bytes. Durable creation needs an fsync of the file *and* of its parent directory. https://danluu.com/file-consistency/
- **F31 [ENG-BLOG]** O_APPEND stops concurrent appenders from overwriting each other, but POSIX does not promise that their writes won't interleave. The PIPE_BUF atomicity rule covers pipes, not regular files. https://nullprogram.com/blog/2016/08/03/
- **F32 [FUNC-DOC]** SQLite WAL: with `synchronous=FULL`, every commit syncs the WAL and survives power loss. With `NORMAL`, recent commits **may roll back after power loss**. There is one writer at a time, and **WAL does not work over a network filesystem**. https://www.sqlite.org/wal.html . SQLite also assumes fsync is honest; if fsync is a no-op, a power loss can cause corruption (§2, §9.2). https://www.sqlite.org/atomiccommit.html . One blog argues WAL is not durable by default and advises setting FULL explicitly. https://www.agwa.name/blog/post/sqlite_durability
- **F33 [FUNC-DOC]** Litestream ships WAL pages to object storage **asynchronously** as LTX files with consecutive TXIDs. On restore it detects TXID gaps instead of silently corrupting. Point-in-time restore works only at file boundaries, and default retention is 24 h unless disabled. Writes not yet shipped can be lost. https://litestream.io/how-it-works/

### 1.7 Erasure vs append-only

- **F34 [ENG-BLOG]** Crypto-shredding: encrypt each subject's fields with a per-subject key and delete the key to "erase". A cited reader comment notes that encrypted personal data is still personal data, so it may not count as erasure. Decrypted projections defeat it. https://verraes.net/2019/05/eventsourcing-patterns-throw-away-the-key/
- **F35 [ENG-BLOG]** Forgettable Payloads: the event holds a *reference*, the sensitive payload lives in a separate store, and deletion removes the payload only. The cost is that the event store is no longer the single source of truth. https://verraes.net/2019/05/eventsourcing-patterns-forgettable-payloads/
- **F36 [PEER]** Redactable blockchains (Ateniese et al., EuroS&P 2017) use chameleon hashes: the trapdoor holder can rewrite blocks while hashes still match. This deliberately weakens immutability for whoever holds the trapdoor. https://eprint.iacr.org/2016/757

### 1.8 Unorthodox: bookkeeping, custody

- **F37 [ENG-BLOG]** Wikipedia, "Trial balance": a balanced trial balance still **misses** errors of omission (whole transaction missing), original entry, reversal, commission, principle, and compensating errors. https://en.wikipedia.org/wiki/Trial_balance . Pacioli's *Summa* (1494) is the first printed account of double entry and trial balances; he recorded existing practice rather than inventing it. https://en.wikipedia.org/wiki/Summa_de_arithmetica
- **F38 [ENG-BLOG]** Grigg, "Triple Entry Accounting" (2005): the issuer signs a receipt that embeds the payer's signed instruction, and **all parties keep the same receipt**. Books are derived from receipts; the receipt *is* the transaction. He claims tamper-evidence and agreement, not strict unforgeability. https://www.iang.org/papers/triple_entry.html
- **F39 [FUNC-DOC]** NIST glossary (SP 800-72, SP 800-101r1): chain of custody records who handled evidence, when, and the **purpose of each transfer**. https://csrc.nist.gov/glossary/term/chain_of_custody . SWGDE 18-F-002 (v2.0 public-comment draft, June 2025) asks for an acquisition hash and a later verification hash, and a record identifying each person who takes possession, made at the time. https://www.swgde.org/documents/published-complete-listing/18-f-002-best-practices-for-digital-evidence-collection/

---

## 2. Primitive → guarantee table

| Primitive | Guarantee | Adversary defeated | Adversary NOT defeated | Cost (single VM) |
|---|---|---|---|---|
| Append-only file / table (no crypto) | Ordering by offset; convention against edits | Accidental overwrite by well-behaved code | Anyone with write access; bugs; torn writes (F30) | ~0 |
| fsync'd append + framed records (len+CRC) or SQLite WAL `synchronous=FULL` | Acknowledged record survives process crash and power loss (if fsync is honest) | Crash, power loss, torn tail (F30, F32) | Disk/VM loss; lying fsync (F32 §9.2); a malicious writer | Fsync latency per commit; batch commits to amortize |
| Off-VM async replication (Litestream) | Bounded-RPO copy off the VM; gap detection on restore (F33) | VM deletion/reclamation, disk failure | Loss of last few seconds of unshipped writes; an attacker who can also delete the bucket (retention settings) | Object storage at small scale + one daemon |
| Content addressing (sha256 id) | Name binds bytes: any change changes the id (F21–F23) | Silent corruption or substitution of a referenced record | Anyone can mint a *new* id for *new* bytes; no authorship, order or completeness | One hash per record |
| Hash chain (prev-hash) | Changing record i breaks every later link | Edit-in-place by someone who doesn't recompute the tail | **The writer**: recomputes the whole chain (F18); truncation undetectable without an external head (F2); proofs are O(n) (F3) | One hash per record |
| Forward-secure MAC chain (Schneier–Kelsey) | Pre-compromise entries can't be forged after key evolution (F1) | Attacker who takes the box later | Deletion/truncation (detected only at next contact with T); everything written after compromise (F2) | Key evolution + trusted verifier holding A0 |
| Merkle tree / history tree (RFC 6962/9162) | O(log n) inclusion and consistency proofs (F3, F7) | Edits/reorders/truncation **relative to a head someone else holds** | The operator against any client that holds no earlier head; split view without gossip (F8) | ~2N hashes (F12), e.g. 64 MB per 1M records (INFERENCE: 2 × 32 B × 1M); µs per append |
| Per-author signatures (Ed25519 / BIP-340 Schnorr) | Attribution: only key holder can produce a valid record (F23) | Agent A forging records as agent B; the relay/VM forging content | The key holder lying, omitting, or signing a forked history; key theft | One key per agent; keys must live outside the agent's writable sandbox |
| Signed checkpoint (STH / C2SP note) | Log operator commits to (size, root); inconsistent heads = signed evidence (F7, F12) | Later denial ("I never said size N had root R") | Split view if heads aren't compared (F8) | One signature per checkpoint period |
| External witness / cosigner (C2SP, transparency.dev, Sigsum) | Append-only enforced by a party the operator doesn't control; one honest witness is enough (F9, F10, F15) | **The log operator/VM owner** rewriting history after a witnessed checkpoint; split view | Records never committed to any witnessed checkpoint; a parallel uncommitted log (F17); collusion of all chosen witnesses | Free public networks (staging/onboarding required, F10); latency of minutes (F15) |
| Owner-held cached head (skeptical client, F12) | Every client that cached a head detects rollback below it | Operator dropping records any client has seen | Split view against a client that never compares; a client that never fetches | ~0: store (size, root) on laptop/phone |
| Public timestamp anchor (OpenTimestamps → Bitcoin; RFC 3161 TSA) | Hash existed before time T (F19, F20) | Back-dating a fabricated history after T | Nothing about completeness; TSA key compromise (F19 §4); hours of imprecision (F20) | OTS free; latency ≥10 min to complete |
| Salted commitment + detachable payload (CONIKS-style, F16; Forgettable Payloads F35) | Chain stays verifiable after the payload is dropped; nonce blocks brute-forcing low-entropy secrets | Leaked secret or PII persisting forever in an immutable log | Copies already replicated/exported; projections holding plaintext (F34) | One 32-byte salt + separate blob table |
| Two-sided handoff records (offer/accept), double entry | Orphan detection: one side present, the other missing (F37) | Silently dropped acceptances; one-sided claims | Whole handoff omitted (error of omission, F37); collusion; wrong-but-balanced entries | One extra record per handoff |

---

## 3. Precise definitions (answers RQ1.b, RQ1.c)

**Lossless (L3 definition).** Byte-level, not semantic. Every record *acknowledged* to an agent:
(L1) is durable on the VM before the acknowledgment, meaning a committed SQLite transaction under `synchronous=FULL` or an fsync'd framed append (F30, F32);
(L2) is copied off the VM within a stated RPO of seconds (Litestream), and restore detects gaps (F33);
(L3) can be retrieved byte-for-byte by its content id forever, with no compaction, replaceable kinds or TTL (F23, F26);
(L4) is never physically removed. Corrections are new reversal/retraction records (F25, F28). The one exception is the *payload* of a redacted record, whose commitment stays (§5).
Summaries and embeddings are *derived views*, not part of the lossless claim. **Test:** kill -9 and power-cut during appends, then restore from object storage onto a fresh VM. Every acknowledged id must be present, and the Merkle root must equal the last published checkpoint. **Failure modes:** a lying fsync (F32); loss inside the replication lag window. The second is detectable if checkpoints are only published *after* replication (eureka candidate, §4).

**Unforgeable (L3 definition).** This means "tamper-evident and attributable", **not** tamper-proof. The literature only offers detection (F2, F3).
(U1) *Attribution:* each record verifies under the authoring agent's public key. No other agent, the relay, or the storage layer can make a record that verifies as that agent's.
(U2) *History integrity:* every record covered by a checkpoint that an independent party has seen cannot be modified, reordered, removed or truncated without a failed consistency or inclusion proof (F7, F9, F12).
(U3) *Time bound (optional):* the checkpoint hash existed before time T (F20).
It does **not** mean the content is true. It does not stop a key holder from signing lies, and it does not rule out a parallel unwitnessed log (F17). Records appended after the last witnessed checkpoint are only as safe as the VM (F2). **Test:** flip one byte, drop one record, reorder two, and rebuild the chain from scratch with the owner's own keys. Each case must fail verification against the externally held checkpoint.

---

## 4. Recommended minimal stack (single owner, small always-on VM)

1. **Record format:** a NIP-01-shaped signed event: `id = sha256(canonical [0,pubkey,created_at,kind,tags,content])`, BIP-340 sig, one key per agent (F23). Use **regular kinds only**; never replaceable, addressable or ephemeral (F23). Add tags for `seq` (writer sequence) and `prev` (previous id by this author), so one author's omissions show without the global tree. Large or sensitive bodies are stored as `content = {"commit": sha256(salt‖payload), "blob": <cid>}` with the payload in a separate blob table (F16, F35).
2. **Appender:** a single writer process owns the SQLite DB in WAL mode with `synchronous=FULL` (F32). Agents submit signed events over a local socket or the relay. The appender checks the signature, assigns the global index, computes the RFC 6962 leaf hash, and stores both. Triggers reject UPDATE and DELETE; this guards against bugs, not attackers. Fallback if the DB is JSONL: length+CRC framing, fsync the file and the directory, and on start truncate a torn tail with a logged recovery record (F30, F31).
3. **Merkle log:** use `golang.org/x/mod/sumdb/tlog` or Tessera's POSIX driver (F11, F13) to keep tiles. Emit a C2SP-format signed checkpoint every N minutes or M records, signed with a **log key that agents cannot read**.
4. **Off-VM durability:** Litestream to object storage with retention deletion disabled or long (F33). **Rule: publish a checkpoint only after the replica has confirmed the TXID covering it.** Loss inside the lag window then produces no published head, so it is never "silent but claimed".
5. **Witnessing, cheapest first:** (a) the owner's laptop/phone caches the latest checkpoint and checks consistency on every sync (F12); (b) post each checkpoint as a signed event to 2–3 *public* Nostr relays the owner does not run; (c) OpenTimestamps the checkpoint hash daily (F20); (d) optionally request the transparency.dev staging witness (F10). A git remote the owner controls is **not** independent, because the owner can force-push. It counts as replication, not witnessing.
6. **Verifier job** (fits assay/crossexam): recompute the tree from the DB; verify every signature; verify a consistency proof from the last externally held checkpoint; check per-author `seq` continuity; check offer/accept balance (§B7). Run it on a schedule and on demand.

Rough cost [INFERENCE: F5, F12 scaled to modern hardware; no measured numbers for this VM]: a few hundred MB of storage per million small records including the tree; one Go/Python process plus Litestream; €0–few/month object storage (UNVERIFIED pricing); zero for OTS and Nostr anchoring.

---

## 5. Append-only vs erasure ("never remove, including mistaken test writes")

- **Mistaken test writes:** keep them. Append a `retraction` record that references the id, as with Datomic retraction or Fowler reversal events (F25, F28). Projections leave retracted records out. Lossless holds, and the history shows the mistake honestly.
- **Secret or PII accidentally logged:** delete the *payload and salt* from the blob table and append a signed `redaction` record (id, reason, actor). The leaf commitment stays, so every proof still verifies (F16, F35). Precedents: Crosby–Wallach safe deletion keeps stubs (F6), and Datomic excision leaves an un-excisable trace (F28). Off-VM copies (Litestream LTX files, snapshots) still hold the payload until retention expires; this needs a written runbook (F33, F34).
- **Two precondition rules.** Secrets must **never be inline in `content`**: if they are in the hashed bytes, removing them changes the id and breaks the chain. And the commitment must be **salted**, or a low-entropy secret can be brute-forced from its hash [INFERENCE from F16 nonce rationale].
- **Rejected:** chameleon-hash redaction (F36), because it reintroduces a trapdoor that can rewrite history; and crypto-shredding as the *only* mechanism, because its legal status is contested and decrypted projections defeat it (F34).

---

## 6. Hypothesis sections

### H4 — "The run ledger should be an audit sidecar, separate from the memory store."
- **For (separate):** Event-sourcing practice reports real costs: schema evolution, projection rebuild time, privacy (F27). Keeping the memory store as an ordinary mutable DB avoids these. Forgettable Payloads also splits storage on purpose (F35).
- **Against (sidecar as *authority*):** Kreps and Fowler treat the log as the source of truth and derived stores as rebuildable (F24, F25). If the ledger is only a sidecar, the memory store can drift from it with no detection: tamper-evidence covers the ledger, not the memory the agents actually read [INFERENCE from F18].
- **L3 verdict (provisional):** *Physically* separate is fine. *Authority* should sit with the ledger: memory entries are projections that cite ledger ids and can be rebuilt by replay. H4 as worded ("sidecar") is **weakly refuted**; the refined form, "ledger is source of truth, memory store is a rebuildable projection", is supported. Kill test for the PoC: drop the memory DB, replay, and diff.

### B1 — "Memory and messaging are the same object."
- **For:** Kreps describes the log as both the store and the integration bus, with subscribers keeping their own offsets (F24). A Nostr relay is both store and subscription server (F23).
- **Against / constraints:** Messaging pressures *lossy* features such as compaction (F26) and Nostr ephemeral/replaceable kinds (F23). These directly break "lossless". B1 survives only if every message is a regular, stored, signed record and transient signals (typing, presence) stay out of the log. Projection rebuild cost grows with log size (F27).
- **Verdict:** compatible with L3 guarantees under the "regular kinds only, no compaction" constraint. Open question for L4: the latency cost.

### B3 — "NIP-01 is already the right memory record; a private relay is ledger + bus + subscription server."
- **For:** The id is a content address over a canonical serialization, there is a per-author Schnorr signature, kind typing, and indexed single-letter tags (F23). These cover attribution (U1) and content addressing.
- **Against:** (1) A relay is **not a tamper-evident log**: it gives no global order, no consistency proofs and no checkpoint, and replaceable/addressable kinds may discard history (F23). (2) `created_at` is set by the author and signed, not trusted time [INFERENCE: NIP-01 defines no time authority; see F23 and the 4rs.nl read]. (3) No per-author sequence or prev pointer, so omissions are invisible. (4) NIP-09 deletion requests exist, and relays may act on them [UNVERIFIED — not fetched]. (5) Canonical JSON escaping is a cross-implementation risk [UNVERIFIED].
- **Verdict:** NIP-01 is a good **record envelope** but not a ledger. B3 is **partially supported**: record = NIP-01 event (regular kinds plus `seq`/`prev` tags), ledger = a Merkle log over event ids next to or inside the relay (F11, F13).

### B7 — "Double-entry / chain-of-custody solve unforgeable handoffs."
- **For:** The balance check finds one-sided entries (F37), which are exactly orphan handoffs. Chain of custody asks for who, when and *why* on every transfer, plus hashes at acquisition and verification (F39). Grigg's shared signed receipt turns two private books into one agreed record (F38).
- **Against:** A balanced ledger still misses an **omitted** handoff (both sides missing) and compensating errors (F37). Balance alone proves nothing about forgery: it needs offer and accept signed by *different* agent keys, and the Merkle log to catch omission. In a single-owner fleet whose keys all sit on one VM, triple entry collapses to one trust domain (F38) [INFERENCE].
- **Verdict:** B7 is **partially supported**. Offer/accept pairs catch orphans; signatures plus a witnessed Merkle log are what provide unforgeability. Bookkeeping adds a cheap *reconciliation check*, not a cryptographic guarantee.

### B8 — "CT's witness model gives unforgeability cheaply; even the VM owner can't rewrite undetected."
- **For:** Crosby–Wallach, RFC 9162, C2SP and transparency.dev all agree that external auditing or witnessing is the *only* thing that stops the operator rewriting history, and one honest witness is enough (F4, F8, F9, F10). Cost is one signature per checkpoint plus free public anchors (F20, F10). Tessera ships the "no witness, no checkpoint" policy (F11).
- **Against / caveats:** (1) It covers only records **inside a witnessed checkpoint**. Anything after the last checkpoint, or in a parallel log, is uncovered (F17, F2). (2) "Even the owner" holds only if the witness is *not owner-controlled*: a git remote you own does not count. (3) It needs someone to *check*. An unverified witness log is security theatre (F4, F8). (4) Public witness networks are staging or onboarding-gated today (F10).
- **Anomaly (threat-model fit):** for a single owner, the realistic adversary is a **compromised or prompt-injected agent or a buggy tool**, not the owner. Against that adversary, *per-agent signatures plus a separate appender holding the log key* matter more than external witnesses. B8 protects third-party trust in the history, for example evidence for a reviewer or court; it does little for day-to-day fleet integrity [INFERENCE: F2, F18].
- **Verdict:** B8 is **supported** as the mechanism for "even the owner can't rewrite", with the caveats above. Cheapest correct form: owner-device cached head + public Nostr relays + daily OTS.

---

## 7. Cross-links to other lanes
- L4/B4: replicated, witnessed checkpoints add minutes of latency (F15, F20). Reflexive messaging must not wait on witnessing; witnessing is asynchronous and covers history, not delivery.
- L2/B6: lossless episodic log + derived consolidations = the CLS split. Consolidated notes must cite ledger ids so they can be checked and rebuilt.
- L5/B9: content-addressed ids are the "pointers" B9 needs; a handoff that cites ids can be verified with an inclusion proof.
- Profile/memory context (from memory, /areas/crossexam.md, /areas/agent-eval-harness.md): the verifier job in §4.6 fits Bonehead's planned crossexam/assay "handoff compiler".
