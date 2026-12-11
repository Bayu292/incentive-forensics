#!/usr/bin/env python3
"""Performance audit harness for Incentive Forensics (REVIEW-ONLY worker R15).

Stdlib only. Cached data only — no network, no wallet, no signing, no TAO.
Reads data/snapshots/*, times the real pipeline functions, writes results
JSON to /tmp and prints a human summary. The coordinator re-runs it with:

    cd ~/workspace/bittensor-global/build
    .venv/bin/python bench.py [--sections 1,2,3,4,5,6,7] [--reps 3]

Sections: 0 env/data census, 1 analyze_snapshot latest (v2 off/on),
2 replay.timeline full history, 3 replay pages + index (old flow),
4 copy_lag_v2 full history, 5 load_snapshots + growth projection,
6 cProfile/call-count hotspot attribution, 7 build_all_replay batch
(one-pass pages + index; the current __main__ entry point).

Notes on method (shared CPU: 4 vCPU VM, other agents may be running):
  * every measurement runs `--reps` times (default 3); min/median/max reported.
  * gc.collect() before each rep; perf_counter for timing.
  * histories are loaded per subnet and freed (del + gc) between subnets:
    one subnet's parsed history is ~150-250 MB of Python objects, so
    holding all 15 at once would OOM this 8 GB box.
  * replay pages / index are rendered to a TMP dir, never to reports/,
    so the audit does not touch shipped artifacts.
  * section 3 attribution measures load / timeline / decomposition /
    alerts back-to-back in one window per subnet and accounts with MINs
    (the least-loaded sample of each component): medians across sections
    are NOT additive on a shared box at loadavg 12-18.
"""
from __future__ import annotations

import argparse
import cProfile
import gc
import gzip
import io
import json
import os
import pstats
import resource
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from forensics import detectors  # noqa: E402
from forensics.copylag import copy_lag_v2  # noqa: E402
from forensics.detectors import analyze_snapshot  # noqa: E402
from forensics.replay import timeline  # noqa: E402
from forensics.replay_ui import (  # noqa: E402
    _per_epoch_rows,
    _subnet_summary,
    build_all_replay,
    build_replay_index,
    build_replay_page,
    replay_alerts_full,
)
from forensics.snapshot import DEFAULT_NETUIDS, data_dir, load_snapshots  # noqa: E402

TMP_OUT = Path("/tmp/bench-replay-2026-12-11")
RESULTS_JSON = Path("/tmp/bench-results-2026-12-11.json")
# Mirror outside the repo so a VM replacement (which wipes /tmp) cannot lose
# the run: ~/workspace persists, build/ stays limited to bench.py + report.
RESULTS_MIRROR = Path.home() / "workspace" / "bench-results-2026-12-11.json"
SUBMIT_DATE = datetime(2027, 1, 10, 0, 0, tzinfo=timezone.utc)  # 10 Jan 2027 00:00 UTC


def _save(results: dict):
    payload = json.dumps(results, indent=1, default=str)
    RESULTS_JSON.write_text(payload)
    try:
        RESULTS_MIRROR.write_text(payload)
    except Exception:
        pass


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def measure(fn, reps: int = 3):
    """Run fn() reps times; return {min, median, max, runs} in seconds."""
    times = []
    last = None
    for _ in range(reps):
        gc.collect()
        s = time.perf_counter()
        last = fn()
        times.append(time.perf_counter() - s)
    return {"min": min(times), "median": statistics.median(times),
            "max": max(times), "runs": [round(t, 3) for t in times]}, last


def fmt(m: dict) -> str:
    return f"min {m['min']:.2f}s / med {m['median']:.2f}s / max {m['max']:.2f}s"


def dir_bytes(path: Path) -> int:
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
    return total


def manifest_stats():
    rows = []
    mpath = data_dir() / "manifest.jsonl"
    if mpath.exists():
        with open(mpath) as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    return rows


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def section0(results: dict):
    print("== §0 environment ==", flush=True)
    env = {
        "python": sys.version.split()[0],
        "cpus": os.cpu_count(),
        "loadavg_1_5_15": [round(x, 2) for x in os.getloadavg()],
        "data_dir": str(data_dir()),
        "data_bytes": dir_bytes(data_dir()),
        "data_mb": round(dir_bytes(data_dir()) / 1e6, 1),
    }
    rows = manifest_stats()
    ok = [r for r in rows if "file" in r]
    caps = sorted(r["captured_at"] for r in ok if r.get("captured_at"))
    env["manifest_rows"] = len(rows)
    env["manifest_ok"] = len(ok)
    env["first_capture"] = caps[0] if caps else None
    env["last_capture"] = caps[-1] if caps else None
    env["avg_file_bytes"] = (round(sum(r.get("bytes", 0) for r in ok) / len(ok))
                             if ok else None)
    env["files_per_subnet"] = {}
    for n in DEFAULT_NETUIDS:
        env["files_per_subnet"][f"sn{n}"] = sum(
            1 for r in ok if r.get("netuid") == n)
    results["env"] = env
    print(f"  python {env['python']} cpus={env['cpus']} loadavg={env['loadavg_1_5_15']}", flush=True)
    print(f"  data/ = {env['data_mb']} MB, {env['manifest_ok']} snapshots in manifest", flush=True)
    print(f"  captures {env['first_capture']} .. {env['last_capture']}", flush=True)
    print(f"  avg file {env['avg_file_bytes']} B; rss peak {rss_mb():.0f} MB", flush=True)


def _subnet_shape(hist):
    last = hist[-1]
    tempo = last.get("tempo")
    blocks = [r.get("block") for r in hist if r.get("block")]
    epochs = sorted({b // tempo for b in blocks}) if tempo else []
    voters = (last.get("weights") or {}).get("voters") or []
    entries = sum(len(v.get("entries") or []) for v in voters)
    return {"snapshots": len(hist), "tempo": tempo,
            "epochs": len(epochs), "epoch_first": epochs[0] if epochs else None,
            "epoch_last": epochs[-1] if epochs else None,
            "voters_latest": len(voters), "entries_latest": entries}


def section1(results: dict, reps: int):
    print("== §1 analyze_snapshot, latest snapshot per subnet (v2 off vs on) ==", flush=True)
    out = {}
    for n in DEFAULT_NETUIDS:
        hist = load_snapshots(n)
        shape = _subnet_shape(hist)
        latest = hist[-1]
        m_off, _ = measure(lambda: analyze_snapshot(latest, hist), reps)
        m_on, res_on = measure(
            lambda: analyze_snapshot(latest, hist, include_copy_lag_v2=True), reps)
        v2 = res_on.get("copy_lag_v2") or {}
        out[f"sn{n}"] = {**shape, "v2_off_s": m_off, "v2_on_s": m_on,
                         "v2_epochs_used": v2.get("epochs_used"),
                         "v2_pairs_tested": v2.get("pairs_tested"),
                         "v2_flagged": len(v2.get("flagged") or [])}
        print(f"  SN{n:>2} voters={shape['voters_latest']:>2} entries={shape['entries_latest']:>4} "
              f"epochs={shape['epochs']:>3} | v2-off {fmt(m_off)} | v2-on {fmt(m_on)} "
              f"(v2: {v2.get('epochs_used')} ep, {v2.get('pairs_tested')} pairs, "
              f"{len(v2.get('flagged') or [])} flagged)", flush=True)
        del hist, latest, res_on
        gc.collect()
    results["analyze_latest"] = out
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)


def section2(results: dict, reps: int):
    print("== §2 replay.timeline() full history per subnet ==", flush=True)
    out = {}
    for n in DEFAULT_NETUIDS:
        hist = load_snapshots(n)
        m, rows = measure(lambda: timeline(hist), reps)
        per_snap = {k: v / len(hist) for k, v in
                    (("min", m["min"]), ("median", m["median"]), ("max", m["max"]))}
        out[f"sn{n}"] = {"snapshots": len(hist), "timeline_s": m,
                         "per_snapshot_s": {k: round(v, 4) for k, v in per_snap.items()}}
        print(f"  SN{n:>2} {len(hist)} snaps: {fmt(m)} "
              f"({per_snap['median'] * 1000:.0f} ms/snapshot median)", flush=True)
        del hist, rows
        gc.collect()
    results["timeline"] = out
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)


def section3(results: dict, reps: int):
    print("== §3 build_replay_page per subnet + 15-subnet batch + index ==", flush=True)
    TMP_OUT.mkdir(parents=True, exist_ok=True)
    out = {"pages": {}, "batch_s": None, "index": {}, "attribution": {}}
    # Lockstep reps so batch totals are real sums of one rep across subnets.
    batch_runs = []
    for rep in range(reps):
        rep_total = 0.0
        for n in DEFAULT_NETUIDS:
            gc.collect()
            s = time.perf_counter()
            p = build_replay_page(n, out=TMP_OUT / f"replay-sn{n}.html")
            dt = time.perf_counter() - s
            rep_total += dt
            out["pages"].setdefault(f"sn{n}", {"runs": [], "html_bytes": p.stat().st_size})
            out["pages"][f"sn{n}"]["runs"].append(round(dt, 3))
        batch_runs.append(rep_total)
        print(f"  batch rep {rep + 1}/{reps}: {rep_total:.1f}s", flush=True)
    for n in DEFAULT_NETUIDS:
        runs = out["pages"][f"sn{n}"]["runs"]
        out["pages"][f"sn{n}"].update(
            {"min": min(runs), "median": statistics.median(runs), "max": max(runs)})
    out["batch_s"] = {"min": min(batch_runs), "median": statistics.median(batch_runs),
                      "max": max(batch_runs),
                      "runs": [round(t, 1) for t in batch_runs]}
    print(f"  PAGES batch (15 subnets): min {out['batch_s']['min']:.1f}s / "
          f"med {out['batch_s']['median']:.1f}s / max {out['batch_s']['max']:.1f}s", flush=True)

    # Component attribution: SAME-WINDOW components, min-based accounting.
    # Medians across sections are NOT additive on this shared box (loadavg
    # was 12-18 during the first run: a page median can come out BELOW the
    # load median measured minutes earlier). So for each subnet we measure
    # load / timeline / decomposition / alerts back-to-back in one window,
    # 3 reps each, and account with MINs — the least-loaded sample of each
    # component, i.e. the machine's capacity estimate. render = page_min -
    # sum(component mins); a small negative remainder is the noise floor.
    print("  -- attribution components (same-window, 3x each; min-based) --", flush=True)
    for n in DEFAULT_NETUIDS:
        hist = load_snapshots(n)
        m_load, _ = measure(lambda: load_snapshots(n), reps)
        m_tl, rows = measure(lambda: timeline(hist), reps)
        m_dec, _ = measure(lambda: _per_epoch_rows(hist, rows), reps)
        m_al, _ = measure(lambda: replay_alerts_full(hist, rows=rows), reps)
        page_min = out["pages"][f"sn{n}"]["min"]
        accounted = (m_load["min"] + m_tl["min"] + m_dec["min"] + m_al["min"])
        out["attribution"][f"sn{n}"] = {
            "load_s": m_load, "timeline_s": m_tl,
            "decomposition_s": m_dec, "alerts_s": m_al,
            "page_min_s": round(page_min, 2),
            "accounted_min_s": round(accounted, 2),
            "render_est_min_s": round(page_min - accounted, 2)}
        print(f"  SN{n:>2} page_min {page_min:6.2f}s = load {m_load['min']:5.2f} + timeline "
              f"{m_tl['min']:6.2f} + decomp {m_dec['min']:5.2f} + alerts "
              f"{m_al['min']:.2f} + render~{page_min - accounted:5.2f}", flush=True)
        del hist, rows
        gc.collect()

    # Index: naive (re-analyses every subnet) vs render-only with summaries
    # precomputed once outside the timed region (the precompute is the same
    # analysis the page batch already paid for — in a real pipeline it is
    # shared, not repeated).
    print("  -- replay index --", flush=True)
    m_idx, _ = measure(
        lambda: build_replay_index(list(DEFAULT_NETUIDS),
                                   out=TMP_OUT / "replay-index.html"), reps)
    gc.collect()
    t0 = time.perf_counter()
    summaries = [_subnet_summary(n) for n in DEFAULT_NETUIDS]
    precompute_s = time.perf_counter() - t0
    m_idx_pre, _ = measure(
        lambda: build_replay_index(list(DEFAULT_NETUIDS),
                                   out=TMP_OUT / "replay-index.html",
                                   summaries=summaries), reps)
    out["index"] = {"naive_s": m_idx, "precompute_once_s": round(precompute_s, 2),
                    "render_only_with_summaries_s": m_idx_pre}
    print(f"  index naive (re-analyses all): {fmt(m_idx)}", flush=True)
    print(f"  index precompute-once: {precompute_s:.1f}s; "
          f"render-only with summaries: {fmt(m_idx_pre)}", flush=True)
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)
    results["replay_pages"] = out


def section4(results: dict, reps: int):
    print("== §4 copy_lag_v2 full history per subnet ==", flush=True)
    out = {}
    for n in DEFAULT_NETUIDS:
        hist = load_snapshots(n)
        m, res = measure(lambda: copy_lag_v2(hist), reps)
        out[f"sn{n}"] = {"epochs_available": res.get("epochs_available"),
                         "epochs_used": res.get("epochs_used"),
                         "pairs_tested": res.get("pairs_tested"),
                         "pair_epoch_evaluations": res.get("pair_epoch_evaluations"),
                         "flagged": len(res.get("flagged") or []),
                         "below_threshold": len(res.get("below_threshold") or []),
                         "reason": res.get("reason"),
                         "copy_lag_v2_s": m}
        print(f"  SN{n:>2} epochs {res.get('epochs_used')}/{res.get('epochs_available')} used, "
              f"{res.get('pairs_tested')} pairs, {res.get('pair_epoch_evaluations')} pair-epochs, "
              f"{len(res.get('flagged') or [])} flagged: {fmt(m)}", flush=True)
        del hist, res
        gc.collect()
    results["copy_lag_v2"] = out
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)


def section5(results: dict, reps: int):
    print("== §5 snapshot.load_snapshots cost + growth projection to 10 Jan 2027 ==", flush=True)
    out = {"per_subnet": {}}
    for n in DEFAULT_NETUIDS:
        m, hist = measure(lambda: load_snapshots(n), reps)
        gz = sum(p.stat().st_size for p in
                 (data_dir() / "snapshots" / f"sn{n}").glob("*.json.gz"))
        out["per_subnet"][f"sn{n}"] = {
            "snapshots": len(hist), "gz_bytes": gz,
            "median": round(m["median"], 2), "min": round(m["min"], 2),
            "max": round(m["max"], 2), "runs": m["runs"],
            "ms_per_snapshot": round(1000 * m["median"] / max(len(hist), 1), 1)}
        print(f"  SN{n:>2} {len(hist)} snaps, {gz / 1e6:.1f} MB gz: {fmt(m)} "
              f"({1000 * m['median'] / len(hist):.0f} ms/snapshot)", flush=True)
        del hist
        gc.collect()
    # One sequential full-corpus load (what a naive all-subnet job pays).
    gc.collect()
    t0 = time.perf_counter()
    total_snaps = 0
    for n in DEFAULT_NETUIDS:
        total_snaps += len(load_snapshots(n))
        gc.collect()
    out["full_corpus_load_once_s"] = round(time.perf_counter() - t0, 1)
    out["full_corpus_snapshots"] = total_snaps
    print(f"  full-corpus sequential load (15 subnets, {total_snaps} snaps): "
          f"{out['full_corpus_load_once_s']}s", flush=True)

    # Projection: observed cadence from manifest + nominal 30-min cadence.
    rows = manifest_stats()
    ok = [r for r in rows if "file" in r and r.get("captured_at")]
    caps = sorted(r["captured_at"] for r in ok)
    first = datetime.fromisoformat(caps[0])
    last = datetime.fromisoformat(caps[-1])
    span_days = (last - first).total_seconds() / 86400
    per_subnet = len(ok) / 15
    observed_per_day = per_subnet / span_days
    avg_bytes = sum(r.get("bytes", 0) for r in ok) / len(ok)
    remain_days = (SUBMIT_DATE - last).total_seconds() / 86400
    cur_mb = sum(r.get("bytes", 0) for r in ok) / 1e6
    load_per_mb = (sum(v["median"] for v in out["per_subnet"].values())
                   / max(cur_mb, 1))
    proj = {}
    for label, per_day in (("observed_cadence", observed_per_day),
                           ("nominal_30min", 48.0)):
        add_snaps = per_day * remain_days * 15
        add_mb = add_snaps * avg_bytes / 1e6
        tot_mb = cur_mb + add_mb
        proj[label] = {
            "snapshots_per_day_per_subnet": round(per_day, 1),
            "additional_snapshots": int(add_snaps),
            "additional_mb": round(add_mb, 0),
            "projected_total_mb": round(tot_mb, 0),
            "projected_total_snapshots": int(len(ok) + add_snaps),
            "projected_full_load_s": round(tot_mb * load_per_mb, 0),
            "projected_per_subnet_load_s": round(
                tot_mb * load_per_mb / 15, 0),
        }
    out["projection"] = {
        "span_days": round(span_days, 2), "first_capture": caps[0],
        "last_capture": caps[-1], "remain_days_to_submit": round(remain_days, 1),
        "observed_snapshots_per_day_per_subnet": round(observed_per_day, 1),
        "avg_file_bytes": round(avg_bytes),
        "current_mb": round(cur_mb, 1),
        "load_s_per_mb": round(load_per_mb, 2),
        "scenarios": proj}
    print(f"  span {span_days:.2f}d, observed {observed_per_day:.1f} snaps/day/subnet, "
          f"avg file {avg_bytes:.0f} B, current {cur_mb:.1f} MB", flush=True)
    for label, p in proj.items():
        print(f"  {label}: +{p['additional_snapshots']} snaps / +{p['additional_mb']:.0f} MB "
              f"-> total {p['projected_total_mb']:.0f} MB, full load "
              f"~{p['projected_full_load_s']}s, per-subnet ~{p['projected_per_subnet_load_s']}s",
              flush=True)
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)
    results["load"] = out


def section7(results: dict, reps: int):
    """§7 build_all_replay: pages + index in ONE analysis pass per subnet.

    The current ``__main__`` entry point (R5). Compare with §3's old flow
    (pages batch + naive index = two full analysis passes).
    """
    print("== §7 build_all_replay batch (pages + index, one pass) ==", flush=True)
    TMP_OUT.mkdir(parents=True, exist_ok=True)
    m, paths = measure(
        lambda: build_all_replay(list(DEFAULT_NETUIDS), out_dir=TMP_OUT), reps)
    total_bytes = sum(p.stat().st_size for p in paths)
    out = {"batch_s": m, "files": len(paths),
           "total_html_bytes": total_bytes,
           "paths": [str(p) for p in paths]}
    print(f"  build_all_replay ({len(paths)} files, {total_bytes / 1e6:.2f} MB): "
          f"{fmt(m)}", flush=True)
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)
    results["build_all_replay"] = out


def _profile_top(fn, label: str, limit: int = 12):
    pr = cProfile.Profile()
    pr.enable()
    fn()
    pr.disable()
    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats("cumulative")
    ps.print_stats(limit)
    print(f"  -- cProfile {label} (top {limit} by cumulative) --", flush=True)
    for ln in s.getvalue().splitlines():
        if "ncalls" in ln or "forensics" in ln or "detectors" in ln \
                or "copylag" in ln or "replay" in ln or "yuma" in ln:
            print(f"     {ln.rstrip()}", flush=True)
    return s.getvalue()


def section6(results: dict):
    print("== §6 hotspot attribution (cProfile + call counts) ==", flush=True)
    out = {}
    # Call counts inside ONE analyze_snapshot (v2 off) on the widest subnet.
    counts = {}

    def counting(name):
        def deco(fn):
            def wrap(*a, **k):
                counts[name] = counts.get(name, 0) + 1
                return fn(*a, **k)
            return wrap
        return deco

    orig = {}
    for name in ("voter_vectors", "cosine", "tv_distance", "jaccard_support",
                 "pairwise_similarity", "similarity_clusters",
                 "effective_independent_voters"):
        orig[name] = getattr(detectors, name)
        setattr(detectors, name, counting(name)(orig[name]))
    hist = load_snapshots(22)
    analyze_snapshot(hist[-1], hist)
    for name, fn in orig.items():
        setattr(detectors, name, fn)
    out["analyze_call_counts_sn22"] = counts
    print(f"  analyze_snapshot SN22 latest: {counts}", flush=True)
    del hist
    gc.collect()

    hist = load_snapshots(22)
    out["profile_timeline_sn22"] = _profile_top(lambda: timeline(hist), "timeline SN22 (128 snaps)")
    del hist
    gc.collect()
    hist = load_snapshots(22)
    out["profile_analyze_sn22"] = _profile_top(
        lambda: analyze_snapshot(hist[-1], hist), "analyze_snapshot SN22 latest (v2 off)")
    del hist
    gc.collect()
    hist = load_snapshots(1)
    out["profile_copylag_v2_sn1"] = _profile_top(
        lambda: copy_lag_v2(hist), "copy_lag_v2 SN1 (128 epochs)")
    del hist
    gc.collect()
    print(f"  rss peak {rss_mb():.0f} MB", flush=True)
    results["hotspot"] = out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sections", default="0,1,2,3,4,5,6,7",
                    help="comma-separated section numbers to run")
    ap.add_argument("--reps", type=int, default=3,
                    help="repetitions per measurement (default 3)")
    args = ap.parse_args()
    wanted = {int(x) for x in args.sections.split(",") if x.strip()}
    order = [0, 1, 2, 5, 3, 4, 6, 7]
    results = {"started_at": datetime.now(timezone.utc).isoformat(),
               "reps": args.reps}
    print(f"bench.py reps={args.reps} sections={sorted(wanted)} "
          f"started {results['started_at']}", flush=True)
    print(f"loadavg at start: {[round(x, 2) for x in os.getloadavg()]}", flush=True)
    for sec in order:
        if sec not in wanted:
            continue
        fn = {0: section0, 1: section1, 2: section2, 3: section3,
              4: section4, 5: section5, 6: section6, 7: section7}[sec]
        print(f"  [loadavg before §{sec}: "
              f"{[round(x, 2) for x in os.getloadavg()]}]", flush=True)
        fn(results) if sec not in (1, 2, 3, 4, 5, 7) else fn(results, args.reps)
        results["rss_peak_mb"] = round(rss_mb(), 0)
        _save(results)
        print(f"  [saved {RESULTS_JSON} + mirror {RESULTS_MIRROR}]", flush=True)
    results["finished_at"] = datetime.now(timezone.utc).isoformat()
    _save(results)
    print(f"done {results['finished_at']} — results: {RESULTS_JSON} "
          f"(mirror: {RESULTS_MIRROR})", flush=True)


if __name__ == "__main__":
    main()
