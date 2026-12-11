# 04 — Adversarial Judge Sim: Incentive Forensics (Track 2)

**Simulated:** 8 Dec 2026, against the core as it exists today (`src/forensics/*` = 519 LOC,
4 tests, 12 subnets × **1 snapshot each** at block ~9,676,2xx, 12 generated reports).
**Rubric:** overall published rubric from `PHASE-1-REPORT.md` §5 (per-track Judging page still
unread — E13/E14; re-score once read). Submit target 10 Jan 2027, deadline 12 Jan 22:59 WIB.
T2 pays only 1st $1,500 / 2nd $1,000 + 5×$100 vote (secondary-source split) — there is no
"decent entry" prize; the bar is top-2 of an estimated ~40 T2 entries.

## Verdict up front

**If submitted today: ~44/100. Mid-pack, no judged prize.** The concept is the strongest part
and the evidence is the weakest: the flagship demo (SN64) currently *disproves its own
headline* — all 14 validators sit in one ≥0.99-cosine cluster, effective voters = 1.00, and
the copy-attack moves consensus by +0.0000. A Bittensor-native judge reads that in 30 seconds
as either "your detector is saturated/broken" or "you don't know validators legitimately
converge" — both fatal to the 30-point criterion the whole bet rests on. Everything else
(no README, no UI, no history, no GTM) is fixable in the 33 days left; the detector-validity
problem is the one that must be fixed first, because no amount of polish rescues a metric
that flags 11 of 12 subnets "LOW" identically.

## Score today (adversarial, judge sees repo + reports only)

| Criterion | Wt | Score | Judge's reasoning |
|---|---:|---:|---|
| Incentive mechanism design | 30 | **14** | Right problem, native to Bittensor, "signals not accusations" framing is mature. But: 0.99 cosine saturates (SN64/SN4/SN9/SN22/SN41/SN51 = 100% of pairs ≥0.99; 11/12 subnets verdict LOW, effective voters 1.00–1.28). No null model, no threshold justification, no distinction between copying vs shared scoring model vs owner-default weights. Attack injection is a no-op on the flagship (+0.0000 movers, cosine 1.0000) and uses the 3 *smallest* validators (0.3% stake on SN64) — the least threatening adversary. Yuma proxy = stake-weighted mean, no clipping/bonds/vtrust — a subnet judge will not accept it as "what breaks." Copy-lag (the only truly temporal detector) has never run: 1 snapshot/subnet. |
| Technical execution | 25 | **11** | Real mainnet data, stdlib-only, snapshot store + manifest + hashes, 4/4 tests pass, CLI works. Against: no README/pyproject/LICENSE/.gitignore, not a git repo, no install path (`PYTHONPATH=src` archaeology), HTML export is escaped Markdown in a `<pre>` (report.py admits "replaced by the web UI in the demo build" — there is no web UI), `chain.py` on-chain verification is **dead code** (never called by CLI/report/snapshot), report footer claims "block cross-checked on subtensor RPC" but nothing cross-checks or stores it — a credibility bug a judge can grep in one minute. Staleness prints absurdities (SN1 uid 248: 72,078 epochs; SN8: 21,628) with no never-updated/sentinel handling. |
| Market | 15 | **5** | Users named only inside the disclaimer (owners/validators/delegators). No sizing (how many subnets/validators/delegators, what emission $ is at stake per subnet), no competitor teardown (Taostats, Backprop, YumaGuard/Subnet Sentinel/TaoPulse/assay from Phase-1 G3), no user evidence, no pricing/willingness-to-pay logic. Judge cannot tell why this isn't a Taostats feature request. |
| Suitability for Bittensor | 10 | **8** | Strongest criterion. Read-only, no wallet, attacks consensus integrity — the protocol's core promise — and fits two named T2 categories (monitoring/analytics, consensus anomalies). Loses 2: single third-party API dependency (Taoswap) with the trustless path (chain.py) unwired; mechanism-count/liquid-alpha/vtrust fields in the data are ignored, so it reads as generic vector math applied to Bittensor rather than Bittensor-deep. |
| Scalability | 10 | **4** | 12 hardcoded netuids, one snapshot each, gzipped-JSON file store, no scheduler in-repo (snapshot_once.py is a cron entry with no cron), no all-subnet sweep, no alerting/webhook (promised in concept G7, absent), no API. Pairwise O(v²) is fine; everything around it is a demo script. No cost/rate-limit math for 100+ subnets. |
| GTM | 10 | **1** | Nothing exists: no README pitch, no landing/demo URL, no deck/GTM summary (a required deliverable), no distribution plan, no community seeding, no vote-prize strategy. The 1 point is for shareable report export existing in principle. |
| **Total** | **100** | **44** | Competitive top-2 bar estimated **75–85**. Gap ≈ 31–41 points; ~⅔ of it is closable by 10 Jan (below). |

**What already earns points — protect it:** real-data credibility (block-stamped, hashed
snapshots), the disclaimer framing, effective-voters as a single memorable headline metric,
stdlib/$0/no-wallet posture, attack-injection *idea*. Do not rebuild these; fix around them.

## Top gaps ranked by score impact (fix in this order)

### 1. Detector validity — the metric saturates and the flagship demo self-refutes
**At stake: +8–10 incentive, +2 technical.** SN64 has 6 *distinct* weight vectors among 14
validators yet all 91 pairs are ≥0.99 cosine — sparse top-15 vectors over the same winners
are near-parallel by construction. Cosine ≥0.99 cannot separate copying from convergence.
Concrete fixes:
- Replace the single threshold with a **discriminating stack**: exact-vector match rate,
  cosine at 0.999/0.9999, L1 distance on shares, support-set Jaccard (already computed,
  unused in verdict), and rank-correlation of top-k. Report the *distribution*, not a binary.
- Add a **null model**: expected pairwise cosine if validators independently scored the same
  miner quality signal (bootstrap/permutation over entries). Flag only similarity *in excess*
  of the null. This one addition converts "everyone looks identical" into a defensible signal
  and is the difference between a tool and a toy in a mechanism judge's eyes.
- **Calibrate on the 12-subnet corpus** and publish the calibration table (threshold sweep →
  how many subnets flag). A verdict that fires on 11/12 subnets must either be re-thresholded
  or re-framed as a cross-subnet ranking ("SN64 ranks #X of 128 for decision diversity") —
  ranking is honest even when absolute thresholds are not.
- Use fields already in the snapshot and currently ignored: `identity.name` (report shows
  bare uids — judges can't act on "uid 252"; "Macrocosmos" they can), `vtrust`,
  `entries_total`, mechanism count. Same-operator clusters (shared identity/hotkey patterns)
  are a stronger collusion signal than cosine alone.
- **Acceptance:** SN64 report no longer reads "1.00 effective voters, LOW" without the null
  context; at least one demo subnet shows a *differentiated* finding (some validators flagged,
  most not); methodology section states what would falsify a flag.

### 2. Attack injection must threaten something
**At stake: +4–6 incentive.** Copying the leader with 0.3% stake when everyone already
agrees proves nothing — the report literally prints +0.0000 five times.
- Parameterize the adversary: *minimum stake share needed* to move consensus share of a
  target miner by X, to flip top-1, or to push a chosen miner into top-10 — a **cost-of-attack
  curve** (stake % vs effect), swept over colluder count/stake, including mid-size validators.
- Add the scenarios judges actually fear: owner+validator self-dealing (boost own miner),
  stale-validator exploitation, and copy-lag free-riding (revenue without scoring cost —
  quantify saved compute vs vtrust/emission retained).
- Implement Yuma clipping (kappa) at minimum, or rename the proxy honestly and bound the
  error vs clipped consensus on the real snapshot. "Directional, not exact" is fine only if
  the direction is demonstrated.
- **Acceptance:** demo shows one attack with a non-trivial, stake-denominated result
  ("X% of voter stake, held by N validators, suffices to lift miner uid M from a% to b%
  consensus share") on a flagship subnet.

### 3. History is the product — and there is exactly one snapshot
**At stake: +3–4 incentive, +3 scalability, +2 technical.** "Replay over historical
snapshots" is the concept sentence; copy-lag, staleness trends, emission shifts, and
cluster formation over time all need a series. One snapshot = a screenshot, not forensics.
- Snapshot cron must actually run daily (verify, don't assume) for the 12 demo subnets —
  by 10 Jan that's ~33 points/subnet; also widen to all active netuids at lower cadence if
  rate limits allow (Taoswap 300–600/min per Phase-1 F5 — do the math in the README).
- Ship the **replay view**: effective-voters / cluster timeline, copy-lag events with
  timestamps, "when did these validators converge?" That timeline is the demo's money shot.
- Fix staleness sentinels (never-updated = label, not 72,078 epochs) and stake-weight the
  staleness headline (a 0-stake stale voter is noise; SN1's top validator at 1.23 epochs is signal).
- **Acceptance:** report for SN64 (or chosen hero subnet) contains a ≥14-day timeline and at
  least one temporal finding; copy-lag output is non-empty somewhere or explicitly null with reason.

### 4. Trust path: wire chain.py, kill the false footer claim
**At stake: +2–3 technical, +1 suitability, and it protects everything else.** One grep
(`verify_voter` — zero callers) plus the footer claim ("block cross-checked on subtensor
RPC", stored nowhere) lets a judge discount every number in the report.
- Wire `verify_voter` into snapshot/report: sample N voters per snapshot, exact-match
  against `SubtensorModule.Weights` storage, embed result + block hash in the report.
  "Verified against chain storage at block B, 14/14 voters exact" is a headline feature
  no Taostats-clone competitor will have.
- Until wired, delete or correct the footer claim. Never ship a claim the code can't cash.
- **Acceptance:** fresh report carries a verification block; a judge re-running the CLI
  reproduces it.

### 5. Judge-facing surface: README, packaging, real HTML/demo
**At stake: +4–5 technical, +2 GTM, +1 market.** Judges score what they can run and see in
~10 minutes. Today: no README, no install, `<pre>` HTML, no demo URL, no video/deck yet
(all required deliverables per Phase-1 §5).
- README as pitch: problem → hero finding (one subnet, one number) → 60-second quickstart
  (`pip install -e .` via pyproject, or a single documented command) → methodology →
  limitations. LICENSE + .gitignore (exclude .venv/data bulk) + public GitHub repo early,
  not on 9 Jan.
- Real HTML report: charts (similarity heatmap, effective-voters timeline, attack curve),
  identity names, evidence links per flag (the disclaimer promises "evidence links" — the
  report contains none). Static-file export is fine; `<pre>` is not.
- Demo path: hosted static reports for the 12 subnets + "paste a netuid" if feasible;
  2–3 min video scripted around ONE finding and ONE attack, not a feature tour.
- **Acceptance:** a stranger goes from repo URL to a rendered SN64 report in <5 minutes
  without asking anyone anything.

### 6. Market + GTM evidence (the 25 points currently scoring 6)
**At stake: +5–7 market, +5–6 GTM.** This is the cheapest large block of points: it is
writing and outreach, not engineering.
- Market: count subnets/validators/delegators; emission value flowing through flagged
  subnets; who pays today for monitoring (Taostats/Backprop tiers) and what they *don't*
  cover (weight-copying forensics specifically). One competitor table, honest about overlap.
- GTM summary (required deliverable): wedge = free public report per subnet → subnet-owner
  alerts (webhook/Telegram — build the minimal version, it was in the concept) → paid
  monitoring for owners/validators. Name the first 10 users (owners of the 12 demo subnets).
- Seeding before submit: publish 2–3 subnet reports publicly (X/Discord) in late Dec, get
  one owner/validator reaction quoted. Even a hostile "that's just our scoring model" reply
  is gold — it validates the problem and feeds the null-model calibration. Also the only
  realistic path to a $100 community-vote slot given small X following.
- **Acceptance:** GTM doc exists with numbers and named users; at least one external
  reaction on record before 10 Jan.

### 7. Scalability story with numbers
**At stake: +3–4 scalability.** All-subnet sweep costed (requests/day vs Taoswap limits,
snapshot storage/day — currently ~35 KB/subnet/snapshot gzipped, so full-network daily is
trivially cheap; say so), incremental analysis, alert thresholds, API/JSON schema stability.
Mostly README + one `snapshot --all` run as proof.

### 8. Test/robustness depth
**At stake: +2 technical.** 4 tests cover happy paths only. Add: chain SCALE decode vectors,
staleness sentinel, single-voter (SN3) and zero-stake edge cases, threshold-sweep
calibration test, report golden-file. CI badge. Cheap, and judges in T2 (developer tools!)
weight this more than the rubric's generic wording suggests.

## Projected score if gaps 1–8 land by 10 Jan

| Criterion | Today | Projected | Driver |
|---|---:|---:|---|
| Incentive (30) | 14 | 23–25 | Null model + calibration + cost-of-attack curve + temporal findings |
| Technical (25) | 11 | 19–21 | Chain verification wired, packaging, real HTML, tests/CI |
| Market (15) | 5 | 10–11 | Sizing + competitor table + named users |
| Suitability (10) | 8 | 9 | Trustless verification path; Bittensor-native fields used |
| Scalability (10) | 4 | 7–8 | All-subnet proof + alerts + costed limits |
| GTM (10) | 1 | 6–7 | GTM doc + seeded reports + one external reaction |
| **Total** | **44** | **74–81** | Top-2 plausible, not safe. Vote $100s still unlikely without seeding traction. |

## Red-team questions the demo must survive

1. "All your subnets flag LOW — is your detector broken, or is Bittensor broken?" → null model + ranking (gap 1).
2. "Validators converge because Yuma rewards consensus — isn't similarity the *point*?" → excess-similarity framing; copy-lag timing is the tell, not static similarity (gaps 1, 3).
3. "Your attack moved nothing. Why should an owner care?" → cost-of-attack curve (gap 2).
4. "Why not just use Taostats?" → competitor table + chain-verified evidence (gaps 4, 6).
5. "Taoswap dies / rate-limits you — then what?" → chain.py direct-storage path as fallback (gap 4).
6. "Who has used this?" → seeded reports + quoted reaction (gap 6). "Nobody yet" costs market+GTM points no code can recover.

## Sequencing to 10 Jan (score-impact order)

- **9–15 Dec:** gap 1 (metric stack + null model + calibration) and gap 4 (wire chain.py,
  fix footer) — validity before surface. Confirm snapshot cron is actually accumulating.
- **16–22 Dec:** gap 2 (cost-of-attack), gap 5 packaging/README/HTML v1, public repo.
- **23–29 Dec:** gap 3 replay timeline on accumulated history; seed first public reports (gap 6 outreach starts — replies take calendar time).
- **30 Dec–4 Jan:** gap 6 market/GTM docs, gap 7 all-subnet proof, gap 8 tests/CI.
- **5–9 Jan:** demo video, deck/GTM final, submit dry-run, re-score against the live
  per-track Judging page (still unread — Phase-1 open item; if T2 criteria differ from the
  overall rubric, this sim's weights must be redone before final polish).
- **10 Jan:** submit. Do not spend January on new detectors; spend it on validity, evidence, and surface.

**Kill list (do not build):** generic dashboard/explorer features (crowded, Phase-1 G3),
more similarity metrics without calibration, multi-chain anything, token/wallet features.
Every hour goes to gaps 1–6 in order.

---

## Re-run 11 Dec 2026 — score 44 → 64, projected 10 Jan 76–81

Full re-score: `lanes/04-judge-sim-rerun-2026-12-11.md` (R17 worker, same rubric,
weights re-verified from PHASE-1-REPORT.md:89).

**New total 64/100** (was 44). Incentive 14→20, Technical 11→18, Market 5→8,
Suitability 8→9, Scalability 4→6, GTM 1→3. Still below the estimated top-2 bar
(75–85); gap narrows from 31–41 to 11–21.

**Biggest movers up:** Technical +7 (README/pyproject/LICENSE/.gitignore, styled
HTML, chain verification wired, false footer claim removed, suite 4 → 217 tests);
Incentive +6 (real Yuma epoch + validation 10/12 first snapshots, real-Yuma
collusion with the kappa cliff, copy-lag v2 running on 54 real epochs, dual-edge
clusters + decomposition + active-voter filter); Market +3 (competitor wedge +
GTM hypothesis documented in lanes 02/05).

**Biggest drags remaining:** GTM still 3/10 — nothing public (no git repo at all,
no push, no URL, no video, no seeding); SN64 flagship still 1.00 effective voters
with no static null model; copy-lag v2 zero-flags on real data (SN64/SN18).

**Test-suite caveat:** the brief's "133 passed + 2 xfailed" baseline was stale —
the R19 batch landed mid-re-run (135 → 217 tests). Measured state at re-run:
**214 passed, 1 xfailed, 2 failed** (deterministic, reproduce in isolation):
`test_collusion_stake_sweep_shape_and_crossing` (its own numbers prove the proxy
caveat inverts above kappa — proxy moves 0.6 while Yuma jumps to 1.0) and
`test_analyze_missing_metagraph` (KeyError, contradicts the docstring). Both must
be green before submit.

**New risks:** SN41 (demo collusion preset) now FAILS Yuma validation on latest
data (TV 0.0200, lag diagnosis) — re-check the preset before recording. SN13
effective voters regressed 2.10 → 1.07 — do not quote 2.10. Yuma bar drifted
10/12 (first snapshots) → 8/12 (latest). `collusion_stake_sweep` and
`fetch_hyperparams` are implemented but have zero callers — unsurfaced/unwired.
`report --verify` prints to stdout only; the report artifact carries no
verification block. README Limitations/Roadmap still describe the pre-Yuma state.

**Projected 10 Jan (76–81)** assumes: video 5–9 Jan, push after Bayu review +
Pages deploy, static null model + calibration table + sweep surfaced, verify
embedded in reports, 2 failing tests green, README refreshed, market/GTM
integrated, one seeded external reaction, all-subnet sweep proof + cost math.
It does NOT assume a positive copy-lag finding or a 12/12 Yuma bar.
