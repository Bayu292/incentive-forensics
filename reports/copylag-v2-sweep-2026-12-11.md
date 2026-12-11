# copy-lag v2 real-data sweep — all 15 subnets

- **Worker:** R4 (review), read-only — no `src/` file was edited, no push, no TAO, no wallet.
- **Run:** started 2026-12-11 23:41 WIB, finished 2026-12-12 ~00:00 WIB.
- **Code:** `src/forensics/copylag.py` (`copy_lag_v2`), tests in `tests/test_copylag_v2.py` (11/11 pass on this data, see §6).
- **Data:** cached snapshots only, `data/snapshots/sn{1,3,4,8,9,13,18,19,22,28,41,51,53,64,75}` — **1,930 snapshots** total, blocks **9,676,254 – 9,700,214** (latest block overall 9,700,214 on SN18/SN19/SN53; per-subnet latest blocks in the table). Snapshot counts grow as the cron appends; re-run to refresh.
- **Method:** `copy_lag_v2(history)` with defaults (lag_epochs=1, min_epochs=3, tv_max=0.02, tail_cos_min=0.99, calibrated margin) over each subnet's FULL cached history; sensitivity at lag_epochs=2; noise floor at explicit margin=0.0 (lag 1). "Top median excess" (last column) is computed by a read-only scratch helper reusing `copylag` internals (`/tmp/copylag_sweep.py`, raw JSON at `/tmp/copylag-sweep-2026-12-11.json`): the highest median per-epoch excess score of any ordered pair, regardless of margin — it pools counted epochs across runs, so its `epochs_counted` can exceed v2's per-run count by 1–2; v2's own numbers are authoritative.
- **Scale bar:** the synthetic true copier in `test_copylag_v2.py` (a) scores **0.447**. Anything at ≤0.01 is two orders of magnitude below a real copy signal; anything at ~1e-04 is four orders below — noise.

## Summary table (lag 1, calibrated margin, unless noted)

| SN | snaps | latest blk | epochs avail/used | pairs | evals | margin (null p95) | null p50 | raw cos p95 | saturated | flagged L1 | below L1 | flagged L2 | below L2 | flags @ margin 0.0 | top median excess (L1) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---|
| 1 | 130 | 9,700,154 | 128 / **0** | 0 | 0 | — | — | — | — | 0 | 0 | 0 | 0 | 0 | −0.0 (f28→l226/252/253) |
| 3 | 128 | 9,700,184 | 55 / 50 | 0 | 0 | — | — | — | No | 0 | 0 | 0 | 0 | 0 | — (no pairs exist) |
| 4 | 130 | 9,700,184 | 56 / 54 | 90 | 3,960 | 0.0 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | 0 | 0.0 (f6→l28/31/50) |
| 8 | 129 | 9,700,184 | 56 / 54 | 156 | 7,180 | 0.0 | −0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | 0 | 0.0 (f1→l27/31/96) |
| 9 | 128 | 9,700,184 | 55 / 50 | 110 | 5,500 | 0.0 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | 0 | 0.0 (f22→l40/64/68) |
| 13 | 129 | 9,700,174 | 56 / 54 | 56 | 3,024 | 0.000004 | −0.000002 | 0.999998 | Yes | 0 | **1** | 0 | 0 | 0 | 0.000005 (f247→l89) |
| 18 | 128 | 9,700,214 | 13 / 10 | 72 | 720 | 0.154812 | −0.009507 | 1.0 | Yes | 0 | 0 | 0 | 0 | **6** | 0.000002 (f10→l26) |
| 19 | 128 | 9,700,214 | 5 / 4 | 72 | 288 | 0.004603 | 0.0 | 1.0 | Yes | 0 | **7** | 0 | 0 | 0 | 0.00477 (f20→l61/67/103) |
| 22 | 128 | 9,700,174 | 55 / 50 | 84 | 2,702 | 0.000088 | −0.000019 | 0.999951 | Yes | **4** | 0 | **1** | **2** | **22** | 0.000109 (f131→l21) |
| 28 | 128 | 9,700,164 | 55 / 50 | 90 | 4,500 | 0.186793 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | 0 | **0.057895** (f14→l3/9/18) |
| 41 | 128 | 9,700,154 | 55 / 50 | 56 | 2,800 | 0.000527 | −0.000036 | 1.0 | Yes | 0 | 0 | 0 | 0 | **6** | 0.000249 (f36→l55) |
| 51 | 130 | 9,700,144 | 56 / 54 | 72 | 3,888 | 0.000226 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | **4** | 0.000063 (f41→l3/189) |
| 53 | 128 | 9,700,214 | 55 / 50 | 182 | 9,100 | 0.0 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | 0 | −0.0 (f0→l11/20/45) |
| 64 | 130 | 9,700,204 | 56 / 54 | 182 | 9,828 | 0.0002 | −0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | **43** | 0.000038 (f6/61/158→l147) |
| 75 | 128 | 9,700,194 | 55 / 50 | 132 | 6,600 | 0.0 | 0.0 | 1.0 | Yes | 0 | 0 | 0 | 0 | **30** | 0.0 (f0→l12/13/34) |
| **Total** | **1,930** | — | — | **1,354** | **60,090** | — | — | — | **13/13 testable** | **4** | **8** | **1** | **2** | **111** | max **0.0579** (SN28) |

Notes on the table: "Below L1/L2" = `below_threshold`: score above margin but a gate failed. Margin 0.0 counts are lag-1 `flagged` at explicit margin=0.0 (the noise floor). SN1/SN3 have no calibrated margin (no testable pairs / no usable epochs). SN28 at lag 2 is the one non-saturated run (raw p95 < 0.99, margin 0.144039, 0 flags).

## Headline

**v2's zero on SN64/SN18 is consistent across all 15 subnets — with one asterisk, SN22.** SN22 is the only subnet where v2 flags anything at the calibrated margin (4 pairs at lag 1, 1 at lag 2), but all five flags score **0.00009–0.00011** — ~4,000× below the synthetic true-copier score of 0.447 and inside the subnet's own noise band (null p95 = 0.000088). No subnet has a near-miss with a score far above its margin: the largest score-to-margin ratio anywhere is SN19's 0.00477 vs 0.004603 (×1.04, and it fails the ordering gate), and the largest absolute top excess anywhere is SN28's 0.0579 — which sits **below** SN28's own margin of 0.187 and is identical across three different leaders, i.e. a saturation artifact, not leader-specific copying.

## Per-subnet notes

### SN22 — the only flags in the sweep (noise-level, not a finding)
- Lag 1, margin 0.000088 (null p95; null p50 −0.000019; raw pairwise cosine p95 0.999951; saturated=True; null_n 2,702). 50 epochs used (single run 26895–26944), 84 pairs, 2,702 evals.
- Flagged (all follower **131**, stake share **0.2748** — ~27.5% of active stake, so the exposure number looks alarming; the scores say otherwise):
  | follower → leader | score | margin | epochs | TV med | tail med | gates (tv/tail/ord/all) |
  |---:|---:|---:|---:|---:|---:|---|
  | 131 → 21 | 0.000109 | 0.000088 | 17 (26928–26944) | 0.008772 | 0.995618 | 17/17/17/17 |
  | 131 → 58 | 0.000100 | 0.000088 | 50 (26895–26944) | 0.006129 | 0.996297 | 50/49/50/49 |
  | 131 → 227 | 0.000095 | 0.000088 | 50 (26895–26944) | 0.008154 | 0.996198 | 50/49/50/49 |
  | 131 → 24 | 0.000090 | 0.000088 | 20 (26907–26926) | 0.008091 | 0.996619 | 20/20/20/20 |
- Why this is noise, not copying: (1) scores are 1e-04 — a true lag-1 copier scores ~0.45 in the synthetic suite; (2) the SAME follower flags against FOUR different leaders, and at margin 0.0 it flags 22 pairs (incl. followers 184, 123, 10) — the signature of a saturated subnet where every vector is near-identical to every other, so "beats consensus by 1e-04" is a rounding-level distinction, not a leader-specific relationship; (3) the margin itself is 8.8e-05, i.e. the detector is operating at the 5th decimal place.
- Lag 2 sensitivity: 1 flag (**22 → 21**, score 0.000110 vs margin 0.000109, 16 epochs, TV 0.012408, tail 0.99292, stake 0.0041) and 2 below-threshold (**131 → 21**, score 0.000117, fails tail 9/16 + persistence; **131 → 227**, score 0.000110, fails tv + tail + persistence 34/49). A genuine lag-1 copier must NOT flag at lag 2 (synthetic test (a) negative control) — the L2 flag is on a different follower and also at 1e-04, so it corroborates "noise floor", not copying. The L2 top excesses (131→21: 0.000117, TV 0.0169) fail the tail gate.
- Stake-weighted exposure reported by v2 for SN22 is 0.274808 — entirely driven by follower 131's stake, not by evidence strength. Do not quote it without the scores.

### SN19 — 7 below-threshold, all the same follower vs 7 leaders (saturation artifact)
- Only 5 epochs available, 4 used (run 1344–1347), 72 pairs, 288 evals. Margin 0.004603, raw p95 1.0, saturated.
- All 7: follower **20** → leaders 61, 67, 103, 124, 202, 221, 241, IDENTICAL score **0.00477**, TV median **0.0**, tail median **1.0**, gates tv 3/4, tail 4/4, ordering **3/4**, all_ok 3/4; failed gate: **ordering** only; stake share 0.010232.
- Identical score/TV/tail across 7 different leaders = follower 20's vector is exactly equal to many leaders' lagged vectors (everyone's vector is the same in this saturated subnet), not copying of a specific leader. It also fails ordering in 1 of 4 epochs, and the history is only 4 epochs deep — the thinnest in the sweep. At lag 2 the same pairs score 0.006198 but TV jumps to 0.0356 (fails TV). Not a lead; re-check when SN19 has ≥10 epochs.

### SN13 — 1 below-threshold, noise
- 54 epochs used (runs 26879–26882 + 26895–26944), 56 pairs, margin 0.000004. Pair **247 → 89**: score 0.000005 vs margin 0.000004, 54 epochs, TV 0.002565, tail 0.995623, gates tv 53/54, tail 49/54, ordering 53/54, all_ok 48/54; failed: tail_cosine, ordering, persistence. Stake 0.126093. At margin 0.0 there are 9 below-threshold pairs and 0 flags — the subnet's entire excess distribution lives at ~1e-06..5e-06. Nothing here.

### SN28 — highest top excess in the sweep, still below its own margin
- 50 epochs used, 90 pairs, margin **0.186793** — the highest calibrated margin in the sweep (null p50 0.0, null p95 0.187, null_n 4,500): SN28's per-epoch excesses have a fat positive tail, i.e. vectors genuinely diverge more here (same family as SN18). Top median excess **0.057895** for follower **14** → leaders 3, 9, 18 (TV 0.0, tail 1.0, 52 epochs) — identical across 3 leaders again, and 3× BELOW the margin. At lag 2 the same pairs score 0.014618 with TV 0.2473 (fails TV by 12×) and tail 0.9149 (fails tail). At margin 0.0: 0 flags, 24 below-threshold. Verdict: the most "divergent" subnet, and still no pair survives its own null. Worth watching on re-sweeps (if a future margin drops while the 0.058 persists, re-examine), but not a flag today.

### SN18 — margin drifted down since 23:30, still zero
- 10 epochs used (run 5380–5389; 13 available), 72 pairs, margin **0.154812** (was 0.170617 at ~23:30 in `test_copylag_v2.py`'s comment — data grew 127 → 128 snapshots; raw p95 is now 1.0, saturated=True). Top median excess 0.000002 (f10→l26; TV 0.3366, tail 0.6704 — fails both gates by an order of magnitude). At margin 0.0: 6 flags, 12 below — all noise (top score 2e-06). Lag 2: margin 0.171519, 0 flags. Consistent with the earlier zero.

### SN64 — reproduces the test comment almost exactly
- 54 epochs used (runs 26879–26882 + 26896–26945), 182 pairs, 9,828 evals, margin 0.0002, raw p95 1.0, saturated. 0 flagged, 0 below. Top median excess 0.000038 (followers 6/61/158 vs leader 147 — same leader, three followers, again a shared-vector artifact). At margin 0.0: **43 flags** (matches the test comment's "SN64 would flag 43 pairs"), 16 below — the noise floor the p95 calibration exists to suppress. Lag 2: margin 0.000559, 0 flags; L2 top excess 0.000115 (f225/234→l46).

### SN75 — clean zero, big margin-0.0 floor
- 50 epochs used, 132 pairs, margin 0.0 (null p95 0.0), 0 flagged, 0 below, top excess 0.0. At margin 0.0: **30 flags** — the second-largest noise floor after SN64. Lag 2 identical (0/0, margin 0.0). Saturated, vectors near-identical.

### SN4 / SN8 / SN9 / SN53 — exact-zero subnets
- Margins 0.0, null p95 0.0, top excess exactly 0.0, 0 flags at margin 0.0 too (SN4: 90 pairs; SN8: 156; SN9: 110; SN53: 182). In these subnets every follower's lagged vector matches its own past vector and consensus exactly (excess ≤ 0 everywhere) — fully converged, nothing to distinguish. SN53's top pairs are all follower 0 (TV 0.000063, tail 1.0, score −0.0).

### SN41 / SN51 — small margins, small noise floors
- SN41: margin 0.000527, top excess 0.000249 (f36→l55, TV 0.0, tail 1.0); margin 0.0 → 6 flags. Lag 2 margin 0.000942, 0 flags.
- SN51: margin 0.000226, top excess 0.000063 (f41→l3/189, TV 0.0, tail 1.0); margin 0.0 → 4 flags, 14 below. Lag 2 margin 0.000227, 0 flags; L2 top excess 0.000029 with TV 0.0168 (fails tail 0.988 < 0.99).

### SN1 — UNTESTABLE by v2 as configured (tempo 99)
- 130 snapshots, 128 epochs available, **0 used**. Tempo is **99 blocks** (all other subnets: 360), while snapshots arrive ~every 150 blocks — so epoch indices advance ~1.5 per snapshot: gaps of 2 dominate (65× gap-2, 59× gap-1, 2× gap-4, 1× gap-44). Longest consecutive run is only **3 epochs** (97844–97846, 97894–97896), giving at most 2 usable lagged epochs < min_epochs 3. Consensus data is present in all 128 epochs and last_update_block in 50/50 sampled voters; the blocker is purely the consecutive-run requirement vs tempo/cadence. A run-pooled helper (not v2) finds pairs with up to 67 counted epochs and top excess ~1e-06 — no signal, but that is not a v2 result. Fix options for the coordinator: snapshot SN1 more often, or allow min_epochs=2 / non-consecutive usable epochs for short-tempo subnets. SN1 has 9 voters/epoch, so it is testable in principle.

### SN3 — UNTESTABLE structurally (1 active voter)
- 55 epochs available, 50 used (longest run 51 epochs, 26894–26944), consensus present, **0 pairs tested, null_n 0**. Diagnostic: exactly **1 active voter in every epoch** (min/p50/max = 1) — with a single voter there are no ordered (follower, leader) pairs at all. Nothing v2 can do here; it is a property of the subnet's cached data (verify against chain whether SN3 genuinely has 1 active voter or the snapshot is dropping voters — see §5).

## Sensitivity (lag_epochs=2) and noise floor (margin=0.0)

- **Lag 2:** 14/15 subnets 0 flags / 0 below. Only SN22: 1 flag (22→21, 0.000110) + 2 below (131→21/227, tail/TV failures). No subnet's lag-2 result strengthens its lag-1 result; SN22's L2 flag is a different follower at the same 1e-04 magnitude.
- **Margin 0.0 (lag 1):** 111 pairs would flag across 6 subnets — SN64 43, SN75 30, SN22 22, SN18 6, SN41 6, SN51 4 — and 0 in the other 9. Every one of those scores is ≤0.00011 except SN18's (≤2e-06 top excess) — i.e. the entire noise floor is at most ~1e-04. This is the calibration doing its job: with the p95 margin, the sweep total is 4 flags; without it, 111. Any future margin change must be justified against this floor, not against zero.
- **Below-threshold totals (calibrated margin, lag 1):** 8 pairs — SN19 7, SN13 1. No subnet has a below-threshold pair whose score is far above its margin (max ratio 1.04×, SN19).

## Judgment

1. **v2's SN64/SN18 zero generalizes.** 13 of 15 subnets are fully testable and saturated (raw pairwise cosine p95 ≥ 0.99 in every one at lag 1); 12 of those 13 return exactly zero flags and zero below-threshold pairs at the calibrated margin. The consensus-baseline subtraction is doing what review §5 designed it to do: in saturated subnets, no follower beats consensus by a meaningful excess.
2. **SN22 is the only subnet where v2 "says something", and what it says is "noise at the 4th decimal place".** Four flags, all follower 131 vs different leaders, scores 9.0e-05–1.09e-04 against a margin of 8.8e-05. A real copier scores ~0.45. The pattern (one follower vs many leaders + 22 flags at margin 0.0) is the saturated-subnet multiple-comparisons artifact, not leader-specific copying. The 27.5% stake share of follower 131 makes the exposure number look serious — it is not evidence; report the scores, not the exposure.
3. **The most interesting numbers are not flags:** SN28's 0.0579 top excess vs its 0.187 margin (the fattest null in the sweep — re-sweep if the margin ever compresses), SN19's 4-epoch history (re-check at ≥10 epochs), SN1's tempo-99 cadence mismatch, and SN3's single voter. None is a copy-lag lead today.
4. **No action recommended on any pair.** No validator warrants follow-up investigation on this evidence. Re-sweep after the snapshot history grows (esp. SN19, SN1 if cadence/min_epochs changes).

## Caveats / follow-ups for the coordinator

- **SN3 single voter:** confirm whether SN3 genuinely has 1 active voter on-chain or the snapshotter is dropping voters (e.g. a stake/active filter). If real, v2 can never test SN3; if a capture bug, fix the capture.
- **SN1 tempo 99:** v2's consecutive-run + min_epochs=3 gate cannot ever pass at the current ~30-min snapshot cadence. Decide: denser SN1 snapshots, or a short-tempo mode (min_epochs=2 / allow gapped runs).
- **SN19 thin history:** 4 usable epochs is the minimum that can flag; treat its 7 below-threshold pairs as provisional until ≥10 epochs exist.
- **SN28 watch:** highest null p95 (0.187) and highest top excess (0.058) in the sweep. If a future sweep shows the margin falling while the 0.058 persists, re-examine follower 14 vs leaders 3/9/18 with per-epoch detail.
- **Test-suite note (§6):** the brief's baseline (133 passed + 2 xfailed) is stale — the suite has grown. Full run now: 218 passed, 1 xfailed, 2 failed; the 2 failures pass in isolation (see §6).

## Appendix — run details

- Commands (read-only): `.venv/bin/python /tmp/copylag_sweep.py` (3 `copy_lag_v2` calls per subnet: default, lag_epochs=2, margin=0.0, plus a read-only top-excess helper reusing `copylag` internals); `.venv/bin/python -m pytest tests/ -q`; `.venv/bin/python -m pytest tests/test_copylag_v2.py -q`. No `src/` file edited; scratch script and raw JSON live in `/tmp` (`/tmp/copylag_sweep.py`, `/tmp/copylag-sweep-2026-12-11.json`).
- Epoch runs used (lag 1): most subnets share the 26895–26944 run (50 usable) after the 8–9 Dec snapshot gap (26883–26894 missing); SN4/SN8/SN9/SN13/SN51/SN64 also have a 26879–26882 run (4 usable); SN53/SN64's long run extends to 26945. SN18: 5380–5389 (10). SN19: 1344–1347 (4). SN1: none (see above). No epochs were skipped for missing consensus in any subnet (`epochs_skipped_no_consensus` empty everywhere); no records skipped for missing block/tempo.
- **Test suite:** full run `218 passed, 1 xfailed, 2 failed` in 113s. The 2 failures — `tests/test_integration.py::test_analyze_survives_corrupt_numeric_fields` and `tests/test_review_fuzz.py::test_analyze_missing_metagraph` (KeyError in `src/forensics/detectors.py:239`) — **pass when run in isolation** (2 passed in 0.18s), i.e. order-dependent/shared-state flakiness in the full run, in the `analyze` path, not in `copylag`. `tests/test_copylag_v2.py` alone: **11 passed**, including both real-data tests (SN64/SN18) against the current snapshots.
