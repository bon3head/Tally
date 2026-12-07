"""PoC-5 minimal private Nostr-subset relay: ONE SQLite store that is both the memory
ledger and the message bus. NIP-01 EVENT/REQ/EOSE/CLOSE with a held-open
subscription, deny-by-default author allowlist (stands in for NIP-42 auth + strfry
write policy). Not production: for production the lanes point at strfry.
Run standalone: python3 relay.py <db> <port> <allow_pubkeys_csv>
"""
import asyncio, json, sqlite3, sys
import websockets
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "poc1_ledger"))
from fleetlog import verify_event

class Relay:
    def __init__(self, db, allow):
        self.db = sqlite3.connect(db)
        self.db.execute("create table if not exists ev(id text primary key, pubkey, kind int, created_at int, raw)")
        self.db.execute("create table if not exists tag(id, k, v)")
        self.db.execute("create index if not exists tkv on tag(k, v)")
        self.allow, self.subs = set(allow), {}

    def match(self, ev, f):
        if "ids" in f and ev["id"] not in f["ids"]: return False
        if "authors" in f and ev["pubkey"] not in f["authors"]: return False
        if "kinds" in f and ev["kind"] not in f["kinds"]: return False
        if "since" in f and ev["created_at"] < f["since"]: return False
        if "until" in f and ev["created_at"] > f["until"]: return False
        for k, vals in f.items():
            if k.startswith("#") and not any(t[0] == k[1:] and t[1] in vals for t in ev["tags"] if len(t) > 1):
                return False
        return True

    def query(self, f):
        rows = self.db.execute("select raw from ev order by created_at desc, id").fetchall()
        out = [e for e in (json.loads(r[0]) for r in rows) if self.match(e, f)]
        return out[: f.get("limit", len(out))]

    async def handle(self, ws):
        mine = {}
        try:
            async for msg in ws:
                m = json.loads(msg)
                if m[0] == "EVENT":
                    ev = m[1]; ok, why = verify_event(ev)
                    if ok and ev["pubkey"] not in self.allow: ok, why = False, "restricted: author not allowlisted"
                    if ok:
                        try:
                            self.db.execute("insert into ev values(?,?,?,?,?)", (ev["id"], ev["pubkey"], ev["kind"], ev["created_at"], json.dumps(ev)))
                            self.db.executemany("insert into tag values(?,?,?)", [(ev["id"], t[0], t[1]) for t in ev["tags"] if len(t) > 1])
                            self.db.commit(); why = ""
                        except sqlite3.IntegrityError:
                            why = "duplicate: already have this event"
                        for (w, sid), fs in list(self.subs.items()):
                            if any(self.match(ev, f) for f in fs):
                                await w.send(json.dumps(["EVENT", sid, ev]))
                    await ws.send(json.dumps(["OK", ev["id"], ok, why if not ok or why else ""]))
                elif m[0] == "REQ":
                    sid, fs = m[1], m[2:]
                    seen = {}
                    for f in fs:
                        for e in self.query(f): seen[e["id"]] = e
                    for e in sorted(seen.values(), key=lambda e: e["created_at"]):
                        await ws.send(json.dumps(["EVENT", sid, e]))
                    await ws.send(json.dumps(["EOSE", sid]))
                    self.subs[(ws, sid)] = fs; mine[sid] = 1
                elif m[0] == "CLOSE":
                    self.subs.pop((ws, m[1]), None)
        finally:
            for sid in mine: self.subs.pop((ws, sid), None)

async def serve(db, port, allow):
    r = Relay(db, allow)
    return await websockets.serve(r.handle, "127.0.0.1", port)

if __name__ == "__main__":
    async def main():
        await serve(sys.argv[1], int(sys.argv[2]), sys.argv[3].split(","))
        await asyncio.Future()
    asyncio.run(main())
