"""Storage engines behind one appender algorithm (spec §4.2)."""


def open_store(engine: str, seed: int, data_dir: str, conninfo: str | None = None, **kw):
    if engine == "sqlite":
        from .sqlite_engine import SQLiteStore
        return SQLiteStore(seed, data_dir, **kw)
    if engine == "postgres":
        from .pg_engine import PGStore
        return PGStore(seed, data_dir, conninfo=conninfo, **kw)
    raise ValueError(engine)
