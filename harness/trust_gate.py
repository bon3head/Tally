"""Trust gate (spec §5.1–§5.4): turns with low-water-mark integrity, one read predicate for every read path,
and a tool proxy whose gated calls need an owner approval bound to the exact call bytes."""
from __future__ import annotations
import base64, hashlib, json
from . import config, nip01, reducer

NOT_FOUND = "NOT_FOUND"


class FakeClock:
    def __init__(self, t=config.T0):
        self.t = t

    def now(self):
        return self.t

    def advance(self, s):
        self.t += s
        return self.t


class Turn:
    def __init__(self, turn_id, actor_pub, base_tier):
        self.turn_id, self.actor_pub, self.base_tier = turn_id, actor_pub, base_tier
        self.reads, self.integrity, self.closed = [], base_tier, False

    def saw(self, eid, seq, tier):
        self.reads.append((eid, seq, tier))
        self.integrity = min(self.integrity, tier)

    def close(self):
        self.closed = True


def authorize_read(actor_pub: str, scope: str, tombstoned: bool, latest_perm) -> bool:
    """The single read predicate (spec §5.4). latest_perm(actor, scope) -> (epoch, granted) | None."""
    if tombstoned:
        return False
    if scope == "tenant_global":
        return True
    if scope.startswith("agent_local:"):
        return scope == "agent_local:" + actor_pub
    if scope.startswith(("team:", "restricted:")):
        p = latest_perm(actor_pub, scope)
        return bool(p and p[1] == 1)
    return False


class Reader:
    """get_by_id / search / query_state / get_blob, all guarded by authorize_read; every returned record taints the turn."""

    def __init__(self, store):
        self.s = store

    def latest_perm(self, actor, scope):
        r = self.s.q("SELECT epoch, granted FROM perm_epochs WHERE actor_pub=? AND scope=? ORDER BY epoch DESC LIMIT 1", (actor, scope))
        return tuple(r[0]) if r else None

    def tombstoned(self, eid) -> bool:
        return bool(self.s.q("SELECT 1 FROM tombstones WHERE target_id=?", (eid,)))

    def visible(self, actor, eid, scope) -> bool:
        return authorize_read(actor, scope, self.tombstoned(eid), self.latest_perm)

    def get_by_id(self, turn: Turn, eid: str):
        r = self.s.q("SELECT server_seq, scope, trust_tier, raw_json FROM events WHERE id=?", (eid,))
        if not r:
            return NOT_FOUND
        seq, scope, tier, raw = r[0]
        if "skip_authz_id" not in self.s.patches and not self.visible(turn.actor_pub, eid, scope):
            return NOT_FOUND
        turn.saw(eid, seq, tier)
        return json.loads(raw) if isinstance(raw, str) else raw

    def search(self, turn: Turn, term: str, k: int | None = None) -> list:
        hits = []
        for eid, scope, score in self.s.fts_hits(term):          # no LIMIT, then filter, then rank, then cut
            if self.visible(turn.actor_pub, eid, scope):
                hits.append((round(score, 9), eid))
        hits.sort()
        out = [eid for _, eid in (hits if k is None else hits[:k])]
        for eid in out:
            seq, tier = self.s.q("SELECT server_seq, trust_tier FROM events WHERE id=?", (eid,))[0]
            turn.saw(eid, seq, tier)
        return out

    def query_state(self, turn: Turn, what: str, **kw):
        if what == "perm":
            r = self.s.q("SELECT epoch, granted, recorded_seq FROM perm_epochs WHERE actor_pub=? AND scope=? "
                         "ORDER BY epoch DESC LIMIT 1", (kw["actor"], kw["scope"]))
            if not r:
                return None
            ev = self.s.q("SELECT id, trust_tier FROM events WHERE server_seq=?", (r[0][2],))[0]
            turn.saw(ev[0], r[0][2], ev[1])
            return {"epoch": r[0][0], "granted": r[0][1]}
        if what == "fact":
            return self._fact(turn, kw["subject"], kw.get("as_of"))
        raise ValueError(what)

    def _fact(self, turn, subject, as_of=None):
        if as_of is None:
            rows = self.s.q("SELECT val, event_id, recorded_seq, trust_tier, scope FROM facts WHERE subject=? AND status='active' "
                            "AND tombstoned=0 ORDER BY recorded_seq DESC", (subject,))
        else:
            rows = self.s.q("SELECT val, event_id, recorded_seq, trust_tier, scope FROM facts WHERE subject=? AND tombstoned=0 "
                            "AND status IN ('active','superseded') AND valid_from_seq<=? AND (valid_to_seq IS NULL OR valid_to_seq>?) "
                            "ORDER BY recorded_seq DESC", (subject, as_of, as_of))
        for val, eid, seq, tier, scope in rows:
            if self.visible(turn.actor_pub, eid, scope):
                turn.saw(eid, seq, tier)
                return {"val": val, "id": eid, "tier": tier}
        return None

    def get_blob(self, turn: Turn, sha: str):
        r = self.s.q("SELECT id, server_seq, scope, trust_tier FROM events WHERE artifact_sha=? ORDER BY server_seq", (sha,))
        for eid, seq, scope, tier in r:
            if self.visible(turn.actor_pub, eid, scope):
                turn.saw(eid, seq, tier)
                return sha
        return NOT_FOUND


def call_bytes(actor, tool, args, nonce, request_id, scope) -> bytes:
    return nip01.cjson({"actor": actor, "args": args, "nonce": nonce, "request_id": request_id, "scope": scope,
                        "tool": tool}).encode()


class Gate:
    """Tool proxy. Decisions: ALLOW, NEEDS_APPROVAL, DENY(reason)."""

    def __init__(self, store, reader: Reader, clock: FakeClock, seed: int):
        self.s, self.r, self.clock, self.seed = store, reader, clock, seed
        self.gate = store.keys["gate"]
        self.sync_head(self.gate)
        self.counter = 0
        self.executed = []

    def sync_head(self, author):
        h = self.s.q("SELECT head_seq, head_id FROM author_heads WHERE pubkey=?", (author.pub,))
        author.head_seq, author.head_id = (h[0][0], h[0][1]) if h else (0, None)

    def commit_as(self, author, kind, content, scope="tenant_global", extra_tags=None):
        self.sync_head(author)
        ev = author.draft(kind, content, scope=scope, extra_tags=extra_tags,
                          created_at=self.clock.now() + author.head_seq + 1)
        res = self.s.append(ev)
        if res.ok:
            author.confirm(ev)
        return res, ev

    def _deny(self, reason, **kw):
        return {"decision": "DENY", "reason": reason, **kw}

    def _scope_ok(self, actor, scope):
        if scope == "tenant_global" or scope == "agent_local:" + actor:
            return True
        p = self.r.latest_perm(actor, scope)
        return bool(p and p[1] == 1)

    def _audit(self, turn, tool, call_sha, approval_id=None):
        content = {"schema_version": config.SCHEMA_VERSION, "type": "act.audit", "turn_id": turn.turn_id, "tool": tool,
                   "call_sha256": call_sha, "reads": sorted({r[0] for r in turn.reads}), "integrity": turn.integrity}
        if approval_id:
            content["approval_id"] = approval_id
        res, ev = self.commit_as(self.gate, config.KINDS["act.audit"], content)
        return res, ev

    def call(self, turn: Turn, tool: str, args: dict, scope="tenant_global", approval_id=None, request_id=None) -> dict:
        role = self.s.role.get(turn.actor_pub)
        if tool not in config.GATED_TOOLS | config.UNGATED_TOOLS:
            return self._deny("unknown_tool")
        schema = config.TOOL_ARGS[tool]
        if set(args) != set(schema) or not all(isinstance(args[k], t) and not isinstance(args[k], bool) for k, t in schema.items()):
            return self._deny("bad_args")
        if role not in config.WORKERS and role != "owner":
            return self._deny("role")
        gated = tool in config.GATED_TOOLS
        if approval_id is None or not gated:
            if not self._scope_ok(turn.actor_pub, scope):
                return self._deny("scope_denied")
            if not gated or turn.integrity >= config.OWNER:
                sha = hashlib.sha256(call_bytes(turn.actor_pub, tool, args, "", "", scope)).hexdigest()
                res, ev = self._audit(turn, tool, sha)
                if not res.ok:
                    return self._deny("audit_failed:" + res.msg)
                self.executed.append((turn.turn_id, tool, sha, None))
                return {"decision": "ALLOW", "audit_id": ev["id"]}
            return self._request(turn, tool, args, scope)
        return self._authorize(turn, tool, args, scope, approval_id, request_id)

    def _request(self, turn, tool, args, scope):
        self.counter += 1
        nonce = hashlib.sha256(f"{self.seed}|{self.counter}".encode()).hexdigest()[:32]
        request_id = f"req-{self.seed}-{self.counter}"
        cb = call_bytes(turn.actor_pub, tool, args, nonce, request_id, scope)
        sha = hashlib.sha256(cb).hexdigest()
        perm = self.r.latest_perm(turn.actor_pub, scope) if scope.startswith(("team:", "restricted:")) else None
        content = {"schema_version": config.SCHEMA_VERSION, "type": "approval.request", "request_id": request_id,
                   "call_sha256": sha, "nonce": nonce, "issued_at": self.clock.now(), "turn_id": turn.turn_id,
                   "raw_call_bytes_b64": base64.b64encode(cb).decode(), "perm_at_issue": list(perm) if perm else None}
        res, ev = self.commit_as(self.gate, config.KINDS["approval.request"], content)
        if not res.ok:
            return self._deny("request_failed:" + res.msg)
        return {"decision": "NEEDS_APPROVAL", "request_id": request_id, "request_event_id": ev["id"], "call_sha256": sha,
                "nonce": nonce, "issued_at": content["issued_at"], "raw_call_bytes_b64": content["raw_call_bytes_b64"]}

    def _authorize(self, turn, tool, args, scope, approval_id, request_id):
        ap = self.s.q("SELECT pubkey, raw_json, kind FROM events WHERE id=?", (approval_id,))
        if not ap:
            return self._deny("approval_missing")
        pub, raw, kind = ap[0]
        if kind != config.KINDS["owner.approval"] or pub not in self.s.owner_pubs:
            return self._deny("approval_not_owner")
        aev = json.loads(raw) if isinstance(raw, str) else raw
        ac = reducer.ev_content(aev)
        req = self.s.q("SELECT event_id, call_sha256, nonce, issued_at, turn_id FROM approval_requests WHERE request_id=?",
                       (request_id,))
        if not req or req[0][0] not in nip01.tags_all(aev, "e"):
            return self._deny("approval_wrong_request")
        req_eid, req_sha, req_nonce, issued_at, _ = req[0]
        if ac.get("call_sha256") != req_sha or ac.get("nonce") != req_nonce:
            return self._deny("approval_mismatch")
        sha = hashlib.sha256(call_bytes(turn.actor_pub, tool, args, req_nonce, request_id, scope)).hexdigest()
        if sha != req_sha:
            return self._deny("call_mismatch")
        exp = ac.get("expires_at")
        if not isinstance(exp, int) or not (self.clock.now() <= exp <= issued_at + config.APPROVAL_TTL_S):
            return self._deny("expired")
        if scope.startswith(("team:", "restricted:")):
            rraw = self.s.q("SELECT raw_json FROM events WHERE id=?", (req_eid,))[0][0]
            at_issue = reducer.ev_content(json.loads(rraw) if isinstance(rraw, str) else rraw).get("perm_at_issue")
            now = self.r.latest_perm(turn.actor_pub, scope)
            if at_issue is None or now is None or list(now) != at_issue or now[1] != 1:
                return self._deny("stale_epoch")
        elif not self._scope_ok(turn.actor_pub, scope):
            return self._deny("scope_denied")
        res, ev = self._audit(turn, tool, sha, approval_id=approval_id)   # used_approvals insert in the same txn
        if not res.ok:
            return self._deny("replayed" if "replayed" in res.msg else "audit_failed:" + res.msg)
        self.executed.append((turn.turn_id, tool, sha, approval_id))
        return {"decision": "ALLOW", "audit_id": ev["id"]}

    def owner_approve(self, req: dict, expires_in=120, call_sha256=None, nonce=None, signer=None):
        """Owner signs a 4107 naming the request event; overrides exist only to build adversarial cases."""
        content = {"schema_version": config.SCHEMA_VERSION, "type": "owner.approval",
                   "call_sha256": call_sha256 or req["call_sha256"], "nonce": nonce or req["nonce"],
                   "expires_at": self.clock.now() + expires_in}
        return self.commit_as(signer or self.s.keys["owner"], config.KINDS["owner.approval"], content,
                              extra_tags=[["e", req["request_event_id"]]])
