# Performance audit — Incentive Forensics (R15, review-only)

**Date:** 11 Dec 2026 (runs 16:55–17:53 UTC / 23:55–00:53 WIB)
**Auditor:** R15 worker. **Scope:** `src/forensics/{detectors,replay,replay_ui,copylag,yuma,snapshot}.py`,
cached `data/` only. No network, no wallet, no signing, no TAO, no push.
**Harness:** `build/bench.py` (stdlib only, re-runnable — see §9).
**Machine:** 4 vCPU / 8 GB shared VM. Every measurement 3×; min / median / max reported.

## 0. Read this first — the code changed under the audit

Sibling review lanes edited `src/forensics/` **during** this audit, so there is no
single "the code" — there are three measured versions. Keep them straight:

| Round | When (UTC) | Code measured | Sections |
|---|---|---|---|
| 1 — baseline | 16:55–17:05, loadavg **17.8** | As read at task start (pre-R5) | §0, §1, §2, §5, calibration probe |
| — VM restart ~17:17, `/tmp` wiped; bench re-launched from workspace copy — | | | |
| 2 | 17:20–17:31, loadavg 10.8 → 2.5 | detectors@16:59, copylag@17:09 (two-pass + leave-one-out margin), replay@17:13 (soft/stake-only rows), replay_ui with `_effective_decomposition` already removed | §1, §3, §4, §6 |
| 3 — **current** | 17:36–17:53, loadavg 9.1 → 4.5 | As round 2 + replay_ui@17:30 (`build_all_replay`) | §1, §2, §3, §4, §7 |

**Headline numbers below are round 3 (current code) unless marked otherwise.**
Run-1 numbers are load-inflated (loadavg 17.8 on 4 CPUs) and pre-fix; they are
kept as before/after context, not as current truth. Absolute seconds on this
box swing several-fold with ambient load — compare **mins** across runs for
capacity, medians within a run for typical cost.

**Tests:** baseline at task start was **133 passed + 2 xfailed (84 s)**.
Re-run 17:57 UTC on the current tree: **269 passed, 1 failed, 1 xfailed (48 s)**.
The suite grew while I worked (new `test_gap_alert.py`, `test_review_fuzz.py`).
The 1 failure is `test_gap_alert.py::test_cli_exit_codes_and_json` — a
**time-bomb test, not a perf regression**: it pins `NOW = 2026-12-11 17:00 UTC`
for fixtures but the CLI under test uses the live clock, so once live-now
passes ~17:50 UTC the fixed 16:50 fixture reads as a 67-min gap over the
60-min bar (observed 17:57 UTC: gap 67.1 min, exit 1, expected 0). Worth a
fix by its owner (R10); out of scope here.

## 1. Verdict

| Question | Answer (current code, round 3) |
|---|---|
| (1) `analyze_snapshot`, latest snapshot | v2-off **0.00–0.06 s** median per subnet; v2-on **0.02–0.60 s**. Worst v2-on: SN22 0.60 s, SN13 0.56 s, SN75 0.53 s. One v2-on analyze per subnet × 15 ≈ **3.2 s total**. |
| (2) `replay.timeline()`, full history | **0.10–10.06 s** median per subnet. Worst: **SN75 10.06 s** (130 snaps, 77 ms/snap); next SN22 4.15 s, SN8 2.82 s, SN13 2.77 s. Sum over 15 subnets ≈ **31.6 s**. |
| (3) Replay pages + index | Old flow (pages then naive index): **~83–98 s warm combined** (min-sums), up to ~200 s under load — the "~70 s" figure is that flow on a quieter box. **New `build_all_replay`: 34.4 / 34.8 / 35.2 s (min/med/max)** for all 15 pages + index. **Yes, acceptable** for a batch/demo regen step (static files, run occasionally); not per-request, which it isn't. |
| (4) `copy_lag_v2`, full history | **0.01–0.21 s** per subnet. Worst: SN22 0.21 s, SN13/SN75 0.18 s. **SN1 is not the worst case — it costs 0.03 s**: 130 epochs available but 0 usable (longest consecutive run is 3 epochs with 0 usable lagged epochs; tempo 99 ≈ 20 min vs ~30-min cadence skips epochs, so v2 bails early). |
| (5) `load_snapshots` + growth | Per subnet **1.2–6.3 s median** (run 1, load-inflated; quiet-box loads ~0.6–2.6 s). Full corpus (1,945 snaps) **38.1 s**. By 10 Jan: **692 MB (observed cadence) / 839 MB (nominal 30-min)**; full load **~340 s / ~411 s**, per-subnet **~23 s / ~27 s**. Linear scaling, stays sane per-subnet. |
| (6) Biggest hotspot + cheapest fix | **Pairwise cosine/TV inside one `analyze_snapshot`** (see §7). Cheapest fix not yet implemented: **one shared pairwise table per call** (details §7). Expected ~50% off `analyze_snapshot` → batch ~35 s → ~20–25 s. |

## 2. (1) `analyze_snapshot` on the latest snapshot — v2 off vs on

Round 3, per subnet (seconds, min / median / max; voters/entries on the latest snapshot):

| Subnet | Voters | Entries | v2-off | v2-on | v2 epochs used | v2 pairs | v2 flagged |
|---|---:|---:|---|---|---|---|---:|---:|
| SN64 | 14 | 224 | 0.01 / 0.01 / 0.01 | 0.08 / 0.08 / 0.09 | 54 | 182 | 0 |
| SN4 | 10 | 39 | 0.00 / 0.00 / 0.00 | 0.03 / 0.03 / 0.04 | 55 | 90 | 0 |
| SN51 | 9 | 774 | 0.01 / 0.01 / 0.02 | 0.10 / 0.19 / 0.22 | 55 | 72 | 0 |
| SN1 | 10 | 45 | 0.00 / 0.00 / 0.00 | 0.06 / 0.06 / 0.07 | 0 | 0 | 0 |
| SN8 | 16 | 1565 | 0.02 / 0.03 / 0.03 | 0.28 / 0.55 / 0.79 | 55 | 156 | **15** |
| SN13 | 9 | 1734 | 0.02 / 0.03 / 0.05 | 0.46 / 0.56 / 0.72 | 55 | 56 | 0 |
| SN22 | 8 | 1992 | 0.02 / 0.05 / 0.05 | 0.57 / 0.60 / 0.60 | 51 | 84 | **5** |
| SN18 | 11 | 373 | 0.01 / 0.01 / 0.02 | 0.02 / 0.02 / 0.03 | 10 | 72 | 0 |
| SN3 | 1 | 3 | 0.00 / 0.00 / 0.00 | 0.01 / 0.02 / 0.02 | 51 | 0 | 0 |
| SN9 | 11 | 22 | 0.00 / 0.00 / 0.00 | 0.04 / 0.05 / 0.06 | 51 | 110 | 0 |
| SN19 | 13 | 315 | 0.01 / 0.01 / 0.01 | 0.01 / 0.02 / 0.02 | 4 | 72 | 0 |
| SN41 | 8 | 1262 | 0.01 / 0.02 / 0.02 | 0.14 / 0.15 / 0.26 | 51 | 56 | **3** |
| SN53 | 14 | 168 | 0.01 / 0.01 / 0.01 | 0.17 / 0.18 / 0.22 | 50 | 182 | 0 |
| SN28 | 10 | 1320 | 0.02 / 0.02 / 0.09 | 0.20 / 0.20 / 0.32 | 51 | 90 | 0 |
| SN75 | 12 | 1816 | 0.03 / 0.06 / 0.06 | 0.38 / 0.53 / 0.59 | 51 | 132 | 0 |

Notes:
- Cost tracks **vector width (entries), not voter count**: SN22 (8 voters, 1,992 entries)
  costs more than SN64 (14 voters, 224 entries). SN3 (1 voter) is ~free.
- v2-on is ~5–12× the v2-off cost on the same snapshot, but the absolute is
  small: the CLI runs v2 once per latest snapshot, ~3.2 s across all 15.
- **Before/after (confounded by load, same direction):** run 1 (old code, loadavg
  17.8) v2-on medians were 0.07–8.54 s (SN13 8.54, SN22 7.88, SN8 7.09).
  The drop is mostly the copylag two-pass rewrite (§8), plus a quieter box.
- **Flag counts moved between rounds — demo-facing warning:** SN8 0 → 15 flagged,
  SN41 0 → 3, SN22 4 → 5 (run 1 → rounds 2/3). Cause: the copylag leave-one-out
  margin recalibration, plus 1–2 added epochs as captures landed. Flags are
  margin-sensitive to history length; re-verify flagged pairs before presenting.

## 3. (2) `replay.timeline()` — full history per subnet

Round 3 (current code), seconds, min / median / max; per-snapshot median cost:

| Subnet | Snaps | Timeline | ms/snap |
|---|---:|---|---:|
| SN64 | 132 | 1.23 / 1.24 / 1.51 | 9 |
| SN4 | 132 | 0.28 / 0.35 / 0.44 | 3 |
| SN51 | 132 | 1.62 / 1.98 / 2.68 | 15 |
| SN1 | 132 | 0.39 / 0.49 / 0.55 | 4 |
| SN8 | 131 | 2.76 / 2.82 / 3.20 | 22 |
| SN13 | 131 | 2.67 / 2.77 / 3.00 | 21 |
| **SN22** | 130 | 3.51 / **4.15** / 4.15 | 32 |
| SN18 | 130 | 0.70 / 0.74 / 0.91 | 6 |
| SN3 | 130 | 0.09 / 0.10 / 0.10 | 1 |
| SN9 | 130 | 0.31 / 0.32 / 0.34 | 2 |
| SN19 | 130 | 0.73 / 0.78 / 0.84 | 6 |
| SN41 | 130 | 2.04 / 2.24 / 2.30 | 17 |
| SN53 | 130 | 0.73 / 0.78 / 1.00 | 6 |
| SN28 | 130 | 2.54 / 2.74 / 2.81 | 21 |
| **SN75** | 130 | 7.69 / **10.06** / 12.95 | 77 |
| **All 15 (sum of medians)** | 1,960 | **≈ 31.6 s** | — |

- **Worst subnet is SN75 (10.06 s median)** — 12 voters × ~151-entry vectors.
  Cost is ~linear in snapshots × (pairs × vector width); nothing superlinear.
- Run-1 (old code, loadavg 17.8) medians for comparison: SN75 15.00, SN22 13.94,
  SN51 13.02, SN13 12.27, SN8 7.03, SN64 3.88 s. Same ordering, ~1.5–4× slower
  under load. The per-snapshot ordering across subnets is stable across runs.
- `timeline()` leaves v2 off by design — the v2-on cost in §2 is *not* paid here.

## 4. (3) Replay pages, batch, index — where the time goes

### Batch totals (seconds, min / median / max, 3 reps)

| Flow | Batch total | Per-subnet page range (median) |
|---|---|---|
| Pages only, round 2 (quiet box) | 50.1 / 53.7 / 103.3 | 0.89–7.78 s |
| Pages only, round 3 (loadavg ~9) | 56.3 / 74.0 / 81.0 | 1.69–10.17 s |
| Index naive (re-analyses all), round 2 | 32.8 / 34.2 / 55.5 | — |
| Index naive, round 3 | 42.0 / 78.0 / 119.6 | — |
| Index render-only with precomputed summaries | **0.00 / 0.00 / 0.00** | — |
| **Old combined flow (pages + naive index)** | **~83–98 s warm (min-sums); up to ~200 s under load** | — |
| **`build_all_replay` (pages + index, one pass), round 3** | **34.4 / 34.8 / 35.2** (16 files, 385,159 B) | — |

**Is the ~70 s combined batch acceptable? Yes.** The "~70 s" figure is the old
flow's warm combined time on a quiet box (my min-sums: 82.9 s round 2, 98.3 s
round 3 — same ballpark given load variance). It is a batch regen step producing
static files, run occasionally before a demo — not per-request, not
user-facing-latency. And the current entry point (`__main__` now calls
`build_all_replay`) does the whole thing in **~35 s**, because the index no
longer re-analyses anything: the index was ~40% pure re-analysis overhead
(33–42 s of the old combined total), now ~0 s.

### Where the time goes inside one page

Per-subnet page = `load_snapshots` + `timeline` + alerts + `_per_epoch_rows` +
render. Measured decomposition (round 3, mins):

- **Timeline (analyze): ~65–75%** — the dominant cost, everywhere.
- **Load (gzip + JSON parse): ~20–30%.**
- **Decomposition: 0.000 s** — R5 already removed it (§8); direct probe:
  `_per_epoch_rows` 0.0003 s, `_render_replay_page` 0.001–0.002 s per subnet.
- **Alerts: ~0.000 s.** **Render: ~0.001–0.002 s** (25 KB HTML, ~55 epoch rows).
- The §3 attribution subtraction leaves ±1–7 s "render residuals" — **that is
  shared-CPU noise, not render**: component mins and page mins were sampled
  under different instantaneous load (loadavg swung 2.5–18.3 across the day).
  The direct render probe settles it: rendering is ~1–2 ms, i.e. <0.1% of a page.

Per-subnet page medians (round 3): SN75 8.67 s, SN13 10.17 s, SN22 7.24 s,
SN28 7.46 s, SN8 6.47 s, SN51 5.50 s, SN64 4.85 s, SN41 4.30 s, SN18 2.80 s,
SN1 2.72 s, SN53 2.67 s, SN19 2.44 s, SN4 1.93 s, SN3 1.95 s, SN9 1.69 s.
(HTML 6.4–53.6 KB per page; SN1's 53.6 KB is its 130-epoch table.)

## 5. (4) `copy_lag_v2` — full history per subnet

Round 3 (current code), seconds, min / median / max:

| Subnet | Epochs used / avail | Pairs | Pair-epochs | Flagged | Below | v2 time |
|---|---:|---:|---:|---:|---:|---|
| SN64 | 54 / 56 | 182 | 9,828 | 0 | 0 | 0.08 / 0.08 / 0.11 |
| SN4 | 55 / 57 | 90 | 4,032 | 0 | 0 | 0.02 / 0.03 / 0.03 |
| SN51 | 55 / 57 | 72 | 3,960 | 0 | 0 | 0.08 / 0.09 / 0.09 |
| SN1 | **0 / 130** | 0 | 0 | 0 | 0 | 0.03 / 0.03 / 0.03 |
| SN8 | 55 / 57 | 156 | 7,312 | **15** | 0 | 0.14 / 0.16 / 0.23 |
| SN13 | 55 / 57 | 56 | 3,080 | 0 | 4 | 0.18 / 0.18 / 0.18 |
| SN22 | 51 / 56 | 84 | 2,758 | **5** | 2 | 0.21 / 0.21 / 0.23 |
| SN18 | 10 / 13 | 72 | 720 | 0 | 0 | 0.01 / 0.01 / 0.01 |
| SN3 | 51 / 56 | 0 | 0 | 0 | 0 | 0.01 / 0.01 / 0.02 |
| SN9 | 51 / 56 | 110 | 5,610 | 0 | 0 | 0.03 / 0.03 / 0.03 |
| SN19 | 4 / 5 | 72 | 288 | 0 | 7 | 0.01 / 0.01 / 0.01 |
| SN41 | 51 / 56 | 56 | 2,856 | **3** | 0 | 0.14 / 0.14 / 0.15 |
| SN53 | 50 / 55 | 182 | 9,100 | 0 | 0 | 0.05 / 0.05 / 0.05 |
| SN75 | 51 / 56 | 132 | 6,732 | 0 | 0 | 0.18 / 0.18 / 0.18 |
| SN28 | 51 / 56 | 90 | 4,590 | 0 | 0 | 0.12 / 0.16 / 0.19 |
| **All 15 (sum of medians)** | | | | **23** | | **≈ 1.4 s** |

- **SN1 is not the worst case.** It has ~130 epochs available but **0 usable**:
  `insufficient_epochs: longest consecutive run has 3 epoch(s) with 0 usable
  lagged epoch(s), need >= 3 consecutive usable epochs (lag 1)`. Tempo 99
  (≈20 min) vs ~30-min capture cadence means snapshots skip epochs, so no
  3-consecutive-epoch run with consensus data exists — v2 bails in 0.03 s.
  (SN1's tempo-99 epochs are a data-shape finding, not a perf problem.)
- **Worst case is SN22 (0.21 s)**, then SN13/SN75 (0.18 s). All trivial.
  Cost tracks pair-epochs × vector width, with a pass-2 gate (§8).
- Before/after: the first-session calibration probe on the old code measured
  SN22 16.1 s, SN8 11.3 s, SN1 0.35 s standalone. The two-pass rewrite (§8)
  cut v2 by ~50–70×; the rest is the quieter box.

## 6. (5) `load_snapshots` cost as data grows

Run 1 (loadavg 17.8 — treat as upper bounds; quiet-box loads run ~0.6–2.6 s).
Per subnet (seconds, min / median / max; gzipped MB on disk):

| Subnet | Snaps | MB gz | Load |
|---|---:|---:|---|
| SN64 | 131 | 4.5 | 1.47 / 1.53 / 1.80 |
| SN4 | 131 | 3.2 | 2.81 / 3.99 / 4.89 |
| SN51 | 131 | 5.5 | 2.70 / 6.30 / 6.64 |
| SN1 | 131 | 3.5 | 1.47 / 1.68 / 4.69 |
| SN8 | 130 | 4.4 | 2.79 / 3.27 / 6.71 |
| SN13 | 130 | 5.7 | 1.87 / 2.10 / 3.67 |
| SN22 | 129 | 7.7 | 2.66 / 2.70 / 2.89 |
| SN18 | 129 | 4.4 | 1.27 / 1.32 / 1.54 |
| SN3 | 129 | 2.4 | 1.12 / 1.21 / 1.33 |
| SN9 | 129 | 3.7 | 1.22 / 1.37 / 1.48 |
| SN19 | 129 | 4.6 | 1.11 / 1.39 / 1.62 |
| SN41 | 129 | 7.2 | 2.00 / 2.09 / 2.34 |
| SN53 | 129 | 4.1 | 1.48 / 1.58 / 1.75 |
| SN28 | 129 | 6.1 | 1.99 / 2.10 / 2.82 |
| SN75 | 129 | 4.0 | 1.88 / 2.08 / 2.90 |
| **Full corpus, sequential (1,945 snaps)** | | **70.9 MB** | **38.1 s (one run)** |

Load is **linear in bytes** (gzip decompress + `json.load` per file; the
block-sort is O(n log n) over ≤~1,500 records — negligible). No superlinear
behaviour to fear. Per-snapshot load cost is flat (~9–48 ms under load).

### Projection to the 10 Jan 2027 submit date

Measured 11 Dec: captures 8 Dec 08:53 → 11 Dec 16:34 UTC (3.34 d span),
**38.8 snapshots/day/subnet observed** (not the nominal 48/day — the cron
averages ~37 min between captures, with historical gaps), avg file 36,437 B,
current total 70.9 MB / 1,930 snapshots. Remaining: ~29.4 days.

| Scenario | +Snapshots | +MB | Total MB | Total snaps | Full-corpus load | Per-subnet load |
|---|---|---:|---:|---:|---:|---:|---:|
| Observed cadence (38.8/day/subnet) | +17,050 | +621 | **692** | ~19,980 | **~339 s (~5.7 min)** | **~23 s** |
| Nominal 30-min cadence (48/day/subnet) | +21,087 | +768 | **839** | ~23,017 | **~411 s (~6.9 min)** | **~27 s** |

**Verdict: stays sane.** Per-subnet load is ~23–27 s by submit — the unit every
workflow actually pays (page build, timeline, v2 all load one subnet).
A full-corpus load becomes a ~6–7 min batch step: keep the existing per-subnet
lazy pattern and never hold all 15 parsed histories at once. (Memory: bench RSS
peaked at 421 MB with one subnet in memory at a time; a single parsed history
runs to order 100 MB as Python objects — inferred from the 158 MB RSS peak with
one history resident — so all 15 at once would be ~1.5 GB plus overhead on a
shared 8 GB box.)
A parsed cache (pickle/marshal of loaded histories) is **not** needed yet —
only if full-corpus loads become routine.

## 7. (6) Single biggest hotspot + cheapest proposed fix (not implemented)

### Evidence (round 2, §6 — current `detectors.py`/`copylag.py`)

One `analyze_snapshot` on SN22's latest snapshot (8 voters, 1,992 entries):

| Call | Count | What it means |
|---|---|---|
| `voter_vectors` | **7** | The same vectors are rebuilt 7× per call |
| `cosine` | **148** | 28 pairs × 3 passes (pairwise + clusters ×2) + 64 in `copy_lag`'s argmax |
| `jaccard_support` | 28 | Once, in `pairwise_similarity` |
| `tv_distance` | **120** | 28 + 28 in the two cluster passes + 64 in the soft-effective V² denom loop |
| `similarity_clusters` | 2 | Direct call + again inside `effective_independent_voters` |
| `pairwise_similarity` / `effective_independent_voters` | 1 each | |

cProfile, single analyze (SN22, 0.131 s under profiler): **`cosine` 148 calls =
0.064 s cumtime — 49% of the whole call**; `copy_lag` 0.048 s; `effective…`
0.036 s; `tv_distance` 130 calls 0.035 s. cProfile, full `timeline` (SN22,
129 snaps): `cosine` 18,544 calls / 6.97 s cumtime; `tv_distance` 16,380 calls /
6.77 s; the TV inner-sum genexpr 4,091,555 iterations / 5.65 s; `voter_vectors`
1,030 calls / 3.95 s; `copy_lag` 129 calls / 3.99 s. (Profiler absolutes are
inflated; the ranking is the finding.)

**Hotspot: the pairwise cosine/TV computation inside one `analyze_snapshot`,
recomputed three times over the same pairs** — `pairwise_similarity`,
`similarity_clusters` (called twice: directly, and again inside
`effective_independent_voters`), and the soft-effective V² `tv_distance` denom
loop — on top of 7 redundant `voter_vectors` rebuilds. Everything else is
small: Yuma validation does not appear in the profile top lines; `copy_lag` v1
is ~1/3 of an analyze and is itself mostly the same cosine calls; render,
alerts, decomposition are ~0 (see §4).

### Proposed fix — one shared pairwise table per `analyze_snapshot` call

In `detectors.analyze_snapshot`, build `vecs = voter_vectors(active)` **once**
and compute **one pairwise table** — `{cosine, tv, jaccard}` per unordered
voter pair — then pass it (or `vecs` + the table) into `pairwise_similarity`,
`similarity_clusters`, and `effective_independent_voters` (the denom loop reads
TV for ordered pairs incl. self-pairs, TV = 0, derivable from the same table),
and into `copy_lag` for its argmax. Pure memoization **within a single call**:
identical floats, no behaviour change, no cross-snapshot cache and no
invalidation to get wrong. Touch `detectors.py` only, on the order of ~100 lines.

**Expected saving:** cosine calls 148 → 28 per snapshot on SN22; TV 120 → ~28–64;
rebuilds 7 → 1. Roughly **~50% off `analyze_snapshot`** → timeline SN75
10.1 s → ~5 s, SN22 4.2 s → ~2 s, `build_all_replay` ~35 s → ~20–25 s.
Cheaper fallback if the table refactor is judged too invasive: thread the
already-built `vecs` dict through as an optional argument (kills the 7 rebuilds
only, ~10–15%). Do **not** cache across snapshots — records are distinct
objects and the win is all within one call.

## 8. Already fixed during this audit — verified, not re-proposed

Two of the three candidate fixes in the brief were implemented by sibling lanes
while I measured. I verified each with before/after numbers; they are done.

1. **Decomposition double-pass in `replay_ui` — removed (R5).** Old
   `_effective_decomposition` re-derived soft/stake-only numbers per snapshot
   with a second V² TV loop. First-session probe (old code): SN22 5.38 s vs
   timeline 25.8 s (21%), SN8 3.47 s vs 26.3 s (13%), SN1 0.30 s vs 4.8 s (6%)
   — R5's docstring says 12–18%; consistent. Now `replay.timeline` rows carry
   both numbers and `_per_epoch_rows` is a trivial merge: **0.0003 s** probed.
2. **Pages-then-index double analysis — removed (R5, `build_all_replay`).**
   Old flow re-analysed every history for the index (32.8–42.0 s min). New
   `_replay_history_data` + `build_all_replay` shares rows/alerts: **index
   render-only 0.00 s; full batch 34.4–35.2 s** vs old combined ~83–98 s warm.
3. **`copy_lag_v2` two-pass + precomputed norms + leave-one-out margin**
   (copylag rewrite, ~17:09 UTC). Pass 1 computes cosine-only excess for all
   pair-epochs; TV/tail-cosine (pass 2) run only for pairs whose median excess
   beats the margin; `_dot_cos` uses precomputed norms. Standalone v2: SN22
   16.1 s → 0.21 s, SN8 11.3 s → 0.16 s (old code + loaded box → new code +
   quieter box; the structural change is the bulk of it). **Side effect:**
   the leave-one-out margin changed flag decisions (SN8 0 → 15 flagged) —
   re-verify flags before presenting (§2 note).

## 9. Reproducibility

```bash
cd ~/workspace/bittensor-global/build
.venv/bin/python bench.py [--sections 1,2,3,4,5,6,7] [--reps 3]
```

- `bench.py` is the audit's only new file in `build/` (stdlib only, no src/test
  edits, cached data only, no network). Sections: 0 env census, 1 analyze
  latest (v2 off/on), 2 timeline, 3 pages + index (old flow), 4 copy_lag_v2,
  5 load + projection, 6 cProfile/call counts, 7 `build_all_replay`.
- Results JSON is written to `/tmp/bench-results-2026-12-11.json` plus a mirror
  at `~/workspace/bench-results-2026-12-11.json` (the mirror exists because a
  VM replacement mid-audit wiped `/tmp`; the round-2 JSON was lost that way and
  its numbers survive only in this report). Replay pages render to
  `/tmp/bench-replay-2026-12-11/`, never to `reports/`.
- Baseline tests (start of audit): 133 passed + 2 xfailed in 83.9 s.
  Current tree (17:57 UTC): 269 passed, 1 failed (time-bomb test, §0), 1 xfailed.
- Data note: snapshots kept landing during the audit (1,930 → 1,960 manifest
  rows); latest captures at report time 17:32–17:34 UTC, all 15 subnets.
