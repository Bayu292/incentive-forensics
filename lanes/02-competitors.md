# Lane 02 — Competitor Differentiation: Incentive Forensics vs the Track 2 Field

**Checked:** 8 Dec 2026 (web search + live HackQuest project-page read for YumaGuard; other entrants from search-indexed page text / demo descriptions — self-reported claims, not independently verified by running their code)
**Our concept:** "Incentive Forensics" — paste a netuid → forensic report on validator weight-copying / collusion / staleness replayed over historical metagraph snapshots; detectors = pairwise weight-vector similarity, identical-weight clusters, stale weights, emission shifts; attack injection on the real snapshot; shareable report + alert webhook. Read-only, $0, no wallet. (PHASE-1-REPORT.md §7.1; deadline Tue 12 Jan 2027 22:59 WIB.)

## Bottom line

The early Track 2 field splits into two crowded shapes and one incumbent data layer — **none of them does forensic replay of actual validator behaviour over time**:

1. **Synthetic mechanism stress-testers** (YumaGuard, assay, Subnet Sentinel) — they simulate *hypothetical* adversaries against a scoring rule / hyperparameter set. Weight-copying appears in all three, but only as a scripted scenario, never as a measurement of what real validators on a real subnet actually did epoch over epoch.
2. **Live-RPC consoles / MCP data tools** (TaoPulse; plus Taoswap MCP, bittensor-mcp outside the hackathon) — point-in-time chain queries, no longitudinal analysis, no similarity/collusion math.
3. **Taostats** (incumbent, not an entrant) — explorer + API with raw validator-weights history endpoints, but no copy/collusion/staleness interpretation layer.

Our wedge is real but narrow and perishable: assay already records twice-daily network structure reads and publishes dated reports, and YumaGuard's paid roadmap explicitly promises "real-time alerts on weight-copying spikes." The differentiators that survive contact with judges are the ones in the matrix below — **copy-lag directionality, effective independent voters, and on-chain-verifiable replay** — because no competitor claims them today. Attack injection alone does **not** differentiate (YumaGuard + assay both ship it); it only differentiates when injected into a *real* snapshot rather than a synthetic matrix.

## Competitor profiles

### YumaGuard — closest thematic rival, different object of study
- HackQuest project page (read live 8 Dec): "Zero-dependency Bittensor subnet incentive mechanism stress-tester, Yuma Consensus v2 + Liquid Alpha adversarial simulator, and live Finney/Testnet Subtensor RPC lab." Node CLI + 4-tab GitHub Pages Web Studio, 14/14 tests, CI gate, MIT, demo video, release v1.0.0.
- Live chain use is **hyperparameter + global storage reads** (specVersion 498, block #9,642,946+, audited SN1/SN8/SN19/SN64 hyperparams) — it does **not** read or analyse actual validator weight vectors over time.
- 5 deterministic attack suites on a modelled Yuma v2 matrix: weight-copying free-rider (drain 26.87% → 1.91% after hardening), validator-miner collusion cartel at 36% stake (44.08% → 0.11% by raising kappa 0.30 → 0.52), Sybil flood, sparsity/concentration, high-latency drift. Output = composite Hardening Score (39 → 92) + exact `btcli sudo set` hyperparameter diffs.
- GTM is the most polished in the field: free MIT core, "YumaGuard Sentinel Cloud $199–$499/mo per subnet" (24/7 monitoring, Telegram/Slack/PagerDuty alerts on weight-copying spikes and cartel concentration crossing 0.85·kappa), pre-launch audits $3,500–$8,000. **That cloud tier is a roadmap claim, not shipped** — but it names our exact territory, so our pitch must show the working version of what they only promise.
- Weakness vs us: answers "are my hyperparameters safe against a hypothetical cartel?" — cannot answer "is someone copying on my subnet *right now*, since when, and how much stake is effectively one voter?"

### assay (assay-bittensor) — strongest engineering rival, adjacent object
- HackQuest page + PyPI: test harness for subnet incentive mechanisms. Point it at a repo, it finds the scoring function, runs six scripted adversaries (lazy miners, **weight copiers, collusion rings, Sybil farms, stale replays**, noise floods) + honest baseline. Submitted 29 Nov 2026; by 5 Dec: 13 commands, 743 tests, 132/132 subnets readable in one pass (PyPI latest seen 0.9.52, 881 tests / 14 commands in the newest crawl — it is iterating fast, daily).
- Real-data credibility is genuine: reward model reproduces on-chain incentive across 17 mainnet subnets (median TVD 0.001, measured 2026-11-30); four published scoring rules measured end-to-end with named findings (e.g. SN34 sybil_farm 0.020 → 0.545); a recorder reads the whole network twice daily (06:10/18:10 UTC+8) and publishes dated structure reports (paid-miner counts, top-1 share, direction changes, overturned directions on netuid 2 and 28).
- Explicitly refuses to rate/rank/judge a subnet; reports measurements against its own reference line. No users / no paying customers yet, stated openly.
- Overlap risk: its recorder + dated reports is the nearest thing to our longitudinal layer, and "live-chain replay" exists as an optional `[chain]` extra. But its time series tracks **payout structure** (how many miners get paid, top-1 share), not **validator-vs-validator weight similarity, copy direction/lag, or staleness of individual validators**. Its adversaries attack a *scoring rule in code*, not the observed behaviour of named validators.
- Weakness vs us: CLI/test-harness shaped, deliberately verdict-free. A judge-readable forensic report with named clusters, lag direction and an effective-voter number is a different product for a different user (subnet owner / delegator doing due diligence vs subnet dev pre-launch).

### Subnet Sentinel — weakest of the three simulators
- YouTube demo/pitch (Samer Tallauze, solo): reproducible miner/validator simulations, incentive scoring/normalization, outage + latency stress testing, duplicate-response detection, read-only RPC diagnostics, JSON experiment exports, zero-install browser demo. 11/11 simulation assertions, four stress scenarios.
- Self-disclosed gap: "Live RPC connectivity remains under validation. Demonstrated simulation results are synthetic." That single sentence is our demo's foil — real metagraph data vs admitted synthetic results.
- No weight-copying/collusion-specific detector claimed; duplicate-response detection is miner-side, not validator weight similarity.

### TaoPulse — different lane entirely (data access, not analysis)
- dev.to write-up 7 Dec 2026: zero-dependency browser console + 5-tool stdio MCP server talking directly to Finney/Archive/Testnet JSON-RPC, no backend/API key/Polkadot.js. Tools: RPC health benchmark, network economics (lock cost, prune candidate), dTAO swap slippage quotes (reverse-engineered 48-byte SCALE SwapResult), subnet comparison by liquidity/spread, extrinsic preflight. 6 live assertions against Finney.
- No weights, no history, no similarity math. Competes with Taoswap MCP / bittensor-mcp / Taostats MCP (all free, read-only) — the MCP-data-server shape Phase 1 already flagged as crowded. Only relevance to us: proves judges will see several "zero-dependency live RPC" entries, so that phrase earns no points by itself; the analysis on top is the entry.

### Taostats — incumbent data layer, not an entrant (and a data source)
- Official explorer + data API + analytics: subnet/metagraph pages, validator explorer with performance history, Pro dashboard/portfolio/alerts, TypeScript SDK, MCP server, 146 API endpoints. Critically, the API already exposes **raw** `GET /v1/validators/weights` and `GET /v1/validators/weights/history` — the exact raw material for copy forensics, with no interpretation layer on top (no similarity, clustering, lag, staleness or effective-voter metric found in docs).
- Positioning consequence: never pitch "we show validator weights" (Taostats does, free tier 5 req/min per Phase 1). Pitch "we tell you what the weights *mean*: who is copying whom, with what lag, and how many independent voters your subnet really has" — and cite Taostats/RPC block numbers as the verifiable source.

### Weight-copying analytics elsewhere — protocol mitigations, no product found
- No standalone weight-copying detection/analytics product surfaced in search. What exists: (a) **protocol defences** — commit-reveal (timelock-encrypted weights, on by default, `commit_reveal_period` default 1 tempo; copiers only see stale weights) and Liquid Alpha (adaptive per-miner alpha amplifying the copying penalty; Opentensor papers/blog 2024); (b) **analysis/commentary** — Opentensor's "Weight Copying in Bittensor" (May 2024), TAO Daily coverage of a Subnet Summer analysis (copiers run 0% commission, attract stake, 5× stake = 5× influence; commit-reveal not enabled on every subnet; stale-copying persists); (c) docs explaining the problem and its caveat — commit-reveal only works if miner performance actually changes within the concealment window; on static subnets stale copying stays profitable.
- That caveat is our market opening, stated by the protocol's own docs: nobody measures *whether* copying is happening on a given subnet despite commit-reveal, or how stale the effective consensus is. Also note AuroraSubnet (HackQuest, simulation environment for validator behaviour) appeared in search — Track-1-flavoured prototype, not a forensics rival.

## Feature matrix vs Incentive Forensics

Legend: ● shipped/claimed working · ◐ partial, roadmap, or adjacent · ○ absent · (self-reported claims as of 8 Dec 2026)

| Capability | **Ours** | YumaGuard | assay | Subnet Sentinel | TaoPulse | Taostats |
|---|---|---|---|---|---|---|
| Real mainnet data (not synthetic) | ● snapshots | ◐ hyperparams only | ● structure reads | ○ synthetic (admitted) | ● point-in-time RPC | ● |
| Longitudinal replay over historical snapshots | ● core | ○ | ◐ payout-structure series | ○ | ○ | ◐ raw history API |
| Pairwise validator weight-similarity / identical clusters | ● core | ○ | ○ (scripted copier vs rule) | ○ | ○ | ○ |
| **Copy-lag / directionality** (A tracks B with k-epoch delay) | ● core | ○ | ○ | ○ | ○ | ○ |
| **Effective independent voters** (stake-weighted, cluster-collapsed) | ● core | ◐ Nakamoto in sim only | ○ | ○ | ○ | ○ |
| Staleness detection (unchanged weights across epochs) | ● core | ◐ latency-drift sim | ◐ stale-replay adversary | ○ | ○ | ○ |
| Collusion/cartel signal on real validators | ● similarity clusters | ◐ simulated 36% cartel | ◐ scripted ring vs rule | ○ | ○ | ○ |
| Attack injection | ● on real snapshot | ● on modelled matrix | ● on scoring rule | ● synthetic scenarios | ○ | ○ |
| Hyperparameter hardening advice (`btcli` diffs) | ○ (not our lane) | ● core | ◐ `--suggest` edits | ○ | ○ | ○ |
| **On-chain verification** (every flag → block/netuid/UID, reproducible read) | ● core | ◐ live reads, sim outputs | ● dated reports + blocks | ○ | ◐ live RPC | ● explorer |
| Shareable report / alert webhook | ● planned | ◐ cloud roadmap $199–499/mo | ● dated web reports | ◐ JSON export | ○ | ◐ Pro alerts |
| Tests / polish signal | TBD — must ship | 14/14, CI, studio, video | 743–881 tests, PyPI, GH Action | 11/11 assertions | 6 live assertions | incumbent product |

## Differentiation strategy (what to build/pitch, in priority order)

1. **Lead with the two metrics nobody else has.** Effective independent voters ("this subnet has 64 validators but 11.3 effective independent voters; top cluster = 38% of stake voting as one") and copy-lag directionality ("UID 17 has tracked UID 3's vector at cosine ≥0.99 with a 1-epoch lag for 23 epochs"). These convert directly into the rubric's 30% incentive-mechanism criterion and are screenshot-able for the demo video. Similarity heatmaps alone are not enough — YumaGuard already shows a 12×24 Yuma matrix heatmap.
2. **Make on-chain verification the trust story.** Every flag carries netuid + block range + UIDs + the exact read (RPC/Taostats endpoint) so a judge can reproduce it. assay's dated-report discipline is the bar; match it (snapshot manifest with block heights + hashes) and beat it on specificity (validator-level, not structure-level). Frame flags as "similarity signals," never accusations (Phase 1 rule) — assay's verdict-free honesty is also judge-pleasing; borrow the posture, keep the verdict-shaped metric.
3. **Attack injection only on the real snapshot.** "Take SN64 as it actually is this week; if these 3 validators start copying the top validator, miner X's incentive moves Y% and effective voters drop to Z." Same feature name as YumaGuard/assay, visibly different input. Never demo injection on a synthetic matrix — that is their home turf and YumaGuard's numbers (drain 44.73% → 3.65%) are already polished.
4. **Exploit the commit-reveal caveat explicitly.** Pitch line: commit-reveal hides weights for ~1 tempo, but the protocol's own docs admit stale copying still pays on static subnets, and not every subnet enables it — Incentive Forensics measures whether it's working, per subnet, from public data. This positions us as complementing the protocol defence, not duplicating YumaGuard's hyperparameter tuning (which assumes the defence is configured right).
5. **Name the user the others don't serve.** YumaGuard/assay/Sentinel serve subnet *developers pre-launch*; TaoPulse/Taostats serve data consumers. Ours serves subnet owners post-launch, validators proving independence, and delegators choosing where to stake (copiers' 0% commission is exactly the trap TAO Daily/Subnet Summer described). Delegator due-diligence is the GTM sentence no rival can copy without rebuilding.
6. **Do not compete on:** zero-dependency RPC plumbing (TaoPulse + YumaGuard), test count (assay 743+ and climbing daily — ship solid tests, don't chase the number), generic dashboards/MCP servers (Taostats/Taoswap/bittensor-mcp), hyperparameter advice (YumaGuard's `btcli` diffs), scoring-rule adversaries (assay). Every hour there is an hour not spent on lag/cluster/voter math over a growing snapshot series — and the snapshot series is the one asset rivals cannot backfill in January, which is why the cron starts now (Phase 1 §6/§8).
7. **Watch items before submission:** assay's recorder could add validator-level reads (it ships daily; re-check its reports in late Dec); YumaGuard's Sentinel Cloud could ship a monitoring MVP before 12 Jan (currently roadmap); either move narrows the wedge to copy-lag + effective voters, which should therefore be demo-ready first, alerts/export second.

## Sources

- YumaGuard HackQuest project page (live read 8 Dec 2026): https://www.hackquest.io/projects/YumaGuard
- assay HackQuest project page: https://www.hackquest.io/projects/assay-oyU3RK
- assay-bittensor on PyPI: https://pypi.org/project/assay-bittensor/0.9.52/ (and 0.9.45 crawl)
- assay dated structure report 2026-12-03: https://assay-bittensor.vercel.app/reports/structure-2026-12-03
- Subnet Sentinel demo/pitch video description: https://www.youtube.com/watch?v=08wsqQS4GuA
- TaoPulse dev.to write-up (7 Dec 2026): https://dev.to/tunansong06png/i-reverse-engineered-bittensors-48-byte-dtao-scale-swapresult-in-pure-js-zero-polkadotjs-live-2jc0
- Taostats docs index (API incl. validators/weights + weights/history endpoints): https://taostats.io/llms.txt ; understanding Taostats: https://taostats.io/llms-full/understanding-taostats.txt
- Taostats commit-reveal concept doc: https://taostats.io/docs/concepts/chain-runtime/commit-reveal-30
- Bittensor docs, commit_reveal_weights_enabled: https://www.bittensor.com/docs/hyperparameters/commit-reveal-weights-enabled
- Opentensor, Weight Copying in Bittensor (May 2024): https://blog.bittensor.com/weight-copying-in-bittensor-422585ab8fa5?gi=62fa303a71bf
- Opentensor, Amplifying the Weight-copying Penalty / Liquid Alpha (Jul 2024): https://learnbittensor.org/papers/liquid-alpha_weight-copying.pdf
- TAO Daily, How Weight Copying Is Affecting Fair Rewards (Subnet Summer analysis): https://taodaily.io/how-weight-copying-is-affecting-fair-rewards-in-bittensor/
- Hackathon page (Track 2 categories incl. "consensus anomalies"): https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon
- Phase 1 report + slices G3/G4/E7/E8: ~/workspace/bittensor-global/PHASE-1-REPORT.md
