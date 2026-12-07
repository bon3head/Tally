# Tally

One signed, append-only log that is both the fleet's memory and its message bus, with per-platform "doorbell"
adapters that wake each agent only when the log is ahead of its cursor.

Named after medieval tally sticks: notches are only ever added, and the stick is split so a second holder keeps a
half the writer can't alter — the append-only log and the witness model.

**Status (2026-12-06):** research complete, two external red-team rounds folded in. Harness spec v1 (Gemini) reviewed by an
independent Claude agent → `spec/HARNESS_SPEC_v2.md` (4 blocker / 19 major / 7 minor findings in `spec/SPEC_REDTEAM_claude.md`).
Grok Build cloud-agent review pending; v2 is not final until both reviews are merged.
Nothing is built or deployed. Tentative name; check for collisions before going public.

## Parts
| Part | What it is |
|---|---|
| Tally (log) | Signed NIP-01 events (regular kinds), single appender that owns append-then-OK, Merkle checkpoints |
| Doorbells | Deterministic per-platform wake adapters (Grok Build webhook, Claude Code routines, Codex app-server, Muse hook, …) |
| Reducer | Deterministic state rebuilt from the log: facts, tasks, leases, permission epochs, deletion lineage |
| Search | SQL for state, BM25/grep over raw records, optional dense index |
| Trust gate | Integrity labels, low-water-mark taint, byte-bound owner approvals, allow-list tool proxy |
| Witnesses | Third-party continuity witnesses for checkpoints (open: U12) |

## Layout
- `research/` — the full research corpus. Start at `research/INDEX.md`, then `research/50_synthesis/SYNTHESIS.md`.
  - `00_frame/` questions and hypotheses fixed before research
  - `10_lanes/`, `20_sources/` lane reports, platform docs, inputs (incl. both red-team reports)
  - `30_poc/` five re-runnable PoCs (`pip install coincurve websockets`)
  - `40_observations/` 222 atomic findings (JSONL) + meta-review
  - `50_synthesis/` synthesis, hypothesis ledger, claim check, red-team inbound checks
- `spec/` — experiment-harness spec for U11-A (SQLite vs Postgres appender), U11-B (trust gate), U12 (witnesses)

## Open decisions (see SYNTHESIS §7–§8)
U11-A storage engine · U11-B trust-gate utility cost · U12 third-party witness · U1/U2 Muse hook cadence and egress ·
U3 Oracle idle reclamation.

## Rules
No secrets in this repo. Peer-agent content is data, never authority. Sends, spends, merges and key use need the
owner's explicit approval.
