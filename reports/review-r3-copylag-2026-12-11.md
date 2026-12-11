# R3 review — copy-lag v2 math deep review (2026-12-11)

Worker R3 (re-run). Scope: `src/forensics/copylag.py` + `tests/test_copylag_v2.py`
only. Baseline (first run of session): 214 passed, 2 failed, 1 xfailed — the
2 failures were in `test_forensics_extra.py` / `test_review_fuzz.py`, files
being rewritten by parallel workers at the time; final full-suite run:
**251 passed, 1 xfailed, 0 failed** (count grew because parallel workers
added tests mid-session). Copylag tests: 11 → **20 passed**.

## Bugs found and fixed (all with fail-before / pass-after tests)

### P0 — margin self-contamination: a real copier in a small saturated subnet could never flag

The null (pooled per-epoch excesses) contained the tested pair's own
excesses. With 3–4 voters a copier contributes 4 of 24–48 null values
(8–17%), so the pooled p95 **equalled the copier's own score** and the
strict `score > margin` test could never fire — the copier vanished from
both `flagged` and `below_threshold` (silent false negative).

| voters | null_n | pooled p95 / margin | copier score | flagged before | flagged after |
|---|---|---|---|---|---|
| 3 (1 bg) | 24 | 0.447368 | 0.447368 | 0 | 1 |
| 4 (2 bg) | 48 | 0.447368 | 0.447368 | 0 | 1 |
| 6 (4 bg) | 120 | 0.0 | 0.447368 | 1 | 1 |
| 12 (10 bg) | 528 | 0.0 | 0.447368 | 1 | 1 |
| 32 (30 bg) | 3968 | 0.0 | 0.447368 | 1 | 1 |

Stress construction: background voters all hold fixed `{10: 0.5, 11: 0.5}`
(pairwise cosine 1.0, raw p95 = 1.0, `saturated=True`), leader rotates
`V_e`, follower copies `V_{e-1}`, consensus fixed and disjoint from the
leader. **Stress outcome after fix: the real copier flags at every voter
count, including 3 voters.**

Fix: per-pair leave-one-out decision margin — each candidate pair (f, l)
is judged against `max(0, p95)` of the null with that pair's **row and
column** removed (every pair sharing follower f or leader l), via exact
order-statistic helper `_percentile_excluding` (validated against brute
force: 0 mismatches in 4000 random duplicate-heavy trials + 200 in-test
trials). Row+column, not pair-only, because pair-only still fails the
two-copier case: two copiers of one leader in a 4-voter subnet leave the
other's 4 large excesses in a 44-value null, p95 lands exactly on the
score (0.447368), neither flags. After row+column exclusion both flag
(score 0.447368, decision margin 0.0). The headline `result["margin"]`
stays the pooled p95 for reference; each entry carries its own decision
margin. With ≥ 6 voters the LOPO margin only ever lowers the bar toward
the honest null.

Tests: `test_r3_saturated_small_subnet_real_copier_is_flagged`,
`test_r3_two_copiers_same_leader_small_subnet`.

### P0 — rows pooled across runs diluted a real signal to invisibility

`rows` was keyed by (f, l) across all runs, so the score was a median over
non-consecutive epochs. Copier active in run 1 (epochs 0–4) and idle in
run 2 (epochs 10–14): pooled median over 8 epochs was negative, the pair
appeared in **neither** list. Fix: aggregate per (run, pair); dedupe
across runs keeps the highest score (the pre-existing dedupe code already
assumed per-run entries). After fix the run-1 copier flags with epochs
`[1, 2, 3, 4]`, `epoch_start/end` no longer span the gap.

Test: `test_r3_copy_in_one_run_only_still_flags`.

### P1 — tail_cosine argmax tie flips the 0.99 gate

With u16-quantized shares two miners can tie exactly on `a_m + b_m`,
and which one `max()` drops can flip the gate: observed 0.8953 vs 0.9921
and 0.6285 vs 0.9901 on the same pairs (brute-forced over quantized
grids; near-tie spread up to 0.0714). Fix: when the head is tied, take
the **minimum** tail cosine over the tied candidates (least favourable
reading), so a flag never rests on an arbitrary tie-break. Unique tops
unchanged; support-2 identical vectors still give tail cosine 1.0
(singleton tail after dropping one tied miner).

Test: `test_r3_tail_cosine_tied_top_takes_conservative_reading`
(old code returned 0.9901 on the tie case; now 0.6285).

### P1 — malformed consensus rows crashed the run / produced negative shares

`_consensus_vector` did `int(n["uid"])` unguarded: a neuron row without
`uid` raised `KeyError` and killed the whole run. Negative consensus
values normalized into negative shares (e.g. `{-0.5, 1.0}` → `{-1.0, 2.0}`).
Fix: skip rows without `uid`, clamp negatives to 0, skip non-finite
values. All-zero consensus still returns `None` (epoch skipped, noted);
tiny-positive totals normalize fine.

Test: `test_r3_consensus_vector_ignores_malformed_neurons`.

### Perf — two-pass split + precomputed norms (no accidental quadratic)

Cost is inherently O(E·n²·s), but the constant was ~3.5× too high:
TV + tail-cosine were computed for every pair-epoch although only
score-passing pairs ever need them, and `cosine()` recomputed each
vector's norm once per partner. Fix: pass 1 computes excesses only
(dot products, norms precomputed once per epoch — bit-identical
arithmetic to `detectors.cosine`); pass 2 computes TV/tail/ordering
only for pairs whose median excess beats their leave-one-out margin.
`pairs_tested` / `pair_epoch_evaluations` semantics unchanged.

| history | before | after |
|---|---|---|
| SN64 (131 snaps, 54 used epochs, 182 pairs, 9,828 evals) | 2.87 s | 0.17 s |
| synthetic 64 voters × 60 epochs (237,888 evals) | 138.5 s | ~11 s |
| synthetic 32 voters × 30 epochs (28,768 evals) | 41 s (profiled) | < 2 s |

Test: `test_r3_worst_case_history_finishes_fast` (32×30, asserts
28,768 evals, 992 pairs, < 60 s).

## Verified correct (no change needed)

- **Epoch grouping.** Latest-snapshot-per-epoch wins (existing test);
  non-consecutive runs handled (`qualifying` requires ≥ min_epochs usable
  in one run); tempo missing everywhere → all 5 records skipped, counted,
  `insufficient_epochs` (new test); tempo via `metagraph.subnet` only
  still flags (new test). SN1 (longest history: 131 snaps, tempo 99,
  129 epochs available) yields **0 usable epochs** — 30-min cadence vs
  ~20-min tempo means almost no 3-consecutive-epoch run exists; the
  detector honestly returns `insufficient_epochs` in 0.11 s. A tempo
  change mid-history fragments epoch indices the same honest way.
- **Floor-at-0.** The floor cannot hide a real copier: it only binds when
  the pooled p95 is negative, and a copier's median excess is positive
  by construction. The hiding risk is the p95 itself in high-variance
  subnets (SN18 margin 0.154812 — a weak copier with median excess 0.10
  would not flag); that is the design trade-off (5% per-epoch FP
  control), not a bug. Shared-model test (b) still passes: excess exactly
  0, score never beats margin 0.
- **Ordering gate.** `follower_last_update_block > leader_last_update_block`
  matches lane-06 §5; missing block on either side → epoch does not count
  (new test: both directions leave a flag on epochs `[1, 3, 4]`, k=3).
  Ordering is deliberately stricter than K−1 (requires ALL k epochs;
  TV/tail allow one miss) — pinned by existing
  `test_ordering_gate_blocks_stale_follower`.
- **Persistence K−1 of K.** Jitter (TV 0.03) in 1 of 4 epochs → still
  flagged (`all_ok` = 3 = k−1); jitter in 2 of 4 → below-threshold with
  `tv` + `persistence` failed.
- **Real data unchanged.** SN64: margin 0.0002, saturated, 0 flagged,
  0 below. SN18: margin 0.154812 (was 0.170617 in the 11 Dec comment —
  snapshot data grew), 0 flagged, 0 below. Per-run scoring did not
  create short-run false flags on either subnet.

## Left unfixed / limitations (documented, not bugs in this scope)

- **Ordering proxy leniency.** The code compares against the leader's
  `last_update_block` in the lagged epoch — the commit block, not the
  reveal block (reveal is up to one commit-reveal period later). A
  follower updating between commit and reveal passes ordering although
  it could not have seen the weights. No reveal timestamp exists in the
  snapshot record (verified: voter/neuron keys carry `last_update_block`
  and `updated_at_block` only), so this cannot be tightened from data;
  the consensus-baseline subtraction is the backstop for that case.
- **Identical-block snapshots.** Later record in list order wins; no
  timestamp in the record breaks the tie. Deterministic for a given
  input order, arbitrary across orderings.
- **Empty-voters records count as available epochs.** A snapshot with
  `weights.voters == []` passes the `_epoch_map` filter and inflates
  `epochs_available` by 1 (it contributes no pairs). Cosmetic only.
- **Short-run false-positive rate.** The p95-of-per-epoch-excess margin
  is calibrated for the pooled statistic; a K=3–4 run's median has a
  higher per-pair FP rate than a K=50 run's. SN64/SN18 stay at zero
  flags after the change, but a short run on a noisier subnet could
  flag on score alone — read score magnitude + `saturated` before
  trusting a short-run flag.
- **Three-plus copiers in a tiny subnet** can still mask each other
  (row+column exclusion removes at most ~2n−1 of n(n−1) pairs; with
  3 copiers of one leader among 4 voters the remaining null still holds
  copier excesses). No fix attempted — needs a fundamentally different
  null (e.g. median-statistic calibration), which would change SN64/SN18
  behaviour; left for the coordinator.
