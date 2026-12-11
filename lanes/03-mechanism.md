# Lane 03 — Mechanism framing: attacking the 30% incentive-mechanism criterion

**Track:** Bittensor Global Hackathon, Track 2 (Developer Tools) — *Incentive Forensics*
**Surface:** mechanism framing only. No accounts, wallet, or spend involved.

> **One-line thesis for judges / README / demo opener:**
> Yuma Consensus pays validators for *agreeing* with stake-weighted consensus — so the
> cheapest way to earn is to predict consensus instead of evaluating miners.
> Incentive Forensics measures whether a subnet's consensus is actually independent:
> how many effective voters it really has, who moves in lockstep or with a lag, how
> stale the votes are, how concentrated stake/emissions are, and how much damage a
> copy/collusion attack would do if injected into today's real weight matrix.

That sentence is the whole 30% argument. Everything below is its evidence chain:
(1) the mechanism, (2) the gaming surface it creates, (3) the metrics that make the
gaming observable, (4) what each actor should do with a signal, and (5) mechanism
improvements the data can actually support — split into owner-settable today vs.
protocol proposals.

---

## 1. The mechanism in 60 seconds (what judges must believe we understand)

Bittensor subnets are subjective-utility markets: miners produce work whose quality
has no objective on-chain measure, validators score miners by setting **weights**
`W_ij` (validator *i* on miner *j*), and **Yuma Consensus** turns the public weight
matrix + validator stake into miner incentive and validator dividends [1].

The core computation, per the official consensus doc [1]:

| Step | Formula (simplified) | Mechanism meaning |
|---|---|---|
| Consensus weight | `W̄_j = max w s.t. Σ_i S_i·{W_ij ≥ w} ≥ κ` (typically κ = 0.5) | The highest weight on miner *j* supported by at least κ of active stake — a stake-weighted median, not an average |
| Clipping | `W̄_ij = min(W_ij, W̄_j)` | Weight above consensus is cut; a minority cannot inflate a favourite |
| Miner incentive | `I_j ∝ Σ_i S_i·W̄_ij` | Miners are paid on clipped, stake-weighted support |
| Bonds | `B_ij` = EMA (rate α) of validator *i*'s clipped, stake-normalised weight on *j*, with bonds penalty β interpolating raw vs. clipped weights | Validators accumulate a position in miners they backed early and in-consensus |
| Validator dividends | `D_i = Σ_j B_ij · I_j` | Validators are paid for bonds on miners that consensus rewards |
| Validator trust | `T_vi = Σ_j W̄_ij` | Share of a validator's weight that survives clipping = agreement score |

Three design facts drive everything that follows:

1. **Agreement is the paid signal.** Yuma "rewards subnet validators … for producing
   evaluations … in agreement with the subjective evaluations produced by other
   subnet validators weighted by stake" [1]. Independence is *assumed*, agreement is
   *measured and paid*.
2. **Robustness is conditional, not absolute.** The guarantee holds "when majority
   stake is honest": a cabal below κ stake cannot lift a poor miner (its high
   self-weight is clipped to the low consensus) nor suppress an honest one (the
   median ignores it), and it forfeits bonds/dividends for scoring off-consensus
   [1]. Above κ, the same machinery faithfully executes the cabal's preferences.
   So the security parameter is not κ alone — it is **how much independent stake
   actually stands behind the median**.
3. **Bonds reward early discovery, but also incumbency.** The EMA bond means a
   validator who finds a good miner first earns more than latecomers [1][2] — the
   intended exploration incentive — while also making dividend share path-dependent
   on history, which matters for how fast a copier can catch up (see Liquid Alpha,
   §2.3).

**Framing line for the demo:** *"Yuma is robust to a dishonest minority. It is not,
by construction, able to tell an independent majority from one opinion repeated
twenty times. That gap is what we instrument."*

---

## 2. The gaming surface: three attacks the mechanism invites

### 2.1 Weight-copying / stake-weighted-median free-riding (the documented problem)

Weights are public — they must be, for emissions to be transparently fair [4] — so a
validator can skip evaluation entirely and submit weights derived from other
validators' revealed vectors, still earning dividends [3]. Opentensor's own write-up
names the perverse core: because Yuma rewards agreement, "subnet validators who copy
the average or median of the weights will receive higher rewards than
weight-originators. We refer to this as *copier advantage*" [2]. The optimised form
is the **stake-weighted averaging attack**: wait for reveal, compute the
stake-weighted median per miner, submit exactly that, maximise vtrust, and thereby
earn higher dividends per TAO staked than any single honest validator — because the
copier predicts consensus better than any individual evaluator who genuinely
disagrees with peers on some miners [3].

Why it is a mechanism failure, not just unfairness [2][3]:

- **Independence collapse.** Yuma's wisdom-of-crowds logic requires independent
  judgements; copying amplifies the bias/error of the few originators instead of
  cancelling noise [2]. Twenty validators, fifteen copying one source, is one
  opinion with twenty dividend streams.
- **Quality degradation.** Bad miners persist, good new miners are recognised late,
  subnet output degrades [3].
- **Rational-actor spiral.** Honest validation costs compute + engineering; copying
  is nearly free. "If weight copying is more profitable than honest validation,
  rational actors will copy weights," centralising real evaluation into a shrinking
  honest set [3] — which then erodes the honest-majority assumption in §1.

Opentensor quantified this with a **copier-advantage ratio G** (copier dividend rate
÷ median honest validator): G > 1 means copying beats honest work. Simulating a pure
consensus-copying strategy over historical subnet data, many subnets could push G
below 1 only with a long enough commit-reveal delay, gains largely converged by
~5 tempos (1800 blocks), and some subnets remained profitably copyable regardless
[2]. G is the exact quantity a forensics tool should estimate per subnet, live.

### 2.2 Collusion / cabal weighting (the κ boundary)

A coordinated bloc that jointly over-weights its own miners and under-weights rivals
is the attack Yuma was designed against [1]. Below κ stake it is clipped and
penalised; the danger zone is therefore measurable in advance:

- a bloc whose **combined stake approaches κ** (typically 50% of active stake);
- a bloc that is not one actor but **several near-identical vectors** whose stake
  only crosses κ when summed — invisible if you audit validators one by one;
- **validator–miner overlap** (same operator on both sides), where over-weighting is
  self-dealing rather than opinion.

The forensic question is not "is there collusion?" (unprovable from weights alone)
but "**how many independent stake blocs stand between this subnet and a κ-crossing
coalition, and how coordinated do their vectors look?**"

### 2.3 Staleness / lazy validation (the quiet attack)

A validator that rarely updates weights free-rides on a static ranking: no copying
needed if yesterday's vector still sits near consensus. This interacts with both
official mitigations:

- **Commit Reveal** (Drand time-lock encryption; weights hidden for
  `commit_reveal_period` tempos, then auto-revealed — no selective-reveal exploit)
  forces copiers onto stale weights [4]. But it "only works if the consensus weight
  matrix changes sufficiently on the time scale of the Commit Reveal interval. If
  the demands on miners are too static … weight copying will still be successful"
  [4]. The prescribed complement is dynamic scoring: demand continuous miner
  improvement so stale weights decay in accuracy [3][4].
- **Liquid Alpha** replaces the fixed bond EMA rate α with a per-miner adaptive
  α (owner-settable bounds, defaults α_low = 0.7, α_high = 0.9), amplifying the
  dividend penalty on reactive/copying validators so that, past a threshold,
  honest evaluation or delegation beats copying [5][6]. Bonds accumulating over
  time also mean a copier starting from zero cannot instantly match an honest
  validator's dividend share [6].

Both mitigations are **hyperparameters a subnet owner must tune blind today**:
commit-reveal on/off + period, immunity period (must exceed reveal interval in
blocks, or new miners can be deregistered before their scores count [4]),
liquid-alpha on/off + bounds, bonds penalty β, bonds moving average [7]. κ itself
is sudo-only, not owner-settable [7] — so owners cannot raise the collusion bar
directly; they can only widen the independent validator set and tune the
anti-copying dials. **That tuning loop is precisely where a forensics tool earns
its keep.**

---

## 3. Detection metrics: making each attack observable

Design rule (already in the codebase, keep it in every output): **signals with
evidence, never accusations.** Near-identical vectors can be legitimate — same
scoring model, owner-published default weights, a deterministic public benchmark,
a tiny miner set. A signal becomes decision-grade only when it is *persistent,
stake-weighted, and temporally structured* (lag/lockstep), not from one snapshot's
similarity alone.

| # | Metric (as implemented / derived) | Attack it exposes | How to read it | False-positive guard |
|---|---|---|---|---|
| M1 | **Pairwise cosine + Jaccard support** between every validator pair's normalised weight vectors | Copying, collusion | Cosine ≈ 1.0 = same allocation; Jaccard = same miner set. Report top pairs + count ≥ 0.99 / ≥ 0.95 | One pair at 0.99 on a static task is weak; require persistence across snapshots |
| M2 | **Similarity clusters (cosine ≥ 0.99, union-find) with cluster stake share** | Collusion blocs, copy rings | A cluster is one effective opinion; its stake share vs. κ (0.5) is the collusion margin | Cluster ≠ conspiracy; label "coordinated-looking bloc", show members + stake |
| M3 | **Effective independent voters** = `1 / Σ(cluster_stake_share²)` (inverse HHI over clusters) + largest-cluster share | Independence collapse (all three attacks) | Headline number: "64 validators, 3.1 effective voters." Directly tests Yuma's honest-*independent*-majority assumption | Threshold-sensitive; show at 0.99 and note sensitivity, don't hide it |
| M4 | **Copy-lag** (needs ≥ 2 snapshots): follower's current vector matches a leader's *previous* vector (cosine ≥ 0.95) better than its own previous vector (+0.02 margin) | Weight-copying, specifically reactive copying | The temporal signature copying cannot easily fake: you resemble who someone *was*, not who you were. Strongest single copying signal we have | Needs snapshot history — the reason the snapshot cron is a mechanism feature, not plumbing |
| M5 | **Staleness**: blocks/tempos since each validator's last weight update, stake-weighted | Lazy validation; commit-reveal ineffectiveness | High-stake + many tempos stale = dividends without fresh evaluation; also tells owners if reveal period exceeds real weight churn | Some subnets legitimately score slowly; compare staleness to subnet's own weight churn, not an absolute bar |
| M6 | **Stake concentration**: top-1/top-3 share, HHI over voters | κ-crossing risk | How few actors must collude (or be copied) to move the median | Concentration alone is not misconduct — it is fragility; frame as margin-to-κ |
| M7 | **Emission concentration**: top-1/5/10 incentive share, HHI, zero-incentive count | Outcome check: is consensus crowning few miners? | Cross-check M2/M3: concentrated emissions + few effective voters = mechanism captured or task winner-take-all — owner must say which | Some tasks are legitimately winner-take-most; pair with M3 before concluding |
| M8 | **Attack injection (counterfactual)**: on the real snapshot, (a) smallest validators copy the leader, (b) a small bloc boosts a target miner; measure consensus/emission shift | Robustness itself — the rubric word | Converts detection into a stress test: "3 copiers move X% of incentive; a 3-validator bloc lifts miner #k by Y ranks." This is the demo's climax | Label as simulation on a consensus proxy, state assumptions; never present as observed behaviour |

**The composite story per subnet** (one screen, in this order):
`validators → effective voters (M3) → largest bloc vs κ (M2+M6) → copy-lag pairs
(M4) → stake-weighted staleness (M5) → emission concentration (M7) → injection
damage (M8)`. That sequence walks a judge from "agreement is paid" to "here is how
much independence this subnet actually bought with its emissions."

**Copier-advantage estimate (roadmap metric, name it honestly as such):** replay
the Opentensor G simulation [2] on our snapshot history — a hypothetical
median-copying validator's dividend rate vs. the median real validator, as a
function of reveal lag. G > 1 at the subnet's current commit-reveal setting is the
single most decision-relevant number an owner can be shown, because it prices the
attack in the attacker's own currency. Until shipped, M4 + M5 + M8 are its proxies;
do not claim G in the demo unless computed.

---

## 4. What each actor should do with a signal

### Subnet owner (primary user — owns the hyperparameters [4][7])
1. **Effective voters ≪ validator count, or largest cluster share approaching κ**
   → your consensus is one opinion repeated. Recruit/incentivise independent
   validators before tuning anything else; no hyperparameter fixes a captured median.
2. **Copy-lag pairs persist (M4) + commit-reveal off** → enable
   `commit_reveal_weights_enabled`; set `commit_reveal_period` from measured weight
   churn (long enough that stale weights miss consensus — Opentensor found gains
   converging ~5 tempos [2] — short enough not to slow miner evaluation), and raise
   `immunity_period` above `commit_reveal_period × tempo` blocks in the same change
   [4].
3. **Copying persists despite commit-reveal** → your ground truth is too static for
   concealment to bite [3][4]. Fix the task, not just the dial: rotate/refresh
   evaluation sets, demand continuous miner improvement (dynamic scoring), shorten
   score half-life. Enable Liquid Alpha so reactive validators pay a bond penalty
   [5][6].
4. **High stake-weighted staleness (M5)** → check activity-cutoff / weight-rate
   settings and whether your scoring cadence actually requires fresh evaluation;
   stale high-stake votes are unpriced free-riding even without copying.
5. **Injection damage (M8) is large at small bloc size** → treat as a pre-incident:
   widen validator set, reduce single-cluster stake share, re-run injection after
   each hyperparameter change. Use the tool as a regression test for mechanism
   changes, not a one-off audit.

### Validator (honest one — the actor the mechanism is failing)
- Use M1/M4 on yourself vs. peers to *prove* independence to delegators: "our
  vector leads consensus changes; copy-lag followers match our previous vector."
  Originators are the ones copiers parasitize [3]; forensic evidence is how an
  originator differentiates when vtrust alone rewards the copier more [2][3].
- If M3 shows the subnet collapsing to few effective voters, your evaluation spend
  is subsidising copiers — escalate to the owner with the cluster evidence, or
  reallocate stake/effort to subnets where independence is priced.

### Delegator / staker
- Dividend APY is not evidence of validation work: an optimised copier can show
  *higher* vtrust and APY than honest validators [3]. Screen validators by
  copy-lag/staleness signals before delegating; prefer originators. If copying is
  more profitable than delegating honestly, the mechanism — not the delegator — is
  mispriced, and subnet-level G (§3) is the number to demand.

### Protocol / governance (what our cross-subnet data can argue)
- Publish effective-voter and cluster-vs-κ statistics per subnet as standard
  health telemetry; the honest-majority assumption [1] should be monitored, not
  assumed.
- κ is sudo-only [7]; if data shows blocs routinely near κ on concentrated
  subnets, that is evidence for either κ policy review or stake-diversity
  incentives — owners currently have no dial for this.

---

## 5. Mechanism improvements our data supports

Split by who can act, so judges see we know the difference between a tool feature,
an owner decision, and a protocol proposal.

**A. Owner-settable today — tool should recommend + verify [4][7]**
1. Commit-reveal on, period tuned to measured weight churn (not guessed), immunity
   period adjusted in lockstep [2][4].
2. Liquid Alpha on, α bounds tuned so reactive/copying bonds accumulate slower
   than originator bonds [5][6].
3. Bonds penalty β / bonds moving average reviewed against observed
   out-of-consensus weight share (clipping loss `1 − T_vi`): if nobody is ever
   clipped, β is decoration; if honest explorers are clipped hardest, β is taxing
   discovery [1].
4. Dynamic scoring / task rotation when M5 + static rankings show concealment
   cannot work [3][4].

**B. Tool-level (our roadmap — detection → prevention support)**
5. Per-subnet **G estimator** (copier advantage vs. reveal lag) replayed on
   snapshot history, replicating Opentensor's method on live data [2].
6. **Independence-adjusted reporting**: dividends and vtrust shown next to
   cluster membership, so a copier's APY is never displayed without its
   effective-voter context.
7. **Alerting on regime change**: effective voters dropping, a cluster crossing
   25%/40% of stake, new copy-lag pair persisting N snapshots — the watcher
   pattern applied to mechanism health.

**C. Protocol proposals (argue from data, don't pretend to ship)**
8. **Diversity-aware dividends**: discount bond accrual for weight mass that is
   near-duplicate of existing consensus beyond what independent evaluation would
   produce — price independence directly instead of only agreement. (Risk to
   state openly: penalising legitimate convergence on a deterministic benchmark;
   needs the M4 temporal test, not similarity alone, as the trigger.)
9. **Audit sampling / canary evaluation**: occasional owner-seeded miner tasks
   with known ground truth, scored only by validators who actually evaluate —
   converts copying from undetectable to measurable. (Subnet-level design choice;
   our staleness/copy-lag data identifies which subnets need it.)
10. **Effective-voter disclosure standard** across explorers, so delegators price
    independence before stake concentrates further [3].

Every proposal above traces to a metric in §3; none requires trusting our
judgement about intent. That is the robustness claim: **we don't accuse validators,
we price the attack and measure the margin.**

---

## 6. Rubric mapping (say this explicitly in README/demo)

| Rubric phrase (30%: incentive mechanism design — robustness vs. gaming / collusion / weight-copying) | Our evidence artifact |
|---|---|
| Robustness vs. **weight-copying** | Copy-lag detector (M4) + staleness (M5) + commit-reveal/liquid-alpha tuning guidance grounded in Opentensor's G analysis [2][3][4][5] |
| Robustness vs. **collusion** | Similarity clusters with stake share vs. κ (M2), stake concentration / margin-to-κ (M6), collusion-boost injection (M8) |
| Robustness vs. **gaming** generally | Effective independent voters (M3) as the headline independence measure; emission concentration cross-check (M7); counterfactual stress tests on real snapshots (M8) |
| Mechanism *design* understanding | §1–§2: κ-clipping, bonds/EMA, copier advantage, honest-majority conditionality, why commit-reveal fails on static tasks — all from official docs/papers, cited |
| Actionability (design → decision) | §4 playbooks per actor; §5 improvements split owner-settable / tool / protocol |

**Demo script beat (30 seconds):** pick a real subnet → "N validators" → collapse
to effective voters → show largest bloc's stake vs. the κ line → show a copy-lag
pair across snapshots → inject 3 copiers / a 3-validator bloc and show emission
shift → close with the owner's fix (commit-reveal period + immunity, liquid alpha)
and the re-run. Detection, quantification, counterfactual, remedy — in that order.

**Honesty constraints (keep, they build judge trust):** similarity ≠ copying;
single-snapshot signals are weak; G is roadmap until computed; injection is a
labelled simulation on a consensus proxy; κ cannot be changed by owners [7].

---

## Sources

1. Bittensor Docs — *Yuma Consensus* (mechanism, κ-clipping, bonds, dividends,
   honest-majority guarantee): https://www.bittensor.com/docs/internals/consensus
2. Opentensor Foundation — *Weight Copying in Bittensor* (2024-05-29; copier
   advantage, G simulation, commit-reveal rationale):
   https://blog.bittensor.com/weight-copying-in-bittensor-422585ab8fa5?gi=62fa303a71bf
3. Bittensor developer docs — *The Weight Copying Problem* (stake-weighted
   averaging attack, vtrust/APY inversion, dynamic-scoring caveat):
   https://coldkey-swap-clarification.developer-docs-6uq.pages.dev/concepts/weight-copying-in-bittensor
4. Bittensor developer docs — *Commit Reveal* (Drand time-lock, period/immunity
   hyperparameters, static-task limitation):
   https://coldkey-swap.developer-docs-6uq.pages.dev/concepts/commit-reveal
5. Opentensor — *Amplifying the Weight-copying Penalty in Bittensor* (working
   paper, 2024-07-12; liquid alpha):
   https://learnbittensor.org/papers/liquid-alpha_weight-copying.pdf
6. Learn Bittensor — *Liquid Alpha* (per-miner adaptive α, defaults 0.7–0.9,
   interaction with commit-reveal):
   https://learnbittensor.org/concepts/scoring-rewards/liquid-alpha
7. Taostats — *Subnet parameters* (hyperparameter reference; κ sudo-only,
   owner-settable commit-reveal / liquid-alpha / bonds dials):
   https://taostats.io/docs/concepts/subnets/subnet-parameters
