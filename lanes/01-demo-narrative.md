# Incentive Forensics — Demo Narrative (Lane 01)

**Scope:** Track 2 demo storyline only. Read-only, $0, no wallet, no accounts, no submission.
**Evidence base:** all 12 reports in `reports/sn*-b*.json` (blocks 9,676,254–9,676,314, captured 2026-12-08 ~08:53–08:54 UTC) + `PHASE-1-REPORT.md` + P0 findings landed 8–11 Dec: `data/hyperparams-2026-12-11.json` (live chain storage), `src/forensics/yuma.py` (validated Yuma epoch, TV < 0.01 on 10/12 subnets), `src/forensics/copylag.py` (copy-lag v2, run 11 Dec on 128–130 snapshots/subnet), `src/forensics/attack.py` R8 (active-voter-only selection, Yuma collusion, `collusion_stake_sweep`, copy-attack vtrust).
**Framing (mandatory, on-screen and spoken):** *Signals, not accusations.* Identical or near-identical weight vectors can be legitimate — shared scoring models, owner defaults, public benchmarks. The tool surfaces similarity evidence for subnet owners, validators and delegators to investigate; it does not allege wrongdoing.

**Number-freeze rule:** every figure below is recomputed from the frozen 8-Dec blocks under the CURRENT detector (dual edge cos ≥0.99 ∧ TV ≤0.02, active-voter filter) and the CURRENT attack module (R8). The frozen blocks did not move; the detector did. Do not mix pre-P0 numbers (single-edge, nominal voters, mean proxy) into this script — the old numbers are listed in §0 only as corrections.

---

## 0. R13 corrections (11 Dec) — old → new, with source

| # | Old claim (8 Dec draft) | New (recomputed 11 Dec) | Source |
|---|---|---|---|
| 1 | SN64 framed as a commit-reveal subnet (implicit: CR delay explains/protects same-epoch similarity) | **SN64 has commit-reveal DISABLED.** Same-epoch similarity on SN64 is NOT CR-protected and not evidence of anything by itself. Honest story: convergence + Yuma's median+clip neutralising small-bloc collusion. SN18/SN8 CR enabled (period 1 epoch); SN13 enabled (period unset, defaults 1). | `data/hyperparams-2026-12-11.json` (live `SubtensorModule.CommitRevealWeightsEnabled`, fetched 11 Dec ~23:30 WIB); `yuma.py` docstring |
| 2 | Collusion beat: SN41 3 smallest (2.34% stake) → proxy 0.1651 → 0.1847 (+1.96 pp), "small stake, visible swing" | **Yuma (kappa 0.5, active voters): 0.1647 → 0.1680 (+0.33 pp).** The proxy overstates the attack ~6×. Visible Yuma move needs the sweep: 5 smallest (9.5%) → +1.42 pp; **6 smallest (17.8%) → 0.1647 → 0.1933 (+2.86 pp).** | `attack.inject_collusion_boost_yuma` + `collusion_stake_sweep`, frozen SN41 block 9,676,314 |
| 3 | SN13 collusion: "4.81% stake → 0.7011 → 0.7147" | **Wrong twice.** 4.81% was the old copy-attack copier share and included zombie voter uid 162 (0.278% stake, inactive — a zombie cannot collude). Real 3-smallest-ACTIVE colluders [72, 121, 3] hold 7.93% of active stake; **Yuma 0.7091 → 0.7187 (+0.96 pp)**; proxy (active) 0.7003 → 0.7248. Note Yuma-before (0.7091) ≠ proxy-before (0.7011) — different consensus definitions, never mix them. | `attack.py` R8 (active-only selection); frozen SN13 block 9,676,254 |
| 4 | SN64 copy-attack null: "moves consensus by 0.0000" (one snapshot) | **Null holds and is now measured, not anecdotal:** pre-copy cosine 1.0000, TV 0.0000 (copiers already run the leader's vector exactly); vtrust 1.0 → 1.0; **copy-lag v2 over 54 usable epochs: 0 flagged pairs** (182 pairs, 9,828 pair-epoch evaluations, margin 0.0002). Caveat: the test has NO power on SN64 — saturated, raw pairwise cosine p95 = 1.0, consensus ≈ every leader, so excess scores are noise-level. Say "no pair beat the baseline", never "proven clean". | `attack.inject_copy_attack` (R8, vtrust); `copylag.copy_lag_v2`, 130 SN64 snapshots |
| 5 | SN18: "11 voters → 1.28, 7 clusters, 7/55 pairs ≥0.99" | **9 ACTIVE voters → 1.28, 5 clusters, 7/36 pairs ≥0.99.** Two nominal voters (uids 35, 166) are zero-stake zombies. Largest cluster still 4 voters = 88.06%, second 2 = 6.48%, top-1 stake still 74.2%. Copy-lag v2 SN18: 13 epochs available, 10 usable, **margin 0.1548** (≈775× SN64's 0.0002 — the wide null IS the genuine-divergence evidence), 0 flagged. | `detectors.analyze_snapshot` (dual-edge + active filter); `copylag.copy_lag_v2`, 128 SN18 snapshots |
| 6 | SN8: "17 → 1.04, 6 clusters, 98.20%, 56/136 pairs; uid 229 19,973 epochs stale on 0.467% — the staleness headline" | **13 ACTIVE → 1.03, 3 clusters, 11-member cluster = 98.66%, 56/78 pairs.** Uids 229/19/2/170 are ALL zombies — the chain already masks them out of consensus, so the 19,973-epoch line is a zombie-accounting lesson, not a live risk. Stalest ACTIVE voter: uid 175, 9.58 epochs on 0.28% stake. | `detectors.split_active_voters` + `analyze_snapshot`, frozen SN8 block 9,676,264 |
| 7 | SN41 row: "collusion +1.96 pp" (see #2); SN19 backup: "uid 65 121 epochs stale on 1.66%" | SN19: **13 → 9 active, eff 1.04 → 1.02, 6 → 3 clusters, 28/78 → 28/36 pairs; uid 65 is a ZOMBIE** — backup staleness line dead as a live risk, same reframing as SN8. | `analyze_snapshot`, frozen SN19 block 9,676,294 |
| 8 | Set close: "median 1.00; six multi-voter subnets at exactly 1.00 (SN4, SN9, SN22, SN41, SN51, SN64); 438/633 pairs ≥0.99" | **Median 1.01; FIVE multi-voter subnets at exactly 1.00** (SN64, SN1, SN22, SN9, SN41) + SN3 trivially. SN4 eff 1.00 → **1.19** (2 clusters), SN51 1.00 → **1.17** (2 clusters) under the dual edge. **Pairs ≥0.99: 431/497.** Range still 1.00–1.28. | `analyze_snapshot` on all 12 frozen snapshots |
| 9 | "No temporal copy claim yet: copy_lag is empty in all 12 reports (single snapshot each)" | **Outdated.** Copy-lag v2 has run on 128–130 snapshots/subnet (8–11 Dec, 30-min cadence). Results: SN64 0 flagged / 54 epochs; SN18 0 flagged / 10 epochs; SN41 0 flagged / 50 epochs; SN13 0 flagged / 54 epochs + 1 noise-level near-miss (uid 247 → 89, score 0.000005 vs margin 0.000004, gates failed — not a finding). The demo may now say "lagged tests found nothing" with the power caveat in #4. | `copylag.copy_lag_v2` runs, 11 Dec |
| 10 | SN13 eff 1.07 presented as a stable number | Frozen 1.07 is correct for block 9,676,254, but **SN13 eff swung 1.07 → 2.10 → 2.78 → 1.07 across 8–11 Dec** (2.78 at blocks 9,677,694 / 9,677,854, 8 Dec 13:33–14:03 UTC). Never present SN13's eff as stable — it is the replay visual (§3 shot 8). | `analyze_snapshot` over all 129 SN13 snapshots |
| 11 | (no SN75 claim in the draft — checked, none) | SN75 owner annotation exists but is NOT in the cast: 3 owner voters sharing one coldkey = **47% of active stake**. If SN75 ever enters the demo, the owner line leads and the `(incl. owner)` cluster tag must be on screen. | BUILD-LOG 8 Dec P0 hardening; `detectors.operator_annotations` |

---

## 1. Verdict: the demo cast (in speaking order)

| Role | Subnet | Why it earns the slot (exact numbers, current detector, frozen blocks) |
|---|---|---|
| **Hero / opener** | **SN64 Chutes** (block 9,676,284) | Cleanest surprise with the fewest confounds: **14 nominal voters → 14 active → 1.00 effective voters**, **91/91 pairs ≥0.99 cosine**, one 14-member cluster = **100.0% of voter stake** (3,709,259 α), yet stake itself is comparatively spread (top-1 **28.3%**, top-3 **79.2%**) and every voter is fresh (max **0.71 epochs** stale). So the collapse is a *similarity* story, not a stake-whale story and not a staleness story. Chutes is also a flagship judges will recognise (Phase-1 report names SN64/SN51/SN4 as flagships). **New framing (mandatory):** CR is DISABLED on SN64 — same-epoch similarity is convergence, not a commit-reveal story — and the Yuma clip neutralises small-bloc collusion (see §3). |
| **Contrast / credibility** | **SN18 Zeus** (block 9,676,254) | Proves the tool does not flatten everything the same way: **11 nominal → 9 active → 1.28 effective** (highest of the 12), **5 clusters**, only **7/36 active pairs ≥0.99**, largest cluster 4 voters = **88.06%**, second cluster 2 voters = **6.48%**. But top-1 stake is **74.2%** — Zeus separates *stake concentration* from *similarity concentration*, the exact distinction a mechanism judge (30% rubric weight per Phase-1) wants to see. Also carries the only *material active* staleness in the cast: uid 10, **2.77 epochs / 4,978 blocks** stale holding **172,979 α = 4.71%** of voter stake. Copy-lag margin **0.1548** (vs SN64's 0.0002) is the genuine-divergence proof — the null itself is wide because validators genuinely disagree. |
| **Staleness / scale** | **SN8 Vanta** (block 9,676,264) | Largest active voter set: **17 nominal → 13 active → 1.03 effective**, 11-member cluster = **98.66%** of active stake, **56/78 pairs ≥0.99**, emission top-1 **71.7%**, 235/256 neurons at zero incentive. Staleness headline with the honesty twist built in — now a *zombie* lesson: uid 229 is **19,973.07 epochs / 7,190,304 blocks** stale (last update block 2,486,013) but holds only **17,420 α = 0.467%** AND is masked out of consensus entirely by the chain; uids 19/2/170 are the same story (zombies, ~11 α each). Stalest voter still in consensus: uid 175, **9.58 epochs on 0.28%** of stake. Perfect for teaching stake-weighted staleness *and* zombie accounting live. |
| **Attack-injection closer** | **SN41 Almanac** (block 9,676,314) | The only subnet where the collusion injection *visibly moves* real Yuma — but only at honest stake: 3 smallest validators (**2.34%** of active stake) all-in on miner uid 46 moves its Yuma incentive **0.1647 → 0.1680 (+0.33 pp)** — the old proxy's +1.96 pp was a 6× overstatement. The visible beat is the sweep: **6 smallest (17.8% of active stake) → 0.1647 → 0.1933 (+2.86 pp)**. Baseline is also clean: **8 → 8 active → 1.00 effective**, **28/28 pairs ≥0.99**, all voters <1 epoch stale, emission comparatively spread (top-1 **16.9%**, top-10 **71.9%**). Copy-attack on SN64 (below) shows the opposite, equally honest result. |

**One-line montage / backup:** SN13 Data Universe as the **replay** visual (eff 1.07 → 2.78 → 1.07 on 8 Dec — the only cast subnet whose decision diversity visibly moved in the snapshot window; frozen block 9,676,254: 9 → 8 active, eff 1.07, 21/28 pairs ≥0.99, Yuma collusion 0.7091 → 0.7187 on miner uid 162). SN3 Teutonic as a 5-second edge case only ("sometimes the answer is literally one voter": 1 voter, 100% stake, 2,730,419 α) — never the hero; it is trivial and possibly a young subnet, so leading with it would look like cherry-picking. SN19 blockmachine is retired as the staleness backup (uid 65 is a zombie); keep only as a montage strip entry (13 → 9 active, eff 1.02, 28/36 pairs).

**Set-level close (carefully scoped):** across this 12-subnet snapshot set, effective voters range **1.00–1.28**, median **1.01**; five multi-voter subnets sit at exactly 1.00 (SN64, SN1, SN22, SN9, SN41); **431/497** validator pairs are ≥0.99 cosine. Say "in this 12-subnet snapshot set" every time — this is a chosen sample at one moment, **not** a network-wide prevalence claim. (The snapshot set has since grown to 15 subnets with SN53/28/75 live; the demo stays frozen on the 12 for number consistency.)

---

## 2. Full ranking of all 12 (demo-story strength, not "worst subnet")

Ranking criteria: legibility in <30 seconds, surprise, contrast value, materiality of stake, defensibility under judge pushback, visible attack-injection delta. A high rank means "good honest demo material", never "most guilty" — there is no guilt metric here.

| # | Subnet (block) | Voters → active → effective | Clusters / largest share | Pairs ≥0.99 | Top-1 / top-3 stake | Staleness that matters | Demo use |
|---|---|---|---|---|---|---|---|
| 1 | SN64 Chutes (9,676,284) | 14 → 14 → **1.00** | 1 / 100.0% (14) | **91/91** | 28.3% / 79.2% | none (max 0.71 ep) | Hero opener; CR disabled |
| 2 | SN18 Zeus (9,676,254) | 11 → 9 → **1.28** | 5 / 88.06% (4) + 6.48% (2) | 7/36 | **74.2%** / 87.0% | uid 10: 2.77 ep, **4.71%** stake, ACTIVE | Contrast; stake≠similarity; copylag margin 0.155 |
| 3 | SN8 Vanta (9,676,264) | 17 → 13 → **1.03** | 3 / 98.66% (11) | 56/78 | 47.3% / 88.0% | uid 229: 19,973 ep, 0.467% — ZOMBIE; stalest active uid 175: 9.58 ep, 0.28% | Scale + zombie accounting |
| 4 | SN41 Almanac (9,676,314) | 8 → 8 → **1.00** | 1 / 100.0% (8) | 28/28 | 73.3% / 90.5% | none (max 0.59 ep) | Attack injection (Yuma sweep: 17.8% stake → +2.86 pp) |
| 5 | SN19 blockmachine (9,676,294) | 13 → 9 → **1.02** | 3 / 98.84% (8) | 28/36 | 46.3% / 80.1% | uid 65: 121.04 ep, **1.66%** — ZOMBIE | Montage only; diversified emission (top-1 21.4%) |
| 6 | SN13 Data Universe (9,676,254) | 9 → 8 → **1.07** | 2 / 96.61% (8) | 21/28 | 53.2% / 77.0% | uid 162: 20,136 ep, 0.278% — ZOMBIE (voter); uid 77: 1.06 ep, 6.00%, active | Replay visual (eff swung to 2.78 same day); Yuma collusion 7.93% stake → 0.7091→0.7187 |
| 7 | SN1 Apex (9,676,284) | 10 → 9 → **1.00** | 1 / 100.0% (9) | 36/36 | **76.4%** / 94.2% | uid 248: 72,078 ep but tempo 99 and only 0.255% stake — zombie | Do not headline the 72k epochs — tempo-inflated, tiny stake, zombie; looks like cherry-picking |
| 8 | SN4 Targon (9,676,264) | 10 → 10 → **1.19** | 2 / 91.17% | 45/45 | 48.5% / 81.8% | none (max 1.08 ep, 0.116%) | Flagship montage; emission top-1 74.7%, 254/256 zero-incentive |
| 9 | SN9 iota (9,676,264) | 11 → 11 → **1.00** | 1 / 100.0% (11) | 55/55 | 40.0% / 88.0% | none (max 0.51 ep) | Montage; emission exactly 50/50 top-2, 254/256 zero-incentive |
| 10 | SN51 lium.io (9,676,304) | 9 → 9 → **1.17** | 2 / 92.16% | 36/36 | 67.3% / 88.5% | none (max 0.60 ep) | Montage; emission top-1 78.2% (highest) |
| 11 | SN22 Desearch (9,676,254) | 8 → 8 → **1.00** | 1 / 100.0% (8) | 28/28 | 63.8% / 97.8% | none (max 0.68 ep) | Montage; only 12/256 zero-incentive — useful "emission can be broad while voting is one signal" nuance |
| 12 | SN3 Teutonic (9,676,264) | 1 → 1 → **1.00** | 1 / 100.0% (1) | 0/0 | 100% / 100% | none (0.18 ep) | Edge-case gag only; no pairs, no cluster, copy-attack N/A ("need ≥2 voters") |

Method definitions to state once, plainly: clusters = union-find over pairs with weight-vector cosine ≥0.99 **and** TV distance ≤0.02 (dual edge — the TV leg is what splits SN4/SN51 into 2 clusters where the old single-edge saw 1); effective voters = 1 / Σ(cluster stake-share²) after collapsing each cluster to one signal, computed over **active voters only** (permit-holding + within the activity cutoff; zombies are reported on their own line, never silently dropped); staleness = blocks since last weight update ÷ tempo (epochs). Note the chaining caveat if asked: a union-find cluster can chain (A≈B, B≈C) without every pair being ≥0.99 — which is exactly why SN64 (91/91 pairs, no chaining needed) is the hero and SN8 (56/78) is presented as a cluster *signal*, not "11 identical validators".

---

## 3. The 3-minute storyline (spoken script + visuals)

~450 spoken words ≈ 3:00 at a calm demo pace. Freeze the demo on the cited blocks so every number on screen matches the script; re-run and re-freeze before recording if fresher snapshots are used, and update every number in this script in the same pass.

### 0:00–0:25 — The question (SN64 on screen, voter list visible)
> "Bittensor pays miners based on validator weights. So a basic question for any subnet owner or delegator is: how many *independent* opinions are actually setting those weights? This is Incentive Forensics. It reads public metagraph data — read-only, no wallet — and measures decision diversity. Signals, not accusations: identical weights can be completely legitimate. We just make the signal visible."

*Visual: report header + signals-not-accusations banner. Do not hide the banner; it is a feature.*

### 0:25–1:05 — Hero reveal (SN64 Chutes, block 9,676,284)
> "Chutes, subnet 64. Fourteen validators set weights. Stake is reasonably spread — the largest holds 28.3 percent. Everyone updated within the current epoch. But collapse validators whose weight vectors are at least 0.99 cosine-similar into one signal, and fourteen voters become **1.00 effective voters**. All 91 pairs clear 0.99. And Chutes runs with commit-reveal disabled — fetched live from chain storage — so there is no reveal delay to hide behind. That may be healthy convergence on a shared benchmark — or no independent check left. Now it's one number, with the evidence underneath."

*Visual: 14 → 1.00 counter; 91/91 pairs; cluster table (uids 1, 6, 46, 59, 61, 71, 84, 147, 158, 205, 220, 225, 234, 252 = 100.0% of 3,709,259 α); "commit-reveal: OFF (chain storage, 11 Dec)" badge.*

### 1:05–1:40 — Contrast (SN18 Zeus, block 9,676,254)
> "It doesn't flatten everything. Zeus, subnet 18: nine active voters, **1.28 effective**, five clusters, only 7 of 36 pairs near-identical. But its top validator holds 74.2 percent of voter stake — so Zeus's concentration is stake, not similarity. And one Zeus voter is 2.77 epochs stale while holding 4.71 percent of the stake — the only material active staleness in this cast. An owner can act on that."

*Visual: side-by-side SN64 vs SN18 effective-voter bars; staleness row uid 10 (172,979 α).*

### 1:40–2:10 — Staleness, honestly weighted (SN8 Vanta, block 9,676,264)
> "Vanta has the most voters we sampled — thirteen active — and still **1.03 effective**, with an eleven-validator cluster holding 98.7 percent of stake. Its staleness table is why we stake-weight everything: one voter hasn't updated in 19,973 epochs, alarming until you see the chain already masks it out of consensus, and it holds 0.467 percent of stake. The stalest voter still in consensus is 9.58 epochs on 0.28 percent. Ancient, stale, and masked-out are three different things. The report shows all three together."

*Visual: staleness table with epochs, stake-share, and ACTIVE/ZOMBIE status columns highlighted as a triple.*

### 2:10–2:40 — Attack injection (SN41 Almanac sweep + SN64 callback)
> "Finally, the stress test — under real Yuma, median and clip, not the mean proxy. On Almanac, the three smallest validators — 2.34 percent of stake — go all-in on one miner: its incentive moves 16.47 to 16.80 percent. A third of a point — the proxy said two. The clip is the defense. Six validators, 17.8 percent of stake, move it three points. The honest opposite: a copy attack on Chutes moves nothing — the copiers already run the leader's vector exactly, cosine 1.0000 — and fifty-four epochs of lagged tests found nothing. Nothing left to copy."

*Visual: proxy-vs-Yuma bars at 2.3% / 9.5% / 17.8% colluder stake (proxy +1.95 / +7.93 / +14.79 pp vs Yuma +0.33 / +1.42 / +2.86 pp); "real Yuma, kappa 0.5, active voters" caption on screen, not buried.*

### 2:40–3:00 — Close (12-subnet summary)
> "Across the twelve subnets in this snapshot set, effective voters range from 1.00 to 1.28, median 1.01. No network-wide claim, no accusations. We're giving subnet owners, validators and delegators the missing instrument: how independent is this incentive — measured from public data at a named block. That's Incentive Forensics."

*Visual: 12-subnet effective-voter strip (1.00–1.28), repo/report link, signals banner returns.*

---

## 4. Honesty guardrails (do-not-say list)

- **Never** say "copying", "colluding", "cheating" or "fake validators" about any real subnet. Say "near-identical vectors", "one effective signal", "similarity cluster". Copy/collusion language is reserved for the *injected simulations*, labelled as simulations.
- **Never** present SN1's 72,078 epochs, SN8's 21,628 epochs or SN13's 20,136 epochs without the stake share (0.255% / ~0.000% / 0.278%) and tempo in the same breath — and all three are **zombies**, masked out of consensus: say so.
- **Never** generalise the 12-subnet set to "Bittensor" or "most subnets". It is a selected sample, one snapshot window (8 Dec 2026, blocks 9,676,254–9,676,314).
- **Commit-reveal:** never imply commit-reveal protects SN64 or explains its similarity — **SN64 CR is OFF** (live chain storage, 11 Dec). SN18/SN8 CR on (period 1 epoch), SN13 on (period unset, defaults 1). Same-epoch similarity on SN64 is convergence evidence only.
- **Attack numbers are Yuma numbers:** never quote the mean-proxy collusion move as the attack result — the proxy is a labelled upper bound that overstates the 3-smallest attack ~6× on SN41 (proxy +1.95 pp vs Yuma +0.33 pp). Quote Yuma incentive moves, kappa 0.5, active voters only. The Yuma "before" and proxy "before" differ (SN13: 0.7091 vs 0.7011) — never mix them in one sentence.
- **Zombies are not live risks:** never present an inactive voter as a staleness risk. Zombies are masked out of consensus by the chain; the report's zombie line is the finding, not a risk line. A zombie also cannot collude or copy — attack scenarios use active voters only.
- **Copy-lag power caveat:** SN64's 0-flagged result is a weak negative — saturated (raw pairwise cosine p95 = 1.0, consensus ≈ every leader), so say "no pair beat the consensus baseline", never "proven clean". SN18's 0-flagged rests on 10 usable epochs and a wide margin (0.155) — genuine divergence, thin history.
- **SN13 eff is unstable:** frozen 1.07 is correct for block 9,676,254, but SN13 swung to 2.78 the same day — never present it as a stable property; it is the replay visual.
- **Copy-attack vtrust is directional, not profit:** on SN18 a divergent small validator copying the leader gains up to +0.91 vtrust in one epoch (uid 236: 0.087 → 1.0) — vtrust feeds bond/dividend accrual over many epochs, which the module does not simulate. Never quote a vtrust delta as a dividend or profit number. On SN64 the vtrust delta is 0.0 (already 1.0).
- **Emission concentration is context, not a verdict:** e.g. SN64 top-10 = 91.5% with 241/256 zero-incentive, SN22 only 12/256 zero-incentive — broad or narrow emission can each be by design.
- If numbers are refreshed before recording, **every** figure in §3 must be re-derived from the new reports — no mixing blocks within a subnet's segment.

## 5. Why this maps to the rubric (Phase-1)

Incentive mechanism design (30%): the demo is literally a measurement instrument for incentive independence, with the stake-vs-similarity distinction as the mechanism insight — now strengthened by the Yuma-clip finding (the clip, not the proxy, is what bounds small-bloc attacks) and the vtrust channel (copying pays in trust on divergent subnets, not in consensus). Technical execution (25%): real mainnet data at named blocks, reproducible reports (JSON/MD/HTML), attack injection on the real snapshot under validated Yuma (TV < 0.01 vs stored consensus on 10/12 subnets), 54-epoch copy-lag history. Suitability for Bittensor (10%): read-only public data, $0, no wallet — the Phase-1 gate profile. Market/GTM (15%+10%): named day-one users (subnet owners, validators, delegators) and a shareable per-subnet report as the distribution unit. Per-track judging criteria remain unverified (Phase-1 §10) — re-check the Judging tab before finalising the recording.

## 6. Beats R13 could NOT save honestly (flagged for the coordinator)

1. **"Small stake, visible swing" is dead.** Under real Yuma no cast subnet shows a visible consensus move from a small colluding bloc: SN41 2.34% → +0.33 pp, SN13 7.93% → +0.96 pp, SN64 0.28% → +0.04 pp. The demo now shows the *defense working* (the clip), not an attack working. If the coordinator wants a "small bloc moves consensus" visual, it does not exist on any cast subnet under Yuma — the honest replacement is the stake sweep (§3, 2:10–2:40).
2. **No large-stake ACTIVE stale voter exists in the cast.** Every headline stale voter (SN8 uid 229, SN19 uid 65, SN13 uid 162, SN1 uid 248) is a zombie. The only material active staleness is SN18 uid 10 (2.77 epochs, 4.71%). The staleness detector's demo value is now zombie accounting + one modest live line — if a "stale whale" visual is wanted, it needs a subnet outside the cast.
3. **SN64 cannot demonstrate copying as a live threat.** CR off + saturation + 54-epoch null means the hero demonstrates convergence and clip-immunity, not a copying threat. The threat framing must be "what if the one voice is wrong / what does it take to move it" (the sweep), not "validators might be copying".
4. **SN18's "0 flagged" copy-lag result is thin.** 13 epochs available (tempo 1800 = ~6 h/epoch), 10 usable, 720 pair-epoch evaluations vs SN64's 9,828. It supports "genuine divergence" (margin 0.155) but not a strong "no copying" claim. Do not oversell it; the contrast beat is the divergence itself, not the clean bill.
