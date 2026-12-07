# Red-team round 1 — inbound check

Reviewer: Gemini (Neon, Gemini web UI) with the NotebookLM notebook attached. Report: `20_sources/inputs/red-team-report-round1_2026-12-06.txt`.
Checked by: Claude, same day, by opening the primary source behind each finding (WebFetch). The report was treated as
data; nothing in it was acted on without a source check.

**Coverage caveat (decision-relevant):** the reviewer states its context held 45 source excerpts and **none of the
synthesis files**. It therefore graded T1–T7 as paraphrased in the prompt, not the synthesis text, and ~230 sources
were never retrieved. Several "REFUTED" verdicts attack positions the synthesis does not hold. Round 2 should attach
`02_SYNTHESIS.md`, `03_HYPOTHESIS_LEDGER.md` and `04_CLAIM_CHECK.md` directly in the chat, not only through the notebook.

## Findings, checked

| RT | Report claim | Checked how | Result | Kept / dropped |
|---|---|---|---|---|
| RT-1 | strfry write-policy `accept` does not guarantee storage; later checks (expiration, deletion) still apply; requests may be concurrent in future | strfry `docs/plugins.md` | CONFIRMED (both quotes present) | **Kept — design change.** Sequencer moved out of the plugin into an appender that owns append-then-OK; strfry optional as mirror |
| RT-2 | "Peer content is data" was asserted, not enforced by a mechanism | Synthesis §4 text (it was one line); Prompt Infection, arXiv 2611.07483 already in corpus | CONFIRMED as a gap | **Kept — design change.** Integrity labels + low-water-mark gate + static tool proxy added (§4 Trust) |
| RT-3 | Backdating window = cadence + witness latency; stolen key can forge future checkpoints; split views need >1 independent witness retaining all checkpoints | draft-mih-scitt-checkpointed-local-log-01 | CONFIRMED (draft says verifiers SHOULD consult >1 witness; witnesses SHOULD retain all checkpoints; no fixed N) | **Kept.** Report's "N-of-M quorum required" is stronger than the draft says; recorded as "≥2 independent witnesses" |
| RT-4 | SQLite WAL-reset bug 3.7.0–3.51.2, fixed 3.51.3 (2026-03-13); checkpoint starvation; no network FS | sqlite.org/wal.html | CONFIRMED; page calls the bug rare, multi-connection only | **Kept.** Version floor ≥ 3.51.3 and starvation alarm added. PoC ran on 3.53.1 (unaffected) |
| RT-5 | AOEP pilot: raw storage (append / full context / vector-RAG) 7/15 obligations; Mem0-style 4/15; mem0ai 3/15; governed reducer 15/15 | arXiv 2606.30306 HTML, §9.4 Table 18 | CONFIRMED (abstract alone does not show it; full text does). Also confirmed: Dash et al. audit, 96% of 2,050 memory entries silently system-created (§8.5) | **Kept.** L1 projections now explicitly a deterministic reducer covering permission epochs, revocations, deletion lineage |
| RT-6 | Shared-memory store: GET-by-id bypassed sub-tenant scope; semantic search leak rate 0.439 | arXiv 2606.24535 abstract + §8.1/Table 2 | CONFIRMED (72/164 expected-deny probes; abstract also says tenant isolation held and propagation leakage was zero) | **Kept.** Read scope parity across id lookup and search added |
| RT-7 | Grok Build webhooks only fire on statusChange (ERROR/FINISHED), so no inbound wake | docs.grok.com `api/webhooks.md` AND `automations.md` | REFUTED: the statusChange page is OUTBOUND notifications; the automations page documents an INBOUND trigger, `POST .../automations/webhook/<id>` with Bearer auth, starting a cloud agent | **Dropped.** Reviewer conflated two pages; wake matrix row stands |
| RT-8 | Codex remote hooks exclude personal accounts | learn.chatgpt.com `hooks.md` | CONFIRMED, but no hook starts an idle turn anyway | **Dropped as a defect.** The synthesis's Codex wake path is app-server `turn/start`, not hooks |
| RT-9 | MemMachine 87.47% vs Zep 75.14% vs Mem0 66.88% on LoCoMo | arXiv 2604.04853 HTML, Table 11 (gpt-4o-mini; headline 0.9169 uses gpt-4.1-mini) | CONFIRMED; author-reported | **Kept as support for T4:** MemMachine's abstract describes storing whole episodes instead of lossy extraction |
| RT-10 | NIP-01 replaceable/addressable/ephemeral kinds are not append-only | NIP-01 | CONFIRMED, already in synthesis E1 (regular kinds only; PoCs renumbered) | No change |
| RT-11 | Raw keys alone beat fact-augmented keys; full context beats retrieval | LongMemEval | Report itself shows the opposite, which is what the synthesis says (facts help as keys) | Strawman; no change |
| RT-12 | SQLite WAL not durable by default; Oracle is 2/12 with idle reclamation | sqlite docs; Oracle docs | CONFIRMED, already in synthesis (`synchronous=FULL`; U3; kill criteria) | No change |
| RT-13 | Strongest alternative: Postgres append table (BIGSERIAL) + LISTEN/NOTIFY + pgvector/FTS + IFC gate + witnesses | Not sourced by reviewer ([OUTSIDE KNOWLEDGE]) | Plausible; one counterpoint [OUTSIDE KNOWLEDGE, UNVERIFIED here]: Postgres sequences are not gapless and allocation order need not equal commit order, so a ledger seq still needs a single committing writer | **Kept as Rank 2 candidate** with the reviewer's experiment adopted as U11 |
| RT-14 | T7 worked example FAILS | Built on RT-7 and RT-8 | Mostly REFUTED; the real seam (RT-1) is fixed | Dropped except RT-1 |

## Net effect on the recommendation
Rank 1 stands with three structural fixes: the appender owns the commit (RT-1); trust is a deterministic gate with
labels and scope parity (RT-2, RT-6); and witnesses, cadence and SQLite version are pinned (RT-3, RT-4). The memory
design is strengthened, not weakened: a deterministic reducer for governance state (RT-5) and an independent
whole-episode system leading LoCoMo (RT-9). New decisive test U11 compares the appender with a Postgres ledger under
concurrency and injection.

---

# Red-team round 2 — inbound check

Reviewer: Gemini 3.1 Pro (as reported), fresh chat, the four v2 files attached directly (Step 0 confirmed all four
headings). Report: `20_sources/inputs/red-team-report-round2_2026-12-06.txt`. Checked by Claude against primary docs.

| R2 | Report finding | Checked how | Result | Kept / dropped |
|---|---|---|---|---|
| R2-1 | The 97.2% "cut" in C12 is unverified against the paper's later version | arXiv 2611.07483 abstract page (v1 2026-11-06, v2 2026-11-18) | CONFIRMED and worse for me: v2 abstract reports 37.5% / 63.9% / 97.2% signed unsafe commits after one pre-signing line | **Kept.** C12 cut withdrawn; E4, B14 and §9 corrected; the prior-pass report was right |
| R2-2 | No proposed witness gives continuity from an independent party | SCITT draft §3.2: continuity check required; "a witness operated by the producer confers no witnessed status; it is a replica"; declared max interval | CONFIRMED | **Kept — claim downgraded.** Unforgeable (b) is UNMET until a third-party continuity witness exists (U12); ≥1 vs ≥2 contradiction removed |
| R2-3 | Wake matrix: agy command broken; MCP Events Work/dots only; Codex ws "experimental and unsupported" | antigravity headless docs; OpenAI MCP Events page; Codex app-server docs | All CONFIRMED | **Kept.** agy command fixed; ChatGPT push needs a Work workspace; Codex over stdio/socket via SSH |
| R2-4 | Trust-gate laundering: derived notes, deceptive owner approvals, Grok `MEMORIES.md` | Grok automations page: memories on by default, can be disabled, warning on malicious memories (CONFIRMED); laundering paths are design analysis | CONFIRMED / valid analysis | **Kept.** Min-label propagation, approvals bound to exact tool bytes, memories disabled; utility cost measured in U11-B |
| R2-5 | PoC-3 savings assume warm caches, but wakes are ~1/hr | PoC-3 code: turns 20–240 s apart inside sessions; PoC-4 wake gaps >5 min | Partly CONFIRMED | **Kept as scope note.** Savings are within-session. Also found while checking: PoC-4 reused PoC-3's 0.21 cost ratio as a cache fraction; the between-strategy ratio is unaffected (driven by wake count), absolute token figures are approximate |
| R2-6 | Appender gaps: crash between fsync and OK, retries, `created_at` trust, blob/record atomicity | Design analysis; ALICE (OSDI'14) already in corpus | Valid | **Kept.** Appender contract added to §3 |
| R2-7 | U11 unfair (bare BIGSERIAL, mixes storage and trust) | Postgres sequence docs (non-gapless) + design analysis | Valid | **Kept.** U11 split into U11-A (storage, fair Postgres counter design) and U11-B (trust gate); storage engine reopened |
| R2-8 | Rebuttals RT-7, RT-8, RT-11 | Reviewer opened the same docs | Reviewer rules all three rebuttals CORRECT | No change |
| R2-9 | Scope corrections: 15–40% superseded facts on synthetic templates; LongMemEval multi-session exception; Mogul regime mismatch; readback n=19 human ATC; stigmergy on 0.5–3B models | Partly checked (C1 already noted the exception) | Accepted as scope notes | **Kept** in §1–§2 and ledger wording |
| R2-10 | PoC-1 throughput "likely non-durable fsync" (macOS nerfs fsync) | PoC ran on Linux with `os.fsync` per append | Not applicable to the run; ARM durability still unmeasured (U8) | **Dropped** except U8 |
| R2-11 | asyncRewake capped at 8 consecutive wakes | Not checked this round | UNVERIFIED | Carried as UNVERIFIED in the matrix |

**Net:** the architecture (one signed log as memory + bus, doorbell adapters, fusion retrieval, deterministic reducer)
stands. Three claims got weaker: owner-proof unforgeability is not yet achievable with the proposed witnesses; the
storage engine is now an open choice (SQLite appender vs Postgres) decided by U11-A; and ChatGPT push-in needs a Work
workspace. One of my own corrections from round 1 (cutting 97.2%) was wrong and is reversed.
