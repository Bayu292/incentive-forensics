# Verification sweep — 2026-12-11 (R16)

Real-data re-validation of every headline number on the LATEST snapshot of all
15 subnets. READ-ONLY run: cached snapshots only, no network, no src/test edits,
no push, no TAO, no wallet. Method: `analyze_snapshot(record, history,
include_copy_lag_v2=True)` per subnet (stdlib-only `src/forensics` public APIs:
`detectors.analyze_snapshot`, `yuma.validate_yuma`, `copylag.copy_lag_v2`,
`replay` alert inputs via `copy_lag` v1).

- Sweep run: 11 Dec 2026 ~23:43–23:55 WIB (16:43–16:55 UTC).
- Latest snapshot per subnet: captured 11 Dec 16:33 UTC (23:33 WIB), blocks
  9,700,144–9,700,214 (see table).
- Snapshot inventory: **1,930 files** (128–130 per subnet). Manifest
  `data/manifest.jsonl` has 1,932 rows = 1,930 snapshots + **2 error rows**
  (9 Dec 16:34/16:36 UTC, Taoswap timeouts on SN64 + SN4; the next scheduled
  runs succeeded — no data gap).
- Test baseline re-confirmed before the sweep: **133 passed + 2 xfailed**
  (`.venv/bin/python -m pytest tests/ -q`, 72.6 s).
- Kappa flag definition: largest-cluster stake share > κ 0.5 (same rule as
  `replay_ui.py`: `⚠ > κ 0.5`).
- Yuma pass bar: TV(incentive) < 0.01 (lane-06 §6).

## 1. Per-subnet headline table (latest snapshot, 11 Dec 16:33 UTC)

TV = total-variation distance, computed vs stored. fracI = fraction of miners
with |computed − stored incentive| < 0.01. Eff = effective voters
(hard / stake-only / soft). Largest = largest-cluster stake share. Act =
active/total voters. Zombie = inactive (zombie) stake share of all voters.
v1 = `detectors.copy_lag` count (last pair of snapshots). v2 = `copy_lag_v2`
flagged pairs (full history, consensus baseline).

| SN | Name | Block | n | TV cons | TV inc | fracI | Yuma | Lag diagnosis (stored ≈) | Eff hard | Eff stake | Eff soft | Largest | κ flag | Act | Inact | Zombie | Pairs ≥.99 | Distinct | v1 | v2 flag | v2 below |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Apex | 9700154 | 130 | 0.0000 | 0.0004 | 1.000 | PASS | matches Yuma | 1.05 | 1.66 | 1.00 | 0.977 | ⚠ | 9/10 | 1 (248) | 0.56% | 36/36 | 5 | 2 | 0* | 0 |
| 3 | Teutonic | 9700184 | 128 | 0.5000 | 0.5000 | 0.992 | **FAIL** | no voter (best 0.5000) | 1.00 | 1.00 | 1.00 | 1.000 | ⚠ | 1/1 | 0 | 0.00% | 0/0 | 1 | 0 | 0 | 0 |
| 4 | Targon | 9700184 | 130 | 0.0000 | 0.0000 | 1.000 | PASS | matches Yuma | 1.00 | 2.59 | 1.00 | 1.000 | ⚠ | 9/10 | 1 (93) | 0.09% | 36/36 | 1 | 0 | 0 | 0 |
| 8 | Vanta | 9700184 | 129 | 0.0005 | 0.0005 | 1.000 | PASS | matches Yuma | 1.00 | 3.06 | 1.00 | 0.998 | ⚠ | 12/16 | 4 (19,2,170,229) | 0.56% | 55/66 | 5 | 0 | 0 | 0 |
| 9 | iota | 9700184 | 128 | 0.0000 | 0.0000 | 1.000 | PASS | matches Yuma | 1.00 | 3.09 | 1.00 | 1.000 | ⚠ | 11/11 | 0 | 0.00% | 55/55 | 1 | 0 | 0 | 0 |
| 13 | Data Universe | 9700174 | 129 | 0.0054 | 0.0048 | 1.000 | PASS | matches Yuma | 1.07 | 3.08 | 1.02 | 0.966 | ⚠ | 8/9 | 1 (162) | 0.61% | 21/28 | 8 | 0 | 0 | 1 |
| 18 | Zeus | 9700214 | 128 | 0.0001 | 0.0030 | 1.000 | PASS | matches Yuma | 1.32 | 1.76 | 1.13 | 0.866 | ⚠ | 9/11 | 2 (35,166) | 0.00% | 7/36 | 6 | 0 | 0 | 0 |
| 19 | blockmachine | 9700214 | 128 | 0.0370 | 0.0369 | 0.996 | **FAIL** | voter 20 (TV 0.0001) | 1.02 | 3.42 | 1.00 | 0.990 | ⚠ | 9/13 | 4 (145,65,161,100) | 1.67% | 28/36 | 3 | 0 | 0 | 7 |
| 22 | Desearch | 9700174 | 128 | 0.0122 | 0.0098 | 1.000 | PASS† | matches Yuma | 1.00 | 2.06 | 1.01 | 1.000 | ⚠ | 8/8 | 0 | 0.00% | 28/28 | 7 | 0 | **4** | 0 |
| 28 | SayGM | 9700164 | 128 | 0.4113 | 0.4146 | 0.953 | **FAIL** | voter 14 (TV 0.0005) | 1.10 | 2.41 | 1.04 | 0.950 | ⚠ | 10/10 | 0 | 0.00% | 21/45 | 2 | 0 | 0 | 0 |
| 41 | Almanac | 9700154 | 128 | 0.0212 | 0.0200 | 0.996 | **FAIL** | voter 36 (TV 0.0006) | 1.00 | 1.77 | 1.00 | 1.000 | ⚠ | 8/8 | 0 | 0.00% | 28/28 | 7 | 0 | 0 | 0 |
| 51 | lium.io | 9700144 | 130 | 0.0229 | 0.0213 | 0.996 | **FAIL** | voter 41 (TV 0.0004) | 1.37 | 2.07 | 1.01 | 0.838 | ⚠ | 9/9 | 0 | 0.00% | 36/36 | 2 | 0 | 0 | 0 |
| 53 | engy | 9700214 | 128 | 0.0000 | 0.0000 | 1.000 | PASS | matches Yuma | 1.00 | 3.73 | 1.00 | 1.000 | ⚠ | 14/14 | 0 | 0.00% | 91/91 | 2 | 0 | 0 | 0 |
| 64 | Chutes | 9700204 | 130 | 0.0068 | 0.0052 | 1.000 | PASS | matches Yuma | 1.00 | 4.46 | 1.00 | 1.000 | ⚠ | 14/14 | 0 | 0.00% | 91/91 | 7 | 0 | 0 | 0 |
| 75 | Hippius | 9700194 | 128 | 0.0010 | 0.0010 | 1.000 | PASS | matches Yuma | 1.00 | 3.44 | 1.00 | 1.000 | ⚠ | 12/12 | 0 | 0.00% | 66/66 | 4 | 0 | 0 | 0 |

\* SN1 copy-lag v2 is **untestable**: tempo 99 blocks vs ~30-min snapshot cadence
means the longest consecutive epoch run is 3 epochs with 0 usable lagged
epochs (needs ≥3 consecutive usable epochs at lag 1). Methodology gap, not a
clean result — see §5.

**Yuma pass bar: 10/15 pass** (SN1, 4, 8, 9, 13, 18, 22, 53, 64, 75).
Fails: SN3, SN19, SN28, SN41, SN51. † SN22 passes on the latest snapshot by
0.0002 but failed 9 of the last 12 snapshots (see §3).

**Kappa flag: all 15 subnets** have largest-cluster share > 0.5 (minimum SN51
0.838, then SN18 0.866, SN28 0.950, SN13 0.966, SN1 0.977, SN8 0.998; the rest
1.000). Effective voters remain ≈1.0 almost everywhere (highest SN51 1.37,
SN18 1.32, SN28 1.10, SN13 1.07).

**Copy-lag:** v1 = 0 on every subnet except SN1 (2 signals). v2 = 0 flagged
everywhere except SN22 (4 pairs — all one follower, weak evidence; see §4).

**Zombie stake:** highest SN19 1.67%, then SN13 0.61%, SN1/SN8 0.56%, SN4
0.09%, SN18 0.00% (2 inactive voters hold ~0 stake), all others 0.00%.
No subnet has unknown-recency voters (all `last_update` present).

**Mechanism:** `mechanism_count` = 1 on all 15 subnets — no "mechanism 0
only" warning fires anywhere. No netuid-0 issues.

**Owners (active-stake share):** SN3 uid 204 = 100% (sole voter); SN18 uid 84
= 74.6%; SN22 uid 58 = 63.6%; SN28 uid 3 = 59.1%; SN4 uid 28 = 56.6%; SN75
uids 0/13/91 (one coldkey) = 46.9%; SN19 uid 103 = 46.5%; SN53 uid 229 =
42.1%; SN64 uid 59 = 22.8%. Same-coldkey voter groups: SN75 [0,13,91],
SN64 [6,158], SN22 [21,227].

## 2. The 8 Dec baseline used for comparison

Two sources, and they do not agree naively — read this before the deltas:

1. **BUILD-LOG tables + `yuma.py` docstring** (authoritative): first snapshots
   8 Dec 08:53 UTC. Yuma TV(incentive): SN64 0.0001, SN18 0.0068, SN8 0.0008,
   SN13 0.0024, SN1 0.0000, SN4 0.0000, SN9 0.0000, SN22 0.0080, SN41 0.0051,
   SN3 0.0000; FAIL SN19 0.0561, SN51 0.0327. Bar 10/12. Effective voters
   (v1 cosine-only table): SN64 1.00, SN4 1.00, SN51 1.00, SN9 1.00, SN22 1.00,
   SN41 1.00, SN1 1.01, SN13 1.07, SN8 1.04, SN19 1.04, SN18 1.28, SN3 1.00.
   P0 text (8 Dec evening): SN8 17→13 active, SN19 13→9, SN18 11→9, SN1/SN13
   −1 zombie each; SN13 eff 2.10; SN75 3 owner voters, one coldkey, 47%
   active stake. SN28/53/75 have no Yuma baseline in the docstring (added to
   coverage later the same day).
2. **Recorded 8 Dec report JSONs** (`reports/sn<N>-b9676*.json`): these predate
   both Yuma validation (no `yuma` field at all) and the active-voter filter
   (pair denominators are pre-filter: e.g. SN1 36/45, SN8 56/136, SN19 28/78
   vs 36/36, 55/66, 28/36 now). They are NOT directly comparable for
   pairs/activity; only their `effective` values are usable, and even those
   predate the dual-edge cluster rule.
3. **Same-code re-run of each subnet's FIRST snapshot** (this sweep, current
   code): the apples-to-apples comparator used for the delta column below.
   First-snapshot re-run values: TV inc SN1 0.0000, SN3 0.0000, SN4 0.0000,
   SN8 0.0008, SN9 0.0000, SN13 0.0027, SN18 0.0068, SN19 0.0561, SN22 0.0080,
   SN28 0.2375, SN41 0.0051, SN51 0.0327, SN53 0.0000, SN64 0.0001,
   SN75 0.0010 — matching the docstring everywhere it exists (SN13 0.0027 vs
   docstring 0.0024 is a 0.0003 rounding/code drift, immaterial).

## 3. Changed since 8 Dec — deltas

### 3.1 Yuma validation flips (pass ⇄ fail)

| SN | 8 Dec TV inc (docstring) | Latest TV inc | Verdict change | Persistence (last 12 snapshots) |
|---|---|---|---|---|
| **SN3** | 0.0000 PASS | **0.5000 FAIL** | **PASS → FAIL** | 0.0000 through b9699904 (15:33 UTC 11 Dec), then 0.5000 at b9700024 + b9700184 — abrupt, last 2 snapshots only |
| **SN41** | 0.0051 PASS | **0.0200 FAIL** | **PASS → FAIL** | 0.0200 on the last 3 snapshots in a row (b9699914, b9699994, b9700154); before that 0.0021–0.0088 all-pass |
| **SN22** | 0.0080 PASS | 0.0098 PASS | pass, but borderline | **Failed 9 of the last 12** (0.0100–0.0110); latest passes by 0.0002 — one snapshot away from flipping |
| SN28 | 0.2375 FAIL (first snapshot; no docstring baseline) | 0.4146 FAIL | still FAIL, worse | Wildly oscillating: last-12 range **0.0005–0.9209** (passes at b9698844 + b9699564, 0.9209 at b9699004/b9699164, 0.7665, 0.2121, 0.4146) |
| SN19 | 0.0561 FAIL | 0.0369 FAIL | still FAIL, improved | Flat 0.0369 on all last 12 |
| SN51 | 0.0327 FAIL | 0.0213 FAIL | still FAIL, improved | Flip-flopped mid-period: PASSED 0.0088–0.0094 for 5 snapshots (~9–10 Dec), back to FAIL 0.0176–0.0213 since |
| SN64 | 0.0001 PASS | 0.0052 PASS | pass, 52× higher | Last-12 range 0.0001–0.0052; latest is the highest in the window — watch item, still 2× inside the bar |
| SN18 | 0.0068 PASS | 0.0030 PASS | pass, improved | Flat ~0.0030 on all last 12 |
| SN13 | 0.0024 PASS | 0.0048 PASS | pass, stable | Last-12 range 0.0010–0.0049, always passing |
| SN1/4/8/9/53/75 | 0.0000–0.0008 PASS | 0.0000–0.0005 PASS | unchanged | Flat |

### 3.2 SN3 root cause — pinned, not a math error

SN3 has exactly **1 voter (uid 204, the owner, 100% stake)**. With one voter,
Yuma consensus must equal that voter's vector by construction, so TV 0.5
cannot be a median/clip error. The data shows why:

- Voter 204's vector, b9699904 (15:33 UTC 11 Dec) and earlier: top miner
  **14 @ 0.5**, 128 @ 0.3, 153 @ 0.2 — stored consensus identical, TV 0.0.
- Voter 204's vector, b9700024 (16:03 UTC) and b9700184 (16:33 UTC): top
  miner **165 @ 0.5**, 128 @ 0.3, 153 @ 0.2 — the voter swapped its top miner
  14 → 165 between 15:33 and 16:03 UTC.
- Stored consensus at 16:33 UTC still reads **14 @ 0.5**, 128 @ 0.3, 153 @ 0.2.
  TV = 0.5 × (|0.5−0| + |0−0.5|) = 0.5000 exactly; frac within 0.01 is still
  0.992 because only the one top miner differs.

The stored fields lag the weights endpoint by **≥2 snapshots (~1 hour)** here.
If the next snapshot's stored fields catch up, TV collapses back to ~0 —
this is a staleness event to watch, not a broken validator.

### 3.3 The one-step-lag story does NOT reproduce on 11 Dec data

`yuma.py`'s docstring explains the 8 Dec SN19/SN51 failures as "stored fields
lag the weights endpoint by one weight-update step" (stored at t ≈ Yuma from
weights at t−1, TV ~0.0001–0.0005). Re-tested on the latest pair for all five
failing subnets — the single-step test **fails everywhere**:

| SN | TV stored(latest) vs Yuma(current weights) | TV stored(latest) vs Yuma(prev-snapshot weights) | Stored ≈ single voter? |
|---|---|---|---|
| SN3 | 0.5000 | 0.5000 | No — stored = sole voter's *previous* vector (top 14 vs current 165) |
| SN28 | 0.4146 | 0.4146 | Yes — voter 14, TV 0.0005 |
| SN41 | 0.0200 | 0.0200 | Yes — voter 36, TV 0.0006 |
| SN19 | 0.0369 | 0.0370 | Yes — voter 20, TV 0.0001 |
| SN51 | 0.0213 | 0.0229 | Yes — voter 41, TV 0.0004 |

In 4 of 5 failing subnets the stored consensus/incentive equal **one minority
voter's vector almost exactly** (TV ≤ 0.0006) while the majority bloc holds a
different, newer vector — and that stored vector matches neither the current
nor the previous snapshot's Yuma. The lag is **multi-step / stale-minority**,
not one-step. Demo-narrative consequence: the "lag by one weight-update step"
claim needs revising to "stored fields can lag by multiple snapshots and
track a stale (minority) voter" — the median+clip math itself is still
validated (TV ~0.0001 whenever the weight set is stable across the window,
and 10/15 subnets pass on current weights).

### 3.4 Effective voters / clusters

- **SN13 "2.10" was a transient, not a regression.** Same-code series over all
  129 snapshots: eff 1.07 at first snapshot, spiked to **2.78 at 8 Dec 13:33
  UTC** (largest cluster 0.55, 6 clusters — vectors temporarily diverged),
  back to 1.07 by 9 Dec 07:33 UTC and **flat 1.07 ever since** (every 8th
  snapshot checked). Latest 1.07 = first-snapshot value. The BUILD-LOG 2.10
  was measured inside that midday-8-Dec spike window.
- **SN51 eff rose: 1.00 (v1 table) → 1.17 (same-code first) → 1.37 latest**;
  largest cluster 0.922 → 0.838. Real diversification, still κ-flagged.
- **SN4 eff fell: 1.19 (same-code first) → 1.00 latest**; largest cluster
  0.912 → 1.000 (a voter went zombie — uid 93, see §3.5).
- SN18 eff 1.28 → 1.32 (stable); SN28 1.10 → 1.10; SN19 1.02 → 1.02;
  SN8 1.03 → 1.00; SN1 1.00 → 1.05; SN64/9/22/41/53/75/3 unchanged at 1.00.
- Distinct vectors moved little: SN1 6 → 5, SN8 9 → 5, SN4 2 → 1, SN9 2 → 1,
  SN64 6 → 7, SN22 5 → 7, SN13 8 → 8, SN18 7 → 6, SN41 8 → 7, others flat.
  Detector saturation (eff ≈ 1.0, largest ≈ 1.0) persists on 10/15 subnets.

### 3.5 Active vs inactive voters / zombie stake

| SN | Active 8 Dec (P0 text / same-code first) | Active latest | Inactive uids (latest) | Zombie stake 8 Dec → latest |
|---|---|---|---|---|
| SN1 | 9 | 9 | 248 | 0.26% → 0.56% |
| SN3 | 1 | 1 | — | 0.00% → 0.00% |
| SN4 | 10 | **9** | 93 (new) | 0.00% → 0.09% |
| SN8 | 13 | **12** | 19, 2, 170, 229 | 0.47% → 0.56% |
| SN9 | 11 | 11 | — | 0.00% → 0.00% |
| SN13 | 8 | 8 | 162 | 0.28% → 0.61% |
| SN18 | 9 | 9 | 35, 166 | 0.00% → 0.00% |
| SN19 | 9 | 9 | 145, 65, 161, 100 | 1.66% → **1.67%** (highest; unchanged) |
| SN22 | 8 | 8 | — | 0.00% → 0.00% |
| SN28 | 10 | 10 | — | 0.00% → 0.00% |
| SN41 | 8 | 8 | — | 0.00% → 0.00% |
| SN51 | 9 | 9 | — | 0.00% → 0.00% |
| SN53 | 14 | 14 | — | 0.00% → 0.00% |
| SN64 | 14 | 14 | — | 0.00% → 0.00% |
| SN75 | 12 | 12 | — | 0.00% → 0.00% |

Only material moves: SN4 lost one voter to zombie status (uid 93, 0.09%
stake — negligible weight) and SN8 went 13 → 12 active. Zombie stake is
≤1.67% everywhere; the active-set filter barely moves any number, same as
8 Dec. SN75 owner concentration unchanged: 3 owner voters, one coldkey,
46.9% active stake (BUILD-LOG: 47%).

### 3.6 Copy-lag v1 vs v2

- **v1** (`detectors.copy_lag`, last snapshot pair): 0 on 14/15 subnets.
  Only **SN1: 2 signals** — uids 30 and 52 both match uid 26's *previous*
  vector (cos 0.9985) better than their own previous vector (cos 0.9237).
  v1 is the known-broken detector (winner's-curse on static scores, no
  consensus baseline — see `copylag.py` §3.3), so this is a lead for v2, not
  a finding — and v2 cannot run on SN1 (tempo 99, §5).
- **v2** (`copylag.copy_lag_v2`, full history, consensus baseline): **first
  flags ever — SN22, 4 pairs, all follower uid 131** (27.5% stake):

  | Follower | Leader | Score | Margin | Epochs | TV med | Tail-cos med | Gates |
  |---|---|---|---|---|---|---|---|
  | 131 | 21 | 0.000109 | 0.000088 | 17 (26928–26944) | 0.0088 | 0.9956 | 17/17 all |
  | 131 | 58 (owner) | 0.000100 | 0.000088 | 50 (26895–26944) | 0.0061 | 0.9963 | 49/50 all |
  | 131 | 227 | 0.000095 | 0.000088 | 50 (26895–26944) | 0.0082 | 0.9962 | 49/50 all |
  | 131 | 24 | 0.000090 | 0.000088 | 20 (26907–26926) | 0.0081 | 0.9966 | 20/20 all |

  **Read these as weak evidence, not confirmed copying.** Scores exceed the
  calibrated margin by only 2–24%, and SN22's margin calibration reports
  `saturated=True` (lagged-epoch pairwise-cosine p95 ≥ 0.99): consensus is
  near-identical to every leader, so excess scores are noise-level and any
  flag is weak by the detector's own design note. Leaders 21/227 share a
  coldkey and 58 is the owner (63.6% stake) — the "leaders" here are the
  dominant bloc itself, which is exactly the shared-model confound v2's
  consensus subtraction is meant to kill; it barely clears the bar. No
  other subnet flags anything (margins 0.0–0.19; SN28's margin is 0.187 —
  its null has a fat positive tail, so nothing can clear it).
- v2 below-threshold (score above margin, gate failed): SN19 7 pairs, SN13
  1 pair — near-misses only, no flags.
- v2 coverage: epochs available 128–130 snapshots → 5 epochs (SN19, tempo
  7200) to 56 (SN4/8/9/13/51/64); epochs used 50–54 on tempo-360 subnets,
  10 on SN18 (tempo 1800), 4 on SN19, 0 on SN1 (untestable).

## 4. Three most important deltas vs 8 Dec

1. **SN3 pass → fail, TV 0.0000 → 0.5000, root cause pinned.** The sole voter
   swapped its top miner (14 → 165) between 15:33–16:03 UTC 11 Dec; stored
   consensus still shows miner 14 at 16:33 UTC — stale ≥2 snapshots. A
   single-voter subnet cannot fail Yuma math, so this is a live staleness
   event in Taoswap's stored fields. If the next snapshots catch up, TV
   returns to ~0; if it persists, it is the longest stored-field lag seen
   so far.
2. **SN41 pass → fail, TV 0.0051 → 0.0200, sustained 3 snapshots.** Stored
   fields equal minority voter 36's vector (TV 0.0006). Combined with SN3,
   this breaks the "one-step lag" explanation: on 11 Dec data the stored
   fields match neither current nor previous weights in any failing subnet
   (§3.3). The demo narrative must stop claiming one-step lag.
3. **First-ever copy-lag v2 flags — SN22, follower 131 vs 4 leaders — but
   weak evidence by the detector's own calibration** (scores 2–24% above a
   ~0.00009 margin on a saturated subnet). Do not present as confirmed
   copying; the honest story is "v2 fires for the first time, on a saturated
   subnet, at noise-level excess — the flag needs a follow-up, not a
   headline." SN22 is also Yuma-borderline (failed 9/12 recent snapshots),
   so it is the subnet to watch on both axes.

## 5. Open items / methodology gaps found by this sweep

- **SN1 v2 untestable (tempo 99).** 30-min snapshot cadence vs 99-block tempo
  yields no run of ≥3 consecutive usable lagged epochs. Options: denser
  snapshots for SN1, or a v2 mode that tolerates short runs. Until then SN1's
  v1 signals (uids 30, 52 → leader 26) have no v2 check.
- **SN28 is the noisiest subnet in the set** (TV range 0.0005–0.9209 in 12
  snapshots). Any single-snapshot Yuma verdict there is meaningless; report
  it as a distribution, never a point value.
- **SN22 sits on the Yuma bar** (0.0098 latest, 9/12 recent fails). A one-line
  "PASS" in the headline table understates it; the replay timeline should
  show the bar-crossing frequency.
- **Stored-field staleness is multi-step, not one-step** (§3.3). `yuma.py`'s
  docstring lag paragraph is now contradicted by 11 Dec data and should be
  updated before the demo video cites it.
- **Recorded 8 Dec report JSONs are stale-format** (no Yuma field, pre-active-
  filter pair counts). Future baselines should be re-generated from snapshots
  with current code (as done here via the same-code first-snapshot re-run)
  rather than read from those JSONs.

## 6. Reproduction

```bash
cd ~/workspace/bittensor-global/build
.venv/bin/python -m pytest tests/ -q            # 133 passed, 2 xfailed
.venv/bin/python /tmp/sweep_r16.py              # per-subnet latest + first (writes /tmp/sweep_r16.json)
.venv/bin/python /tmp/sweep_r16b.py             # TV series, SN13 eff series, lag check, SN3 detail, manifest audit
```

No network was used (cached `data/snapshots/` only); no src/test file was
edited; nothing pushed, staked, signed, or spent. Sweep scripts are scratch
in `/tmp` (`sweep_r16.py`, `sweep_r16b.py`); full per-subnet numbers are in
`/tmp/sweep_r16.json`.
