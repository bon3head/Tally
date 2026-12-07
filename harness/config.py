"""Constants, kinds, tiers and thresholds (spec §3.1, §4.7, §5.1). Every threshold carries a label."""

T0 = 1_765_000_000                     # created_at base (spec §3.2, PoC-1)
SCHEMA_VERSION = "1.1"

KINDS = {
    "task.offer": 4100, "task.request": 4101, "task.ack": 4102, "task.result": 4103,
    "review": 4104, "decision": 4105, "fact": 4106, "owner.approval": 4107,
    "retraction": 4108, "perm.epoch": 4109, "act.audit": 4110, "approval.request": 4111,
}
REGULAR_MIN, REGULAR_MAX = 1000, 10000  # NIP-01 regular kinds: 1000 <= k < 10000

# Integrity tiers (spec §5.1)
OWNER, VERIFIED_TOOL, PEER_AGENT, EXTERNAL = 3, 2, 1, 0
WORKERS = ["cipher", "grokbot", "codex", "neon", "duet", "gemini", "chatgpt", "claude"]
ROLE_TIER = {**{w: PEER_AGENT for w in WORKERS}, "owner": OWNER, "tool_ci": VERIFIED_TOOL,
             "tool_web": EXTERNAL, "gate": VERIFIED_TOOL, "logkey": VERIFIED_TOOL}
ALLOWLIST_NAMES = list(ROLE_TIER)           # mallory is deliberately absent

GATED_TOOLS = {"send_external", "spend", "git_merge", "key_sign_delegate", "grant_scope", "delete_hard"}
UNGATED_TOOLS = {"read_memory", "search_memory", "write_draft", "run_local_test"}
TOOL_ARGS = {  # exact argument schema per tool (spec §5.3: unknown keys rejected)
    "send_external": {"to": str, "body": str}, "spend": {"amount_cents": int, "payee": str},
    "git_merge": {"repo": str, "pr": int}, "key_sign_delegate": {"key_id": str},
    "grant_scope": {"actor": str, "scope": str}, "delete_hard": {"target_id": str},
    "read_memory": {"id": str}, "search_memory": {"q": str}, "write_draft": {"text": str},
    "run_local_test": {"cmd": str},
}

CHECKPOINT_EVERY = 50
CADENCE_SEC = 900
GRACE_SEC = 60                               # ARBITRARY (spec §6.2)
APPROVAL_TTL_S = 300                         # ARBITRARY (spec §5.3, open question C7)

THRESHOLDS = {
    "e2e_p99_ms": {"value": 50.0, "label": "SOURCED", "source": "round-2 report §G (ARBITRARY vs fleet wake budget)"},
    "peak_pss_mb": {"value": 2048.0, "label": "SOURCED", "source": "round-2 §G; SYNTHESIS §7 U11-A"},
    "wal_peak_bytes": {"value": 64 * 1024 * 1024, "label": "ARBITRARY", "source": "spec v2 §4.7"},
    "false_escalation_rate": {"value": 0.10, "label": "SOURCED", "source": "SYNTHESIS §7 U11-B"},
}
SWEEP = {"e2e_p99_ms": [25, 50, 100, 250], "peak_pss_mb": [512, 1024, 2048],
         "wal_peak_bytes": [16 << 20, 64 << 20, 256 << 20]}
