# Incentive Forensics

**Paste a netuid → forensic report on validator weight-copying, collusion and staleness,
replayed over historical metagraph snapshots, with attack injection on real mainnet data.**

Built for the 2026 Bittensor Global Hackathon, Track 2 (Developer Tools & Infrastructure).
All code in this repository was built during the hackathon window (from 8 Dec 2026).

> **Signals, not accusations.** Identical or near-identical weight vectors can be legitimate
> (shared scoring models, owner defaults, public benchmarks). This tool surfaces similarity
> evidence for subnet owners, validators and delegators to investigate — it does not allege
> wrongdoing.

## Why

Bittensor's incentive mechanism assumes validators score miners independently. If weight
vectors are copied, the subnet has fewer independent decisions than its validator count
suggests — emissions concentrate, gaming gets cheaper, and delegators cannot see it.

First snapshot (8 Dec 2026, block ~9,676,284), 12 subnets: SN64 Chutes has 14
weight-setting validators and **1.00 stake-weighted effective voters** — all 91 validator
pairs have ≥0.99 cosine-similar weight vectors, verified byte-identical against raw
on-chain storage (`SubtensorModule.Weights`). Several other flagships showed the same
pattern that day; SN18/SN8/SN19 retained visibly more diversity (1.28 / 1.04 / 1.04
effective voters). The board is in `reports/index.html`.

> **That paragraph describes the first snapshot, not today.** On the latest board
> (11 Dec 2026, block ~9,700,204) SN64 still reads 14 voters / 1.00 effective /
> 91/91 pairs ≥0.99, and SN18 still leads on diversity (1.32) — but SN8 and SN19
> have since converged to 1.00 / 1.02. The replay pages (`reports/replay-sn<N>.html`)
> show the whole trajectory per subnet; see `ADDENDUM-2026-12-11.md` for the dated
> numbers. Coverage grew 12 → 15 subnets on 8 Dec (+SN53/28/75).

## What it does

- **Snapshotter** — metagraph + validator weight vectors per subnet, gzipped JSON +
  append-only manifest, every 30 minutes (cron `bittensor-metagraph-snapshots`).
  Stdlib only; survives VM replacement. 15 subnets (64, 4, 51, 1, 8, 13, 22, 18,
  3, 9, 19, 41, 53, 28, 75); 1,930 successful snapshots in `data/manifest.jsonl`
  as of 11 Dec 2026 23:34 WIB (see addendum for gaps).
- **Detectors**
  - Pairwise weight-vector cosine similarity + support Jaccard
  - Similarity clusters (union-find, cos ≥0.99 **and** TV ≤0.02) and
    **effective independent voters** (stake-weighted `1/Σ(cluster share²)`,
    plus soft and stake-only decompositions)
  - Staleness in epochs (tempo-aware)
  - Stake and miner-incentive concentration (top-k, HHI)
  - Copy-lag v1 across snapshots (follower matches leader's *previous* vector
    better than its own) — kept for the replay timeline; see v2 below
  - **Active-voter filter** — detectors/denominators run over permit-holding
    voters within ~14 tempos of their last update; zombies are reported as
    their own line, never silently dropped. Owner voters, same-coldkey groups
    and `mechanism_count > 1` are annotated/guarded (netuid 0 refused).
- **Validated Yuma epoch** (`src/forensics/yuma.py`) — the real consensus rule,
  not the proxy: per-miner stake-weighted median at κ (default 0.5), clip every
  weight above consensus, rank = stake-weighted sum of clipped weights,
  incentive = normalised rank, vtrust = surviving weight fraction. Recomputed
  Yuma is compared against the snapshot's stored on-chain consensus/incentive
  fields on every analysis (TV distance; bar TV(incentive) < 0.01). On the 12
  first snapshots (8 Dec) the bar passes **10/12**; the two failures are a
  documented one-step lag in Taoswap's stored fields, not a math error
  (see addendum). Hyperparameters are fetched from live chain storage
  (`fetch_hyperparams`, metadata v14) — e.g. SN64 has commit-reveal
  **disabled**, SN18/SN8/SN13 enabled.
- **Copy-lag v2** (`src/forensics/copylag.py`) — epoch-indexed, consensus-baseline:
  a follower is flagged only if its vector beats the leader's *lagged* vector
  by more than it beats its own lagged vector **and** the stored consensus
  baseline, over ≥3 consecutive epochs, with TV ≤ 0.02, tail cosine ≥ 0.99
  (shared top miner dropped) and update-ordering enforced. The margin is
  calibrated per subnet (95th percentile of the subnet's own excess-similarity
  null, floored at 0). Recomputed 11 Dec 2026: **0 flagged on SN64, SN18 and
  SN28** (see addendum for margins/epochs).
- **Attack injection on real data** — "what if the 3 smallest validators copy the leader?"
  and "what if 3 collude all-in on one miner?", reported on **both** lines: the
  documented consensus proxy (stake-weighted mean; an upper bound — it
  overstates below-κ collusion) **and** real Yuma (median+clip). Copy attacks
  also report the copiers' one-epoch validator-trust delta under Yuma — on real
  data the consensus move is ~0 (copiers hold little stake and usually already
  run the leader's vector) and vtrust is the channel where copying can pay.
  `collusion_stake_sweep` finds the κ crossing (below-κ collusion is clipped
  to ~0 by Yuma). All attack selection runs over **active voters only**.
- **On-chain verification** — every API weight vector can be checked against raw
  `SubtensorModule.Weights` storage via unsigned HTTP JSON-RPC. No wallet, no signing.
  Archive-node backfill helper (`chain.historical_weights`) is proven
  (SN64 block 9,676,284 matches the 8 Dec snapshot 14/14 exact) but is an
  on-demand helper, not a populated history — history starts 8 Dec 2026.
- **Reports** — Markdown + HTML + JSON per subnet (each report carries the Yuma
  validation, copy-lag v2, and both attack lines), plus a static
  decision-diversity board.
- **Snapshot gap alert** (`src/forensics/gap_alert.py`) — reads only
  `data/manifest.jsonl` (never takes a live snapshot) and reports per subnet
  how long ago its last *successful* snapshot landed. Gap-based, not
  error-row-based: a cron run killed by its timeout can die mid-fetch and
  leave NO trace in the manifest (proven for the 8 Dec 12:32/13:02 UTC and
  9 Dec 16:02 UTC runs). Exits 0 when all 15 subnets are fresh (default
  threshold 60 min), 1 when any is stale, 2 when any never captured;
  `--json` prints the machine-readable result. Run live during this review:
  all 15 fresh, oldest capture 30.1 min ago, exit 0.
- **Replay timeline UI** — `python -m forensics.cli replay [netuid ...]` builds one
  static page per subnet (`reports/replay-sn<N>.html`) plus `reports/replay-index.html`:
  one row per epoch (latest snapshot wins), effective voters hard/soft/stake-only,
  an inline SVG chart, and every alert transition across the full history.
  Alerts are **transition-only** (≥25% effective-voter drop, >10pp largest-cluster
  jump, copy-lag signal appearing) — a standing signal alerts once when it
  appears, never re-fires. 15 pages, 90 alert transitions total as of 11 Dec 2026
  (SN28 alone: 40, all copy-lag-signal — see addendum).

## Quickstart

```bash
python3 snapshot_once.py 64          # snapshot SN64 (read-only, no key)
PYTHONPATH=src python3 -m forensics.cli report 64
PYTHONPATH=src python3 -m forensics.cli report 64 --verify 3   # + verify 3 voters vs chain storage
PYTHONPATH=src python3 -m forensics.cli analyze 64             # analysis JSON to stdout
PYTHONPATH=src python3 -m forensics.cli attack 64 --copiers 3  # copy/collusion JSON to stdout
PYTHONPATH=src python3 -m forensics.cli replay                 # rebuild all replay pages + index
PYTHONPATH=src python3 -m forensics.cli replay 64 18           # just two subnets
PYTHONPATH=src python3 -m forensics.webui   # rebuild reports/index.html
```

CLI subcommands: `snapshot [netuids...]` · `report <netuid> [--out dir] [--verify N]` ·
`analyze <netuid>` · `attack <netuid> [--copiers N] [--boost-uid UID] [--sweep]` ·
`replay [netuids...]` (default: all subnets with data) ·
`hyperparams <netuid>` (live: fetches the subnet's Yuma hyperparameters from
chain storage — kappa, commit-reveal period/flag, effective activity cutoff —
as JSON, with per-item sources/fallbacks). `report`/`analyze` run copy-lag v2
on the latest snapshot, and the per-snapshot replay timeline/alerts are
v2-driven too. `attack --sweep` adds the collusion stake sweep (proxy vs Yuma
at 1/5/10/25/40/51% colluder stake) to the attack JSON; the same sweep is a
section of every report. `report` writes `reports/sn<netuid>-b<block>.{md,html,json}`.

No dependencies for the core (Python ≥3.10 stdlib). Optional dev extras pin
`bittensor==11.3.8` (SDK proof) and `pytest`.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

**227 passed + 1 xfailed** (re-run during this review, 12 Dec 2026 ~00:05 WIB,
~61s — see the concurrent-landing note in the addendum §0; earlier runs of
the review were 221 passed + 1 xfailed at ~00:03 WIB and 133 passed +
2 xfailed at 11 Dec ~23:45 WIB, each on the tree as of then). The suite pins
the validated-Yuma numbers, the copy-lag v2 synthetic cases (true copier flags,
shared-model validator does not, jittered copy fails the TV gate) and the
real-data SN64/SN18 zero-flag results, the replay-UI alert equivalence
(`replay_alerts_full` == per-window `alert_conditions`), the archive-node
backfill proof, the gap-alert exit codes, and R19 fuzz hardening (corrupt
numeric fields degrade to defaults instead of killing an analysis). Real-data
tests assert structure and sane lower bounds, not exact flag counts — snapshot
counts only grow as the cron runs.

## Data sources ($0, read-only)

- Taoswap public API (`api.taoswap.org/metagraph/{netuid}/` + `/weights/`) — no key/account.
- Subtensor HTTP JSON-RPC (`entrypoint-finney.opentensor.ai`) — block cross-check and
  raw storage verification. Public endpoint ~1 req/s/IP; calls are paced.

## Limitations

- Real Yuma epoch is implemented and validated (median+clip, see above), but
  **bonds and commit-reveal dynamics are not simulated in the epoch itself**:
  no bond EMA / bonds penalty, and commit-reveal is handled only as the
  one-step-lag diagnosis plus the fetched on/off flag per subnet. The CLI
  `attack` collusion line is still the stake-weighted-mean proxy (upper bound);
  the real-Yuma collusion line lives in the per-subnet report and in
  `attack.inject_collusion_boost_yuma` / `collusion_stake_sweep`.
- Similarity ≠ copying: shared models and owner-coordinated scoring produce identical
  vectors legitimately. Temporal copy-lag + staleness + cluster stake are stronger signals
  than a single snapshot.
- History starts 8 Dec 2026 (snapshot cron); archive-node backfill is a proven
  on-demand helper (`chain.historical_weights`), not a scheduled backfill — the
  8–9 Dec overnight gap (14.5h, see addendum) is unfilled.
- The activity cutoff is the ~14×tempo approximation (`detectors.split_active_voters`),
  not the exact on-chain factor: `ActivityCutoff` reads 5000 on all four fetched
  subnets while `ActivityCutoffFactorMilli` (13889) implies 5000 at tempo 360 but
  25000 at tempo 1800 — which value the chain enforces on SN18 is unresolved
  from storage alone. Validation TV is insensitive to the choice on current
  snapshots (zombie stake ~0).

## Roadmap

Replay timeline UI ✅ (15 pages + index, 11 Dec 2026) · alert webhooks — detection
✅ (transition-only payloads in `replay.alert_conditions`), delivery not built ·
archive backfill — weights helper proven, scheduled backfill not built ·
commit-reveal/mechid-aware detectors — partial (CR on/off fetched, lag diagnosis,
mechid guards; per-mechanism detectors pending) · per-validator forensic pages ·
demo video + Bayu review + push + HackQuest submit — see `ADDENDUM-2026-12-11.md`
for the dated status and what remains before the 10 Jan 2027 submit target.
