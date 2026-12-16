"""Command line front end for the latency probe."""

import argparse
import datetime
import json
import sys
from pathlib import Path

from rpclat_probe import ProbeError, http_fetch, load_endpoints, measure, summarize
from rpclat_store import connect, recent_runs, record_run

DEFAULT_METHOD = "eth_blockNumber"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="rpclat", description="Measure JSON-RPC latency and block freshness"
    )
    parser.add_argument("endpoints", type=Path, help="file with one endpoint per line")
    parser.add_argument("--samples", type=int, default=5, help="calls per endpoint")
    parser.add_argument("--method", default=DEFAULT_METHOD, help="JSON-RPC method")
    parser.add_argument("--timeout", type=float, default=5.0, help="per-call seconds")
    parser.add_argument("--db", type=Path, default=Path("rpclat.sqlite3"))
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--history", action="store_true", help="print recent rows")
    return parser


def format_table(rows):
    header = "{0:<20}{1:>4}{2:>8}{3:>8}{4:>8}{5:>12}{6:>6}".format(
        "endpoint", "ok", "min", "p50", "p95", "head", "lag"
    )
    lines = [header, "-" * len(header)]
    for name, summary in rows:
        head = "-" if summary["head"] is None else str(summary["head"])
        lag = "-" if summary["lag"] is None else str(summary["lag"])
        lines.append(
            "{0:<20}{1:>4}{2:>8.1f}{3:>8.1f}{4:>8.1f}{5:>12}{6:>6}".format(
                name,
                summary["ok"],
                summary["min_ms"],
                summary["p50_ms"],
                summary["p95_ms"],
                head,
                lag,
            )
        )
    return "\n".join(lines)


def run_probe(args, fetch):
    endpoints = load_endpoints(args.endpoints)
    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    runs = []
    for name, url in endpoints:
        run = measure(fetch, url, samples=args.samples, method=args.method, timeout=args.timeout)
        runs.append((name, run))
    heads = [run["head"] for _, run in runs if run["head"] is not None]
    reference = max(heads) if heads else None
    conn = connect(args.db)
    rows = []
    for name, run in runs:
        summary = summarize(run, reference)
        rows.append((name, summary))
        record_run(conn, started_at, name, summary, url=run["url"], samples=run["samples"])
    return rows


def main(argv=None, fetch=http_fetch):
    args = build_parser().parse_args(argv)
    if args.samples < 1:
        print("samples must be at least 1", file=sys.stderr)
        return 2
    try:
        if args.history:
            for row in recent_runs(connect(args.db)):
                print(
                    "{0}  {1}  p50={2:.1f}ms".format(
                        row["started_at"], row["endpoint"], row["p50_ms"]
                    )
                )
            return 0
        rows = run_probe(args, fetch)
    except (OSError, ProbeError) as exc:
        print("probe failed: {0}".format(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({name: summary for name, summary in rows}, indent=2))
    else:
        print(format_table(rows))
    failed = [name for name, summary in rows if summary["ok"] == 0]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
