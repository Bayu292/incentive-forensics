# BUILD-LOG — Incentive Forensics (Track 2)

Bayu approved build 8 Dec 2026 15:49 WIB ("Gas bangun Track 2 Incentive Forensics").
Spec: `~/workspace/bittensor-global/PHASE-1-REPORT.md`. Deadline Tue 12 Jan 2027 22:59 WIB,
submit target 10 Jan. Hard rules: no account creation by Astro (Bayu created HackQuest
account himself 8 Dec ~15:53 WIB; parent completing registration via browser), no wallet
connect/sign, no TAO/staking, no submission without Bayu review+go, $0.

## 8 Dec 2026 — Readiness + snapshot cron + core v1

### Readiness proof (toolchain before building)
- Python 3.12.3 VM. `bittensor==11.3.8` installed in `build/.venv` (pip, ~45s), imports OK.
- SDK websocket path BLOCKED from VM: `bt.Subtensor(network="finney").block` →
  `RpcConnectionError: no response during WebSocket handshake with wss://lite.sub.latent.to:443`
  (VM egress proxy; SDK transport does not use it). v11 API also differs from v10
  (no `get_current_block`/`metagraph()` on Subtensor sync wrapper).
- Working alternative PROVEN (read-only, $0, no wallet):
  1. **Taoswap public API** (no key): `GET /metagraph/{netuid}/` + `/metagraph/{netuid}/weights/`
     → 200 from VM (no 451 region block). SN64: 256 neurons, 14 voters, entries
     `{uid, weight, share}`, `last_update_block`, stake, vtrust, identities.
  2. **Subtensor HTTP JSON-RPC** `https://entrypoint-finney.opentensor.ai`:
     `chain_getHeader` → block 9,676,315 at proof time. ~1 req/s/IP — pace calls,
     remote disconnects on bursts (retry with backoff implemented).
  3. **Raw storage cross-check**: `SubtensorModule.Weights` key =
     `twox128("SubtensorModule") ++ twox128("Weights") ++ netuid:u16 LE ++ uid:u16 LE`
     (Identity hashers; prefix hex in `src/forensics/chain.py`). Value = SCALE
     `Vec<(miner_uid:u16, weight:u16)>`. SN64 uid 1/6/46: API entries **exact-match**
     chain storage. uid1 and uid6 storage bytes identical on-chain.
- Decision: core is **stdlib-only Python** on Taoswap + HTTP JSON-RPC; SDK kept as pinned
  optional dev extra. Snapshot/report path survives VM replacement (no venv dependency).

### Snapshot cron STARTED 8 Dec (core dependency)
- First snapshot 8 Dec 08:53 UTC / 15:53 WIB: 12 subnets
  (64, 4, 51, 1, 8, 13, 22, 18, 3, 9, 19, 41), blocks ~9,676,254–9,676,314,
  gz JSON in `data/snapshots/sn<N>/`, manifest `data/manifest.jsonl`. All parseable.
- Cron `bittensor-metagraph-snapshots`: every 30m Asia/Jakarta, runs
  `snapshot_once.py`, silent on success, reports failures. Next run was 16:02 WIB 8 Dec.

### Core v1 built + tested
- `src/forensics/client.py` (Taoswap + subtensor block, 429-aware), `snapshot.py`,
  `detectors.py` (cosine/Jaccard pairs, ≥0.99 clusters, effective independent voters,
  staleness epochs, stake/incentive concentration, copy-lag), `attack.py`
  (copy attack + collusion boost on consensus proxy), `chain.py` (on-chain verification),
  `report.py` (md/html/json), `cli.py`, `webui.py` (static board, cached data only).
- Tests: 4/4 pass (`tests/test_detectors.py`, pytest in venv).
- Reports generated for all 12 subnets + `reports/index.html` board.

### First real-data finding (signals, not accusations)
| Subnet | Voters | Effective voters | Pairs ≥0.99 |
|---|---|---|---|
| SN64 Chutes | 14 | 1.00 | 91/91 |
| SN4 Targon | 10 | 1.00 | 45/45 |
| SN51 lium.io | 9 | 1.00 | 36/36 |
| SN9 iota | 11 | 1.00 | 55/55 |
| SN22 Desearch | 8 | 1.00 | 28/28 |
| SN41 Almanac | 8 | 1.00 | 28/28 |
| SN1 Apex | 10 | 1.01 | 36/45 |
| SN13 Data Universe | 9 | 1.07 | 28/36 |
| SN8 Vanta | 17 | 1.04 | 56/136 |
| SN19 blockmachine | 13 | 1.04 | 28/78 |
| SN18 Zeus | 11 | 1.28 | 7/55 |
| SN3 Teutonic | 1 | 1.00 | — |

Interpretation guardrail: identical vectors can be legitimate (shared scoring/owner
defaults). Demo narrative must stay evidence-linked, never accusatory.

### Judging page read (partial)
- HackQuest main page read signed-out (crawl 7 Dec): deliverables = overview+track,
  open-source GitHub repo + working prototype, demo video/walkthrough, pitch deck or GTM
  summary; Track 1 only: testnet NetUID. Overall rubric confirmed (incentive 30 /
  technical 25 / market 15 / suitability 10 / scalability 10 / GTM 10) with note:
  "check the Judging page for specific criteria for each track."
- Per-track Judging page + prizes tab still NOT read (not indexed; needs live-browser
  pass — parent is in the registration browser flow; flagged to parent).
- Per-place T2 split ($1,500/$1,000 + 5×$100 vote) remains TAO-Daily-sourced.

### 20 lane agents fanned out 8 Dec
01 demo narrative · 02 competitors · 03 mechanism framing · 04 judge-sim · 05 GTM ·
06 detector review · 07 archive backfill · 08 demo script · 09 UI design · 10 README ·
11 tests · 12 deployment · 13 alerts · 14 API design · 15 data retention ·
16 subnet coverage · 17 community seeding · 18 risk register · 19 branding · 20 schedule.
Outputs in `lanes/` (workers do not edit core).

## Next
- Integrate lane outputs; replay timeline over accumulating snapshots; alert webhook;
  archive backfill if lane 07 proves it; GitHub repo decision (Bayu: Kopikirinalone vs
  Bayu292) before any push; demo video 5–9 Jan; submit 10 Jan after Bayu go.

### Lane 08 (demo script) landed 8 Dec
- 12 shots, 2:45, SN64 hook; SN64 copy-attack is a null result (already one voice) —
  script uses it as punchline; collusion preset SN41 for visible delta.
- Note: lane's "verification = block cross-check only" is superseded — storage-level
  exact-match verification (chain.py) landed same day; update script before recording.

### Lanes landed (batch 1)
- 02 competitors: wedge real — rivals synthetic (YumaGuard/assay/Sentinel) or raw data
  (TaoPulse/Taostats weights API, no interpretation). Lead with effective voters +
  copy-lag + on-chain-verifiable flags. assay iterating daily = watch item.
- 05 GTM: owners primary payer, delegators distribution; $49–149/mo Pro hypothesis;
  no invented traction. 10 README draft 320 lines (placeholders: demo/repo URLs).
- 12 deployment: GitHub Pages primary, Cloudflare mirror (Bayu phone), surge emergency;
  cached-snapshot architecture, zero upstream calls from judge browser.
- 20 schedule: M0–M6, submit 10 Jan, cut list, Bayu-side 8 items.

### All 20 lanes landed + integration (8 Dec ~16:05 WIB)
- Judge-sim (04): 44/100 today, projected 74–81 with fixes; detector saturation is the
  fatal demo risk. Fixes applied same day: dual cluster edge (cos≥0.99 ∧ TV≤0.02),
  metric decomposition (eff / stake-only / soft), exact-match + distinct-vector counts,
  staleness display cap, honest proxy caveat (Yuma median-clip overstatement),
  `report --verify N` wired to chain storage, styled HTML report, parametrized attack CLI.
- Detector review (06) P0s partially applied (above); remaining: active-voter filter,
  owner/mechid/netuid-0 guards, validated Yuma epoch, copy-lag v2 (consensus-baseline).
- Backfill (07) PROVEN + implemented: archive node historical Weights via
  `chain.historical_weights()`; SN64 pairs ≥0.99: 91/91 now, 91/91 at -7d, 78/91 at -30d.
  Taoswap disproven for historical vectors. Historical stake/hotkey mapping still open.
- Coverage (16): snapshot set 12→15 (+SN53/28/75 live); SN120/44/107 held for mechid.
- Tests (11) integrated: 77 passed + 3 xfailed. Data integrity (15): atomic writes,
  weights_hash manifest, error rows, corrupt-skip. Cron verified: manifest 12→30 lines
  after first scheduled run (16:02 WIB, 15 subnets).
- Lanes 01/02/03/05/08/09/10/12/13/14/17/18/19/20 in `lanes/` (demo cast SN64→SN18→SN8→SN41;
  competitors wedge; mechanism thesis; GTM; deployment GitHub Pages; alerts spec;
  API design; seeding discipline; risk register; branding keep name; schedule M0–M6).

## Decision — 8 Dec 2026 16:11 WIB
- Repo account: **Bayu292** (Bayu pick over Kopikirinalone). Push only after Bayu review; auth route to be arranged at push time.

### P0 hardening landed 8 Dec night (~18:50 WIB)
- Snapshot data verified accumulating: manifest 105 rows (15 subnets × 7 runs),
  0 error rows, all 105 gz parse, latest 18:33 WIB — cron on schedule.
- **Active-voter filter** (`detectors.split_active_voters`): cutoff ≈14 tempos
  (5,040 blocks @ tempo 360; exact `activity_cutoff_factor` fetch still P1).
  All detectors/denominators now over active voters; zombies reported as own
  line (uid, stake share, masked-by-chain). Missing `last_update` kept +
  flagged, never silently dropped. Copy-lag also active-filtered.
- **Owner/mechid/netuid-0 guards**: netuid 0 hard-refused (ValueError);
  `mechanism_count > 1` ⇒ analysis + report carry "mechanism 0 only" warning;
  owner voter uid(s) + active-stake share annotated, clusters tagged
  `(incl. owner)`; same-coldkey hotkey groups annotated + cluster tag.
- Real-data effect (latest snapshots): SN8 17→13 active, SN19 13→9, SN18 11→9,
  SN1/SN13 −1 zombie each; SN75 has 3 owner voters sharing one coldkey (47%
  active stake) — previously anonymous cluster members. SN13 eff voters now
  2.10 (dual-edge + active filter partially breaks detector saturation).
- Tests: 88 passed + 2 xfailed (was 77+3; +10 new `tests/test_p0_guards.py`,
  mech-blind pin updated, mechanism_count xfail now passes for real).
- Remaining P0: validated Yuma epoch, copy-lag v2 (consensus-baseline),
  replay UI over accumulating snapshots, hyperparameter fetch (CR/kappa/
  activity_cutoff_factor), seeding late Dec. No push (Bayu292, after review).

### P0 hardening — 11 Dec 2026 night (Bayu: "Gas semuanya yang bisa jalan" 23:18 WIB; "Pake 100 agent masing masing" 23:34 WIB)
- Scale actually run (honest count): 3 build workers + 20 review workers + coordinator = 24 agents (spawn admission timeouts limited the batch; several spawns failed "database write admission timeout after 5000ms" and were retried). NOT 100.
- Build workers landed: `src/forensics/yuma.py` + `tests/test_yuma.py` (16 tests; pure-Python xxhash64 validated vs chain constants; runtime metadata v14 fetched live, 433,277 bytes; Tempo/Kappa/CR/BondsMA/MinAllowedWeights/ActivityCutoff Identity-hashed; NO `CommitRevealPeriod` item — period lives in `RevealPeriodEpochs` (Twox64Concat); kappa 32767 ≈0.5 everywhere; SN64 CR DISABLED; CR period 1 epoch where enabled; ActivityCutoff 5000 everywhere; ActivityCutoffFactorMilli 13889; TaoWeight = 0.18·2⁶⁴ exactly; `yuma_epoch()` = stake-weighted median at kappa → clip → rank → incentive; `validate_yuma()` vs stored on-chain consensus/incentive; validation bar PASSED 10/12 on 8 Dec first snapshots, failures SN19 TV 0.0561 + SN51 TV 0.0327, diagnosed as stored fields lagging weights by one update step). `src/forensics/copylag.py` + `tests/test_copylag_v2.py` (11 tests; epoch-indexed lag L=1, score = median_t[cos(w_f(t), w_l(t-L)) − max(cos(w_f(t), w_f(t-L)), cos(w_f(t), consensus(t-L)))], margin = 95th percentile of pooled excess-similarity null floored at 0, TV ≤0.02, tail cosine ≥0.99, persistence ≥K−1 of K epochs K≥3; 0 flagged on SN64 (55 epochs, 182 pairs) and SN18 (12 epochs, 72 pairs) — at margin 0.0 SN64 would flag 43 noise pairs, so calibration is load-bearing). `src/forensics/replay_ui.py` + `tests/test_replay_ui.py` (9 tests; 15 per-subnet pages + reports/replay-index.html, epoch rows, inline SVG chart, full-history alerts; pre-fix alert counts totalled 99; SN28's 47 + SN18's 10 are one standing copy-lag signal re-firing every snapshot — state, not transition — contradicting lane 13 §3/§7.3).
- Coordinator integration: `detectors.analyze_snapshot` now includes `"yuma"` (always on, lazy import) and `"copy_lag_v2"` (opt-in via `include_copy_lag_v2`, off for per-snapshot replay path); `attack.inject_collusion_boost_yuma()`; `report.py` renders Yuma validation + copy-lag v2 sections (md + HTML) + Yuma collusion line; `cli.py` gains `replay` subcommand and passes v2 for latest snapshot; `webui.py` adds Replay column + replay-index link; copy-lag alert made transition-only in both `replay.py` and `replay_ui.py`; `tests/test_integration.py` (9 tests). Regenerated `reports/index.html` + all replay pages + sample SN64 report (regen took ~393s).
- Review batch R1–R20, all delivered (reports in `build/reports/`, full log in `build/reports/coordinator-log-2026-12-11.md`):
  - R1 Yuma math: FIXED kappa-boundary float collapse (math.fsum + last-voter assign; test test_median_kappa_one_float_boundary); validate_yuma diagnosis misfires fixed with 3 new branches (incentive-only divergence — SN18 63/128 snapshots; partial match — 48/1,546 snapshots; single-voter lag — SN3 23/128); lag branch VERIFIED as one-epoch lag (SN19 latest matches epoch-1345 weights TV 0.0003, latest epoch 1347; SN51/SN41 previous epoch TV 0.0021/0.0006). Yuma bar now 8/12 on latest snapshots (was 10/12 on first); kappa sweep 0.3–0.7 rules out kappa as cause. Left: shares-sum-to-1 not enforced in yuma_epoch (belongs in voter_vectors); alpha-vs-root-TAO stake unresolvable from snapshots.
  - R2 hyperparameter fetch: xxhash64/twox128/storage keys CORRECT (630/630 vs C reference); Twox64Concat positively confirmed live (RevealPeriodEpochs SN18 = 1 under Twox64Concat, None under others); zero drift on 4 Dec-11 subnets. HIGH: activity_cutoff returns legacy stored 5000, NOT the chain-enforced factor×tempo/1000 — effective SN18 25000 (code 5× too small), SN1 4950 (new: tempo 99, factor at max 50000, MaxVal 128); SN75 second CR-off subnet. Proposed patches supplied (effective cutoff, _fetch status triple, strict _decode, BondsPenalty fallback 65535, netuid validation, CR-period None when disabled, more xxhash vectors).
  - R3 copy-lag v2 (re-dispatched after first attempt hit output token cap): FIXED 4 bugs — P0 margin self-contamination (per-pair leave-one-out margin; a real copier's score BECAME the p95 0.447368 and vanished), P0 cross-run pooling dilution (aggregate per run,pair), P1 tail-cosine argmax tie (min over tied top miners), P1 malformed consensus rows (skip/clamp non-finite). Stress test: saturated subnet + real rotating-leader copier flags at every voter count (3,4,6,12,32). Perf: SN64 2.87s → 0.17s; synthetic 64×60 epochs 138s → ~11s. Real data unchanged: SN64/SN18 0 flags. Report: reports/review-r3-copylag-2026-12-11.md.
  - R4 copy-lag v2 sweep, all 15 subnets (1,930 snapshots, 1,354 pairs, 60,090 pair-epoch evals): ONLY SN22 flags — 4 at lag 1 (follower 131 → leaders 21/58/227/24, scores 0.000090–0.000109 vs margin 0.000088) + 1 at lag 2 — judged NOISE, not a finding (scores ~4,000× below synthetic true-copier 0.447; one follower vs 4 leaders + 22 margin-0.0 flags = saturated-subnet artifact; follower 131 holds 27.5% active stake — never quote exposure without scores). Structural: SN1 untestable (tempo 99 vs 30-min cadence, 0 usable epochs), SN3 untestable (exactly 1 active voter in all 55 epochs — verify vs chain whether real or capture bug), SN28 fattest null (margin 0.187), SN19 only 4 usable epochs. Noise floor at margin 0.0: 111 flags total — p95 calibration load-bearing. Report: reports/copylag-v2-sweep-2026-12-11.md.
  - R5 replay UI: HEADLINE BUG — alert_conditions analysed prev row against a 1-snapshot history, so prev copy_lag_signals was always 0 and standing signals re-fired every snapshot (the transition-only fix's premise was false). Fixed with true-prefix analysis (history[:-1] / history); SN28 47 → 40 alerts (then 41 as snapshot 129 landed), SN1 +2 and SN53 +1 phantom alerts removed; full SN28 prefix-sweep equivalence = True. Also fixed SVG x-axis (ordinal hid epoch gaps up to 44 epochs on SN1) and y-label collisions; removed decomposition double-pass (12–18% of timeline) and index re-analysis (137s) via build_all_replay — full regen 359s → 54.5s. Tests 9 → 18. Left: SN51 flapping (eff 1.00↔1.39) + SN28 copy-lag flapping need a design decision (median-baseline + persistence per lane 13 §5.1/§7.3, or debounce); test_alert_conditions_matches_replay_ui_on_transition is vacuous.
  - R6 detectors integration: FIXED 4 — v2 result shape (always a dict when flag on), v1 copy_lag unguarded KeyError on missing "weights" (degrades to [] + "copy_lag_error" key), corrupt numeric fields killing analysis (_safe_number/_safe_float on stake/share/weight/incentive/last_update/tempo/mechanism_count; staleness() TypeError on string last_update), missing "metagraph" KeyError (R19 F1 — degrades to 0 neurons). Import order verified clean (lazy imports, acyclic). Timing: analyze v2-off ~0.09s, v2-on median ~2.8–4.0s; timeline() unchanged ~6.2s; default-off justified (~150s+ if v2-on per snapshot). 4 new tests.
  - R7 report rendering: FIXED 8 — "Below-κ collusion is clipped to ~0 by Yuma" was FALSE for the top-miner target (SN13 Yuma +0.0100 = 42% of proxy, SN18 +0.0059 = 53%); now "damped, not zero" + voter-set disclosure (Yuma active-only, proxy all voters, zombie-stake % printed) + real kappa; _pct(None)/NaN/inf crash → "n/a"; tiny scores printed as zero → 6-decimal fallback; SN3 "margin None" fake negative → reason shown; saturated-subnet caution on SN22/SN13/SN19; per-pair leave-one-out Margin column (SN22 per-pair 0.000038–0.000045 vs pooled headline 0.000089); v1 labelled "Legacy v1 detector"; subnet-name newline injection sanitised. 15-subnet render matrix all PASS. 10 new tests. Left: attack.py docstrings still carry the stale "~0" claim; copy-attack vtrust deltas not rendered in report text (JSON only).
  - R8 attack module: FIXED Yuma-on-all-voters (threshold INVERSION proven synthetically: zombie with 67% total stake made target incentive 0.0→0.0 where true active-only Yuma is 1.0); all Yuma math + leader/copier/colluder selection now active-only, with n_voters_active/total, zombie_stake_share, *_stake_share_active in output. Kappa-crossing correction: threshold is κ = 50% of ACTIVE stake, only for a zero-consensus target (pinned exactly: 40%→0.0, 50%→0.5 tie, 60%→1.0 on 10 equal voters); for the top-miner target there is NO threshold — Yuma moves at 1% colluder share (damped ~10–55% of proxy). Above κ, Yuma can EXCEED proxy (SN64 top target at 51%: proxy +0.5777 vs Yuma +0.8060) — the "proxy is an upper bound" claim is FALSIFIED (its test now fails by design — see R14 M3). Copy attack vacuous on consensus (max proxy TV move 0.0101) but REAL on vtrust (SN18 mean +0.4918; uid 236 0.1676→1.0); vtrust fields + disclaimer added; full bond-EMA simulation left for later. Also fixed negative-count slice bug + 0-voter cosine 0.0→1.0. 8 new tests; new collusion_stake_sweep (smallest-first greedy on active stake).
  - R9 chain/client: FIXED 7 — SCALE decode mode-2 compact length, truncated-payload struct.error → ValueError, trailing bytes → ValueError, bare-hex garbage → accepted; retry behaviour (429 Retry-After safe-parse, 5xx retried, RPC envelope validation — error envelopes used to flow in as "no result", onchain_weights silently []; -32603 retried; subtensor_block 0→3 retries); historical_weights paging bug (single 1000-key page silently truncated >1000-voter subnets; now loops with exclusive start_key; queryStorageAt chunks ≤24); block_hash None → clean RuntimeError. Live: SN64 @ block 9,676,284 historical fetch 14/14 voters exact-match vs snapshot (18.5s). NEW: archive node lags head by ~2,271–5,271 blocks (~7.5–17.5h) — latest snapshot block NOT served; use blocks >~1 day old for historical work. verify_voter latest SN64 vs live head: 2/3 exact (uid 6 mismatch = weight update in 67-block gap). 14 new tests; §1 43 passed.
  - R10 snapshot store + gap alert: manifest audit 1,930 ok + 2 error rows, 0 unparseable/duplicates/missing/corrupt/stale-tmp; manifest↔disk in sync 1,930/1,930; total 70.3 MB — group-notes "~850 MB" figure is WRONG (actual ~72 MB). Gaps >60 min: 45 total, exactly 3/subnet (8 Dec midday 86–120 min; 8–9 Dec 870 min = 14.5 h silent hole; 9 Dec evening 90 min). No gap >60 min since 9 Dec 17:03 UTC — cron healthy 2+ days. KEY: timeout kills leave ZERO manifest trace (8 Dec 12:32/13:02, 9 Dec 16:02 runs produced no rows) — only gap-based alerting detects them. FIXED in snapshot.py: shared .tmp concurrency bug (now PID-unique), stale .tmp never cleaned (new _cleanup_stale_tmp, >600s), corrupt-gz skip silent (now logs), take_all error rows ignored root (new root= param). NEW src/forensics/gap_alert.py (check_gaps + format_alert + CLI, exit 0/1/2) + 9 tests; live exit 0, 15/15 ok. Latency evidence for 300→900s: normal run median span 78s, worst completed 209s; 900s covers worst 4× and slow-but-alive (~450–600s) but NOT a fully-dead-Taoswap day (~1,500s) — gap alert is the backstop. Duplicate-manifest-row quirk NOT fixed (pinned by test, needs test-pin change first).
  - R11 coverage audit: total 70.9% (1836/2590, stdlib tracer lower bound); attack 97.0%, detectors 92.6%, replay 92.1%, gap_alert 91.4%, client 84.6%, snapshot 80.0%, cli 72.7%, replay_ui 72.4%, report 71.2%, yuma 69.2%, chain 67.6%, webui 61.4%, copylag 38.8% (STALE — measured mid-rewrite, must re-measure). Top gaps: LOPO margin has no direct unit tests; yuma._rpc/_decode/fetch_hyperparams success path zero tests; chain._rpc_at untested; report rendering with flagged v2 pairs untested; xxhash64 n≥32 branch untested; CLI snapshot/analyze/attack E2E + report --verify + bare replay rebuild untested; real-data brittleness (indexed-snapshot tests, flagged==[] pins, hardcoded values). No test depends on live network. Report: reports/coverage-audit-2026-12-11.md.
  - R12 docs: README rewritten (stale "Why" numbers labelled 8 Dec first snapshot — SN8/SN19 have since converged to 1.00/1.02; "What it does" + Quickstart incl. all 5 CLI subcommands + report --verify; Limitations rewritten — old "no clipping/bonds/CR modelling yet" was flat wrong; Roadmap statuses). NEW build/ADDENDUM-2026-12-11.md (396+ lines, every number sourced). Confirmed: timeout fix 300→900s NOT applied — cron still timeout 300 / timeout_secs 600, still awaiting Bayu. Could NOT verify: no pre-fix SN28 count exists; 14.5 h gap's own cause unattributed; reports/replay-sn999.html origin unknown (SN999 not tracked — flagged, not deleted).
  - R13 demo narrative: lanes/01-demo-narrative.md + lanes/08-demo-script.md fully rewritten against new evidence. Collusion boost corrected: SN41 3-smallest proxy +1.96pp → Yuma +0.33pp (proxy overstates ~6×); visible beat is now the sweep (6 smallest, 17.8% active stake → +2.86pp). SN64 copy-null still true + measured (v2: 54 epochs, 182 pairs, 9,828 evals, 0 flagged — but test has no power there, "no pair beat the baseline", never "proven clean"). SN18 contrast survives (9 active, 5 clusters, 7/36 pairs, copy-lag margin 0.1548 ≈775× SN64's, on only 10 usable epochs). Zombie-accounting corrections throughout (SN8 uids 229/19/2/170 all zombies; SN19 uid 65, SN13 uid 162 zombies). Beats that could NOT be saved honestly: "small stake, visible swing" is DEAD (no cast subnet shows a visible move from a small bloc — demo now shows the DEFENSE working, the clip); no large-stake ACTIVE stale voter exists in cast (only SN18 uid 10, 2.77 ep, 4.71%); SN64 cannot demonstrate copying as a live threat. New beat: SN18 copy-attack vtrust uid 236: 0.087→1.0 (+0.91 in one epoch), directional, never profit.
  - R14 security audit: Critical 0, High 1, Medium 4, Low 8. Wallet/signing: NONE confirmed (zero keys/seeds/API keys/passwords/tokens in build/; no sign/send/stake/connect path; no bittensor/substrate import; no eval/exec/subprocess/pickle; bittensor SDK in .venv never imported — runtime stdlib-only). H1: snapshot store holds validator axon IPs (84,206 neuron rows) + self-published identities (34,672 rows) verbatim, and NO git repo exists under ~/workspace/bittensor-global/ so .gitignore protects nothing yet — FIX BEFORE FIRST PUSH: strip ip/port/identity at capture, or verify repo excludes data/. M1: write-side path traversal via unvalidated netuid (proven in sandbox). M2: markdown injection via subnet_name in report.py:25. M3: "proxy is an upper bound" falsified (51% collusion: proxy 0.6 < Yuma 1.0). M4: analyze_snapshot KeyError 'metagraph' (R19 F1, fixed by R6). Network verified clean: only 3 read-only endpoints (api.taoswap.org, entrypoint-finney.opentensor.ai, archive.chain.opentensor.ai). Recommended fix order: H1 → M1 → M2 → M3+M4 → L3. Report: reports/security-audit-2026-12-11.md.
  - R15 performance audit: bench.py harness (stdlib-only, re-runnable) + reports/perf-audit-2026-12-11.md. analyze_snapshot latest v2-off 0.00–0.06s/subnet, v2-on 0.02–0.60s (~3.2s all 15); timeline() full history 0.10–10.06s/subnet (worst SN75 10.06s; sum ~31.6s); build_all_replay 34.4–35.2s for 15 pages + index (acceptable for batch/demo regen); copy_lag_v2 full history 0.01–0.21s/subnet (SN1 0.03s — 0 usable epochs, bails early); load_snapshots full corpus 38.1s at 71 MB / 1,930 snaps; projection to 10 Jan: 692–839 MB → full load ~340–411s, per-subnet ~23–27s — keep per-subnet lazy pattern, never hold all 15 parsed histories at once (~100 MB each as Python objects). Top hotspot (NOT implemented): pairwise cosine/TV inside one analyze_snapshot (cosine 148 calls = 49% of one SN22 analyze; voter_vectors rebuilt 7×) — proposed shared pairwise table in detectors.py only (~100 lines, ~50% off analyze). R5 + R3 fixes already landed mid-audit (decomposition 6–21% → 0; index re-analysis 33–42s → 0; v2 16.1s → 0.21s SN22). Flag counts moved between rounds (SN8 0→15 flagged) from LOPO recalibration — re-verify flagged pairs before presenting.
  - R16 real-data verification sweep: reports/verification-sweep-2026-12-11.md. Latest snapshots 11 Dec 16:33 UTC (blocks 9,700,144–9,700,214). Yuma bar 10/15 pass; failures SN3 TV 0.5000 (sole voter swapped top miner 14→165, stored consensus stale ≥2 snapshots — live staleness event), SN41 TV 0.0200 sustained 3 snapshots (stored = minority voter 36's vector), SN28 TV 0.4146 noisy (flips pass/fail), SN19 improved 0.0561→0.0369, SN51 improved 0.0327→0.0213. One-step-lag explanation does NOT reproduce on 11 Dec data — demo narrative must stop claiming one-step lag. First-ever v2 flags: SN22 follower 131 (27.5% stake) vs leaders 21/58/227/24 — weak evidence (scores 0.00009–0.00011 vs margin 0.000088, saturated=True). SN13 "2.10 eff" transient (spiked 2.78 on 8 Dec 13:33 UTC, back to 1.07 since 9 Dec). SN1 v1 has 2 signals but v2 untestable (tempo 99 → 0 usable lagged epochs).
  - R17 judge-sim re-run: 44/100 (8 Dec) → 64/100 (11 Dec) → 76–81 projected at 10 Jan submit; still below estimated top-2 bar (75–85). Incentive 14→20, Technical 11→18, Market 5→8, Suitability 8→9, Scalability 4→6, GTM 1→3. Biggest drags: GTM 3/10 (no git repo at all, no URL/video/seeding); flagship saturates (SN64: 1.00 eff, one 14-validator cluster, 91/91 pairs ≥0.9999; no static null model, no calibration table; v2 zero-flags); red suite at re-run time (2 failures, since fixed); README Limitations/Roadmap stale pre-Yuma (fixed by R12). New risks: SN41 (demo collusion preset) now FAILS Yuma validation (TV 0.0200) — re-check before recording; SN13 eff regressed 2.10→1.07, don't quote 2.10; Yuma bar drifted 10/12→8/12 (R1: 8/12 on latest); collusion_stake_sweep + fetch_hyperparams implemented but have ZERO callers. Report: lanes/04-judge-sim-rerun-2026-12-11.md + lanes/04-judge-sim.md updated.
  - R18 CLI/webui: FIXED 6 in cli.py — replay <explicit nets> silently shrank shared index (replay 999 left 1-row no-data index; explicit runs no longer rebuild index; new --out-dir); report 0 / negative netuids had no root refusal (now exit 2, no traceback); report --out <existing file> FileExistsError traceback → clean exit 2; report prints all 3 paths (md/html/json); help text bare → full descriptions; replay "← Subnet board" dangle surfaced via stderr note. webui: no defect; 15/15 rows render, standalone, sort holds; CLI report (v2 on) vs board (v2 off) effective dicts IDENTICAL on all 15 subnets. 15 new tests. Left: README replay example doesn't mention index behaviour on explicit runs; snapshot live path + report --verify still unexercised end-to-end.
  - R19 fuzz: tests/test_review_fuzz.py (52 tests, 51 passed, 1 failed). F1: analyze_snapshot raised KeyError on record missing "metagraph" (detectors.py:239) — FIXED by R6. Fuzz invariants held (200 seeded trials). Also flagged failing test_collusion_stake_sweep_shape_and_crossing (R8's test; fails standalone on proxy_move >= yuma_move — the "proxy is upper bound" claim falsified above-κ; test needs updating to the corrected claim, not a code fix).
  - R20 consistency audit: reports/consistency-audit-2026-12-11.md — 22 sections D01–D22 (D10 verified-consistent; 21 divergences: 5 high, 9 medium, 7 low). Top: (1) active-voter definition — THREE cutoff rules coexist (14×tempo used; stored ActivityCutoff 5000 only in never-called fetch_hyperparams; factor-implied tempo×13.889 computed nowhere), diverging 5× on SN18 (25,200 vs 5,000) and 20× on tempo-7200 subnets (100,800 vs 5,000); "permit-holding" claimed in 4 docstrings but no code reads is_validator — 7.0% of voter-rows (1,405/20,182) are non-validators passing the filter. Fix: one resolve_activity_cutoff() source of truth, wire fetch_hyperparams into analyze/validate, is_validator exclusion + flagged bucket. (2) Copy-lag v1 presented as live signal — md report shows v1 flags with no v1 label/warning; every replay timeline/alert is v1-only and never says so. Fix: rename "Copy-lag v1 (superseded — see v2)" + caveat; preferred: switch timeline/alerts to v2. (3) Bare "consensus" on proxy numbers — report.py:146,153,179 proxy-mean numbers read as real Yuma; proxy/Yuma JSON keys identically named. Fix: reword + rename keys proxy_target_share_* vs yuma_target_share_*. Other: mechanism-0 warning only in md+JSON, absent from HTML/board/replay/CLI (D21), never fired on real data (D22); κ symbol reused for cluster-majority flag (D08); only 1 of ~15 stake numbers carries the α label; TaoWeight 0.18 in no user-facing output; α-vs-TAO stake semantics unresolved (D18–D19); "epoch" = both block//tempo index and blocks/tempo duration in same report (D01); md silently omits v2 when not run, HTML discloses (D16); README Limitations stale (fixed by R12).
- Coordinator close-out (12 Dec ~01:00 WIB): final full suite on settled tree 270 passed, 1 xfailed (was 269+1 failed+1 xfailed — the 1 failure was R15's flagged time-bomb test test_cli_exit_codes_and_json, fixed-NOW=17:00 UTC fixture vs live clock; fixed by adding optional `now` param to gap_alert.main() and passing now=NOW in the test). Regenerated reports: reports/sn64-b9700484.{md,html,json} (block 9,700,484), all 15 replay pages + replay-index.html (SN28: 41 alert transitions), reports/index.html — verified corrected "damped, not zero" wording live in SN64 report. Full per-worker log: build/reports/coordinator-log-2026-12-11.md.
- Still open (not blockers for 10 Jan submit target, but must be scheduled): (a) R2/R20 proposed patches — effective activity cutoff (SN18 5× wrong), _fetch status triple, strict _decode, BondsPenalty fallback, netuid validation, CR-period None, xxhash vectors; resolve_activity_cutoff() + is_validator exclusion. (b) Copy-lag v1→v2 switch for replay timeline/alerts (R20 D14/D15) + "proxy-mean" relabelling (D11). (c) H1 pre-push: strip ip/port/identity at capture OR verify repo excludes data/ (no git repo exists yet). M1 path traversal, M2 markdown injection. (d) test_collusion_stake_sweep_shape_and_crossing must be updated to the corrected above-κ claim (proxy NOT an upper bound). (e) fetch_hyperparams + collusion_stake_sweep have zero callers — wire sweep into report/CLI, wire hyperparams into analyze/validate. (f) Snapshot timeout 300→900s STILL awaiting Bayu's go (cron still timeout 300 / timeout_secs 600); gap_alert.py is the backstop. (g) Demo video 5–9 Jan 2027 (lane 08 script needs its verification line updated before recording; SN41 preset re-check — it now FAILS Yuma validation). (h) Bayu review + push under Bayu292; submit 10 Jan 2027 (deadline 12 Jan 22:59 WIB). (i) Re-measure copylag.py coverage on settled tree (R11's 38.8% was stale); LOPO margin needs direct unit tests. (j) SN3 single-voter: verify vs chain whether 1 active voter in all 55 epochs is real or a capture bug.
- No push, no TAO spend/stake/sign, no wallet connect in this whole pass. Data now ~72 MB (not ~850 MB as previously recorded).

### Pre-push package — 12 Dec 2026 ~01:18–02:05 WIB (Bayu: "Gas" 01:17 WIB on the P0 report)
- Scale (honest count): **4 agents — 1 coordinator + 3 workers** (A privacy, B hyperparams/cutoff, C v1→v2/report/CLI). No 100-agent scale: the work is 3 tightly-coupled file sets, more workers would have collided on shared files.
- **H1 (Worker A):** `take_snapshot` now strips `ip`/`port`/`identity` from every neuron row at capture (grep proved zero uses in src/tests, so all three dropped entirely; coldkey/hotkey kept). New `strip_neuron_privacy()` + `tests/test_snapshot_privacy.py` (30 cases). Historical files untouched (still contain IPs on disk — excluded from the repo by the blanket `data/` rule, per the audit's accepted alternative).
- **M1:** shared `src/forensics/netuid.py::validate_netuid()` (single source of truth; int or digit-string only, 0 < netuid ≤ 65535) now guards `take_snapshot`, `load_snapshots`, `weights_storage_key`, `historical_weights`, yuma `storage_key`, `build_replay_page`, `build_replay_index`.
- **M2:** `_sanitize_md_name` in `render_markdown` strips newlines + Markdown metachars from `subnet_name`; Yuma diagnosis / mechanism warning verified code-generated only.
- **M3:** report wording corrected — proxy is "an upper bound ONLY while colluder stake is below κ"; sweep test already asserted the corrected above-κ crossing (verified, not rewritten); attack.py stale "~0" docstrings fixed.
- **M4:** `analyze_snapshot` uses `record.get("weights") or {}` / `record.get("metagraph") or {}` — missing-metagraph fuzz test passes.
- **R2/R20:** `resolve_activity_cutoff()` = min(factor, 50000) × tempo // 1000 (default factor 13889); 14×tempo retired. Effective: SN18 25,000 (was 5,000), SN1 4,950, tempo-7200 100,000. `fetch_hyperparams` wired into analyze/validate with `(value, source, ok)` triples, cached `get_hyperparams()` (latency-gated probe — Finney was degraded ~10–14s/RPC mid-task), BondsPenalty fallback 65535, CR-period None when disabled, strict `_decode`. `is_validator is False` rows excluded into a reported `non_validators` bucket (7.0% of voter-rows). Cutoff switch moves ZERO active voters on all 12 first snapshots (R1 pins untouched). `fetch_hyperparams` + `collusion_stake_sweep` now have callers: `hyperparams <netuid>` CLI subcommand + `attack --sweep` (+ sweep section in md/HTML/JSON reports).
- **v1→v2 switch:** replay timeline/alerts now run copy-lag v2 (v1 kept as a labelled legacy column only, "Legacy v1 detector (superseded — see v2)"). Cost: timeline() ~10–15s per full-history subnet (was ~1s) — full 15-subnet regen now takes minutes, not ~55s.
- **Proxy/Yuma key split (D11):** `proxy_target_share_*` vs `yuma_target_share_*` everywhere; deprecated `target_share_*` aliases REMOVED by the coordinator (tests moved to the new keys); report prints the cutoff factor (was the stale "≈14 tempos").
- **Redaction catch (coordinator, pre-push scan):** Worker A's test fixtures + the security-audit report quoted two REAL validator axon IPs and the real Kraken identity as examples — replaced with RFC 5737 documentation addresses (192.0.2.10, 198.51.100.20) + synthetic identity, with a redaction note in the audit report. Re-verified: zero real IPs/identities, zero SS58 values, zero secrets in the 86 tracked files (only false positives: PyPI version 0.7.4.9, audit prose naming secret patterns).
- **Cron timeout 300→900s DONE + verified:** `bittensor-metagraph-snapshots` body now `timeout 900 python3 snapshot_once.py`, `timeout_secs` 900 (runtime floor extends effective to 1800s on the 30m interval). Next run 01:32 WIB 12 Dec.
- **Full suite on settled tree: 351 passed, 1 xfailed, 0 failed** (114.35s; the xfail is the pre-existing strict-xfail `test_zero_voter_report_wording`).
- **Repo: created LOCALLY ONLY (commit `7844ffc`, 86 files, branch main, author Bayu292). PUSH BLOCKED — see below. `.gitignore` verified via scratch `git init`: data/, .venv/, __pycache__, reports/*.html|*.json all ignored; src/, tests/, reports/*.md tracked.**
- **PUSH BLOCKER (exact):** the remote repo `Bayu292/incentive-forensics` does not exist (`gh repo view` → "Could not resolve to a Repository"), and the only GitHub auth on this VM is `gh` logged in as **callend100**, which cannot create a repo under Bayu292. Direct SSH to github.com is reset by the egress proxy; the proxied SSH attempt needs a user approval that timed out unanswered (not retried). **Needed from Bayu, one of:** (a) create the empty public repo `Bayu292/incentive-forensics` on github.com from his phone/browser and tell Astro, after which push may still need Bayu292 auth — see (b); or (b) provide Bayu292 GitHub auth for this VM (a fine-grained PAT with repo scope, via Secure Vault — never in chat — or `gh auth login` as Bayu292 from his own machine). Until then the commit sits local-only at `~/workspace/bittensor-global/build/.git`.
