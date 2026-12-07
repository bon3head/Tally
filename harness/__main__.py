"""CLI: python -m harness {preflight|selftest|mutate|u11a|u11b|u12|decide|bundle|powerloss} (spec §2.4)."""
import argparse, importlib, os, sys


def main():
    ap = argparse.ArgumentParser(prog="harness")
    ap.add_argument("cmd", choices=["preflight", "selftest", "mutate", "u11a", "u11b", "u12", "decide", "bundle", "powerloss"])
    ap.add_argument("--engine", default="both", choices=["sqlite", "postgres", "both"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out", default="./runs")
    ap.add_argument("--in", dest="indir")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--i-understand-this-reboots", dest="reboot_ok", action="store_true")
    args = ap.parse_args()
    if args.cmd not in ("decide", "bundle") and os.geteuid() == 0 and not os.environ.get("HARNESS_ALLOW_ROOT"):
        print("refusing to run as uid 0 (spec §2.1)", file=sys.stderr)
        sys.exit(2)
    mod = {"u11a": "experiments.u11a", "u11b": "experiments.u11b", "u12": "experiments.u12"}.get(args.cmd, args.cmd)
    sys.exit(importlib.import_module(f"harness.{mod}").main(args))


if __name__ == "__main__":
    main()
