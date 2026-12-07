"""Receipts (spec §2.5): one JSONL per run (phase records + summary) and a .sha256 sidecar."""
from __future__ import annotations
import datetime as dt, hashlib, json, os, platform, subprocess, sys
from . import config, sqlitedb

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e:
        return f"unavailable: {e.__class__.__name__}"


def files_sha256() -> dict:
    out = {}
    for root, _, files in os.walk(HERE):
        for f in sorted(files):
            if f.endswith(".py"):
                p = os.path.join(root, f)
                out[os.path.relpath(p, REPO)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def config_sha256() -> str:
    return hashlib.sha256(open(os.path.join(HERE, "config.py"), "rb").read()).hexdigest()


def fs_info(path: str) -> dict:
    path = os.path.abspath(path)
    fstype = _run(["stat", "-f", "-c", "%T", path])
    mount = ""
    try:
        best = ""
        for line in open("/proc/self/mountinfo"):
            parts = line.split()
            mp = parts[4]
            if path.startswith(mp) and len(mp) >= len(best):
                best, mount = mp, " ".join(parts[5:6] + parts[parts.index("-") + 1:])
    except Exception:
        pass
    return {"path": path, "fs_type": fstype, "mount": mount}


def environment(data_dirs=()) -> dict:
    mem = 0
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal"):
                mem = int(line.split()[1]) // 1024
    except Exception:
        pass
    cpu = ""
    try:
        for line in open("/proc/cpuinfo"):
            if line.lower().startswith(("model name", "cpu part", "processor\t")) and not cpu:
                cpu = line.split(":", 1)[1].strip()
    except Exception:
        pass
    b = sqlitedb.backend()
    return {
        "git_commit": _run(["git", "-C", REPO, "rev-parse", "HEAD"]),
        "git_dirty": bool(_run(["git", "-C", REPO, "status", "--porcelain", "harness"])),
        "harness_files_sha256": files_sha256(), "config_sha256": config_sha256(),
        "python": {"version": sys.version, "platform": platform.platform(),
                   "pip_freeze": _run([sys.executable, "-m", "pip", "freeze"]).splitlines()},
        "sqlite": {"backend": b, "version": sqlitedb.lib_version(b) if b != "none" else None,
                   "lib_path": sqlitedb.lib_path() if b != "none" else None},
        "hardware": {"arch": platform.machine(), "cpu": cpu, "cpu_count": os.cpu_count(), "mem_total_mb": mem,
                     "kernel": platform.release(), "loadavg": os.getloadavg(),
                     "data_dirs": [fs_info(d) for d in data_dirs],
                     "lsblk": _run(["lsblk", "-o", "NAME,TYPE,ROTA,MODEL,TRAN"])},
        "volume_type": os.environ.get("HARNESS_VOLUME_TYPE", "unset"),
    }


class Receipt:
    def __init__(self, out_dir, experiment, engine="na", seed=42, rep=0, valid_for_decision=True):
        os.makedirs(out_dir, exist_ok=True)
        ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.path = os.path.join(out_dir, f"{experiment}_{engine}_seed{seed}_rep{rep}_{ts}.jsonl")
        self.base = {"schema_version": config.SCHEMA_VERSION, "experiment": experiment, "engine": engine,
                     "seed": seed, "rep": rep, "valid_for_decision": valid_for_decision}
        self.started = dt.datetime.now(dt.timezone.utc)
        self.f = open(self.path, "w")

    def phase(self, name, **data):
        self.f.write(json.dumps({**self.base, "record": "phase", "phase": name, **data}, default=str) + "\n")
        self.f.flush()

    def summary(self, metrics: dict, gates: dict, thresholds: dict | None = None, data_dirs=(), **extra) -> str:
        failed = [k for k, v in gates.items() if not v["pass"]]
        rec = {**self.base, "record": "summary", "started_utc": self.started.isoformat(),
               "duration_s": (dt.datetime.now(dt.timezone.utc) - self.started).total_seconds(),
               **environment(data_dirs), "metrics": metrics, "thresholds": thresholds or {},
               "gates": gates, "verdict": "PASS" if not failed else "FAIL", "failed_gates": failed, **extra}
        self.f.write(json.dumps(rec, default=str) + "\n")
        self.f.close()
        h = hashlib.sha256(open(self.path, "rb").read()).hexdigest()
        with open(self.path + ".sha256", "w") as s:
            s.write(f"{h}  {os.path.basename(self.path)}\n")
        return rec["verdict"]


def gate(value, ok: bool) -> dict:
    return {"value": value, "pass": bool(ok)}
