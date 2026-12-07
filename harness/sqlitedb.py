"""SQLite adapter (spec §2.2). Uses the stdlib sqlite3 when its linked library carries the WAL-reset fix,
otherwise APSW (owner-approved Path B, pinned apsw==3.53.4.0). Both run in autocommit mode with explicit
BEGIN/COMMIT so the appender controls transaction boundaries."""
from __future__ import annotations
import os, sqlite3

try:
    import apsw  # type: ignore
except Exception:  # pragma: no cover
    apsw = None


def _parse(v: str) -> tuple:
    return tuple(int(x) for x in v.split(".")[:3])


def sqlite_ok(v: str) -> bool:
    """True only on a branch carrying the WAL-reset fix ([SQ-WAL] §11, [SQ-NEWS])."""
    t = _parse(v)
    if t == (3, 52, 0):
        return False                       # withdrawn release
    return t >= (3, 51, 3) or (3, 50, 7) <= t < (3, 51, 0) or (3, 44, 6) <= t < (3, 45, 0)


def backend() -> str:
    forced = os.environ.get("HARNESS_SQLITE_BACKEND")
    if forced:
        return forced
    if sqlite_ok(sqlite3.sqlite_version):
        return "sqlite3"
    if apsw is not None and sqlite_ok(apsw.sqlite_lib_version()):
        return "apsw"
    return "none"


def lib_version(b: str | None = None) -> str:
    b = b or backend()
    return apsw.sqlite_lib_version() if b == "apsw" else sqlite3.sqlite_version


def lib_path() -> str:
    """Path of the loaded SQLite library, from /proc/self/maps (spec §2.2 check 2)."""
    b = backend()
    if b == "apsw":
        import apsw as a
        return os.path.realpath(a.__file__)  # APSW statically bundles SQLite into its extension module
    try:
        with open("/proc/self/maps") as f:
            for line in f:
                if "libsqlite3" in line:
                    return line.split()[-1]
    except OSError:
        pass
    return "static-or-unknown"


PRAGMAS = ["PRAGMA journal_mode=WAL", "PRAGMA synchronous=FULL", "PRAGMA busy_timeout=5000",
           "PRAGMA foreign_keys=ON", "PRAGMA wal_autocheckpoint=1000", "PRAGMA journal_size_limit=67108864"]


class DB:
    def __init__(self, path: str, readonly: bool = False, pragmas: bool = True, synchronous: str | None = None):
        self.backend = backend()
        if self.backend == "none":
            raise RuntimeError("no SQLite with the WAL-reset fix available (need >=3.51.3, or 3.50.7/3.44.6 backports)")
        if self.backend == "apsw":
            flags = apsw.SQLITE_OPEN_READONLY if readonly else (apsw.SQLITE_OPEN_READWRITE | apsw.SQLITE_OPEN_CREATE)
            self.c = apsw.Connection(path, flags=flags)
            self.c.setbusytimeout(5000)
        else:
            uri = f"file:{path}?mode=ro" if readonly else f"file:{path}"
            self.c = sqlite3.connect(uri, uri=True, isolation_level=None, check_same_thread=False, timeout=5.0)
        if pragmas and not readonly:
            for p in PRAGMAS:
                self.execute(p)
            if synchronous:
                self.execute(f"PRAGMA synchronous={synchronous}")
        elif readonly:
            self.execute("PRAGMA busy_timeout=5000")

    def execute(self, sql: str, params=()) -> list:
        cur = self.c.cursor()
        res = cur.execute(sql, params)
        try:
            return list(res) if res is not None else []
        except Exception:
            return []

    def executemany(self, sql: str, rows):
        self.c.cursor().executemany(sql, rows)

    def executescript(self, script: str):
        for stmt in [s.strip() for s in script.split(";") if s.strip()]:
            self.execute(stmt)

    def one(self, sql, params=()):
        r = self.execute(sql, params)
        return r[0] if r else None

    def begin(self, immediate=True):
        self.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")

    def commit(self):
        self.execute("COMMIT")

    def rollback(self):
        try:
            self.execute("ROLLBACK")
        except Exception:
            pass

    def close(self):
        self.c.close()

    def setting(self, name):
        r = self.one(f"PRAGMA {name}")
        return r[0] if r else None

    def compile_options(self) -> list:
        return [r[0] for r in self.execute("PRAGMA compile_options")]
