<!-- DRAFT for submission README. Before publishing: replace every [TODO: ...]
     placeholder (repo/demo/video links), refresh the findings table with the
     latest snapshot run, and delete this comment. -->

# Incentive Forensics

**How many independent validators does a Bittensor subnet *really* have?**

Incentive Forensics replays real metagraph weight data to measure validator
decision diversity — weight-copying similarity, collusion-shaped clusters,
stale weights, and stake/emission concentration — then stress-tests the
snapshot with attack injection: *what breaks if validators start copying or
colluding?*

Read-only. No wallet, no signing, no API key, $0 to run. Paste a netuid, get a
shareable forensic report (Markdown / HTML / JSON) whose every number can be
cross-checked against raw on-chain storage.

> **Signals, not accusations.** Identical or near-identical weight vectors can
> be legitimate — shared scoring models, subnet-owner defaults, public
> benchmarks. This tool surfaces similarity *evidence* for subnet owners,
> validators, and delegators to investigate. It does not allege wrongdoing.

- **Live demo:** [TODO: demo URL]
- **Demo video:** [TODO: video URL]
- **Sample report:** [TODO: link to reports/sn64-*.md in repo]
- **Built for:** Bittensor Global Hackathon, Track 2 — Developer Tools &
  Infrastructure. **Disclosure: this project was built during the hackathon
  window** (first code and first mainnet snapshots: 8 Dec 2026). No
  pre-existing project was reused.

---

## The problem

Bittensor's security model assumes validators independently evaluate miners
and set weights; Yuma consensus then aggregates those judgments, stake-weighted,
into miner emissions. The nominal validator count is visible on every explorer.
The *effective* number of independent judgments is not.

If validators copy each other's weight vectors — or all run the same default
scoring path — a subnet can show 14 weight-setting validators while its
emissions are effectively decided by one opinion. Delegators staking to "the
consensus" may actually be staking to a single point of failure, and subnet
owners cannot tell whether their incentive mechanism is being independently
exercised or merely echoed. Existing explorers show weights; none answer the
forensic questions:

1. How similar are validators' weight vectors, pairwise and as clusters?
2. After collapsing near-identical vectors, how many *effective* independent
   voters remain, stake-weighted?
3. Whose weights are stale, and how concentrated are stake and emissions?
4. Over time, does a validator's new vector match another validator's
   *previous* vector better than its own (temporal copy-lag)?
5. If copying/collusion started tomorrow, how much would consensus move?

Incentive Forensics answers all five from public data, on real mainnet
snapshots, with an on-chain verification path for every input.

## What we found on real data (first snapshot run, 8 Dec 2026)

Twelve subnets — flagships and diverse mechanisms — snapshotted from mainnet
(blocks 9,676,254–9,676,314). Headline metric: **effective independent
voters** = `1 / Σ(cluster_stake_share²)` after collapsing validators whose
weight vectors are ≥0.99 cosine-similar into one cluster.

| Subnet | Validators | Effective voters | Pairs ≥0.99 cosine | Top-3 stake share |
|---|---:|---:|---:|---:|
| SN64 Chutes | 14 | **1.00** | 91/91 | 79.2% |
| SN4 Targon | 10 | **1.00** | 45/45 | 81.8% |
| SN51 lium.io | 9 | **1.00** | 36/36 | 88.5% |
| SN9 iota | 11 | **1.00** | 55/55 | 88.0% |
| SN13 Data Universe | 9 | 1.07 | 28/36 | 77.0% |
| SN22 Desearch | 8 | **1.00** | 28/28 | 97.8% |
| SN1 Apex | 10 | 1.01 | 36/45 | 94.2% |
| SN8 Vanta | 17 | 1.04 | 56/136 | 87.6% |
| SN18 Zeus | 11 | 1.28 | 7/55 | 87.0% |
| SN3 Teutonic | 1 | 1.00 | — (single voter) | 100% |
| SN19 blockmachine | 13 | 1.04 | 28/78 | 78.7% |
| SN41 Almanac | 8 | **1.00** | 28/28 | 90.5% |

Every sampled subnet sits at or near **one effective independent voter**.
That is a measurement, not a verdict: it is consistent with several
explanations, from owner-provided default weights to genuinely convergent
scoring — which is exactly why the tool reports evidence and lets subnet
communities interpret it. But whichever explanation holds, "14 validators"
overstates the decision diversity delegators are relying on, and until now
nobody was publishing the corrected number.

### Deep dive: SN64 Chutes, block 9,676,284

- 256 neurons, 14 weight-setting validators, tempo 360 blocks.
- **All 91/91 validator pairs ≥0.99 cosine** — one cluster holding 100% of
  voter stake; effective independent voters **1.00 of 14 nominal**.
- Stake concentration: top-1 validator 28.3%, top-3 79.2% of 3,709,259 α
  staked by voters.
- Miner incentive concentration: top-1 miner 18.4%, top-10 91.5%,
  241/256 neurons at zero incentive.
- No staleness: every voter updated within the current epoch window.
- Attack injection on this snapshot (see below): a copy attack by the 3
  smallest validators (0.3% of voter stake) moves consensus **not at all**
  (cosine before/after 1.0000) — there is nothing left to copy; the vectors
  already coincide. A collusion boost putting those 3 validators 100% on the
  top miner moves its consensus share 18.44% → 18.67%.

Full report: `reports/sn64-b9676284.md` (Markdown, HTML, and JSON exports are
generated for all 12 subnets in `reports/`).

## How it works

```
Taoswap public API (no key)          Subtensor RPC (unsigned read)
metagraph + weights per netuid       chain_getHeader / state_getStorage
          │                                        │
          ▼                                        ▼
   snapshot store ── gzipped JSON per (netuid, block) + manifest.jsonl
          │           (sha256-tagged, append-only; history accumulates)
          ▼
   detectors ── similarity · clusters · effective voters · staleness
          │     concentration · copy-lag (across snapshots)
          ▼
   attack injection ── copy attack · collusion boost on the real snapshot
          │
          ▼
   report ── Markdown + standalone HTML + JSON, disclaimer built in
```

1. **Snapshot.** For each netuid, fetch the metagraph and validator weights
   from the Taoswap public API and store them gzipped, keyed by block, with a
   sha256 digest in an append-only manifest. Snapshots are the time series:
   run on a schedule and history — and copy-lag detection — accumulates.
   The current block is cross-checked against subtensor RPC.
2. **Detect.** Pure-function detectors over the snapshot (and across the last
   two snapshots for copy-lag). No ML, no black box: every metric is a
   closed-form statistic a judge can recompute by hand.
3. **Inject.** Counterfactual attacks are applied to the *real* snapshot
   vectors and stake, measuring how far a consensus proxy moves.
4. **Report.** A shareable report with the headline verdict, cluster table,
   most-similar pairs, staleness table, copy-lag signals, and attack results —
   always carrying the signals-not-accusations disclaimer.

## Detectors

| Detector | Method | What it surfaces |
|---|---|---|
| Pairwise similarity | Cosine over normalized weight-share vectors + Jaccard over support sets (miners with weight > 0), all validator pairs | Who votes alike, and whether it's the same miners or the same proportions |
| Similarity clusters | Union-find over pairs with cosine ≥ 0.99; cluster stake share | Groups acting as one opinion, and how much stake they command |
| Effective independent voters | `1 / Σ(cluster_stake_share²)` (inverse HHI over clusters) | The headline: real decision diversity vs nominal validator count |
| Staleness | Blocks since each voter's last weight update, in epochs (÷ tempo); flag ≥ 1 epoch | Validators not actively evaluating |
| Stake concentration | Top-1 / top-3 share + HHI over voter stake | How few validators control the vote |
| Emission concentration | Top-1 / top-5 / top-10 incentive share + HHI + zero-incentive neuron count | How winner-take-all miner rewards are |
| Copy-lag | Across ≥2 snapshots: a validator whose current vector matches another's *previous* vector at cosine ≥ 0.95 **and** beats its own previous vector by > 0.02 | Temporal following behaviour that a single snapshot can't show |

Verdict line in each report: effective/nominal ratio < 0.35 → decision
diversity LOW; < 0.65 → MODERATE; otherwise HEALTHY at the 0.99 threshold
(single-voter subnets get their own verdict).

## Attack injection

Detectors describe the present; injection stress-tests it. Two scenarios run
on the real snapshot, against a **consensus proxy** = stake-weighted mean
weight vector. The proxy is a documented simplification of Yuma consensus
(no clipping, no bonds/dividends) — directional, not exact, and labelled as
a proxy in every report.

- **Copy attack** — the *N* smallest-stake validators (default 3) replace
  their vectors with the largest-stake validator's. Reports copier stake
  share, consensus cosine before/after, top-10 miners before/after, and the
  biggest miner-share movers. On SN64 this moves nothing (vectors already
  coincide) — itself the finding: copy-resilience is moot where diversity
  is already 1.00.
- **Collusion boost** — the *N* smallest validators put 100% weight on one
  target miner. Reports colluder stake share and the target's consensus
  share before/after — a direct read on how cheaply emissions can be bent
  by small-stake coordination.

## On-chain verification

API data is convenient; chain data is authoritative. `forensics/chain.py`
reads `SubtensorModule.Weights` storage directly over unsigned HTTP JSON-RPC
— no wallet, no SDK dependency:

- Storage key = `twox128("SubtensorModule") ++ twox128("Weights") ++
  netuid:u16 LE ++ uid:u16 LE` (Identity hashers), layout verified live
  against mainnet (block ~9,676,315).
- Value decoded as SCALE `Vec<(miner_uid:u16, weight:u16)>` with compact
  length prefix.
- `verify_voter(netuid, voter)` compares an API voter row against raw chain
  storage entry-for-entry and returns an exact-match boolean — any number in
  a report can be audited back to chain state by a third party.
- Calls are paced for the public endpoint's ~1 req/s/IP budget, with
  backoff on failure; the API client likewise honours `Retry-After` on 429.

## Quickstart

Requirements: Python ≥ 3.10. **Zero runtime dependencies** — standard library
only, so snapshots and reports survive environment rebuilds. No wallet, no
API key, no funds.

```bash
git clone [TODO: repo URL] && cd incentive-forensics

# 1. Snapshot the 12 demo subnets (or pass your own netuids)
PYTHONPATH=src python -m forensics.cli snapshot        # default set
PYTHONPATH=src python -m forensics.cli snapshot 64 4   # specific netuids

# 2. Generate a forensic report (Markdown + HTML + JSON into reports/)
PYTHONPATH=src python -m forensics.cli report 64

# 3. Or print the raw analysis JSON to stdout
PYTHONPATH=src python -m forensics.cli analyze 64
```

Scheduled history (cron-friendly, one pass over the demo set, block
cross-checked on subtensor RPC):

```bash
python snapshot_once.py            # all 12 demo subnets
python snapshot_once.py 64 51 22   # subset
```

Data lands in `data/snapshots/sn<netuid>/` (gzipped JSON per block) with
`data/manifest.jsonl` as the index; set `FORENSICS_DATA` to relocate the
store. Reports use the latest snapshot for the netuid and the full stored
history for copy-lag.

Tests (detectors + attack injection on synthetic vectors with known answers):

```bash
python -m pytest tests/ -q
```

## Architecture

```
src/forensics/
├── client.py     Read-only data clients: Taoswap API + subtensor RPC
│                 (gzip, 429-aware, stdlib urllib only)
├── snapshot.py   Snapshot store: gzipped JSON per (netuid, block),
│                 sha256-tagged manifest, history loading
├── detectors.py  Pure-function detectors (similarity, clusters,
│                 effective voters, staleness, concentration, copy-lag)
├── attack.py     Attack injection on real snapshots (copy / collusion)
│                 over a stake-weighted consensus proxy
├── chain.py      On-chain verification: raw Weights storage reads,
│                 SCALE decoding, exact-match voter verification
├── report.py     Markdown / HTML / JSON report rendering, disclaimer
└── cli.py        snapshot | analyze | report
snapshot_once.py  Cron entry point for accumulating history
tests/            Detector + attack tests with known-answer fixtures
reports/          Generated sample reports (12 subnets, 8 Dec 2026)
data/             Snapshot store + manifest
```

Design choices, deliberately boring: stdlib-only Python (nothing to install,
nothing to break), pure-function detectors (trivially testable, recomputable
by hand), immutable block-keyed snapshots (every report is reproducible from
stored inputs), and public no-key data sources (anyone can rerun this for $0 —
including the subnet owners being measured).

## Who it's for

- **Subnet owners** — is my incentive mechanism being independently exercised,
  or echoed? Where is diversity actually coming from?
- **Validators** — benchmark your independence; prove you're not a copy.
- **Delegators / stakers** — the effective-voter number behind the nominal
  validator count you're trusting with stake.
- **Researchers & governance** — a reproducible, chain-verifiable dataset on
  consensus diversity across subnets and over time.

## Limitations — read before citing a number

- **Signals, not accusations** (again, because it matters). Near-identical
  vectors have legitimate causes: owner defaults, shared scoring models,
  public benchmarks, convergent evaluation of the same miners. The tool
  measures similarity; only the subnet community can judge intent.
- **One snapshot is a photograph, not a film.** The 8 Dec 2026 findings are
  the first run; copy-lag and trend claims need the accumulating history.
  Snapshot cadence bounds temporal resolution.
- **Threshold sensitivity.** Clusters use cosine ≥ 0.99; effective voters
  move with that choice. The threshold is a parameter, and pair counts at
  ≥0.95 are reported alongside — but no single threshold is "truth".
- **Consensus proxy ≠ Yuma.** Attack injection uses a stake-weighted mean
  without clipping or bonds. Direction and rough magnitude are meaningful;
  exact emission deltas are not claimed.
- **API trust, mitigated.** Snapshots ingest via the Taoswap public API
  (freshness is the API's); `chain.py` provides the independent on-chain
  cross-check, currently as a library function rather than wired into every
  report (see roadmap).
- **Voters only.** Analysis covers weight-setting validators in the snapshot;
  it does not resolve validator identity, common ownership, or off-chain
  coordination, and stake is as reported per voter at snapshot time.
- **No statistical baseline yet.** Similarity is reported raw, without a
  null model for "how similar would independent honest scoring look on this
  subnet?" — the most important open methodological question (roadmap).

## Roadmap

**Hackathon window**
- [ ] Replay timeline: effective-voters / cluster evolution across stored
      history, per subnet
- [ ] Web UI: paste a netuid → report; subnet comparison view
- [ ] Wire `verify_voter` into reports (per-voter on-chain exact-match badge)
- [ ] Threshold sensitivity sweep (0.90–0.999) in every report
- [ ] Alert webhook when a subnet's effective voters drop or a new
      ≥0.99 cluster forms

**After**
- Null-model baselines per subnet mechanism (expected similarity under
  independent scoring) so signals carry a significance read
- Full Yuma-consensus simulation (clipping + bonds) for attack injection
- All-subnet continuous monitoring with public historical dataset
- Validator independence badge / API for explorers and delegator tools

## Disclosure & licence

Built during the Bittensor Global Hackathon window for Track 2 (Developer
Tools & Infrastructure); first snapshots taken from mainnet on 8 Dec 2026.
All data used is public and read-only; no wallet was connected and no
transaction was signed at any point. [TODO: licence — e.g. MIT]
