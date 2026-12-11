# Lane 05 — GTM + Pitch Outline: Incentive Forensics

**Track:** Bittensor Global Hackathon, Track 2 (Developer Tools & Infrastructure)
**Product:** Paste a netuid → evidence-linked forensic report on validator
weight-copying / collusion-like similarity / staleness, replayed over historical
metagraph snapshots, plus attack-injection ("what if N validators copy the top
validator?") on the real snapshot.
**Rubric surfaces owned here:** Market relevance **15%** + GTM **10%** = 25% of score.
(Incentive mechanism design 30% and technical execution 25% are owned by other
lanes; this file only frames how to *sell* them.)
**Source:** `~/workspace/bittensor-global/PHASE-1-REPORT.md` (8 Dec 2026).
**Honesty rule for everything below:** zero users, zero revenue, zero partnerships,
zero waitlist today. Every number that is not from the Phase-1 report or the local
build is labelled a hypothesis/scenario to validate, never traction.

---

## 1. One-line positioning

> **Taostats tells you what the weights are. Incentive Forensics tells you whether
> the weights look independently earned — with replayable evidence.**

- Adjacent to explorers/analytics (Taostats, Taoswap data, Backprop, official
  SDK/`btcli`), not a replacement for them. We consume the same public data and
  add the forensic layer none of them ship: pairwise weight-vector similarity,
  identical-weight clusters, stale-weight detection, emission-shift replay, and
  counterfactual attack-injection.
- Explicitly **not** another generic dashboard or synthetic simulator (Phase-1 G3/G4:
  early entrants YumaGuard, Subnet Sentinel, TaoPulse, assay already crowd that
  space; Subnet Sentinel's niche is synthetic simulation — ours is real-mainnet replay).
- Language discipline is part of the product: flags are **"similarity signals"**,
  evidence-linked to block/snapshot, never accusations of collusion. Similarity has
  innocent explanations (shared scoring code, shared upstream model, small miner set).
  This framing is both ethically required and the only way subnet communities will
  let the tool in the door.

## 2. Problem and why now (Market relevance, 15%)

Bittensor's core promise is that emissions follow independently-judged quality:
validators score miners, Yuma consensus aggregates stake-weighted scores into
incentives. That promise breaks silently if validators copy each other's weights,
coordinate, or stop updating them — the subnet still *looks* alive on an explorer
while its incentive signal is hollow. Today, detecting that requires a subnet owner
or delegator to pull raw metagraph data and do the pairwise math themselves.
Nobody does this routinely, so copying is effectively unobserved.

Why now, using only Phase-1-verified facts:

1. **dTAO raised the stakes.** Since Feb 2025 each subnet has an alpha token and
   staking is a swap (F13) — delegators now hold subnet-specific exposure, so
   "is this subnet's incentive signal real?" is a portfolio question, not trivia.
2. **Emissions are concentrated.** Flagship subnets (SN51/SN64/SN4) take ~33% of
   emissions (E4) — small distortions in validator behaviour move real money, and
   long-tail subnets compete for delegator trust where a clean forensic report is
   a differentiator.
3. **The data is finally free to build on.** Public RPC, Taoswap no-key API,
   Taostats/Backprop free tiers (F5/F8/F19) make a $0, read-only, no-wallet tool
   possible. The moat is not data access; it is accumulated snapshot history +
   detector methodology + trust.
4. **The hackathon itself names the gap.** Track 2 lists monitoring/analytics and
   consensus-anomaly tooling as wanted categories (E5), and Phase-1 found gaps in
   incentive stress-testing specifically (E7/G1) while explorer/analytics is crowded.

What we must **not** claim in the pitch: any statistic about how widespread copying
actually is, until our own snapshots produce it. The demo shows signals on real
subnets; prevalence claims wait for data.

## 3. Who uses, who pays (they are not the same people)

| Persona | Job they hire it for | Uses free? | Plausible payer? | Main objection |
|---|---|---|---|---|
| **Subnet owner / team** | Prove incentive integrity to delegators; catch lazy/copying validators on *their* subnet; defend alpha-token credibility | Yes — public report is their marketing asset | **Yes — primary payer.** Pro dashboard, alerts, history, embeddable badge/report for their subnet | "Your flag could embarrass my subnet" → answer: private preview + right-of-reply annotation before public digest features |
| **Honest validator operator** | Prove independence (differentiation for delegation); monitor peers; early warning if their own weights go stale (ops bug) | Yes | **Yes — secondary payer.** Per-validator monitoring/alerts, independence report | "Why pay to be watched?" → they pay to *show* delegators, not to be policed |
| **Copying/lazy validator** | — | Will read reports about themselves | **No.** Never model revenue from the people the tool exposes | — |
| **Delegator / alpha staker** | Due diligence before staking; periodic check that a held subnet's signal is still real | Yes — main free audience, drives sharing | Maybe, later: small Pro tier (watchlist + alerts). Do not depend on it | Free explorers feel "good enough" until a scare |
| **Researcher / journalist / X analyst** | Content: anomaly threads, subnet comparisons | Yes | No — they are distribution, not revenue | Needs shareable, citable report links |
| **Federation / OTF-adjacent / grant programs** | Ecosystem health tooling | Yes | Possibly grants/sponsorship — speculative, never in base case | Requires proven usage first |
| **Auditor / due-diligence buyer** (fund, listing, partnership) | One-off forensic deep-dive on a subnet before committing capital | Sample report | **Yes — episodic high-value.** Fixed-fee engagement | Needs methodology credibility + reproducible evidence |

Key GTM insight to state plainly in the pitch: **the free public report is the
acquisition channel; subnet owners and honest validators are the business.**
Delegators and analysts create the audience pressure that makes owners/validators
care about having a clean, monitored report.

## 4. Market size — honest bottom-up, no top-down theatre

Do **not** pitch "AI market is $X trillion." Judges for a Bittensor tooling track
will discount it instantly. Use bottom-up with live counts pulled at pitch time:

```
Serviceable accounts = (active subnets with a team that markets to delegators)
                     + (validator operators competing for delegation)
Revenue scenario     = paying accounts × price/month × 12
```

- Pull the actual subnet and validator counts from chain/snapshot data when the
  deck is made; do not hardcode a count from memory. (Internal status 8 Dec:
  snapshot cron already collecting 12 subnets — SN1/3/4/8/9/13/18/19/22/41/51/64 —
  which is real build progress we *can* claim, not market data.)
- Illustrative arithmetic only (label it as such): 50 paying subnet/validator
  accounts × $99/mo ≈ $59k/yr; 150 × $99/mo ≈ $178k/yr. That is a sustainable
  solo/indie tool business, not a venture outcome — say so. Credibility > fantasy TAM.
- Expansion levers if the core works: API/embed licensing to explorers and
  delegator dashboards, one-off audit engagements, and the same forensic method
  applied to other stake-weighted scoring networks. All post-validation.

## 5. Monetization beyond emissions

Explicit stance for the pitch: **this is not a subnet and does not live on
emissions.** No NetUID, no alpha token, no emission farming. Revenue must come
from people who value incentive integrity — which also aligns incentives: a tool
paid by emissions would be judging the hand that feeds it.

Proposed model (pricing = hypotheses to test in interviews, not validated):

1. **Free / open source (forever):** public per-netuid report, detector code,
   methodology docs, snapshot-derived signals with evidence links. This is the
   trust and distribution layer; the hackathon repo is open source anyway (E17/E18).
2. **Pro — subnet/validator monitoring (~$49–149/mo hypothesis):** continuous
   snapshots at higher cadence, alert webhooks (new identical-weight cluster,
   staleness threshold crossed, emission shift), longer history, private preview
   + annotation/right-of-reply, embeddable "incentive integrity" badge/report
   for the subnet's site and docs.
3. **API / embed (usage-based, later):** similarity signals and report data for
   explorers, delegator dashboards, and analyst tools — Taostats-adjacent, i.e.
   selling *into* the existing analytics stack rather than competing with it.
4. **Forensic engagements (fixed fee, episodic):** deep-dive report on one subnet
   for a fund/partner/owner, reproducible from snapshots, delivered with
   methodology appendix.
5. **Grants/sponsorship (upside only):** Federation/OTF ecosystem tooling support
   once usage is demonstrable. Never the base case; no contact or commitment exists.

What stays free is a feature of the pitch: judges should hear that the public-good
layer (open detectors, public reports) is permanent, and money is made on
*monitoring, history, alerts, and service* — the parts that cost us to run.

## 6. Acquisition channels (GTM, 10%)

Ordered by expected value for a solo builder with a small X following
(Phase-1 G12: community-vote prizes are our weak surface — the plan must not
depend on follower count):

1. **Value-first subnet outreach (primary).** Generate a real report for a subnet,
   send it privately to the owner team (Discord/X) with one specific, evidence-linked
   observation and an offer to annotate/correct. No mass spam, no public call-outs
   as a launch tactic. Each report is a demo, a conversation, and potential
   testimonial. Target list built from snapshot subnets first, then expand.
2. **Subnet Discords + Bittensor Discord.** Post in the relevant subnet's channel
   only with a report *about that subnet* and a question, not a product ad.
   Respect each server's self-promo rules; ask mods where required. Discord joins
   and posting from Bayu's accounts are Bayu-side steps (known browser/hCaptcha
   limits) — plan copy so he can paste in minutes.
3. **Shareable report pages + X threads.** Every report gets a stable URL and a
   screenshot-ready summary card. Content format: "Subnet X forensic replay:
   3 similarity signals, here's the evidence" threads, plus a recurring digest
   (e.g. weekly) only once snapshot history supports it. X posting is Bayu-side
   via phone; drafts delivered one-by-one, X-counted ≤280, per standing rules.
4. **Taostats-adjacent distribution.** Position as a complementary layer:
   link out to explorers for raw data, offer embed/API to analytics surfaces,
   publish methodology so existing tools can cite or integrate signals.
   **No partnership exists or is implied** — pitch wording: "designed to plug
   into the existing analytics stack," never "partnering with Taostats."
5. **GitHub / open source.** Detector library + reproducible snapshot format so
   researchers can verify flags themselves. README badge for subnets
   ("incentive integrity: monitored") turns customers into distribution.
6. **Hackathon/Federation surface.** Demo video, GTM summary, and community-vote
   window are a launch moment to the exact audience (subnet builders), including
   Track-1 teams who will need validator-integrity proof for their new subnets.
7. **Delegator/analyst communities.** Due-diligence checklists ("before you stake
   alpha: 5 signals") where the report is the worked example. Content, not ads.
   Paid ads: none — wrong economics at this scale.

**Funnel + activation metric:** report viewed → second subnet checked or report
shared → alert/watchlist subscribed → owner/validator claims their page → Pro.
North-star early metric: **number of subnet/validator teams who reply to, annotate,
or share their own report** (engagement by the watched, not pageviews).

## 7. Validation plan (what we do instead of inventing traction)

Before/at submission, in order — each is cheap and solo-doable:

1. **10 problem interviews** (subnet owners, validators, delegators): "How do you
   currently check whether validators on your subnet score independently?"
   Record verbatim; pricing hypothesis tested here, not asserted.
2. **5 private report deliveries** to subnet teams; measure reply/annotation/share
   rate. A polite "interesting" is not validation; a correction, annotation, or
   forward to their delegators is.
3. **False-positive review:** manually inspect top similarity flags on snapshot
   subnets for innocent explanations; publish detector limitations in methodology.
4. **Willingness-to-pay probe:** offer Pro monitoring (alerts + history) as a
   manual/concierge service to report recipients before building billing.
5. Only then update the deck: real quotes (with permission), real reply rates,
   real snapshot depth. If interviews contradict the payer hypothesis, the deck
   says what we learned and pivots the payer — judges reward that honesty.

Current claimable status (8 Dec 2026): concept locked, snapshot collection running
on 12 subnets, $0 build cost, no wallet/TAO required. Everything else is plan.

## 8. Roadmap

| Horizon | Milestone | Why it matters |
|---|---|---|
| Hackathon window (→ submit 10 Jan 2027) | MVP: ingestion + snapshots, 4 detectors (similarity, identical clusters, staleness, emission shift), replay timeline, attack-injection, shareable report export, alert webhook | Judged artifact; real-data demo |
| +0–30 days post-submit | Private report outreach to snapshot-subnet teams; 10 interviews; methodology + limitations published; right-of-reply annotation | First validation + trust |
| +1–3 months | Claimed subnet/validator pages, watchlist alerts for delegators, embeddable badge, concierge Pro pilots (manual billing) | First revenue test |
| +3–6 months | Self-serve Pro + API/embed beta, longer history tiers, digest publication cadence | Repeatable monetization |
| +6–12 months | Audit-engagement offering, explorer/dashboard integrations, evaluate adjacent stake-weighted networks | Expansion, only if core retention proven |

Roadmap discipline: no token, no subnet launch, no paid-inference dependency at
any stage. Snapshot history compounds daily — every week of collection is a
defensible asset competitors starting later cannot backfill.

## 9. Risks and mitigations (say them before judges find them)

- **False positives / reputational harm:** similarity ≠ collusion. Mitigation:
  signal language, evidence links, published limitations, private preview +
  annotation for featured subnets, no "cheater" labelling anywhere.
- **Incumbent absorption:** Taostats/explorers could add similarity metrics.
  Mitigation: depth (replay + attack-injection + history), neutrality, API/embed
  so absorption becomes distribution.
- **Small market ceiling:** Bittensor-only tooling caps out. Mitigation: honest
  indie-scale economics first; method ports to other scoring networks later.
- **Data limits:** free-API historical depth unverified (Phase-1 §10). Mitigation:
  own snapshot cron from day one (already running); cache-by-design demo.
- **Payer reluctance:** owners may fear scrutiny more than they value proof.
  Mitigation: delegator/analyst audience creates pull; private-first delivery;
  honest-validator differentiation angle.

## 10. Pitch outline

Deliverable choice (E17): short pitch deck **or** written GTM summary. Recommendation:
do both from one source — a 9-slide deck for the demo/video, and this file condensed
to a 1–2 page GTM summary for the submission form. Same claims, no divergence.

### Deck (9 slides, ~3 minutes spoken)

1. **Hook / title** — "Incentive Forensics: are your validators actually scoring,
   or copying?" One real report screenshot. (No invented stat.)
2. **Problem** — emissions follow validator weights; copying/staleness is invisible
   on explorers; dTAO made delegators hold subnet-specific risk.
3. **Demo** — paste netuid → similarity clusters, stale weights, replay timeline.
   Real mainnet data, evidence-linked, "signals not accusations."
4. **Attack-injection** — "what if 3 validators copy the top one?" counterfactual
   on the real snapshot; emission shift quantified. (This slide carries the 30%
   incentive-mechanism criterion from the GTM side: we stress-test the mechanism,
   not just display it.)
5. **Who it's for** — owners (prove integrity), honest validators (prove
   independence), delegators (due diligence). Users vs payers, honestly split.
6. **Market** — bottom-up: active subnets + validator operators (live counts),
   indie-scale revenue scenarios labelled as scenarios.
7. **GTM** — free public reports → private value-first outreach to subnet teams →
   claimed pages/alerts → Pro. Channels: subnet Discords, X report threads,
   Taostats-adjacent API/embed, GitHub badge distribution.
8. **Business model** — free/open core forever; Pro monitoring, API/embed,
   forensic engagements. Explicitly: no subnet, no emissions dependency.
9. **Roadmap + ask** — snapshot history compounding, validation plan (interviews,
   private reports), what winning funds: history depth + alerting infrastructure.
   Close on the trust line: "Every flag reproducible from public snapshots."

### Demo-video beats (align with other lanes)

Cold open on a real subnet report (not a landing page) → one similarity cluster
with evidence → replay scrub → attack-injection slider → shareable export →
30-second GTM close (who pays, why free layer stays free).

### Rubric crosswalk for this lane

| Rubric item | Weight | Where answered |
|---|---|---|
| Market relevance | 15% | §2 problem/why-now, §3 personas, §4 bottom-up sizing |
| GTM | 10% | §6 channels/funnel, §7 validation, §5 monetization, §8 roadmap |
| Incentive mechanism design | 30% | Supported via §10 slide 4 framing (attack-injection as mechanism stress-test); substance owned by mechanism lane |
| Suitability for Bittensor | 10% | §2 dTAO/concentration, §5 no-emissions stance, Track-2 category fit (E5) |

### Do-not-claim list (deck, video, form — no exceptions)

- No users, revenue, waitlist, partnerships, or "interest from" any named subnet,
  validator, Taostats, Federation, or OTF unless documented and permitted.
- No prevalence statistics about copying until produced from our own snapshots
  with methodology attached.
- No pricing presented as validated; label as hypothesis being tested.
- No accusation language ("cheating", "colluding") about any identifiable
  validator/subnet — "similarity signal" + evidence + innocent explanations.
- No hardcoded subnet/validator counts from memory — pull live at deck time.
