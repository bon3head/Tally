"""SQLite engine (spec §4.2): one write connection owned by one thread, BEGIN IMMEDIATE per event,
server_seq = MAX+1 under the single writer. Reads use separate read-only connections."""
from __future__ import annotations
import os, re
from .. import schema, sqlitedb
from .base import Store

_TOKEN = re.compile(r"[A-Za-z0-9_]+")


def fts_match(term: str) -> str:
    """Quote every token so user text can never become FTS5 query syntax."""
    toks = _TOKEN.findall(term)
    return " ".join('"' + t + '"' for t in toks) if toks else '""'


class SQLiteStore(Store):
    engine = "sqlite"

    def __init__(self, seed, data_dir, fault=None, clock=None, synchronous=None):
        super().__init__(seed, data_dir, fault, clock)
        self.path = os.path.join(data_dir, "fleet.db")
        self.db = sqlitedb.DB(self.path, synchronous=synchronous)
        self.db.executescript(schema.SQLITE)

    def q(self, sql, params=()):
        return self.db.execute(sql, params)

    def begin_write(self):
        self.db.begin(immediate=True)

    def commit(self):
        self.db.commit()

    def rollback(self):
        self.db.rollback()

    def next_seq(self):
        r = self.q("SELECT coalesce(max(server_seq),0) FROM events")[0][0] + 1
        if "skip_seq_10" in self.patches and r == 10:
            r = 11
        return r

    def close(self):
        self.db.close()

    def reader(self):
        return sqlitedb.DB(self.path, readonly=True)

    # search primitives (spec §5.4: MATCH with no LIMIT, then filter, then bm25, then cut)
    def fts_hits(self, term: str):
        """[(event_id, scope, bm25)] for every match, unfiltered."""
        return self.q("SELECT event_id, scope, bm25(ev_fts) FROM ev_fts WHERE ev_fts MATCH ?", (fts_match(term),))

    def raw_search(self, term):
        return sorted(r[0] for r in self.fts_hits(term))
