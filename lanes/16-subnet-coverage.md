# Lane 16 — Subnet coverage: add/drop for demo + judge relevance

Date: 2026-12-08. Sources (read-only, paced ≥1.2s): Taoswap `GET /subnets/` (1 call, all 135 non-root subnets, root `as_of_block` 9676334), `GET /metagraph/{id}/weights/` for 14 candidates + `?mechid=1` for 4 multi-mechanism candidates, and existing `reports/*.json` / snapshots at blocks 9676254–9676314. "Validators" below = weight-setting voters returned by Taoswap, not validator permits. Emission = Taoswap `emission_percent` (sums to 100 across 135 subnets; 26 subnets at 0%, 52 below 0.01% — emission is extremely concentrated, top 10 = 52.0%, top 20 = 72.6%).

## Verdict

**Expand the snapshot set 12 → 18, drop nothing from snapshotting, but demote SN13/SN22 (and SN1) from the demo/coverage claim.** Snapshot cost is trivial (~18–56 KB gz each, 2 requests), and dropping a subnet destroys copy-lag continuity, which is the one detector that needs history. The real problem is not set size, it is composition:

1. **No multi-mechanism subnet at all** — all 12 are `mechanism_count=1`, yet 10/135 subnets have 2 mechanisms, including 5 of the top 21 by emission (SN120, SN44, SN107, SN68, SN93). A judge who knows subnets will ask about mechid; today the tool is mechid-blind (see trap below).
2. **No contrast case** — effective independent voters is 1.00–1.28 on every current subnet, so the headline metric looks like a constant. SN44 Score measures 2.80 (mech0) / 2.29 (mech1): the only candidate that proves the detector can say "healthy".
3. **Four legacy names carry ~0 emission** — SN13 0.0012% (rank 95), SN22 0.0115% (82), SN1 0.028% (68), SN18 0.045% (67). Recognizable to judges, but they cannot support a "we cover X% of emission" claim; keep them as labelled legacy/tempo cases, not coverage.

Current 12 cover **37.5%** of emission. Recommended 18 cover **55.7%**; a hard 12-cap variant covers 48.6% (below).

## Current set audit

| SN | Name | Em% (rank) | Voters | Eff. voters | Tempo | Commit-reveal | Role / problem |
|---|---|---|---|---|---|---|---|
| 51 | lium.io | 13.07 (1) | 9 | 1.00 | 360 | on, period 1 | Hero. #1 emission, all 36 pairs ≥0.99 cosine. |
| 64 | Chutes | 7.11 (2) | 14 | 1.00 | 360 | **off** | Hero. Most recognizable; CR-off flagship. |
| 4 | Targon | 6.27 (3) | 10 | 1.00 | 360 | on, 1 | Hero. Sparse vectors (3 entries/voter). |
| 8 | Vanta | 4.56 (4) | 17 | 1.04 | 360 | on, 1 | Hero. Most voters in set; trading/prop-firm story judges get. |
| 9 | iota | 2.91 (10) | 11 | 1.00 | 360 | off | Keep. 2-entry vectors — sparsest scoring in set. |
| 3 | Teutonic | 2.09 (15) | 1 | 1.00 | 360 | on, **4** | Keep as labelled degenerate edge case: 2% of emission, ONE weight-setter, attack injection errors ("need ≥2 voters"). Unique CR period 4. Never a hero. |
| 19 | blockmachine | 0.73 (38) | 13 | 1.04 | **7200** | off | Keep: only ultra-long tempo; staleness semantics differ. |
| 41 | Almanac | 0.69 (39) | 8 | 1.00 | 360 | on, 1 | Keep: dense vectors (~154 entries), 154 active miners, prediction-market angle. |
| 18 | Zeus | 0.045 (67) | 11 | **1.28** | **1800** | on, 1 | Keep despite emission: highest eff. voters in set (7 clusters), long tempo, weather = judge-legible. |
| 1 | Apex | 0.028 (68) | 10 | 1.01 | **99** | on, 1 | Demote to legacy appendix; keep snapshotting (only sub-360 tempo). |
| 22 | Desearch | 0.012 (82) | 8 | 1.00 | 360 | on, 1 | Demote: dense vectors (247 entries) but emission ≈ 0. First drop under a cap. |
| 13 | Data Universe | 0.0012 (95) | 9 | 1.07 | 360 | on, 1 | Demote: famous name, dead emission. First drop under a cap. |

Commit-reveal balance today: 9 on / 3 off (64, 9, 19) — adequate, and the CR-off flagship (Chutes) is actually the best copy-risk demo. Tempo: 9× 360 plus 99/1800/7200 — good diversity, all of it in the low-emission tail, which is why those three survive the cut.

## Add (in priority order)

| SN | Name | Em% (rank) | Voters (mech0/mech1) | Eff. voters | Mech split | CR | Why |
|---|---|---|---|---|---|---|---|
| 44 | Score | 3.19 (9) | 7 / 9 | **2.80 / 2.29** | [0, 100] | off | **Must-add #1.** Only real contrast case; multi-mech; camera/vision story. Also exposes the mechid trap (below). |
| 120 | Affine | 4.26 (5) | 2 / 1 | 1.03 / 1.00 | [90, 10] | on, 1 | **Must-add #2.** Top-5 emission currently missing; multi-mech; but only 2+1 voters — itself a finding ("4.3% of emission, 3 weight-setters across both mechanisms"). Dense 250-entry vectors. |
| 53 | engy | 3.72 (6) | 14 | 1.00 | 1 | on, 1 | Rank 6, 14 voters, sparse 8-entry vectors, high 24h volume ($676k). Pure emission coverage. |
| 28 | SayGM | 2.64 (11) | 10 | 1.10 | 1 | on, 1 | 125 active miners, dense 128-entry vectors, consumer-legible (LLM access), $1.24M 24h volume. |
| 107 | Minos | 2.42 (12) | 10 / 7 | 1.01 / 1.00 | [90, 10] | on, 1 | Third multi-mech case with a *normal* voter count (vs Affine's 2) — proves mech handling isn't an Affine quirk. Genomics = mechanism diversity. |
| 75 | Hippius | 2.00 (16) | 12 | 1.00 | 1 | off | Recognizable storage/cloud subnet, dense vectors, emission stable (−0.8%/30d vs −15…−38% for most adds), adds a CR-off case with 12 voters. Preferred over SN110 Green Compute (rank 8, 3.27%) on recognizability + scoring-mechanism diversity; SN110 is first reserve. |

Reserves / watchlist, not in the 18: **SN110** Green Compute (3.27%, 14 voters, CR off, eff 1.00 — add first if expanding to 20); **SN92** REAX (2.31%, eff 1.39 = second-best contrast, 230 miners, but emission +114%/30d and $13k-TAO mcap — spike risk); **SN5** Hone (1.37%, RLVR, dense 238-entry, CR on — judge-legible); **SN35** TTedu (3.63%, rank 7, but 3 voters, 133 holders, 5,441 TAO mcap, no 30d history — anomaly to *mention* as a watchlist finding, never a hero; verify before citing). SN24 ms.computer (eff 1.87 but only 2 voters) and SN68 NOVA (mech [71,29], 1-entry median vectors) don't beat the six adds.

## Recommended sets

- **Snapshot set (18):** `64, 4, 51, 8, 9, 3, 19, 41, 18, 1, 13, 22` (existing, for copy-lag continuity) `+ 120, 44, 53, 28, 107, 75` → **55.7% of emission**, 3 multi-mechanism, CR 13 on / 5 off, tempos {99, 360, 1800, 7200}, voter counts 1–17, eff. voters 1.00–2.80.
- **Demo hero order (8):** SN64 Chutes (CR-off flagship) → SN51 lium.io (#1 emission, perfect cluster) → SN44 Score mech1 (contrast: eff 2.29) → SN120 Affine (top-5, 2 voters, multi-mech) → SN8 Vanta (17 voters) → SN18 Zeus (tempo/cluster diversity) → SN3 Teutonic (30-second degenerate edge case) → SN28 SayGM or SN53 engy (dense-vs-sparse). Everything else is a table row / appendix; SN13/SN22 appear only as "legacy names, ~0 emission today" if at all.
- **If capped at 12:** drop SN1, SN13, SN22; add SN120, SN44, SN53 → 48.6% emission, keeps tempo diversity via SN18/SN19 and the SN3 edge case. (Dropping SN41 instead of SN1 gives 48.0% and loses the dense-vector case — worse.)

## Implementation traps this exposes (for the owning lane — not done here)

1. **Mechid trap:** `fetch_weights`/`fetch_metagraph` pass no `mechid`, so they read mech0. For SN44 the split is [0, 100] — the default snapshot would analyze the mechanism carrying **0%** of emission and report it as the subnet. Multi-mech subnets need one snapshot per mechid, keyed `(netuid, mechid, block)`, with reports weighted/labelled by `mechanism_emission_split`. Do not add SN44/SN120/SN107 to `DEFAULT_NETUIDS` before this lands, or the first demo run publishes a wrong-mechanism report.
2. **Commit-reveal labelling:** CR-on subnets (13/18 in the new set) hide weights for `commit_reveal_period` epochs (SN3: 4), so identical vectors there are weaker evidence of direct copying than on CR-off SN64/SN44/SN75, and copy-lag must be read against the reveal period, not raw snapshot spacing. Reports should print CR status/period next to every cluster claim.
3. **Emission claims must be dated:** emission share moves fast (several adds are −15…−38% over 30d; SN92 +114%). Any "covers 55.7% of emission" line needs the block/date attached and re-verification before submission (deadline 12 Jan 2027) — re-run the one-call `/subnets/` check then; if SN35/SN92-type spikes persist, promote from the reserve list.
4. **Voter count ≠ validator count:** Taoswap `weights.count` is weight-setters this epoch (1–17 here). Say "weight-setting validators" in the demo, never "the subnet has N validators".

## Bottom line

Keep snapshotting all 12, add **120, 44, 53, 28, 107, 75** (after mechid support), demote **13/22/1** to legacy appendix. That fixes the three judge-visible gaps — no multi-mechanism coverage, no healthy-contrast case, dead-emission names carrying the coverage claim — and lifts emission coverage 37.5% → 55.7% with CR, tempo, density, and voter-count diversity intact.
