# L6 — Platform functionality documentation (wake surfaces, persistence, limits)

Lane: L6. Date of all checks: 2026-12-06 (WebFetch stored copies carry their own retrieval stamps, noted where older).
Method: WebSearch then WebFetch of official docs. Paraphrased; no quote longer than 15 words.
Labels per frame: `[VENDOR-DOC]` official provider docs, `[SPEC]` protocol text, `[FUNC-DOC]` open-source project
docs / vendor forum staff answers, `[ENG-BLOG]` engineering or trade-press write-up, `[LOCAL]` the onboarding doc
(`/mnt/user-data/uploads/attachment-f0fdb026.txt`).

Access notes (honest gaps):
- BLOCKED (permission prompt timed out): `https://www.oracle.com/cloud/free/faq/` (UK mirror fetched instead),
  `https://muse.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse` (Meta safety write-up, not read).
- `https://code.claude.com/docs/en/channels` blocked; the `.md` variant of the same page was fetched successfully.
- A session fetch limit was hit late in the run; `https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm`
  was NOT read. Gemini/Antigravity hooks page, ChatGPT/Vertex agent docs, Claude Agent SDK overview, and Claude Code
  GitHub Actions page were NOT read.

---

## 1. Oracle Cloud Infrastructure (OCI) Always Free — the always-on VM

What it is: OCI free tier resources usable indefinitely; hosts Cipher's VM per [LOCAL] (implied "this VM").

| Item | Value | Source |
|---|---|---|
| Ampere A1 Flex allowance | 1,500 OCPU-hours + 9,000 GB-hours / month = **2 OCPU + 12 GB RAM** | [VENDOR-DOC] resourceref (page modified 2026-06-12) |
| Prior allowance | 4 OCPU + 24 GB (3,000 / 18,000 hours); cut took effect 2026-06-15 without announcement | [ENG-BLOG] InfoQ 2026-07-03 |
| Over-limit free-only accounts | instances shut down until resized to 2/12; recreate above new limit may be impossible | [ENG-BLOG] InfoQ (quoting Oracle doc warning) |
| PAYG treatment of the cut | Oracle support emails reportedly said PAYG keeps 4/24 at no charge; **no public Oracle clarification** | [ENG-BLOG] InfoQ — UNVERIFIED |
| AMD micro | up to 2 × VM.Standard.E2.1.Micro (1/8 OCPU, 1 GB) | [VENDOR-DOC] |
| Block volume | 200 GB combined boot + block, home region only; 5 volume backups total | [VENDOR-DOC] |
| Object storage | free-only state: 20 GB combined (Std/IA/Archive) + 50k API req/month; paid/trial: 10 GB each tier | [VENDOR-DOC] |
| Outbound data | 10 TB / month | [VENDOR-DOC] |
| Networking | 2 VCNs (free-only tenancies), 1 flexible LB 10 Mbps, 1 NLB, 50 site-to-site IPSec; outbound TCP 25 blocked by default | [VENDOR-DOC] |
| Idle reclamation | Oracle MAY reclaim idle Always Free compute if over 7 days: CPU p95 < 20%, network < 20%, memory < 20% (memory test A1 only) | [VENDOR-DOC] |
| Account abandonment | accounts idle 30+ days may be deemed abandoned → suspension/termination eligible | [VENDOR-DOC] OCI Free Tier FAQ (UK mirror) |
| Does PAYG upgrade exempt reclamation? | **Not stated in any official page read.** resourceref speaks only of "idle Always Free compute instances"; FAQ says Always Free stays available after upgrade. Exemption is community folklore only. | UNVERIFIED |
| Inbound | not covered in pages read (security lists / NSG rules not fetched) | UNKNOWN |

Wake relevance: the VM itself is the always-on host. A host that is mostly idle waiting for pushes is the exact
profile the reclamation rule targets (all three thresholds low). An always-on relay/bus on this VM must either keep
utilisation above a threshold or the account must be on a footing Oracle confirms is exempt.

URLs: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm ;
https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/ ; https://www.oracle.com/uk/cloud/free/faq/

---

## 2. Claude Code (laptop peer; also cloud scheduled tasks)

### 2a. Hooks  [VENDOR-DOC] https://code.claude.com/docs/en/hooks
- 34 events listed incl. SessionStart, Setup, UserPromptSubmit, PreToolUse, PermissionRequest, PostToolUse,
  PostToolUseFailure, PostToolBatch, Notification, SubagentStart/Stop, TaskCreated/Completed, Stop, StopFailure,
  TeammateIdle, ConfigChange, CwdChanged, **FileChanged**, PreCompact/PostCompact, Elicitation, SessionEnd.
- Hook types: `command`, `http` (POSTs event JSON to a URL), `mcp_tool`, `prompt`, `agent` (experimental).
- Returns: exit 0 (+ optional JSON), exit 2 = block on blocking events, other = non-blocking error.
  JSON: `continue`, `stopReason`, `systemMessage`, `decision`/`reason`, `hookSpecificOutput`
  (`permissionDecision` allow/deny/ask/defer, `additionalContext` ≤10,000 chars).
- Stop hook `decision:"block"` + `reason` keeps Claude working (reason fed back).
- **Wake primitive:** `async: true` runs a hook in background; output arrives only on the next turn. **`asyncRewake: true`
  + exit 2 wakes Claude immediately even when the session is idle**; stderr shown as a system reminder.
- FileChanged watch paths are set from SessionStart output (`watchPaths`); FileChanged cannot block.
- Notification matchers incl. `permission_prompt` (~6 s wait) and `idle_prompt` (~60 s after finishing).
- Under `-p`, async hooks still running at teardown are killed (outcome `cancelled`).

### 2b. Headless `-p` / stream-json  [VENDOR-DOC] https://code.claude.com/docs/en/headless
- `--output-format text|json|stream-json`; `--input-format stream-json`; `--resume <id or .jsonl path>`, `--continue`.
- `json` output includes `session_id`, `total_cost_usd`; stream emits `system/init` (with `capabilities` array),
  `system/api_retry`, `result` messages; a task notification can follow a `result` and start another turn.
- `--bare` skips hooks/MCP/CLAUDE.md discovery and never reads OAuth (needs `ANTHROPIC_API_KEY`); docs say it will
  become default for `-p` in a future release. **Hooks do not run in bare mode.**
- `--permission-prompts none` (v2.1.259+) denies would-be prompts in unattended runs; `-p` starts in Manual mode (v2.1.302+).
- Run stays open for background work (background commands, subagents, Monitor watches, `/loop` wakeups) up to a
  10-minute idle cap (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`). Closing stdin+stdout with stream-json input can stop
  Monitor watches.
- SIGTERM → exit 143, in-progress turn left unfinished; SIGINT ends the turn cleanly.
- `--cloud <session-id> -p` queues a message into an existing cloud session and exits (a push-in into cloud sessions).
- Multi-message stdin in one process: the doc implies it (stream-json input with stdin held open) but does not spell
  out the per-message schema on this page → remains a test item (matches [LOCAL] §12.6 unknown).

### 2c. Channels — push into a RUNNING session  [VENDOR-DOC] https://code.claude.com/docs/en/channels.md ,
https://code.claude.com/docs/en/channels-reference.md
- A channel = local stdio MCP server declaring `capabilities.experimental['claude/channel']` and emitting
  `notifications/claude/channel` `{content, meta}`; arrives in context as a `<channel source=...>` tag.
- Two-way via a normal `reply` tool; optional permission relay (`claude/channel/permission`,
  `notifications/claude/channel/permission_request` → verdict `notifications/claude/channel/permission`).
- Webhook receiver example: local HTTP on 127.0.0.1:8788 forwarded to the session.
- No acks: notification resolves when written to transport; dropped silently if not registered. Events queue and
  batch onto the next turn.
- Events arrive only while the session is open; always-on requires a persistent/background process.
- Research preview; requires claude.ai or Console auth. Pro/Max/Ultra without an org opt in per session with `--channels`.
  Only allowlisted plugins (Telegram, Discord, iMessage, fakechat) register via `--channels`; custom channels need
  `--dangerously-load-development-channels`, which is **ignored under `-p` and the Agent SDK**.
- v2 MCP runtime does not register a channel server that negotiates MCP revision 2026-07-28 (per channels page).
- Docs warn an ungated channel is a prompt-injection vector; gate on sender identity.

### 2d. Cloud scheduled tasks (formerly "routines")  [VENDOR-DOC] https://code.claude.com/docs/en/routines.md
- Saved prompt + repos + connectors run on Anthropic cloud (laptop can be closed). Triggers: schedule (≥1 h cron),
  **API** (`POST https://api.anthropic.com/v1/claude_code/routines/<trig_id>/fire`, `Authorization: Bearer`,
  beta header `experimental-cc-routine-2026-04-01`, optional `text` body), GitHub events.
- `text` is delivered wrapped in a `<routine-fire-payload>` block labelled untrusted; the saved prompt must opt in to act on it.
- Limits: 100 scheduled runs/h/account; API fires 30/h per task and 100/h per account; no overage on these caps.
- Token scoped per task, shown once, revocable. claude.ai users only; not part of Platform API.
- Default cloud env has Limited network (allowlist) → a relay host must be allowlisted.

### 2e. MCP support  [VENDOR-DOC] https://code.claude.com/docs/en/mcp.md
- `list_changed` handled; MCP tasks extension supported from v2.1.304; v2 runtime speaks MCP 2026-07-28.
  No mention of `resources/subscribe` / `subscriptions/listen` consumption → UNKNOWN whether Claude Code acts on
  resource-update pushes.

Wake summary: push-in = channels (running interactive session), asyncRewake hook (running session),
`/fire` API (fresh cloud session), stdin stream-json (running headless process). Push-out = http hooks, Stop/Notification
hooks, channel reply tool, stream-json `result` lines.

---

## 3. Anthropic API prompt caching (cost model)  [VENDOR-DOC]
https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- TTL 5 min default (refreshed free on each hit, measured from request start); optional 1 h.
- Multipliers vs base input: 5-min write 1.25×, 1-h write 2×, read 0.1× (0.05× on Opus 5.5 / Sonnet 5.5; lower on
  some other models).
- Min cacheable: 512 tokens on current 5.x models (1,024–4,096 on older).
- ≤4 breakpoints; automatic caching (top-level `cache_control`) uses one slot and moves forward with the conversation.
- Prefix order tools → system → messages; a change invalidates that level and later. Tool definition changes
  invalidate everything; tool_choice, images, thinking config, effort changes invalidate messages.
- Implication: append-only context = cache-friendly; mutable early blocks or reordered tools = cache miss (B2).

---

## 4. Claude Duet  [VENDOR-DOC] https://www.claude.com/resources/articles/claude-duet
- Announced 2026-10-21 (research preview, waitlist; US Pro/Max/Ultra); Opus 5.5; own cloud VM + browser; works with
  app closed; checks connected accounts **every few hours** (cadence chosen to protect plan limits); morning brief.
- 6,000+ connectors/plugins from the Claude Marketplace; MCP not named.
- Approval gate before send / pay / sign / delete; securities trading and inter-account money movement blocked.
- **No API, webhook, external trigger, or inbound-message-starts-task is documented.** A secondary report
  ([ENG-BLOG] blockchain.news 2026-10-23) mentions "routines" while away, without trigger mechanics.
- Verdict: no official inbound wake channel for Duet. The only documented wake is its own few-hour poll of connected
  apps — so the closest push-in is indirect: put a message where a connector it checks will see it (e.g. Gmail/Slack),
  latency bounded by the check cadence. That is [INFERENCE] from the cadence statement, not a documented feature.

---

## 5. Grok Bot = Grok Build desktop (formerly Cursor) — Automations webhooks
Context: cursor.com docs now 302 to docs.grok.com/build; SpaceX acquired Cursor (Aug 2026) and renamed it Grok Build
([ENG-BLOG] The New Stack, 2026-12-01). This matches [LOCAL] §10.2 (*.cursor.sh endpoints in "Grok Bot desktop").

- [VENDOR-DOC] https://docs.grok.com/build/agents-window/cloud-agent/automations.md
  - Triggers: schedule/cron, GitHub/GitLab/Bitbucket Cloud, Slack, **Webhook**, Linear, Sentry, PagerDuty.
  - Webhook: `POST https://api2.cursor.sh/automations/webhook/<automationId>`, auth **`Authorization: Bearer <webhook API key>`**
    (service-account automations also accept team API key with `agent:*`/`admin:*`). Any JSON body; a string `context`
    field is passed to the agent with the prompt, other fields as payload. 200 returns `backgroundComposerId`.
  - **Runs as background cloud agents** (or self-hosted pool workers) — not inside the local desktop chat session.
  - Persistence: per-automation `MEMORIES.md` carried across runs (doc warns untrusted input can plant memories).
  - Tools: PR create/comment, Slack send/read, MCP servers, computer use.
- [FUNC-DOC] vendor forum (staff reply 2026-09-16) https://forum.cursor.com/t/automation-webhook-returns-http-400-while-scheduled-trigger-works/171792
  — confirms Bearer header + JSON `{"context": ...}`; a trailing newline in the secret broke the request (HTTP/2 header split).
- [VENDOR-DOC] https://docs.grok.com/build/agents-window/cloud-agent/api/webhooks.md — outbound: cloud agent
  `statusChange` (ERROR/FINISHED) POSTed with `X-Webhook-Signature: sha256=<hmac>`; retries on error.
- xAI Grok desktop docs beyond these pages: not found/not read → UNKNOWN. Local-exec-daemon shell-out remains [LOCAL].

This resolves [LOCAL] §15 gate 7 / §17.2 (key transport = Bearer header) **on paper**; a live 2xx is still required.

---

## 6. Meta Muse (Cipher's platform)
- [VENDOR-DOC] https://about.fb.com/news/2026/09/introducing-muse-personal-ai-agent/ (2026-09-08): per-user
  "Muse Secure VM" with its own browser; keeps working after app closes and returns when something changes or needs
  approval; reachable via Muse app or WhatsApp. **Network egress requires approval by a separate Sentinel agent.**
  No developer API, hooks, webhooks or MCP mentioned.
- [ENG-BLOG] DataCamp tutorial: reminders/scheduled tasks visible under "Upcoming"; no cron/hook mechanism described.
- [ENG-BLOG] Tailscale blog 2026-09-30 https://tailscale.com/blog/meta-muse-ai-agent-tailscale : Muse can join a tailnet
  as its own node; **outbound connections only**; first connection to a device prompts Allow/Deny with standing or one-time grant.
- Official docs for hooks (`hooks.dry_run`), Monitor tool, cron (`a2a-inbox-poll`) cited in [LOCAL]: **none found** →
  these are LOCAL claims only. Sentinel per-connection vs persistent grant semantics: UNKNOWN (safety post blocked).

---

## 7. OpenAI Codex CLI; Gemini CLI / Antigravity (agy)
Codex (docs now redirect developers.openai.com → learn.chatgpt.com):
- [VENDOR-DOC] app-server https://learn.chatgpt.com/docs/app-server.md — JSON-RPC 2.0; transports stdio (default),
  `--listen ws://IP:PORT` (**experimental/unsupported**), unix socket. Non-loopback ws allows unauthenticated
  connections by default during rollout; configure `--ws-token-file` or `--ws-shared-secret-file` (Bearer at handshake).
  Methods `thread/start|resume|fork|...`, `turn/start`, **`turn/steer`** (inject into active turn), `turn/interrupt`.
  Server notifications `turn/started`, `turn/completed`, `item/*`. Threads persist as JSONL rollouts; thread unloads
  60 s after last subscriber leaves.
- [VENDOR-DOC] CLI reference https://learn.chatgpt.com/docs/developer-commands.md?surface=cli — `exec` (`--json`
  JSONL events, `resume`); **`mcp-server` has been removed** (use app-server); `cloud exec|list`. No scheduler subcommand.
- [VENDOR-DOC] config-advanced https://learn.chatgpt.com/docs/config-file/config-advanced.md — `notify` runs a program
  on `agent-turn-complete` only (JSON: thread-id, turn-id, cwd, last-assistant-message).
- [VENDOR-DOC] hooks https://learn.chatgpt.com/docs/hooks.md — events PreToolUse, PermissionRequest, PostToolUse,
  Pre/PostCompact, UserPromptSubmit, SubagentStart/Stop, Stop (block = continue), SessionStart, SessionEnd,
  Interrupt, Pre/PostModelRequest. Types command, mcp_tool. **No hook starts a turn in an idle session.**
Gemini / Antigravity:
- [VENDOR-DOC] https://geminicli.com/docs/cli/headless.md — `-p`, `--output-format json|stream-json` (init, message,
  tool_use, tool_result, error, result); exit codes 0/1/42/53.
- [VENDOR-DOC] https://antigravity.google/docs/cli/headless — `agy -p`; `--input-format stream-json` keeps one process
  open for multiple prompts; `--conversation <id>` resume; unattended runs deny un-approved actions and exit 0.
  Hooks, MCP, `/schedule`, Remote Agents exist as separate pages — not read → UNKNOWN details.

---

## 8. Infrastructure building blocks
- Tailscale Funnel [VENDOR-DOC] https://tailscale.com/docs/features/tailscale-funnel.md — beta, all plans; public
  internet → relay → TLS terminated on device; ports 443/8443/10000 only; needs MagicDNS, HTTPS certs, `funnel` nodeAttr;
  non-configurable bandwidth limits.
- Tailscale Serve [VENDOR-DOC] https://tailscale.com/docs/features/tailscale-serve.md — tailnet-only; access rules
  apply; injects `Tailscale-User-Login/Name/Profile-Pic` (stripped from clients; absent for tagged devices); a port is
  Serve or Funnel, last command wins.
- ntfy [FUNC-DOC] https://docs.ntfy.sh/install/ , /config/ , /subscribe/api/ — static binary incl. arm64; subscribe via
  `/json`, `/sse`, `/raw`, `/ws` with keepalives; `since=` (duration, timestamp, message ID, all) and `poll=1` replay;
  cache is in-memory 12 h by default, lost on restart unless `cache-file` (SQLite) set; `auth-default-access: deny-all`
  recommended; tokens grant full account access (no per-topic token scope); default rate limits (burst 60, 1 req/5 s refill, 30 subs/visitor).
- strfry [FUNC-DOC] https://github.com/hoytech/strfry (README + docs/plugins.md; stored copies 2026-10) — LMDB; `OK`
  only after commit; NIP-42 needs `relay.auth.serviceUrl`; write-policy plugin = long-running stdin/stdout JSON-lines
  process returning accept/reject/shadowReject, sees `authed` pubkey after AUTH; pubkey whitelist example; negentropy
  sync; `export` JSONL / `import` with signature verify; `compact`; binds localhost:7777 by default.
- NATS JetStream [VENDOR-DOC] https://docs.nats.io/learn/deployment/sizing-and-resources — no minimum figures; defaults
  `max_memory_store` 75% RAM and `max_file_store` 75% disk unless pinned; max_payload 1 MiB.
- SQLite FTS5 [VENDOR-DOC] https://www.sqlite.org/fts5.html — unicode61/porter/trigram tokenizers; bm25 (lower = better);
  external-content tables kept in sync by triggers (append-only log ⇒ only the insert trigger is needed —
  [INFERENCE]); phrase + NEAR queries; highlight/snippet; prefix indexes.
- Litestream [FUNC-DOC] https://litestream.io/how-it-works/ — async WAL shipping as TXID-ordered LTX files; takes over
  checkpointing (one Litestream per DB, no other checkpointer); snapshots daily, retention 24 h default; PITR by TXID/
  timestamp at whole-file granularity; un-synced recent writes can be lost (RPO not quantified).

---

## 9. MCP specification (push primitives)
- [SPEC] 2025-11-25 https://modelcontextprotocol.io/specification/2025-11-25/server/resources — `resources.subscribe`
  capability; `resources/subscribe {uri}` → `notifications/resources/updated {uri}` (URI only; client re-reads);
  `notifications/resources/list_changed`. Changelog adds experimental **tasks** (SEP-1686), SSE polling (SEP-1699).
- [SPEC] **2026-07-28 (current)** https://modelcontextprotocol.io/specification/2026-07-28/changelog.md and
  .../basic/transports/streamable-http.md:
  - Stateless: no `initialize` handshake, no `Mcp-Session-Id` (SEP-2567/2575); `server/discover` added.
  - **GET stream and `resources/subscribe`/`unsubscribe` removed**, replaced by `subscriptions/listen` — one
    long-lived POST whose SSE response carries opted-in change notifications (`resourceSubscriptions`, list changes),
    tagged with a subscription id; keep-alive comments encouraged.
  - **No SSE resumability** (`Last-Event-ID` removed): a broken stream loses in-flight messages; client must re-issue.
  - Server→client requests replaced by MRTR (`InputRequiredResult`, SEP-2322).
  - Tasks moved to extension `io.modelcontextprotocol/tasks` (poll `tasks/get`, `tasks/update`; SEP-2663).
  - `tools/list` SHOULD be deterministic to help LLM prompt-cache hit rates; list results carry `ttlMs`/`cacheScope`.
- [VENDOR-DOC] Anthropic post 2026-07-28 (fr locale): Claude support "rolling out"; no per-product detail.

---

## 10. Wake matrix (agent → inbound wake → outbound → verified?)

| Agent | Inbound wake primitive (push in) | Outbound primitive (push out) | Verified? |
|---|---|---|---|
| Cipher (Meta Muse) | Muse app / WhatsApp chat (vendor); "returns when something changes" (no mechanism). Hooks, Monitor, cron = [LOCAL] only | Egress via Sentinel-approved network; tailnet node, outbound-only | Inbound: **LOCAL claim only** (no official hook/webhook doc). Outbound: **VERIFIED from doc** (Sentinel gate; Tailscale blog) |
| Grok Bot (Grok Build desktop, ex-Cursor) | Automations webhook `POST api2.cursor.sh/automations/webhook/{id}` + Bearer webhook key, `context` field — wakes a **cloud background agent**, not the desktop session | Cloud agent `statusChange` webhook (HMAC-SHA256); Slack send; PR; local-exec-daemon shell-out [LOCAL] | Webhook in + statusChange out: **VERIFIED from doc**; waking the local desktop bot: **UNKNOWN**; shell-out: **LOCAL claim only** |
| Claude Code (laptop) | Channels `notifications/claude/channel` into a running session (preview; custom channels need dev flag, ignored under `-p`); `asyncRewake` hook exit 2 wakes idle session; stream-json stdin to a live `-p` process | `http` hooks; Stop/Notification hooks; channel `reply` tool; stream-json `result` lines | **VERIFIED from doc** (channels, asyncRewake, stream-json output); multi-message stdin: **UNKNOWN** (test) |
| Claude Code cloud scheduled task | `POST .../routines/{trig}/fire` Bearer + `text` (wrapped as untrusted); cron ≥1 h; GitHub events | Connectors (Slack etc.), PRs, session URL | **VERIFIED from doc** (research preview, beta header) |
| Codex CLI | app-server `turn/start` / `turn/steer` over stdio, unix socket or experimental ws (auth must be configured) | `notify` on agent-turn-complete; app-server `turn/completed` notifications; hooks | **VERIFIED from doc**; `codex mcp-server`: **REMOVED** per docs |
| Gemini / Antigravity (`agy`) | `agy -p --input-format stream-json` long-lived process; no push trigger documented | stream-json events (`result`) | Headless: **VERIFIED from doc**; hooks/remote agents/schedule: **UNKNOWN** (not read) |
| ChatGPT (Astra/Sol) / Vertex | none found | none found | **UNKNOWN** (no docs read) |
| Claude Duet | none documented; self-polls connected apps every few hours | Connectors (Gmail, Slack...) behind approval | No inbound trigger: **VERIFIED absence in launch post**; indirect via connector mailbox: **[INFERENCE]** |
| Always-on VM (OCI A1) | n/a (host) — can run strfry/ntfy/NATS/MCP server; inbound rules not checked | 10 TB/mo egress; port 25 blocked | Limits **VERIFIED from doc**; PAYG reclamation exemption **UNVERIFIED** |
