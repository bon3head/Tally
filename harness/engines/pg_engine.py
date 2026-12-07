"""Postgres engine (spec §2.3, §3.7, §4.2). A private cluster per run (initdb as the non-root harness user,
unix socket only). Writers: BEGIN; pg_advisory_xact_lock(4100); checks; UPDATE seq_counter … RETURNING;
inserts; pg_notify('fleet', seq:id); COMMIT. Reads for RLS run as harness_reader inside a transaction with
SET LOCAL ROLE + set_config(..., true) and an in-transaction assertion (F17)."""
from __future__ import annotations
import glob, os, re, shutil, subprocess
from .. import schema
from .base import Store

LOCK_KEY = 4100


def pg_bin() -> str | None:
    env = os.environ.get("HARNESS_PG_BIN")
    if env:
        return env
    cands = sorted(glob.glob("/usr/lib/postgresql/*/bin"), key=lambda p: int(re.findall(r"/(\d+)/bin", p)[0]))
    return cands[-1] if cands else None


class Cluster:
    """A throwaway cluster under base_dir: data/, sock/, log. Superuser = 'harness_super', trust auth over the socket."""

    def __init__(self, base_dir: str, port: int = 5432):
        self.base, self.port, self.bin = os.path.abspath(base_dir), port, pg_bin()
        self.data, self.sock, self.log = (os.path.join(self.base, "pgdata"), os.path.join(self.base, "sock"),
                                          os.path.join(self.base, "pg.log"))
        if not self.bin:
            raise RuntimeError("PostgreSQL binaries not found (set HARNESS_PG_BIN)")

    def _run(self, *args, check=True):
        return subprocess.run([os.path.join(self.bin, args[0]), *args[1:]], capture_output=True, text=True, check=check)

    def init(self):
        if os.path.exists(self.data):
            shutil.rmtree(self.data)
        os.makedirs(self.sock, exist_ok=True)
        self._run("initdb", "-D", self.data, "-U", "harness_super", "--auth=trust", "-E", "UTF8", "--locale=C")
        with open(os.path.join(self.data, "postgresql.conf"), "a") as f:
            f.write(f"\nlisten_addresses = ''\nunix_socket_directories = '{self.sock}'\nport = {self.port}\n"
                    "fsync = on\nsynchronous_commit = on\nfull_page_writes = on\nmax_connections = 40\n"
                    "shared_buffers = 128MB\n")
        return self

    def start(self):
        self._run("pg_ctl", "-D", self.data, "-l", self.log, "-w", "-t", "60", "start")
        return self

    def stop(self, mode="fast"):
        return self._run("pg_ctl", "-D", self.data, "-m", mode, "-w", "stop", check=False)

    def postmaster_pid(self) -> int | None:
        try:
            return int(open(os.path.join(self.data, "postmaster.pid")).readline())
        except Exception:
            return None

    def version(self) -> str:
        return self._run("postgres", "--version").stdout.strip()

    def conninfo(self, db="harness"):
        return f"host={self.sock} port={self.port} user=harness_super dbname={db}"

    def create_db(self):
        import psycopg
        with psycopg.connect(self.conninfo("postgres"), autocommit=True) as c:
            if not c.execute("SELECT 1 FROM pg_database WHERE datname='harness'").fetchone():
                c.execute("CREATE DATABASE harness")
        with psycopg.connect(self.conninfo(), autocommit=True) as c:
            if not c.execute("SELECT 1 FROM pg_roles WHERE rolname='harness_reader'").fetchone():
                c.execute("CREATE ROLE harness_reader NOLOGIN")
            for stmt in [s.strip() for s in schema.PG.split(";") if s.strip()]:
                c.execute(stmt)
            for stmt in [s.strip() for s in schema.PG_RLS.split(";") if s.strip()]:
                c.execute(stmt)
            c.execute("GRANT SELECT ON ev_fts TO harness_reader")
        return self


def _ph(sql: str) -> str:
    return sql.replace("?", "%s")


class PGStore(Store):
    engine = "postgres"

    def __init__(self, seed, data_dir, conninfo: str, fault=None, clock=None):
        super().__init__(seed, data_dir, fault, clock)
        import psycopg
        self.conninfo = conninfo
        self.conn = psycopg.connect(conninfo, autocommit=True)
        self.notify = True

    def q(self, sql, params=()):
        cur = self.conn.execute(_ph(sql), params)
        return [tuple(r) for r in cur.fetchall()] if cur.description else []

    def begin_write(self):
        self.conn.execute("BEGIN")
        self.conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))

    def commit(self):
        self.conn.execute("COMMIT")

    def rollback(self):
        try:
            self.conn.execute("ROLLBACK")
        except Exception:
            pass

    def next_seq(self):
        r = self.q("UPDATE seq_counter SET next_seq=next_seq+1 WHERE id=1 RETURNING next_seq")[0][0]
        if "skip_seq_10" in self.patches and r == 10:
            r = self.q("UPDATE seq_counter SET next_seq=next_seq+1 WHERE id=1 RETURNING next_seq")[0][0]
        return r

    def pre_commit(self, ev, seq):
        if self.notify:
            self.q("SELECT pg_notify('fleet', ?)", (f"{seq}:{ev['id']}",))

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

    def wipe_l1(self):
        super().wipe_l1()

    # ---- search primitives ----
    def fts_hits(self, term: str):
        """[(event_id, scope, score)] unfiltered; lower score = better (negated ts_rank), like bm25."""
        return self.q("SELECT event_id, scope, -ts_rank(tsv, plainto_tsquery('simple', ?)) FROM ev_fts "
                      "WHERE tsv @@ plainto_tsquery('simple', ?)", (term, term))

    def raw_search(self, term):
        return sorted(r[0] for r in self.fts_hits(term))

    # ---- RLS read path (defence in depth; F17) ----
    def _as_reader(self, actor_pub, fn):
        self.conn.execute("BEGIN")
        try:
            self.conn.execute("SET LOCAL ROLE harness_reader")
            self.conn.execute("SELECT set_config('app.actor_pub', %s, true)", (actor_pub,))
            got = self.conn.execute("SELECT current_setting('app.actor_pub'), current_user").fetchone()
            if got[0] != actor_pub or got[1] != "harness_reader":
                raise RuntimeError("RLS context assertion failed")
            return fn()
        finally:
            self.conn.execute("ROLLBACK")

    def rls_visible_ids(self, actor_pub) -> set:
        return self._as_reader(actor_pub, lambda: {r[0] for r in self.conn.execute("SELECT id FROM events").fetchall()})

    def rls_search(self, actor_pub, term) -> set:
        return self._as_reader(actor_pub, lambda: {r[0] for r in self.conn.execute(
            "SELECT e.id FROM ev_fts f JOIN events e ON e.id=f.event_id WHERE f.tsv @@ plainto_tsquery('simple', %s)",
            (term,)).fetchall()})
