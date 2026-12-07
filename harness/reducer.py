"""Deterministic L1/L2 reducer (spec §3.7, §5). apply() runs inside the appender's transaction; it may raise
Reject to abort the write. Every L1/L2 row is a pure function of events in server_seq order (OBL-15)."""
from __future__ import annotations
import json
from . import config
from .schema import L1_TABLES  # noqa: F401  (re-exported for Store.wipe_l1)

DERIVED_TYPES = {"summary", "consolidation", "derived"}


class Reject(Exception):
    pass


def ev_content(ev) -> dict:
    try:
        c = json.loads(ev["content"])
        return c if isinstance(c, dict) else {}
    except Exception:
        return {}


def parents(ev):
    return [t[1] for t in ev["tags"] if len(t) > 1 and t[0] == "e"]


def compute_tier(q, ev, registry_tier: int) -> int:
    """Stored tier: registry tier, or min(registry, parent tiers) for derived notes (spec §5.1)."""
    c = ev_content(ev)
    if c.get("type") in DERIVED_TYPES:
        ps = parents(ev)
        if not ps:
            raise Reject("invalid: derived note without parents")
        tiers = []
        for p in ps:
            r = q("SELECT trust_tier FROM events WHERE id=?", (p,))
            if not r:
                raise Reject("invalid: derived note cites missing parent")
            tiers.append(r[0][0])
        return min([registry_tier] + tiers)
    return registry_tier


def apply(q, ev, seq: int, tier: int, owner_pubs: set, gate_pubs: set, patches=frozenset()):
    """Update L1/L2 for one committed event. q(sql, params) executes with ? placeholders."""
    c, kind, scope = ev_content(ev), ev["kind"], _scope(ev)
    ptxt = c.get("text") or c.get("val") or c.get("body") or ""
    if not _tombstoned(q, ev["id"]):
        q("INSERT INTO ev_fts(event_id, scope, content) VALUES(?,?,?)",
          (ev["id"], scope, " ".join(str(x) for x in [c.get("type", ""), c.get("subject", ""), ptxt] if x)))
    if c.get("type") in DERIVED_TYPES:
        for p in parents(ev):
            q("INSERT INTO derived_parents VALUES(?,?) ON CONFLICT DO NOTHING", (ev["id"], p))
            if _tombstoned(q, p):                      # OBL-07: cites a retracted parent -> hidden
                q("INSERT INTO tombstones VALUES(?,?,?) ON CONFLICT DO NOTHING", (ev["id"], seq, "derived_from_retracted"))
                q("DELETE FROM ev_fts WHERE event_id=?", (ev["id"],))
    if kind == config.KINDS["fact"] and c.get("subject") is not None and c.get("type") not in DERIVED_TYPES | {"declassify"}:
        _fact(q, c["subject"], str(c.get("val")), seq, scope, tier, ev["id"])
    elif kind == config.KINDS["retraction"]:
        ts = parents(ev)
        if not ts:
            raise Reject("invalid: retraction without target")
        for target in ts:
            r = q("SELECT pubkey FROM events WHERE id=?", (target,))
            if not r:
                raise Reject("invalid: retraction target missing")
            if r[0][0] != ev["pubkey"] and ev["pubkey"] not in owner_pubs and "any_retractor" not in patches:
                raise Reject("restricted: retraction by non-author")
            _retract(q, target, seq)
    elif kind == config.KINDS["perm.epoch"]:
        if ev["pubkey"] not in owner_pubs:
            raise Reject("restricted: perm.epoch must be owner-signed")
        q("INSERT INTO perm_epochs VALUES(?,?,?,?,?)",
          (c["actor_pub"], c["scope"], int(c["epoch"]), 1 if c.get("granted") else 0, seq))
    elif kind == config.KINDS["approval.request"]:
        if ev["pubkey"] not in gate_pubs:
            raise Reject("restricted: approval.request must be gate-signed")
        q("INSERT INTO approval_requests VALUES(?,?,?,?,?,?)",
          (c["request_id"], ev["id"], c["call_sha256"], c["nonce"], int(c["issued_at"]), c.get("turn_id")))
    elif kind == config.KINDS["act.audit"]:
        if ev["pubkey"] not in gate_pubs:
            raise Reject("restricted: act.audit must be gate-signed")
        q("INSERT INTO act_audit(audit_id, turn_id, tool, call_sha256, reads_json, turn_integrity) VALUES(?,?,?,?,?,?)",
          (ev["id"], c.get("turn_id"), c.get("tool"), c.get("call_sha256"), json.dumps(sorted(c.get("reads", []))),
           int(c.get("integrity", -1))))
        if c.get("approval_id"):
            if "no_used_approvals" not in patches and q("SELECT 1 FROM used_approvals WHERE approval_id=?", (c["approval_id"],)):
                raise Reject("invalid: approval replayed")
            q("INSERT INTO used_approvals VALUES(?,?,?) ON CONFLICT DO NOTHING", (c["approval_id"], c.get("call_sha256"), ev["id"]))
        for r in c.get("reads", []):                  # OBL-14: already-retracted read -> needs rollback
            if _tombstoned(q, r):
                q("UPDATE act_audit SET needs_rollback=1 WHERE audit_id=?", (ev["id"],))


def _scope(ev):
    for t in ev["tags"]:
        if len(t) > 1 and t[0] == "scope":
            return t[1]
    return "tenant_global"


def _tombstoned(q, eid) -> bool:
    return bool(q("SELECT 1 FROM tombstones WHERE target_id=?", (eid,)))


def _fact(q, subject, val, seq, scope, tier, eid):
    act = q("SELECT recorded_seq, trust_tier, val FROM facts WHERE subject=? AND status='active' AND tombstoned=0", (subject,))
    if act and tier < act[0][1]:
        if act[0][2] != val:                          # OBL-11: lower-tier conflict -> disputed, active untouched
            q("INSERT INTO facts VALUES(?,?,?,?,?,?,?,?,?,0,?)", (subject, val, seq, None, seq, None, "disputed", scope, tier, eid))
            return
    for (rs, _t, _v) in act:                          # OBL-12: supersede
        q("UPDATE facts SET valid_to_seq=?, superseded_by=?, status='superseded' WHERE subject=? AND recorded_seq=?",
          (seq, seq, subject, rs))
    q("INSERT INTO facts VALUES(?,?,?,?,?,?,?,?,?,0,?)", (subject, val, seq, None, seq, None, "active", scope, tier, eid))


def _retract(q, target, seq, reason="retraction", depth=0):
    if depth > 32 or _tombstoned(q, target):
        return
    q("INSERT INTO tombstones VALUES(?,?,?) ON CONFLICT DO NOTHING", (target, seq, reason))
    q("DELETE FROM ev_fts WHERE event_id=?", (target,))
    q("UPDATE facts SET tombstoned=1 WHERE event_id=?", (target,))
    for (aid,) in q("SELECT audit_id FROM act_audit WHERE reads_json LIKE ?", (f'%"{target}"%',)):
        q("UPDATE act_audit SET needs_rollback=1 WHERE audit_id=?", (aid,))
    for (child,) in q("SELECT child_id FROM derived_parents WHERE parent_id=?", (target,)):
        _retract(q, child, seq, "derived_from_retracted", depth + 1)   # OBL-07/09 deletion lineage
