# Lane 06 — Adversarial detector-math review

Scope: `src/forensics/detectors.py` + `src/forensics/attack.py` (report-layer
consequences noted where they inherit detector flaws). Empirical checks ran
against the 12 snapshots in `data/snapshots/` (SN1, 3, 4, 8, 9, 13, 18, 19, 22,
41, 51, 64; captured 2026-12-08). No code was changed.

## Verdict up front

The detector measures **convergence**, not copying — and on real data it
saturates. At the 0.99 threshold, 10 of 11 multi-voter subnets collapse to
`effective_voters ≈ 1.00–1.07` (SN18: 1.28). A headline metric that returns
~1.0 for almost every subnet cannot rank subnets, cannot detect change, and
will read as an accusation no matter how good the disclaimer is. The math
needs three fixes before any public report: (1) cosine alone is the wrong
distance on the simplex, (2) hard single-linkage clustering + HHI conflates
stake concentration with similarity and is discontinuous, (3) the
stake-weighted-mean "consensus proxy" overstates exactly the attack
(collusion boost) that Yuma clipping exists to neutralize — by the full
colluder stake share, in every snapshot tested.

## 1. Empirical threshold sensitivity (12 snapshots)

`effective_voters` by clustering threshold t:

| Subnet | voters | t=.90 | t=.95 | t=.99 | t=.995 | t=.999 | t=1.0 | pairs ≥.95 / ≥.99 |
|---|---|---|---|---|---|---|---|---|
| SN1 Apex | 10 | 1.00 | 1.01 | 1.01 | 1.01 | 1.01 | 1.65 | 36/36 of 45 |
| SN13 Data Universe | 9 | 1.00 | 1.07 | 1.07 | 1.07 | 1.07 | 3.08 | 28/28 of 36 |
| SN18 Zeus | 11 | 1.28 | 1.28 | 1.28 | 1.28 | 1.28 | 1.77 | 7/7 of 55 |
| SN19 blockmachine | 13 | 1.03 | 1.03 | 1.04 | 1.06 | 1.06 | 1.06 | 36/28 of 78 |
| SN22 Desearch | 8 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 2.04 | 28/28 of 28 |
| SN4 Targon | 10 | 1.00 | 1.00 | 1.00 | 1.00 | 1.19 | 1.19 | 45/45 of 45 |
| SN41 Almanac | 8 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.80 | 28/28 of 28 |
| SN51 lium.io | 9 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.17 | 36/36 of 36 |
| SN64 Chutes | 14 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.28 | 91/91 of 91 |
| SN8 Vanta | 17 | 1.01 | 1.01 | 1.04 | 1.04 | 1.04 | 3.08 | 78/56 of 136 |
| SN9 iota | 11 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.10 | 55/55 of 55 |

(SN3 Teutonic: 1 voter, excluded.)

Readings:

- **0.95 vs 0.99 barely matters.** Pairwise cosines are bimodal: almost no
  mass in [0.93, 0.97) (only SN19 has any, 7 pairs). Validators either run
  near-identical vectors (cos ≥ 0.99, usually ≥ 0.999) or clearly different
  ones. The 0.95 count in `analyze_snapshot` adds almost no information over
  0.99; where it differs (SN8: 78 vs 56, SN19: 36 vs 28) it is single-linkage
  chaining, not new structure (see §3).
- **The real cliff is at t = 1.0**, where float equality splits
  near-duplicates (SN9: 1.00 → 3.10; SN13/SN8: → ~3.08). Never expose a
  threshold at/near exact 1.0; exact-duplicate detection should be a hash of
  the raw u16 vector, reported as its own tier.
- Because the distribution is bimodal, threshold choice is *not* the main
  risk. The main risk is interpreting the ≥0.99 mass as copying when the
  benign explanations below predict exactly this bimodality.

## 2. False-positive modes

| Mode | Mechanism | What current code does | Fix |
|---|---|---|---|
| **Shared scoring model / reference validator code** | Most validators run the subnet's published validator (or a fork). Deterministic scoring on the same miner responses ⇒ bit-identical or near-identical vectors. This is the *expected* state, and Yuma's vtrust/bonds reward agreement, so convergence is incentivized by design. | Clusters them; headline "effective voters ≈ 1, LOW diversity". | Report convergence as a *descriptive* stat with the reference-code explanation first; reserve "copy signal" language for temporal evidence (§5) that a shared model cannot explain. Add a per-subnet "known reference implementation" annotation field. |
| **Owner defaults / owner-as-validator** | Owner hotkey always holds a permit and often runs the reference validator; others may ship owner defaults. Owner was a voter in 9/12 snapshots; owner stake share: SN18 74%, SN22 64%, SN19 46%, SN4 49%, SN64 23%. SN3's sole voter *is* the owner. Two `is_owner` neurons appear on SN19/SN22. | Owner is an anonymous cluster member; a cluster containing the owner + default-runners looks like collusion. | Tag owner uid(s) in clusters/pairs (data already in metagraph `is_owner`); report "cluster incl. owner, X% stake" separately. Never count owner-default similarity as a copy signal. |
| **Commit-reveal (CR)** | CR is on by default; weights are timelock-encrypted and revealed `commit_reveal_period` tempos later (default 1), specifically to stop same-epoch copying. Similarity *despite* CR therefore implies common inputs/model or off-chain coordination — not on-chain copying. Conversely, the only on-chain copy channel CR leaves open is **lagged** copying of revealed weights. | Code has no notion of CR at all: no hyperparameter fetch, no epoch alignment. `copy_lag` compares "previous snapshot" regardless of tempo/reveal period. | Fetch `commit_reveal_weights_enabled` + `commit_reveal_period` per subnet and print them in the report; interpret similarity conditional on CR state. Align copy-lag lags to `reveal_period` tempos (§5). If CR is off, same-epoch similarity is weaker evidence (copying is trivially possible but also legitimately observable). |
| **mechid > 0 (multiple mechanisms)** | Each mechanism has its own weight matrix, bond pool, and emission split, stored under index `netuid + mechid × 4096`; validators must set weights on *all* mechanisms. All 12 snapshots have `mechanism_count = 1`, so this is untested — and the data model cannot represent it: voter rows have no mechid, and `chain.py`'s storage key is (netuid, uid) only. | On a multi-mech subnet the tool would silently analyze whichever mechanism Taoswap returns (presumably mech 0) and present it as the subnet; or, if rows from mechanisms were ever merged, cross-mechanism similarity (same validator, different tasks) would be meaningless. `emission_concentration` over `neurons` also breaks if the API returns per-mech rows (SN18 already returns 257 neurons). | Key everything by `(netuid, mechid)`; fetch `mechanism_count` + `mechanism_emission_split`; run detectors per mechanism and stake-weight the headline by emission split. Guard: if `mechanism_count > 1` and mechid is unknown, label the report "mechanism 0 only". Extend `chain.py` key to `netuid + mechid*4096`. |
| **Root subnet (netuid 0)** | Root has no miners, no alpha, no validation work; root TAO stake counts toward stake weight on every subnet (× TaoWeight, currently 0.18). | Nothing stops `analyze_snapshot` on netuid 0; "voters"/"miners" there are a different object, and similarity there means something else entirely (emission allocation preferences). | Hard-guard netuid 0 with a distinct report type or an explicit refusal. Separately, document what Taoswap's `stake` field is (alpha only? alpha + 0.18·TAO stake weight?) — every stake-weighted number inherits this ambiguity. |
| **Zombie / inactive voters** | Validators past the activity cutoff (~14 tempos ≈ 5,000 blocks at tempo 360 by default) have stake masked out of consensus. Snapshots contain voters with `last_update` up to **7.1M blocks** ago (SN1, SN13, SN8), vtrust 0: SN19 has 5/13 voters >5,000 blocks stale, SN8 4/17. | Zombies inflate nominal voter count, pair counts, and the verdict ratio denominator; their frozen vectors form fake "clusters" or fake singletons. `staleness` flags ≥1 epoch, far stricter than the chain's cutoff, so the report cries wolf on healthy validators while keeping true zombies in the voter set. | Define **active voters** = permit-holding ∧ `blocks_since_update ≤ activity_cutoff_factor × tempo / 1000` (fetch the hyperparameter; ~5,000 blocks default). Run all detectors on active voters; report zombies as their own line ("k inactive voters, x% stake, masked by chain"). |
| **Same operator, multiple hotkeys** | One coldkey can run several validator hotkeys; childkey/parent and weight-delegate arrangements also produce legitimately identical vectors. Duplicate coldkeys among voters already appear in SN19, SN22, SN64; duplicate identity name ("Datura") in SN19. | Counted as independent voters who "copy" each other. | Join voters to metagraph `coldkey`/`identity`; collapse same-coldkey hotkeys into one operator *before* similarity analysis (or annotate). This is a data join the snapshot already supports. |
| **Forced support / quantization** | `min_allowed_weights` forces a minimum number of entries (padding with dust weights); u16 quantization makes small weights coarse. Support sizes range from 1–4 (SN1, SN9: all voters support=2, identical) to 242–247 (SN13/SN22). With support 2, identical vectors are nearly forced. | Cosine treats support-2 identity and support-247 identity as the same evidence. Jaccard is computed but never used in clustering. | Condition evidence strength on support size and entropy (§4 null model). Report support/entropy next to every cluster. |
| **Stale-vector persistence** | A validator that stops updating keeps its last vector on-chain indefinitely; two validators who both stopped during a period of stable scores look identical forever. | Indistinguishable from active copying. | Covered by the active-voter filter; also require `last_update_block` recency for copy-lag (below). |
| **Snapshot timing** | Weights land at reveal boundaries; a snapshot mid-epoch mixes vectors committed in different epochs. | `copy_lag` treats adjacent snapshots as adjacent epochs regardless of cadence vs tempo. | Record epoch index (`block // tempo`, plus `blocks_since_epoch`, already in subnet metadata) in each snapshot; only compare snapshots a known number of epochs apart. |

## 3. Detector-math flaws

### 3.1 Cosine is the wrong geometry for weight shares

Weight vectors live on the simplex (shares sum to 1). Cosine is dominated by
the head: a singleton `{m: 1.0}` vs a vector with top share p=0.7 and the
remaining 0.3 spread over 241 miners has cosine ≈ 0.9996 but total-variation
distance TV = 0.30 — they disagree on 30% of emission. This is not
hypothetical: **SN13 uid 89 vs uid 162 (the owner): cosine 0.9996, TV 0.30,
support 242 vs 1, Jaccard ≈ 0.004** — and the code puts them in the same
0.99 cluster. Max TV among cos ≥ 0.99 pairs per subnet: SN13 0.30, SN4 0.066,
SN19 0.057, SN8 0.039, SN51 0.035. A "near-identical" label for TV=0.30 is
indefensible in a public report.

Fix — dual criterion, both reported:

- `TV(a,b) = ½ Σ_m |a_m − b_m|` (fraction of emission allocated differently;
  directly interpretable), and/or Jensen–Shannon divergence, Hellinger
  `H² = ½ Σ (√a_m − √b_m)²` (better tail sensitivity).
- Cluster edge iff `cos ≥ 0.99 ∧ TV ≤ 0.02` (calibrate TV on the bimodal
  gap; in current data most true duplicates have TV < 0.01, the SN13-type
  artifacts have TV ≥ 0.035).
- Also add **tail cosine**: drop the shared top miner, renormalize, recompute
  cosine. Copiers match the tail; independent validators who agree on the
  obvious winner but score the tail themselves do not. This is the single
  most discriminating cheap statistic available.

### 3.2 Single-linkage clustering chains

Union-find over threshold edges is single-linkage: A~B, B~C merges A,C even if
cos(A,C) is far below threshold. Observed: SN8 at t=0.95 forms one 13-member
cluster whose minimum intra-cluster cosine is 0.974; SN19 at 0.95: 9 members,
min 0.970. Cluster "size" then overstates the identical bloc.

Fix: complete-linkage (edge set must be a clique at threshold) or report
cluster **diameter** (min intra-cluster cosine / max intra-cluster TV)
alongside size and stake share. With the dual criterion in §3.1, complete
linkage is cheap at these voter counts (≤ ~64 permits).

### 3.3 `copy_lag` as written will fire on benign convergence

- Only the last two snapshots, whatever their spacing; no relation to tempo
  or reveal period.
- `best > self_sim + 0.02 ∧ best ≥ 0.95`: when scores are static, everyone's
  vector matches everyone's previous vector; the argmax over ~10–60 leaders
  is a multiple-comparisons winner's-curse — *someone* will beat self-sim by
  0.02 by chance, especially if the follower's own vector moved slightly for
  legitimate reasons (its self-sim drops, making the test easier to pass —
  exactly backwards).
- No requirement that the follower actually updated between snapshots, that
  the leader updated before the follower's commit, or that the match
  persists. No stake weighting. Direction (who copied whom) is asserted from
  one lag.
- The correct null is not "own previous vector" but "what a shared model /
  last revealed consensus predicts": a validator running the reference code
  will match the leader's previous vector because both match the same scores.

Fix (formula in §5): multi-epoch persistence, update-block ordering,
consensus-baseline subtraction, and a margin calibrated against the
subnet's own pairwise-similarity distribution.

### 3.4 Smaller issues

- `voter_vectors`: `float(e.get("share") or 0.0)` — a voter whose shares are
  present but all zero, or with duplicate uid entries, is silently mangled;
  zero-vector voters become singleton clusters carrying stake in the HHI
  denominator. Validate: shares sum to 1 ± ε, no duplicate uids, else flag
  the row. Prefer recomputing shares from raw u16 weights always (one code
  path, matches `chain.py` verification).
- `pairs_ge_095/099` scale with n² and include zombies; report fractions
  over active voters only.
- `emission_concentration`: incentive over all neurons mixes miners with
  zero-incentive validators/owner; fine as a concentration stat, but label
  the denominator (neurons vs miners) and make it mech-aware (§2).
- `stake_concentration` denominator is voter stake, not active stake; with
  zombies included it understates top shares vs what Yuma sees.
- `staleness` ≥1-epoch flag vs chain activity cutoff: see §2.

## 4. Effective-voters metric critique

`effective_voters = 1 / Σ_c (cluster stake share)²` is an inverse HHI over
hard clusters. Problems:

1. **It conflates two different risks.** Stake concentration alone (no
   clustering) already gives eff. voters of 1.67 (SN1), 1.77 (SN18), 1.80
   (SN41), 2.06 (SN22), 3.08 (SN13), 4.44 (SN64). Clustering then multiplies
   by 0.22–0.72. A subnet can score ~1.0 because one validator holds 76% of
   stake (SN1 top-1) with zero copying, or because 14 equal validators run
   the same code (SN64). The report must decompose:
   `eff_stake = 1/Σ s_i²`, `eff_clustered`, and the ratio — three numbers,
   not one.
2. **Discontinuity.** A pair at cos 0.9899 vs 0.9901 flips cluster membership
   and jumps the metric. With bimodal data this rarely bites, but a copier
   who jitters weights by TV≈0.02–0.05 evades the cluster entirely while
   changing almost nothing economically — the metric rewards cosmetic
   jitter. (Evasion is also why tail-cosine/TV matter: jitter that preserves
   emission is small in TV but can drop cosine below 0.99 when the head is
   split.)
3. **Partial similarity is ignored.** Two clusters at cos 0.98 with each
   other count as fully independent; at 0.99 as one voter. Reality is
   graded.
4. **It is blind to the kappa threshold that actually governs control.**
   Clusters at 51%/49% give eff ≈ 2.00 — "healthy" — yet the 51% bloc sets
   the stake-weighted median for every miner. Conversely 90% + ten 1%
   singletons gives eff ≈ 1.23. For governance risk the operative numbers
   are: largest cluster share vs kappa (0.5), and the minimum coalition
   stake that can move the median (Nakamoto-style coefficient), neither of
   which HHI expresses.
5. **Verdict thresholds are uncalibrated.** `verdict_line` cuts at ratio
   0.35/0.65 of nominal voters — but nominal includes zombies and the ratio
   mechanically shrinks as voter count grows (eff is bounded by stake HHI,
   nominal is not). On current data nearly everything is "LOW", which will
   train readers to ignore the verdict.

### Proposed replacement (keep HHI as a component, not the headline)

Soft, correlation-adjusted effective voters. Let s_i be active-stake shares
and ρ_ij ∈ [0,1] a similarity kernel, e.g.
`ρ_ij = clip((cos_ij − c0)/(1 − c0), 0, 1)` with c0 ≈ 0.90, or
`ρ_ij = 1 − TV_ij` (preferred: emission-denominated). Then

```
eff_soft = (Σ_i s_i)² / Σ_ij s_i s_j ρ_ij        (ρ_ii = 1)
```

Properties: ρ = I ⇒ eff_soft = eff_stake (pure HHI); all ρ = 1 ⇒ eff_soft =
1; graded similarity gives graded credit; no threshold discontinuity; jitter
evasion gains only proportionally to actual divergence. Report the triple
`(eff_stake, eff_soft, eff_hard@0.99)` plus `largest_cluster_share`,
`largest_cluster_share ≥ kappa?`, and the threshold-sweep curve
eff(t), t ∈ {0.90, 0.95, 0.98, 0.99, 0.995, 0.999} so readers see stability
instead of trusting one cut.

Null model for "is this similarity surprising?": permute miner labels within
each vector (preserving support and share distribution), recompute pairwise
cos/TV, and report the observed pair's percentile / z-score against that
null. Support-2 identity (SN9) will correctly show as unsurprising;
support-247 tail agreement (SN22) as highly surprising. This converts the
report from raw similarity to evidence strength — the difference between a
forensics tool and a similarity printer.

## 5. Copy-lag v2 (concrete)

For follower f, leader ℓ, lag L = commit_reveal_period epochs (test L and
L+1), over K ≥ 3 consecutive epochs:

```
score(f,ℓ) = median_t [ cos(w_f(t), w_ℓ(t−L)) − max( cos(w_f(t), w_f(t−L)),
                                                      cos(w_f(t), consensus(t−L)) ) ]
```

Require all of: score > margin calibrated from the subnet's pairwise null
(§4); f's `last_update_block` after ℓ's reveal block in each epoch; TV
(w_f(t), w_ℓ(t−L)) ≤ 0.02 (emission-level match, not just cosine); tail
cosine also ≥ 0.99; persistence in ≥ K−1 of K epochs. Report stake-weighted
exposure: Σ stake of flagged followers. A shared-model validator fails the
consensus-baseline subtraction; a true lagged copier passes it. That
subtraction is the whole ballgame — without it, copy-lag detects the
reference implementation.

## 6. Consensus proxy vs real Yuma

Real Yuma (per epoch, per mechanism): active stake (permit + activity
cutoff) → per-miner consensus = stake-weighted median at kappa (default
0.5: highest weight level supported by ≥ kappa of active stake) → every
weight above consensus is **clipped** to it → rank = stake-weighted sum of
clipped weights → incentive = normalized rank; validator trust = fraction of
weight surviving clipping; bonds (EMA, `bonds_moving_avg`, liquid-alpha
variants, bonds penalty) convert clipped agreement history into dividends.

The proxy (stake-weighted mean of shares) differs in ways that flip attack
conclusions:

- **Collusion boost is overstated by construction.** Under the mean, k
  colluders going all-in on a zero-consensus miner move its share to exactly
  their stake share. Under median+clip, if colluder stake < kappa the
  consensus for that miner stays ~0 and the clipped contribution is ~0.
  Reimplementing median+clip on the 12 snapshots (illustrative; validate
  against on-chain `consensus`/`incentive`/`vtrust` fields already in the
  snapshot before shipping): 3-smallest collusion moved target share under
  the proxy by +0.048 (SN13), +0.023 (SN41), +0.017 (SN51), +0.013 (SN9) —
  under clipped Yuma: **0.000 in every subnet**. The current report's
  collusion line therefore advertises a vulnerability Yuma already
  neutralizes, on every report. That is the fastest way to lose credibility
  with subnet owners who know their own consensus math.
- **Copy attack is near-vacuous as staged.** The 3 smallest validators
  typically hold 0.0–4.8% combined stake and, given §1, usually already run
  the leader's vector — measured proxy TV movement ≈ 0.000–0.002. It
  demonstrates nothing about copying profitability, which in Yuma runs
  through **vtrust and bonds/dividends over time** (copiers historically
  earned *better* vtrust per stake — the reason CR exists), not through
  one-epoch consensus movement.
- **Bonds make one-epoch snapshots the wrong timescale for validator-side
  harm.** Dividends follow the bond EMA; a copier's gain and an honest
  validator's loss accrue over many epochs. Any attack number without a
  time horizon and bond dynamics is directional at best — the current
  "directional, not exact" label is honest but undersells how wrong the
  collusion sign/magnitude is.
- **Mean vs median also distorts the baseline**: proxy-vs-clipped-rank TV on
  current snapshots is small (≤0.017 except SN18 0.073, where the owner holds
  74% stake and vectors genuinely diverge) — precisely because vectors are
  already near-identical. The proxy looks accurate exactly when nothing is
  happening and fails exactly under attack. Worst possible error profile.

### Proposed attack module v2

1. Implement `yuma_epoch(weights, active_stake, kappa)` = weighted median →
   clip → rank → incentive; validate against snapshot `consensus`,
   `incentive`, `vtrust` (acceptance: TV < 0.01 on ≥ 10/12 subnets; if it
   fails, the stake-field semantics or active-set definition is wrong —
   find out which before publishing attack numbers).
2. Replace fixed "3 smallest" scenarios with **stake-sweep curves**: for
   colluder stake share x ∈ {1%, 5%, 10%, 25%, 40%, 51%}, target-miner
   incentive under Yuma vs proxy; report the **kappa crossing** — minimum
   stake that moves consensus — which is the number owners actually need.
3. Copy-attack scenario: simulate bond-EMA dividends over T epochs for
   copier vs honest validator (parameters: `bonds_moving_avg`,
   `liquid_alpha_enabled`, `bonds_penalty` from hyperparameters), with and
   without CR lag. Report dividend-per-stake ratio — the actual incentive
   to copy.
4. Keep the mean proxy only as a labelled baseline curve next to Yuma, so
   the clipping effect is visible rather than hidden.

## 7. Prioritized fix list

**P0 — before any report leaves the building**

1. Dual edge criterion `cos ≥ 0.99 ∧ TV ≤ 0.02`; print TV + support +
   diameter for every cluster; complete-linkage or diameter cap. (Kills the
   SN13-type false cluster.)
2. Active-voter filter (permit + activity cutoff); zombies reported
   separately; all denominators over active stake.
3. Decompose effective voters into `(eff_stake, eff_soft, eff_hard)` +
   largest-cluster-vs-kappa; retire the 0.35/0.65 verdict ratio or
   recalibrate it on eff_soft/eff_stake.
4. Replace collusion-boost proxy numbers with median+clip Yuma (validated
   against on-chain fields) or remove the collusion line until then.
5. Guards/labels: netuid 0 refused or special-cased; `mechanism_count > 1`
   ⇒ "mech 0 only" label (until per-mech support lands); owner and
   same-coldkey annotation in clusters.

**P1 — makes it a forensics tool rather than a similarity printer**

6. Hyperparameter fetch per subnet: `commit_reveal_weights_enabled`,
   `commit_reveal_period`, `kappa`, `min_allowed_weights`,
   `activity_cutoff_factor`, `bonds_moving_avg`, mechanism count/split.
   Print CR state in every report; interpret similarity conditional on it.
7. Null-model evidence strength (label-permutation percentile) + tail
   cosine for every flagged pair/cluster.
8. Copy-lag v2 (§5): reveal-aligned lag, consensus-baseline subtraction,
   update ordering, multi-epoch persistence.
9. Attack stake-sweep + kappa-crossing + bond-EMA copy-profitability (§6).
10. Threshold-sweep curve eff(t) in the report instead of a single 0.99.

**P2 — robustness**

11. `voter_vectors` validation (share-sum, duplicate uids, zero vectors);
    recompute shares from raw u16 uniformly.
12. Per-mechanism data model `(netuid, mechid)` end-to-end, incl.
    `chain.py` storage key `netuid + mechid×4096`; emission-split-weighted
    subnet headline.
13. Snapshot epoch indexing (`block // tempo`) and cadence discipline for
    temporal detectors; uid-reuse handling across long histories.
14. Regression tests from this review's counterexamples: SN13 singleton-vs-
    spread pair must not cluster; 51/49 clusters must flag kappa control
    despite eff ≈ 2; collusion below kappa must move Yuma incentive by ~0;
    zombie voter must not enter denominators; jittered copy (TV 0.03) must
    still register in eff_soft.

## Sources

- Yuma consensus / kappa / clipping: https://www.bittensor.com/docs/internals/consensus , https://www.bittensor.com/docs/hyperparameters/kappa
- Commit-reveal: https://www.bittensor.com/docs/hyperparameters/commit-reveal-weights-enabled , https://www.bittensor.com/docs/hyperparameters/commit-reveal-period , https://taostats.io/docs/concepts/chain-runtime/commit-reveal-30
- Mechanisms: https://www.bittensor.com/docs/guides/mechanisms
- Root / stake weight / permits / activity cutoff: https://www.bittensor.com/docs/concepts/network , https://www.bittensor.com/docs/guides/validating
- Hyperparameters: https://taostats.io/docs/concepts/subnets/subnet-parameters
- Empirical numbers: computed from `data/snapshots/` (12 snapshots, 2026-12-08) with the current detector code; Yuma median+clip figures from an illustrative reimplementation in this review, to be validated against on-chain fields before use.
