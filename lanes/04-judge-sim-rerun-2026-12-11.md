# 04 — Judge-Sim Re-run: Incentive Forensics (Track 2)

**Re-run:** 11 Dec 2026 ~23:47 WIB, same rubric and method as the 8 Dec sim
(incentive 30 / technical 25 / market 15 / suitability 10 / scalability 10 / GTM 10 —
weights re-verified against `~/workspace/bittensor-global/PHASE-1-REPORT.md:89`;
per-track Judging page still unread, same caveat as 8 Dec).
**Scope of evidence:** repo as it stands at re-run time (`src/forensics/*` = 13 modules,
`tests/` = 9 files), live snapshot store (`data/manifest.jsonl`: 1,932 rows, 15 subnets,
first 8 Dec 08:53 UTC → last 11 Dec 16:34 UTC, ~128–131 snapshots/subnet), generated
reports (`reports/`), and the lane docs in `lanes/`. No network calls made by this
re-run except none — all evidence is local: tests run in `.venv`, `validate_yuma` and
`analyze_snapshot` re-run against cached snapshots.

## Verdict up front

**Old (8 Dec): 44/100. New (11 Dec): 64/100. Projected at 10 Jan submit if the
remaining plan lands: 76–81/100.** The P0 hardening landed real validity: the detector
is no longer a stake-weighted-mean proxy with a dead verification path — it is a
validated Yuma implementation with a diagnosed failure mode, a real-Yuma collusion
model, and a temporal detector that can tell a copier from a shared model on synthetic
data. That is worth +20 points and it is the honest story of the last three days.

It is still **below the estimated top-2 bar (75–85)**. The three things that would
move it there are all still undone and none of them is code: nothing is public (no
git repo, no URL, no video), the flagship still saturates (SN64: 1.00 effective
voters on the latest snapshot, same as 8 Dec), and there is still no null model for
static similarity. A judge who runs the test suite today also sees 2 failures.
Do not submit at 64 expecting a prize; submit at 64 only if 10 Jan forces it.

## Test-suite note — read this before trusting any count in this file

The brief for this re-run stated a baseline of "133 passed + 2 xfailed". That was
already stale when the re-run started. Between ~16:49 and ~16:54 UTC on 11 Dec —
during this re-run's own first test invocation — the R19 review batch landed new
and rewritten test files (`tests/test_review_fuzz.py`, `tests/test_gap_alert.py`,
`tests/test_forensics_extra.py`, `tests/test_integration.py`; mtimes 16:49–16:54 UTC).
The first invocation collected 135 tests (133 passed + 2 xfailed); the second, after
the batch landed, collected 217.

**Current measured state (full run, `.venv/bin/python -m pytest tests/ -q`,
127.85s): 214 passed, 1 xfailed, 2 failed.** The 2 failures reproduce
deterministically in isolation (2.21s) — they are not flakes:

1. `tests/test_forensics_extra.py::test_collusion_stake_sweep_shape_and_crossing` —
   the test asserts `yuma_move == 1.0` AND `proxy_move == 0.6` on the 51% row AND
   `proxy_move >= yuma_move` for every row. The first two assertions pass; the
   third cannot pass given the first two. The test's own numbers prove the proxy
   UNDERSTATES the Yuma move above kappa (Yuma's cliff jumps incentive to 1.0
   while the proxy moves 0.6) — which inverts the report's standing caveat that
   the proxy "OVERSTATES small-bloc collusion impact". The caveat is true below
   kappa and false above it. The report (`src/forensics/report.py:143-159`) prints
   both the proxy line and the real-Yuma line, so the judge-visible surface is
   honest; the failing test is a real finding about the proxy claim, not a typo
   to silence.
2. `tests/test_review_fuzz.py::test_analyze_missing_metagraph` — `analyze_snapshot`
   raises `KeyError: 'metagraph'` (`src/forensics/detectors.py:239`) on a record
   missing the `metagraph` key, contradicting the function's own docstring ("a
   corrupt numeric field … degrades to the missing-value default instead of
   raising"). Narrow — real snapshot records always carry `metagraph` — but the
   docstring overclaims and a judge fuzzing the CLI finds the crash in one call.
   Both failures are R19 adversarial desired-behaviour tests: they stay failing
   by design until src/ or the test is fixed. They must be green (or the claim
   corrected) before submit; a red suite is a technical-execution penalty a judge
   can see without reading a line of code.

## Re-score (adversarial, judge sees repo + reports only)

| Criterion | Wt | 8 Dec | 11 Dec | Projected 10 Jan | Driver of the move |
|---|---:|---:|---:|---:|---|
| Incentive mechanism design | 30 | 14 | **20** | 24–25 | Yuma epoch + validation, real-Yuma collusion, copy-lag v2, dual-edge + decomposition + active filter |
| Technical execution | 25 | 11 | **18** | 20–21 | README/pyproject/LICENSE/.gitignore, styled HTML, verify wired, footer fixed, 214 tests — held back by 2 failures, no git/CI |
| Market | 15 | 5 | **8** | 10–11 | Competitor wedge + GTM hypothesis documented in lanes; no sizing/user evidence in repo surface |
| Suitability for Bittensor | 10 | 8 | **9** | 9 | Trustless path wired; Bittensor-native fields now used; Taoswap still sole live read path |
| Scalability | 10 | 4 | **6** | 7–8 | 15 subnets × ~130 snapshots, replay UI, transition alerts firing; no all-subnet sweep, no delivery, no API |
| GTM | 10 | 1 | **3** | 6–7 | GTM/deployment/demo-script docs exist; nothing public, no video, no seeding |
| **Total** | **100** | **44** | **64** | **76–81** | Gap to top-2 bar (75–85) narrows from 31–41 to 11–21 |

## (1) What the 8 Dec 44 penalised, item by item — and what is fixed

### Incentive (14 → 20, +6)

| 8 Dec penalty | Status 11 Dec | Evidence |
|---|---|---|
| Cosine ≥0.99 saturates: SN64/SN4/SN9/SN22/SN41/SN51 = 100% of pairs ≥0.99; 11/12 subnets LOW; effective voters 1.00–1.28 | **PARTIAL.** Dual-edge clusters (edge iff cos ≥0.99 **and** TV ≤0.02) + metric decomposition (effective / stake-only / soft) + exact-match + distinct-vector counts + active-voter filter all landed. But on the **latest** SN64 snapshot the flagship is unchanged: 14 voters, 1 cluster, 91/91 pairs ≥0.99, 91/91 ≥0.9999, 43 exact-match pairs, 7 distinct vectors, effective voters **1.00** (`detectors.similarity_clusters`, `detectors.py:108`; `effective_independent_voters`, `detectors.py:131-148`; re-run against latest SN64, block 9700204). SN13's 2.10 (8 Dec night, per BUILD-LOG) has regressed to **1.07** on latest data. The decomposition softens the headline (SN64 stake-only effective 4.46) but the cluster-collapse number — the one the judge reads first — still saturates. | `src/forensics/detectors.py:108-148`; latest-snapshot re-run, §"Observed numbers" |
| No null model, no threshold justification, no copying-vs-shared-model-vs-owner-default distinction | **PARTIAL, split by detector.** Copy-lag v2 HAS a null calibration (`margin_calibration`: `null_n`, `null_p95`; `src/forensics/copylag.py`, `tests/test_copylag_v2.py:317-341`). Static similarity still has NO null model, no calibration table, no cross-subnet ranking. Owner-default distinction improved: owner voter uids + active-stake share annotated, same-coldkey groups tagged (SN64: owner uid 59, 22.8% of active stake; same-coldkey pair [6, 158]; `detectors.operator_annotations`, `detectors.py:46`). Shared-model distinction exists only inside copy-lag v2's ordering/tail-cosine gates (synthetic test B: shared-model validator NOT flagged). | `src/forensics/copylag.py:178`; `tests/test_copylag_v2.py:154-171`; `src/forensics/detectors.py:46` |
| Attack injection is a no-op on the flagship (+0.0000, 3 smallest validators, 0.3% stake) | **PARTIAL.** The copy attack on SN64 is still ~null (everyone already agrees) — now framed as the demo punchline per lane 08, which is honest. The collusion side is fixed properly: `inject_collusion_boost_yuma` runs real Yuma (median-at-kappa + clip, `src/forensics/attack.py:185`), tests prove below-kappa collusion moves Yuma by exactly 0 and crossing kappa flips the whole incentive vector (`tests/test_yuma.py:190-229`). The cost-of-attack curve exists as `collusion_stake_sweep` (`attack.py:226`) and its shape is pinned by test — **but it is not wired into any judge-visible surface**: no caller in `report.py` or `cli.py` (grep: only `attack.py` + test). The CLI `attack` subcommand still serves the proxy boost only (`cli.py:46`). The report prints both proxy and real-Yuma boost lines (`report.py:150-159`), so the surface is half-fixed. | `src/forensics/attack.py:185-226`; `src/forensics/report.py:150-159`; `src/forensics/cli.py:46` |
| Yuma proxy = stake-weighted mean, no clipping/bonds/vtrust | **FIXED, with a scored caveat.** `yuma_epoch` implements the real epoch: stake-weighted median at kappa, clip, vtrust (`src/forensics/yuma.py:272-352`); `validate_yuma` compares recomputed consensus/incentive against the snapshot's stored fields (`yuma.py:354`). Bar (lane-06 §6: TV(incentive) < 0.01 on ≥10/12): **10/12 on the 8 Dec first snapshots** (SN19 0.0561, SN51 0.0327 fail on the diagnosed one-step lag artifact; `tests/test_yuma.py:250-272`), **8/12 on the latest snapshots** (re-run below). Every non-degenerate failure carries the lag diagnosis (stored consensus equals one voter's vector, TV ≈ 0.0001–0.0006). Scored as partial because the bar is 10/12 not 12/12, it drifted to 8/12 on latest data, and the fetched-kappa path is unused (kappa defaults to 0.5 everywhere). | `src/forensics/yuma.py:272-352,354-...`; `tests/test_yuma.py:230-272` |
| Copy-lag never ran (1 snapshot/subnet) | **FIXED as a detector; NULL as a finding.** `copy_lag_v2` is epoch-indexed, consensus-baseline, with ordering gate, tail-cosine, per-epoch runs, and null-margin calibration (`src/forensics/copylag.py:178`). Synthetic suite A–E passes: true lagged copier flagged (lag 1 and lag+1), shared-model validator not flagged, jittered copy visible but not flagged, insufficient epochs returns empty with reason (`tests/test_copylag_v2.py:112-238`). On real data it runs and finds nothing: SN64 — 54 epochs used, 100+ pairs tested, **0 flagged, 0 below-threshold, saturated=True**; SN18 — 0 flagged, margin > 0.1 (`tests/test_copylag_v2.py:317-341`). v1 flags 2 pairs on SN1 (latest analysis). A zero-flag result with a stated margin is honest evidence, not a demo finding — the "temporal tell" the 8 Dec sim asked for still has no positive real-data instance. v2 runs in the CLI for the latest snapshot only (`cli.py:42`, `include_copy_lag_v2=True`); the per-snapshot replay timeline leaves it off for speed. | `src/forensics/copylag.py:178`; `tests/test_copylag_v2.py:112-341`; `src/forensics/cli.py:42` |
| Staleness absurdities (SN1 uid 248: 72,078 epochs) | **FIXED for the reported case.** `staleness()` returns `None` epochs when `last_update` is missing instead of a huge number (`detectors.py:149-...`); display cap applied per BUILD-LOG. No absurd value observed in latest analyses. | `src/forensics/detectors.py:149` |

Net for incentive: the validity core the 8 Dec sim demanded (real Yuma, validated;
temporal detector that runs; attack that can threaten something) is now real, which
is why this moves +6. It does not move further because the flagship still reads
1.00, the static null model does not exist, the sweep is unsurfaced, and the
temporal detector's real-data answer is zero.

### Technical (11 → 18, +7)

| 8 Dec penalty | Status 11 Dec | Evidence |
|---|---|---|
| No README/pyproject/LICENSE/.gitignore, not a git repo, no install path | **MOSTLY FIXED, one piece missing.** `README.md` (74 lines), `pyproject.toml` (`pip install -e .`, `[project.scripts] incentive-forensics`), `LICENSE`, `.gitignore` all exist. **There is still no git repo at all** (`ls -a`: no `.git`) — not just unpushed, uninitialised — and no CI. A judge cannot clone anything and cannot see history. | build root listing; `pyproject.toml` |
| HTML export is escaped Markdown in a `<pre>`; no web UI | **FIXED.** `render_html` builds real styled HTML (cluster tables, top pairs, Yuma validation line, copy-lag v2 line; `src/forensics/report.py:167-...`); `reports/index.html` is a styled table board, not `<pre>`; replay pages carry an inline SVG effective-voters chart (`replay_ui.py:174`). | `src/forensics/report.py:167`; `reports/index.html`; `src/forensics/replay_ui.py:174-217` |
| `chain.py` dead code; footer claims "block cross-checked on subtensor RPC" but nothing cross-checks | **FIXED in code, PARTIAL in the artifact.** `report --verify N` is wired to `chain.verify_voter` against `SubtensorModule.Weights` storage (`cli.py:57-60`). The false footer claim is gone; the footer now points at the verify command (`report.py` footer). BUT the verification result prints to **stdout only** — it is not embedded in the md/html/json report artifact. Gap 4's acceptance ("fresh report carries a verification block") is not met. A judge re-running the CLI sees it; a judge reading the report file does not. | `src/forensics/cli.py:57-60`; `src/forensics/report.py:163` |
| 4/4 tests, happy paths only | **FIXED in volume, DAMAGED in outcome.** Suite is now 217 tests (214 passed, 1 xfailed, 2 failed — see suite note). Coverage added: Yuma vectors/validation, copy-lag v2 A–E, P0 guards, replay UI, gap alerts, integration, review fuzz. The 2 failures are the price: a red suite on the day a judge runs it. | full-suite run, §"Test-suite note" |
| README staleness (new) | **NEW DING.** README lags the code it describes: Limitations still says "Consensus proxy ≠ Yuma consensus (no clipping/bonds/commit-reveal modelling yet)" — false since `yuma_epoch` landed; "What it does" still describes attack injection as proxy-only; Roadmap lists "Replay timeline UI · alert webhooks" as future though both exist. A judge reading the README gets an outdated picture of the strongest work. Cheap to fix, currently unfixed. | `README.md` |

### Market (5 → 8, +3)

Competitor teardown exists and is genuinely useful (lane 02: rivals are synthetic
— YumaGuard/assay/Sentinel — or raw data — TaoPulse/Taostats weights API, no
interpretation; wedge = effective voters + copy-lag + on-chain-verifiable flags;
assay iterating daily as a watch item). GTM hypothesis exists (lane 05: owners
primary payer, delegators distribution, $49–149/mo Pro hypothesis, no invented
traction). But both live only as working notes in `lanes/` — the repo surface a
judge reads first (README) has no sizing (no subnet/validator/delegator counts, no
emission $ at stake per flagged subnet), no competitor table, no named first-10
users, no willingness-to-pay evidence. Lane docs are in the repo directory, so a
browsing judge finds them; a judge scoring from README + reports does not. +3 for
the analysis existing; the remaining 7 points need it integrated and evidenced.

### Suitability (8 → 9, +1)

Trustless path is now wired (verify via CLI) and Bittensor-native fields are now
used: vtrust via Yuma validation, `mechanism_count` warnings, owner/mechid guards,
tempo-aware staleness, kappa. The last point stays out: Taoswap remains the sole
live read path (chain.py is verification-only, not a weights fallback), and
hyperparameters are still approximated (see below).

### Scalability (4 → 6, +2)

15 subnets (was 12) snapshotting every 30 min; 1,932 manifest rows, 2 error rows,
0 corrupt; ~128–131 snapshots/subnet over 3.3 days. Replay UI exists over the full
history (`replay.py`, `replay_ui.py`), and transition-only alerts are live and
**firing on real data**: 9 of 15 subnets have alert transitions (SN28: 40, SN51: 15,
SN18: 10, SN1: 6, SN8: 5, SN53: 5, SN19: 4, SN13: 3, SN41: 2; SN64/75/22/3/4/9:
none). Manifest-gap alerting is tested (`tests/test_gap_alert.py`, 9 tests). Still
missing: no all-subnet sweep (128 netuids), no scheduler in-repo (cron is external),
no webhook delivery (alert payloads are "webhook-ready" only, `replay.py:23-42`),
no API, no cost/rate-limit math in README. +2 for proven accumulation + live
alerts; the rest is the 10 Jan work.

### GTM (1 → 3, +2)

GTM doc (lane 05), deployment doc (lane 12: GitHub Pages primary, Cloudflare
mirror, surge emergency; cached-snapshot architecture), demo script (lane 08:
12 shots, 2:45, SN64 hook with the null copy-attack as punchline, SN41 collusion
preset). README is a pitch. But: no repo pushed, no live demo URL, no deck/GTM
summary deliverable file, no seeding (no public report posted, no owner/validator
reaction on record), no demo video, no vote strategy executed. The 2 points are
for the docs existing; GTM is still a plan, not a motion.

## (2) What penalties REMAIN

1. **Nothing is public.** No git repo, no push, no Pages deploy, no demo URL, no
   video. This is the single largest remaining block (GTM 7 points + technical
   packaging points + market evidence). Push is gated on Bayu's review (repo
   account Bayu292, decided 8 Dec) — the gate is known, the work is not done.
2. **The flagship still saturates.** SN64 latest: effective voters 1.00, one
   14-validator cluster, 91/91 pairs ≥0.9999. No static null model, no calibration
   table, no cross-subnet ranking. The 8 Dec red-team question 1 ("is your detector
   broken, or is Bittensor broken?") still has no in-repo answer — the honest
   answer now exists in pieces (decomposition, exact-match counts, Yuma validation)
   but not as a methodology section.
3. **Copy-lag v2's real-data answer is zero.** SN64 and SN18: 0 flags. The
   temporal detector is proven on synthetic data and empty on real data. If no
   subnet flags by 10 Jan, the demo must present the null result honestly (margin
   + saturation) rather than hunting for a flag — or find one on another subnet
   (SN1 v1 flags 2 pairs; v2 on SN1 not yet reported).
4. **Yuma bar is 10/12, drifting.** First snapshots 10/12; latest snapshots 8/12
   (SN19 0.0369, SN41 0.0200, SN51 0.0213 fail on the lag artifact; SN3 0.5000 is
   degenerate single-voter). All three lag failures diagnose cleanly (stored
   consensus equals voter 20/36/41's vector, TV ≈ 0.0001–0.0006). The bar is
   time-varying, which is itself a finding the methodology should state — and
   **SN41 is the demo's collusion preset (lane 08)**: its stored fields currently
   lag, so the demo script's Yuma-validation line would FAIL on SN41 today.
   Re-check the preset before recording.
5. **Two failing tests** (sweep proxy≥Yuma assertion; missing-metagraph KeyError)
   — see suite note. Both must be resolved (fix code or correct the claim/test)
   before submit.
6. **Hyperparameter gaps, still open.** `fetch_hyperparams` exists
   (`yuma.py:509`, flagged fallbacks, tested) but has **no callers** outside its
   own test — it is not wired into snapshot/detectors/report/CLI. The activity
   cutoff is still the 14×tempo approximation (`detectors.activity_cutoff_blocks`,
   `detectors.py:11-14`), so the SN18 activity-cutoff question from the brief is
   unanswered in production. Kappa is hardcoded 0.5 in every call path.
7. **Cost-of-attack curve unsurfaced.** `collusion_stake_sweep` implemented and
   tested, zero callers in report/CLI. A judge cannot see the curve without
   reading `attack.py`.
8. **Verification not embedded in reports.** `report --verify` prints to stdout
   only; the artifact carries no verification block.
9. **README stale** (Limitations/Roadmap/attack bullet describe pre-Yuma state).
10. **Scaling sub-experiment dropped** (per brief; no in-repo evidence of it
    landing — no all-subnet sweep, no cost math; see Scalability above).
11. **Demo video not recorded; repo not pushed; no live deployment; GTM unproven;
    no seeding, no external reaction, no community-vote traction.** (GTM §.)
12. **Per-track Judging page still unread** (E13/E14, open since 8 Dec). If T2
    criteria differ from the overall rubric, this sim's weights — and the 64 —
    must be redone before final polish. This is a standing risk to the whole
    re-score, not just a gap.

## (3) Observed numbers (re-run measurements, latest snapshots 11 Dec)

| Subnet | Snaps | Voters | Eff. voters | Stake-only eff. | Clusters | Yuma TV(inc) | Bar |
|---|---:|---:|---:|---:|---:|---:|---|
| SN64 Chutes | 130 | 14 | 1.00 | 4.46 | 1 | 0.0052 | PASS |
| SN18 Zeus | 128 | 9 | 1.32 | 1.76 | 5 | 0.0030 | PASS |
| SN8 Vanta | 129 | 12 | 1.00 | 3.06 | 2 | 0.0005 | PASS |
| SN13 Data Universe | 129 | 8 | 1.07 | 3.08 | 2 | 0.0048 | PASS |
| SN1 Apex | 130 | 9 | 1.05 | 1.66 | 2 | 0.0004 | PASS |
| SN19 blockmachine | 128 | 9 | 1.02 | 3.42 | 3 | 0.0369 | FAIL (lag, voter 20) |
| SN41 Almanac | 128 | 8 | 1.00 | 1.77 | 1 | 0.0200 | FAIL (lag, voter 36) |
| SN51 lium.io | 130 | 9 | — | — | — | 0.0213 | FAIL (lag, voter 41) |
| SN3 Teutonic | 128 | 1 | 1.00 | 1.00 | 1 | 0.5000 | FAIL (degenerate) |
| SN4 / SN9 / SN22 | 128–131 | 9–11 | — | — | — | 0.0000–0.0098 | PASS |

SN18 remains the differentiated demo subnet (5 clusters, eff 1.32 — the only
subnet above 1.32; SN1 has 2 v1 copy-lag signals). Replay history: epochs
26878–26945 on SN64 (67 epochs, ~3.3 days) — the ≥14-day timeline from gap 3
cannot exist yet; it exists by 10 Jan only if the cron keeps running (then ~33
days, ~1,600 snapshots/subnet at current cadence).

## Projected score at 10 Jan submit (if the remaining plan lands)

Assumes: demo video recorded 5–9 Jan, push after Bayu review + Pages deploy,
null model + calibration table + sweep surfaced, verify embedded in reports,
2 failing tests green, README refreshed, market/GTM sections integrated, one
seeded external reaction, all-subnet sweep proof + cost math. It does NOT assume
a positive copy-lag finding on real data or a 12/12 Yuma bar — those are not
plannable.

| Criterion | 11 Dec | Projected 10 Jan | What has to land |
|---|---:|---:|---|
| Incentive (30) | 20 | 24–25 | Static null model + calibration table + cross-subnet ranking; sweep surfaced in report/CLI; methodology section answering red-team Q1 |
| Technical (25) | 18 | 20–21 | 2 failing tests green; git init + push + CI; verify block embedded in report artifact; README refreshed; hyperparams wired (or the approximation documented as a limitation with the fetch existing) |
| Market (15) | 8 | 10–11 | Sizing + competitor table + named first-10 users in README; one external reaction quoted |
| Suitability (10) | 9 | 9 | Nothing further required; 10 needs a Taoswap-independent read path (not in the plan) |
| Scalability (10) | 6 | 7–8 | All-subnet sweep proof + cost/rate-limit math; 8 needs webhook delivery as well |
| GTM (10) | 3 | 6–7 | Public repo + live Pages URL + demo video + ≥1 seeded public report with a reaction |
| **Total** | **64** | **76–81** | Top-2 plausible at the low end, not safe; vote $100s still unlikely without seeding traction |

## Biggest movers

**Up (8 Dec → 11 Dec):**
1. **Technical +7 (11→18)** — README/pyproject/LICENSE/.gitignore, styled HTML
   reports + board, chain verification wired, false footer claim removed, suite
   4 tests → 217 tests.
2. **Incentive +6 (14→20)** — real Yuma epoch + validation (10/12 first
   snapshots), real-Yuma collusion with the kappa cliff, copy-lag v2 running on
   54 epochs of real data, dual-edge clusters + decomposition + active filter.
3. **Market +3 (5→8)** — competitor wedge and GTM pricing hypothesis documented
   (lanes 02/05); still unintegrated into the repo surface.

**Down / still dragging (what keeps the score at 64, not 74):**
1. **GTM unmoved in substance (+2 only, 1→3)** — docs exist, nothing is public:
   no repo, no URL, no video, no seeding. The largest single remaining block.
2. **Incentive capped by the flagship** — SN64 still 1.00 effective voters; no
   static null model; sweep unsurfaced; copy-lag v2 zero-flags on real data.
3. **Technical held back by the red suite** — 2 failing tests (one of which
   proves the proxy caveat inverts above kappa), no git/CI, verify not embedded
   in the report artifact, stale README lines.

## New risks found by this re-run (not in the 8 Dec sim)

- **SN41 (demo collusion preset) fails Yuma validation on latest data** (TV 0.0200,
  lag diagnosis) — re-check the preset before recording; the script's validation
  line would read FAIL on camera.
- **SN13 effective voters regressed 2.10 → 1.07** between 8 Dec night and 11 Dec —
  the dual-edge "partially breaks saturation" result was transient; do not quote
  2.10 in the demo.
- **The proxy caveat inverts above kappa** — the report's "proxy OVERSTATES
  small-bloc collusion" is true below kappa and false above it (Yuma jumps to 1.0
  while the proxy moves 0.6). The report shows both lines, so it is honest; the
  caveat sentence needs the qualifier.
- **The test suite grew mid-re-run** (135 → 217 tests as the R19 batch landed) —
  any score or count quoted from a single run on 11 Dec must carry its timestamp;
  the suite is still moving.

## Red-team questions — updated survival status

1. "All your subnets flag LOW — is your detector broken, or is Bittensor broken?"
   → **Still open.** Decomposition + exact-match counts + Yuma validation are
   partial answers; the null model + ranking that closes it does not exist.
2. "Validators converge because Yuma rewards consensus — isn't similarity the point?"
   → **Partially survivable.** Copy-lag v2 (timing is the tell) + ordering/tail
   gates answer it in principle; no positive real-data instance yet.
3. "Your attack moved nothing. Why should an owner care?" → **Survivable now.**
   Real-Yuma collusion + kappa cliff + (unsurfaced) sweep answer it — once the
   sweep is surfaced.
4. "Why not just use Taostats?" → **Survivable now.** Competitor wedge (lane 02)
   + chain-verified evidence + Yuma validation; needs to be in the README, not
   just a lane doc.
5. "Taoswap dies / rate-limits you — then what?" → **Still open.** chain.py is
   verification-only; no weights fallback read path.
6. "Who has used this?" → **Still open.** Nobody yet; seeding is the only fix
   and it takes calendar time — start before Christmas, not in January.
