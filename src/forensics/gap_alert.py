"""Snapshot gap alert: detect stale / missing subnets from the manifest.

Reads only ``data/manifest.jsonl`` (never takes a live snapshot) and reports,
per expected subnet, how long ago its last *successful* snapshot landed.

Why gap-based, not error-row-based: a cron run killed by its timeout can die
mid-fetch and leave NO trace in the manifest at all (proven 8 Dec 12:32/13:02
UTC and 9 Dec 16:02 UTC runs: zero rows). Error rows are reported, but only
the time since the last successful capture decides ok/stale/missing.

Cron-friendly: ``python -m forensics.gap_alert [--json]`` exits 0 when every
expected subnet is fresh, 1 when any subnet is stale, 2 when any subnet has
never captured. ``--json`` prints the machine-readable result.
"""
from __future__ import annotations
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

from .snapshot import DEFAULT_NETUIDS, data_dir

STATUS_OK = "ok"
STATUS_STALE = "stale"
STATUS_MISSING = "missing"

EXIT_OK = 0
EXIT_STALE = 1
EXIT_MISSING = 2


def _parse_ts(raw) -> datetime | None:
    if not isinstance(raw, str):
        return None
    try:
        ts = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _read_manifest(root: Path):
    """Parse manifest.jsonl -> (per-netuid rows, malformed count, total lines).

    A crash mid-append can leave a partial final line; unparseable lines are
    skipped and counted, never fatal. Blank lines are ignored silently.
    """
    path = root / "manifest.jsonl"
    by_netuid: dict[int, list[dict]] = {}
    malformed = 0
    total = 0
    if not path.exists():
        return by_netuid, malformed, total
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            total += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            netuid = row.get("netuid")
            if not isinstance(netuid, int) or "captured_at" not in row:
                malformed += 1
                continue
            by_netuid.setdefault(netuid, []).append(row)
    return by_netuid, malformed, total


def check_gaps(root: Path | None = None, max_gap_minutes: float = 60,
               now: datetime | None = None,
               netuids=None) -> dict:
    """Per-subnet freshness from the manifest.

    Returns {"checked_at", "max_gap_minutes", "manifest_lines",
    "malformed_lines", "subnets": {str(netuid): {...}},
    "ok": [...], "stale": [...], "missing": [...], "exit_code": int}.
    Per subnet: netuid, status, last_captured_at (ISO or None),
    gap_minutes (float, None when never captured), ok_rows, error_rows,
    last_error_at, last_error (latest error row, if any).
    """
    root = root or data_dir()
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    expected = list(netuids) if netuids is not None else list(DEFAULT_NETUIDS)
    by_netuid, malformed, total = _read_manifest(root)

    subnets: dict[str, dict] = {}
    ok_list, stale_list, missing_list = [], [], []
    for n in expected:
        rows = by_netuid.get(n, [])
        good = [r for r in rows if "error" not in r]
        bad = [r for r in rows if "error" in r]
        last_ok = None
        for r in good:
            ts = _parse_ts(r.get("captured_at"))
            if ts and (last_ok is None or ts > last_ok):
                last_ok = ts
        last_err = None
        for r in bad:
            ts = _parse_ts(r.get("captured_at"))
            if ts and (last_err is None or ts > last_err[0]):
                last_err = (ts, str(r.get("error", ""))[:200])
        if last_ok is None:
            status = STATUS_MISSING
            gap = None
            missing_list.append(n)
        else:
            gap = round((now - last_ok).total_seconds() / 60, 1)
            if gap > max_gap_minutes:
                status = STATUS_STALE
                stale_list.append(n)
            else:
                status = STATUS_OK
                ok_list.append(n)
        subnets[str(n)] = {
            "netuid": n,
            "status": status,
            "last_captured_at": last_ok.isoformat() if last_ok else None,
            "gap_minutes": gap,
            "ok_rows": len(good),
            "error_rows": len(bad),
            "last_error_at": last_err[0].isoformat() if last_err else None,
            "last_error": last_err[1] if last_err else None,
        }
    if missing_list:
        exit_code = EXIT_MISSING
    elif stale_list:
        exit_code = EXIT_STALE
    else:
        exit_code = EXIT_OK
    return {
        "checked_at": now.isoformat(),
        "max_gap_minutes": max_gap_minutes,
        "manifest_lines": total,
        "malformed_lines": malformed,
        "subnets": subnets,
        "ok": ok_list,
        "stale": stale_list,
        "missing": missing_list,
        "exit_code": exit_code,
    }


def format_alert(result: dict) -> str:
    """Plain-text summary for cron mail / chat. Empty-ish when all fresh."""
    lines = [f"Snapshot gap check {result['checked_at']} "
             f"(threshold {result['max_gap_minutes']} min, "
             f"manifest {result['manifest_lines']} lines)"]
    subs = result["subnets"]
    if result["missing"]:
        lines.append("MISSING (never captured):")
        for n in result["missing"]:
            s = subs[str(n)]
            lines.append(f"  sn{n}: no successful snapshot "
                         f"({s['error_rows']} error row(s))")
    if result["stale"]:
        lines.append("STALE (last capture over threshold):")
        for n in result["stale"]:
            s = subs[str(n)]
            lines.append(f"  sn{n}: last {s['last_captured_at']} "
                         f"({s['gap_minutes']} min ago, "
                         f"{s['ok_rows']} ok / {s['error_rows']} error rows)")
    errs = {n: subs[str(n)] for n in subs
            if subs[str(n)]["error_rows"] and subs[str(n)]["last_error_at"]}
    if errs:
        lines.append("ERROR ROWS (latest per subnet):")
        for n, s in sorted(errs.items()):
            lines.append(f"  sn{n}: {s['last_error_at']} {s['last_error']}")
    if result["malformed_lines"]:
        lines.append(f"WARNING: {result['malformed_lines']} malformed "
                     f"manifest line(s) skipped")
    if result["exit_code"] == EXIT_OK:
        worst = max((s["gap_minutes"] or 0) for s in subs.values())
        lines.append(f"OK: all {len(subs)} subnets fresh "
                     f"(oldest capture {worst} min ago)")
    return "\n".join(lines)


def main(argv=None, now=None) -> int:
    parser = argparse.ArgumentParser(
        description="Alert when a subnet's metagraph snapshots go stale.")
    parser.add_argument("--root", type=Path, default=None,
                        help="data dir holding manifest.jsonl (default: build/data)")
    parser.add_argument("--max-gap-minutes", type=float, default=60)
    parser.add_argument("--netuids", default=None,
                        help="comma-separated netuids to expect "
                             "(default: the 15 snapshotted subnets)")
    parser.add_argument("--json", action="store_true",
                        help="print the machine-readable result as JSON")
    args = parser.parse_args(argv)
    netuids = ([int(x) for x in args.netuids.split(",") if x.strip()]
               if args.netuids else None)
    result = check_gaps(root=args.root,
                        max_gap_minutes=args.max_gap_minutes,
                        now=now,
                        netuids=netuids)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_alert(result))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
