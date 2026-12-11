"""CLI: snapshot / analyze / report / replay / attack / hyperparams.

Usage (from the build/ directory):
    PYTHONPATH=src python -m forensics.cli report 64
    PYTHONPATH=src python -m forensics.cli replay --out-dir /tmp/replay

Everything except `snapshot` reads cached snapshots only (data/snapshots/):
read-only, no wallet, no TAO. `snapshot` is the one live command — it hits
the Taoswap public API. `report --verify N` also goes live (chain storage
check) for N voters, and `hyperparams` goes live (chain storage read of the
subnet's Yuma hyperparameters).
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
from .snapshot import take_all, load_snapshots, DEFAULT_NETUIDS, data_dir
from .detectors import analyze_snapshot
from .report import render_markdown, render_html, analysis_json
from .attack import inject_copy_attack, inject_collusion_boost
import json as _json

ROOT_REFUSAL = ("SN0 is the root network, not a subnet: root has no miners/alpha — "
                "its 'voters' are emission-allocation preferences, not validation "
                "weights, so similarity semantics differ")


def _netuid_error(netuid: int) -> str | None:
    """Friendly refusal for netuids the forensics cannot meaningfully handle.

    Returns the message, or None when the netuid is usable. SN0 is refused
    up front (detectors.analyze_snapshot raises the same refusal) so the
    outcome never depends on whether root snapshots happen to be cached.
    """
    if netuid == 0:
        return ROOT_REFUSAL
    if netuid < 0:
        return f"invalid netuid {netuid}: netuids are >= 0 (SN0 is the root network)"
    return None


def _fail_netuids(netuids) -> int | None:
    """Print one stderr line per unusable netuid; return 2 if any, else None."""
    bad = [(n, _netuid_error(n)) for n in netuids]
    bad = [(n, m) for n, m in bad if m]
    if not bad:
        return None
    for n, m in bad:
        print(f"error: {m}", file=sys.stderr)
    return 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="incentive-forensics",
        description="Validator weight-copying, collusion & staleness forensics for "
                    "Bittensor subnets, replayed over cached metagraph snapshots. "
                    "Read-only, no wallet, $0 — except `snapshot`, which captures "
                    "fresh data from the live Taoswap API, `report --verify`, and "
                    "`hyperparams`, which read live chain storage.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot",
                       help="capture fresh metagraph snapshots (live API)",
                       description="Capture fresh metagraph + weight snapshots from "
                                   "the live Taoswap API. The only subcommand that "
                                   "touches the network (besides report --verify).")
    s.add_argument("netuids", nargs="*", type=int,
                   help="netuids to snapshot (default: all 15 demo subnets)")
    r = sub.add_parser("report",
                       help="write Markdown/HTML/JSON report for a subnet",
                       description="Analyse a subnet's latest cached snapshot and "
                                   "write sn<netuid>-b<block>.md/.html/.json.")
    r.add_argument("netuid", type=int,
                   help="subnet netuid, e.g. 64 (SN0, the root network, is refused)")
    r.add_argument("--out", default=None,
                   help="directory for the report files (default: reports/)")
    r.add_argument("--verify", type=int, default=0,
                   help="verify N voters against chain storage (live RPC)")
    a = sub.add_parser("analyze",
                       help="print the JSON analysis for a subnet's latest snapshot",
                       description="Analyse a subnet's latest cached snapshot and "
                                   "print the full analysis as JSON on stdout.")
    a.add_argument("netuid", type=int,
                   help="subnet netuid, e.g. 64 (SN0, the root network, is refused)")
    rp = sub.add_parser("replay",
                        help="build static replay-timeline pages (+ index)",
                        description="Build one static replay-timeline HTML page per "
                                    "subnet from cached snapshots, plus the replay "
                                    "index. With explicit netuids only those pages "
                                    "are built and the shared index is left alone — "
                                    "run bare `replay` to refresh the full index.")
    rp.add_argument("netuids", nargs="*", type=int,
                    help="subnets to build replay pages for (default: all with data)")
    rp.add_argument("--out-dir", default=None,
                    help="directory for the replay pages (default: reports/)")
    t = sub.add_parser("attack",
                       help="inject copy/collusion attacks on a snapshot, print JSON",
                       description="Run attack injection on a subnet's latest cached "
                                   "snapshot: the smallest validators copy the leader, "
                                   "and optionally collude all-in on one miner.")
    t.add_argument("netuid", type=int,
                   help="subnet netuid, e.g. 64 (SN0, the root network, is refused)")
    t.add_argument("--copiers", type=int, default=3,
                   help="how many of the smallest validators copy the leader (default: 3)")
    t.add_argument("--boost-uid", type=int, default=None,
                   help="miner uid the colluders go all-in on (omit for copy-only)")
    t.add_argument("--sweep", action="store_true",
                   help="also run collusion_stake_sweep on the boost target "
                        "(--boost-uid, else the top miner): proxy vs Yuma target "
                        "share at 1/5/10/25/40/51%% colluder stake")
    h = sub.add_parser("hyperparams",
                       help="fetch a subnet's Yuma hyperparameters from chain storage",
                       description="Fetch a subnet's Yuma hyperparameters (kappa, "
                                   "commit-reveal period/flag, activity cutoff, tempo) "
                                   "from live chain storage and print them as JSON, "
                                   "with the effective activity cutoff and per-item "
                                   "sources/fallbacks. Live read-only RPC; no wallet.")
    h.add_argument("netuid", type=int,
                   help="subnet netuid, e.g. 64 (SN0, the root network, is refused)")
    args = p.parse_args(argv)
    if args.cmd == "snapshot":
        rc = _fail_netuids(args.netuids)
        if rc is not None:
            return rc
        for e in take_all(args.netuids or DEFAULT_NETUIDS): print(e)
        return 0
    if args.cmd == "replay":
        from .replay_ui import _reports_dir, build_replay_page, build_replay_index
        from .snapshot import load_snapshots as _ls
        rc = _fail_netuids(args.netuids)
        if rc is not None:
            return rc
        out_dir = Path(args.out_dir) if args.out_dir else _reports_dir()
        explicit = bool(args.netuids)
        nets = list(args.netuids) if explicit else [n for n in DEFAULT_NETUIDS if _ls(n)]
        if not nets:
            print("no cached snapshots for any subnet — run `snapshot` first",
                  file=sys.stderr)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            for n in nets:
                print(build_replay_page(n, out=out_dir / f"replay-sn{n}.html"))
            if explicit:
                # The index is one shared file: rebuilding it from an explicit
                # subset would silently shrink it to those rows. Leave it alone
                # and say so; bare `replay` refreshes the full index.
                print("note: replay-index.html not rebuilt (explicit subnets only) — "
                      "run bare `replay` to refresh the full index", file=sys.stderr)
            else:
                print(build_replay_index(nets, out=out_dir / "replay-index.html"))
        except OSError as e:
            print(f"cannot write replay pages to {out_dir}: {e}", file=sys.stderr)
            return 2
        if not (out_dir / "index.html").exists():
            # Replay pages + replay index link back to the subnet board, which
            # is a different command's output (python -m forensics.webui).
            # Say so instead of leaving a dangling link unexplained.
            print(f"note: no index.html (subnet board) in {out_dir} — the "
                  "'← Subnet board' links on the replay pages will dangle "
                  "until the board is built there", file=sys.stderr)
        return 0
    rc = _fail_netuids([args.netuid])
    if rc is not None:
        return rc
    if args.cmd == "hyperparams":
        # Live read-only chain-storage fetch (no snapshots needed).
        from .yuma import fetch_hyperparams
        print(_json.dumps(fetch_hyperparams(args.netuid), indent=2, default=str))
        return 0
    history = load_snapshots(args.netuid)
    if not history:
        print(f"no snapshots for SN{args.netuid} — run snapshot first", file=sys.stderr); return 2
    record = history[-1]
    # Latest snapshot: full analysis incl. copy-lag v2 (epoch-indexed; the
    # per-snapshot replay timeline leaves v2 off for speed).
    try:
        analysis = analyze_snapshot(record, history, include_copy_lag_v2=True)
    except ValueError as e:
        # e.g. a root-network record cached before the refusal existed.
        print(f"cannot analyze SN{args.netuid}: {e}", file=sys.stderr); return 2
    if args.cmd == "attack":
        from .attack import collusion_stake_sweep
        out = {"copy": inject_copy_attack(record, args.copiers)}
        if args.boost_uid is not None:
            out["boost"] = inject_collusion_boost(record, args.boost_uid, args.copiers)
        if args.sweep:
            target = args.boost_uid
            if target is None:
                top = out["copy"].get("top_before") or []
                target = top[0][0] if top else None
            if target is None:
                print("cannot run --sweep: no boost target (need >=2 active voters "
                      "for a top miner, or pass --boost-uid)", file=sys.stderr)
                return 2
            out["sweep"] = collusion_stake_sweep(record, int(target))
        print(_json.dumps(out, indent=2, default=str)); return 0
    if args.cmd == "analyze":
        print(analysis_json(record, analysis)); return 0
    out = Path(args.out) if args.out else Path(__file__).resolve().parents[2] / "reports"
    stem = f"sn{args.netuid}-b{record.get('block')}"
    try:
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{stem}.md").write_text(render_markdown(record, analysis))
        (out / f"{stem}.html").write_text(render_html(record, analysis))
        (out / f"{stem}.json").write_text(analysis_json(record, analysis))
    except OSError as e:
        print(f"cannot write report to {out}: {e}", file=sys.stderr); return 2
    print(out / f"{stem}.md")
    print(out / f"{stem}.html")
    print(out / f"{stem}.json")
    if args.verify:
        import time as _t
        from .chain import verify_voter
        for v in (record["weights"].get("voters") or [])[: args.verify]:
            print(verify_voter(args.netuid, v)); _t.sleep(1.3)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
