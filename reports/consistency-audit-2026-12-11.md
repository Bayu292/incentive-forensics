# Cross-module consistency audit — Incentive Forensics (REVIEW-ONLY)

- **Date:** 2026-12-11 (audit run ~23:47–23:58 WIB)
- **Scope:** `src/forensics/*.py`, `tests/test_integration.py`, `README.md`,
  `BUILD-LOG.md`, `lanes/06-detector-review.md`, plus generated `reports/*`
  (spot-checked) and the live snapshot corpus `data/snapshots/` (1,930 files).
- **Method:** read-only. No file edited (this report is the only file written).
  Test baseline re-run: **133 passed, 2 xfailed** (90.6 s,
  `.venv/bin/python -m pytest tests/ -q`), matching the stated baseline.
  Note: the suite actually contains 9 test files (incl. `test_gap_alert.py`,
  `test_review_fuzz.py`, not named in the brief).
- **Corpus facts measured during this audit** (1,930 snapshots):
  `mechanism_count` = 1 in 1,930/1,930; tempos present: 360 (1,544), 99 (130),
  1800 (128), 7200 (128); `blocks_since_epoch` present in subnet metadata in
  1,930/1,930; voter rows with `is_validator=False`: **1,405 / 20,182 (7.0%)**.

## Verdict

**21 divergences found** (D01–D21 below): 5 high, 9 medium, 7 low.
No term is fully consistent. The worst cluster is the **"active voter"**
definition: three different cutoff rules coexist (diverging up to 20× on
tempo-7200 subnets), the "permit-holding" half of the definition is claimed
in four docstrings but implemented nowhere, and 7% of voter rows are
non-validators that pass the filter anyway. Second worst: **copy-lag v1 is
still presented as a live signal** — unlabeled in the Markdown report and
the sole basis of every replay timeline and alert — even though
`copylag.py` documents it as broken. Third: attack-injection lines call the
stake-weighted-mean proxy bare **"consensus"**, so a quoted line reads as a
real Yuma result.

Per-term summary:

| # | Term | Consistent? | Divergences |
|---|------|-------------|-------------|
| 1 | epoch | **No** — two quantities share the word; `blocks_since_epoch` unread, epoch index never stored | D01, D02 |
| 2 | active voter | **No** — 3 cutoff rules (up to 20× apart); permit check missing; `staleness` runs on full weights; report label assumes one rule | D03–D07 |
| 3 | kappa | Mostly — default 0.5 everywhere, but κ symbol reused for cluster-majority; two hardcoded 0.5s; fetched kappa never wired in | D08, D09 (wiring: D04) |
| 4 | consensus | **No** — proxy lines use bare "consensus"; Yuma line uses all-voter stake share; README Limitations stale | D11–D13 |
| 5 | copy-lag v1 vs v2 | **No** — v1 unlabeled + unwarned in md; replay/alerts are v1-only and never say so; md silently omits v2 when not run | D14–D16 |
| 6 | effective voters | Partial — md headline labels hard/soft/stake-only; HTML big number, board, replay index show hard unqualified | D17 |
| 7 | stake semantics | **No** — α vs TAO stake unresolved; TaoWeight 0.18 in no user-facing output; only 1 of ~15 stake numbers carries the α label | D18–D20 |
| 8 | mechanism 0 only | **No** — warning exists in md + JSON only; absent from HTML, board, replay pages, CLI attack output; never fired on real data | D21, D22 |

---

## D01 (medium) — "epoch" is two different quantities in the same report

- **Epoch index** = `block // tempo`: `src/forensics/copylag.py:39-42,126,142`
  (`_epoch_map`), `src/forensics/replay_ui.py:63-68` (`_epoch_of`).
  Used for v2 grouping, replay rows, alert epochs.
- **Epoch duration** = `blocks_since_update / tempo` (float):
  `src/forensics/detectors.py:149-159` (`staleness`, `epochs_since_update`),
  rendered as the report's "Epochs stale" column (`src/forensics/report.py:87-94`)
  and replay's `stale_voters_ge_1epoch` (`src/forensics/replay.py:18-19`).
- The same report therefore shows "Epochs used 12/15" (indices, v2 section),
  an "Epoch" column (index, replay pages) and "Epochs stale 2.50" (a duration)
  with nothing distinguishing them. A reader can read "2.5 epochs stale" as
  "stale since epoch 2.5".
- **Fix:** rename the duration field/label everywhere it surfaces to
  `tempos_since_update` / "Tempos stale" (`detectors.py:149-159`,
  `report.py:87-94`, `replay.py:18-19`, replay-ui "Stale ≥1 ep." header),
  keeping `epoch` exclusively for the `block // tempo` index. Keep the JSON
  key `epochs_since_update` as an alias for one release if anything consumes it.

## D02 (low–medium) — `blocks_since_epoch` exists, is never read; epoch index is never stored

- `blocks_since_epoch` is present in the subnet metadata of **1,930/1,930**
  snapshots (verified by scan; sample values 186, 236, 26, 176, 326) but no
  code reads it — grep finds it only in `lanes/06-detector-review.md:71`,
  which recommended recording epoch index **plus** `blocks_since_epoch` in
  each snapshot. `snapshot.py:take_snapshot` stores no `epoch` field
  (record keys: netuid, subnet_name, tempo, block, captured_at, neurons,
  voters, metagraph, weights).
- The two on-the-fly computations (`copylag.py:142`, `replay_ui.py:68`) use
  the identical formula, so this is currently a missing-field / design-debt
  divergence, not a numeric one — but a mid-epoch snapshot mixes vectors
  committed in different epochs and nothing records where in the epoch it was
  taken.
- **Fix:** in `snapshot.py:take_snapshot`, store
  `"epoch": block // tempo` and `"blocks_since_epoch": <from subnet meta>`
  in the record; use the stored values in `copylag.py` / `replay_ui.py`
  instead of recomputing.

## D03 (HIGH) — three activity-cutoff rules coexist, diverging up to 20×

| Rule | Location | Cutoff (blocks) at tempo 99 / 360 / 1800 / 7200 |
|------|----------|--------------------------------------------------|
| (a) `14 * tempo`, fallback 5000 if tempo falsy | `detectors.py:11-16` — **the rule every analysis path actually uses** | 1,386 / 5,040 / 25,200 / 100,800 |
| (b) stored on-chain `ActivityCutoff` (5000 on all 4 subnets fetched) | `yuma.py:578-585` (`fetch_hyperparams` prefers it) | 5,000 everywhere |
| (c) factor-implied `tempo × ActivityCutoffFactorMilli/1000`, factor 13889 | `yuma.py:72,80-86` — **computed nowhere in code** | 1,375 / 5,000 / 25,000 / 100,008 |

- At tempo 360 the rules nearly agree (5,040 vs 5,000 — still a 40-block gap).
  At tempo 1800 (SN18, 128 snapshots) rule (a) is **5×** rule (b); at tempo
  7200 (128 snapshots) rule (a) is **20×** rule (b). `yuma.py:80-86` admits
  this is "unresolved from storage alone" — and then the codebase keeps
  using rule (a) everywhere while the fetch path implements rule (b).
- **Fix:** one source of truth. Add `resolve_activity_cutoff(record,
  hyperparams=None)` in `detectors.py` implementing the documented precedence
  (on-chain `ActivityCutoff` when fetched, else `14 * tempo`, recording which
  rule + value in the analysis dict as `activity.cutoff_rule`), and make
  `split_active_voters`, `validate_yuma` and `fetch_hyperparams` all call it.
  Until the precedence is decided, the report must print the rule, not just
  the number (see D06).

## D04 (HIGH) — `fetch_hyperparams` is a dead end: fetched kappa/cutoff never reach any analysis

- `fetch_hyperparams` (`yuma.py:509`) fetches on-chain kappa, ActivityCutoff,
  FactorMilli, CR state, TaoWeight — but **no production code calls it**
  (grep: only the definition and `tests/test_yuma.py`). `analyze_snapshot`
  calls `validate_yuma(record)` with no kappa (`detectors.py:260`), and
  `validate_yuma` defaults to 0.5 (`yuma.py:378`).
- Meanwhile `detectors.py:14-15` still says the "exact
  `activity_cutoff_factor` hyperparameter is not in the snapshot yet (P1
  fetch)" — stale: the fetch landed in `yuma.py` (11 Dec) and was never wired
  in. The docstring and the code disagree about the state of the world.
- **Fix:** wire it: `analyze_snapshot` accepts optional `hyperparams`
  (fetched once per subnet by the CLI/cron, cached), passes
  `hyperparams["kappa"]` and `hyperparams["activity_cutoff_blocks"]` into
  `validate_yuma` and `split_active_voters`; update the stale
  `detectors.py:11-16` docstring. Pin with a test that a fetched kappa ≠ 0.5
  actually changes `yuma["kappa"]`.

## D05 (HIGH) — "permit-holding" is claimed in 4 docstrings, implemented in 0 places; 7% of voter rows are non-validators

- Claims: `yuma.py:17` ("active voters = permit-holding +
  `last_update <= 14 * tempo`"), `yuma.py:288`, `yuma.py:358`,
  `attack.py:8` ("permit-holding + within the activity cutoff").
- Reality: `split_active_voters` (`detectors.py:37-47`) tests **only**
  `last_update`. No code anywhere in `src/` reads a voter's/neuron's
  `is_validator` field (grep: zero hits) — the only permit proxy the
  snapshot carries. Measured on the corpus: **1,405 / 20,182 voter-rows
  (7.0%) have `is_validator=False`** and currently pass the filter, entering
  every denominator (pairs, clusters, effective voters, Yuma kappa threshold).
- **Fix:** in `split_active_voters`, exclude rows with
  `is_validator is False` into a new `non_validator` bucket (kept + flagged,
  same pattern as `unknown_recency`), report the count/share in the activity
  line, and correct the four docstrings to name the exact field checked.
  Add a regression test with a mixed `is_validator` fixture.

## D06 (medium) — report prints "≈14 tempos" unconditionally

- `report.py:52`: `"(cutoff {cutoff_blocks} blocks ≈14 tempos; …)"`. True
  only under rule D03(a). Under the stored on-chain cutoff (5,000), an SN18
  line would read "cutoff 25200 blocks ≈14 tempos" while the chain cutoff is
  2.78 tempos — the label would be wrong by 5×, and the reader has no way to
  tell.
- **Fix:** print the rule actually used, e.g.
  `"cutoff {n} blocks (14 × tempo {tempo})"` or
  `"cutoff {n} blocks (on-chain ActivityCutoff)"` (see D03 fix), and drop the
  hardcoded "≈14 tempos".

## D07 (medium) — `staleness` runs on ALL voters while every other detector runs on active voters

- `detectors.py:310`: `"staleness": staleness(weights, tempo)` — full weights;
  clusters/pairs/effective/Yuma/copy-lag all use the active split
  (`detectors.py:249`). So the report's staleness table (incl. zombies stale
  for e.g. ~20,000 epochs, cf. `lanes/01-demo-narrative.md:67`) and replay's
  `stale_voters_ge_1epoch` count voters the same report elsewhere says are
  "masked by chain". The ≥1-epoch staleness flag is also far stricter than
  the ~14-tempo activity cutoff (`lanes/06-detector-review.md:67`).
- **Fix:** compute staleness over the active split for the headline table and
  add a separate one-line zombie line ("k inactive voters, oldest X epochs
  stale"), or label the table "Staleness (all voters incl. inactive)".
  Minimum: change the section heading to state the denominator.

## D08 (medium–high) — κ is reused for a different threshold on replay pages

- `replay_ui.py:36`: `KAPPA = 0.5  # largest-cluster stake share above this =
  single-cluster majority`, rendered as `"⚠ > κ 0.5"` (`replay_ui.py:266`)
  and "above κ = 0.5" (`replay_ui.py:308-313`). This is a **cluster-majority
  flag**, not Yuma's median kappa (`yuma.py:274,283-284`). Same symbol, same
  value, different meaning — a reader comparing a replay page with the
  report's "κ=0.5" Yuma line will equate them.
- **Fix:** rename to `CLUSTER_MAJORITY = 0.5` and render as
  `"⚠ largest cluster > 50% of voter stake"` with no κ symbol anywhere in
  `replay_ui.py` (also fix `tests/test_replay_ui.py:7,101` "kappa breach"
  wording).

## D09 (low–medium) — hardcoded κ=0.5 in code and user-facing text

- `attack.py:131,134`: `yuma_epoch(..., 0.5)` hardcoded for the copy-attack
  vtrust delta. `report.py:156`: `"Collusion boost, real Yuma (median+clip,
  κ=0.5):"` — hardcoded string, ignores `boost_y['kappa']` (which
  `inject_collusion_boost_yuma` returns). On-chain kappa is 32767/65535 =
  0.4999924 (`yuma.py:61-71,574-577`), so the numeric error today is in the
  5th decimal — but the display would still say 0.5 on a subnet whose
  on-chain kappa differed, and the hardcoded call sites bypass D04's fix.
- Defaults are otherwise consistent: 0.5 in `yuma_epoch`, `validate_yuma`,
  `inject_collusion_boost_yuma`, `collusion_stake_sweep`, and the
  `FALLBACKS["Kappa"] = 32767 → 0.5` contract (`yuma.py:491,574-577`).
- **Fix:** thread kappa as a parameter (`attack.py:131,134` take the same
  kappa the caller resolved; `report.py:156` interpolates
  `boost_y['kappa']` instead of the literal `0.5`).

## D10 — kappa: verified consistent (no divergence counted)

- Default 0.5 is used uniformly wherever a default is needed (see D09).
  The only kappa divergences are D08 (symbol reuse) and D09 (hardcoding);
  there is no place where a *different numeric* kappa default is used.

## D11 (medium–high) — attack lines call the mean proxy bare "consensus"

- `report.py:146`: `"consensus cosine before/after …"` (copy attack, proxy);
  `report.py:153`: `"target consensus share {before:.4f} → {after:.4f}"`
  (collusion boost, proxy); `report.py:179` (HTML): `"consensus cosine"`.
  Only the section headings say "(consensus proxy)"
  (`report.py:139,223`) — a reader quoting or screenshotting one line loses
  the qualifier, and "consensus share" is not even a Yuma concept (Yuma has
  consensus *levels* and *incentive* shares; the proxy mean has neither).
  CLI/JSON: `inject_collusion_boost` and `inject_collusion_boost_yuma`
  return identically-named `target_share_before/after` keys — only the
  `scenario` string distinguishes proxy from Yuma.
- **Fix:** `report.py:146,153,179` → "proxy-mean cosine" /
  "target proxy-mean share"; rename output keys to
  `proxy_target_share_before/after` in `inject_collusion_boost` and
  `yuma_target_share_before/after` in `inject_collusion_boost_yuma`
  (`attack.py:167-181,205-226`), updating `report.py` and
  `tests/test_integration.py:96-110` accordingly.

## D12 (medium) — the Yuma boost line's stake share is on the wrong denominator

- `report.py:157` (Yuma line) and `report.py:152` (proxy line) both use
  `colluder_stake_share` — share of **all** voter stake. But the Yuma
  computation runs on active voters only, and the docstring rule is "colluder
  stake reaches kappa of **ACTIVE** stake" (`attack.py:26-27`). Both
  functions already return `colluder_stake_share_active`; the report uses
  the wrong one for the Yuma line. Same pattern in the copy-attack line
  (`report.py:145` uses `copier_stake_share`, not `copier_stake_share_active`).
- **Fix:** `report.py:145,152,157` use the `*_active` fields and label them
  "of active voter stake".

## D13 (medium) — README Limitations contradicts the shipped code

- `README.md:65`: "Consensus proxy ≠ Yuma consensus (no clipping/bonds/
  commit-reveal modelling yet)." False since the Yuma work landed: real
  median+clip Yuma is implemented (`yuma.py`), validated against stored
  fields, and reported (`report.py:127-158`, incl. the Yuma collusion line).
  The README's detector list also describes only copy-lag v1
  ("follower matches leader's *previous* vector…") with no v2 mention, and
  never mentions Yuma validation at all.
- **Fix:** rewrite `README.md` Limitations + detector list: state that Yuma
  median+clip is implemented and validated (TV bar), that the proxy survives
  only as a labelled upper-bound baseline, and add copy-lag v2 + hyperparameter
  fetch to the feature list.

## D14 (HIGH) — copy-lag v1 is shown with no "v1" label and no warning that it is superseded/broken

- `report.py:97-102`: heading `"## Copy-lag signals (vs previous snapshot)"`,
  table of follower/leader/cosines. No "v1", no deprecation, no caveat —
  while `copylag.py:1-11` documents v1 as broken: no tempo/reveal alignment,
  no consensus baseline, winner's-curse argmax ("v1 detects convergence, not
  copying"). A reader sees v1 flags next to the v2 section and treats them
  as two corroborating detectors.
- **Fix:** rename the heading to `"## Copy-lag v1 (superseded — see v2
  below)"` and add one line: "v1 compares only the last two snapshots with
  no consensus baseline; it detects convergence, not copying — treat flags
  as weak, v2 as authoritative." Same rename in `analysis_json` consumers
  if any reference the heading.

## D15 (HIGH) — replay timelines and alerts are v1-only and never say so

- `replay.py:17`: `copy_lag_signals = len(a["copy_lag"])` — v1
  (`detectors.py:198,284`). `replay_ui.py:329-333` ("How to read") defines
  copy-lag by the v1 rule ("current vector matches *another* voter's
  previous vector better than their own previous vector") with no v1 label
  and no mention that v2 exists. Alert type `copy_lag_signal`
  (`replay.py:36-38`, `replay_ui.py:118-122,223`) is v1-based. `cli.py:40-41`
  notes v2 is on only for the latest snapshot, so **every** replay timeline,
  replay alert and full-history alert count in the product is v1.
  `tests/test_integration.py:131,145` even calls it "v1 copy_lag" in comments
  — the internal naming exists; the user-facing naming does not.
- **Fix (minimum):** rename the field/label to `copy_lag_v1_signals` /
  "Copy-lag v1 signal" in `replay.py`, `replay_ui.py`
  (`ALERT_LABELS`, table header "Copy-lag", "How to read", index text) and
  add the D14 caveat line to the replay page. **(Preferred:)**
  switch the timeline/alert counts to v2 (epoch-indexed, consensus-baseline)
  and keep v1 only as a labelled legacy column.

## D16 (low) — Markdown silently omits v2 when it was not run; HTML discloses it

- `report.py:105-124`: if `copy_lag_v2` is None (the default —
  `analyze_snapshot` leaves v2 off unless requested, `detectors.py:223-227`;
  replay-timeline analyses never run it), the md contains **no** v2 section
  at all. The HTML for the same analysis says "not run for this snapshot
  (enable in CLI for the latest snapshot)" (`report.py:200`). Same analysis,
  different disclosure.
- **Fix:** add an `else` branch in `render_markdown` mirroring the HTML line.

## D17 (medium) — "effective voters" is unqualified on the headline surfaces

- The md headline **does** label all three (`report.py:35-38`:
  "Effective independent voters (stake-weighted, 0.99 cluster collapse) …
  stake-only effective …, soft-similarity effective …"). But:
  - `report.py:211` (HTML big number): `"{eff:.2f} effective voters of
    {n} nominal"` — hard only, no qualifier, no soft/stake-only numbers
    anywhere in the HTML.
  - `webui.py:19,28,46-50` (board): column "Effective voters", hard only
    (footer defines it as hard — partial mitigation, but the column itself
    is unlabelled).
  - `replay_ui.py:386` (replay index): "Latest eff. voters", hard only.
  - Replay page table headers **are** labelled ("Eff. hard / Eff. soft /
    Eff. stake-only", `replay_ui.py:272-273,308-313`) and the chart says
    "(hard)" — the inconsistency is between surfaces, not within the replay
    page.
  - Sub-note: "nominal" in the md headline is the **active** voter count
    (`effective["voters"]` counts active only); a reader may read "X of N
    nominal" as a share of all voters — the inactive count appears only in
    the activity line (`report.py:52-56`).
- **Fix:** qualify every headline occurrence as "effective voters (hard,
  0.99 cluster collapse)" and add the soft + stake-only numbers to the HTML
  report (they are already in the analysis dict); in the md headline write
  "of {n} active voters (nominal)" or "of {n} active of {total} voters".

## D18 (HIGH) — stake-field semantics are asserted, not proven; TaoWeight 0.18 appears in no user-facing output

- `yuma.py:281`: stakes are "alpha stake as reported by Taoswap" — an
  assertion with no evidence cited. `lanes/06-detector-review.md:66` flags
  the open question: "alpha only? alpha + 0.18·TAO stake weight?" Every
  stake-weighted number in the product inherits this ambiguity.
- `TaoWeight = 0.18` (root TAO stake weight) appears only in
  `yuma.py:72-73` (docstring) and `lanes/06-detector-review.md:66` — in **no**
  user-facing output (md/html/json/board/replay). If Taoswap's `stake`
  already includes the 0.18-weighted root TAO, every "stake share" is
  misdescribed; if it does not, the 0.18 fact is still material context
  missing wherever stake shares are shown. `fetch_hyperparams` returns
  `tao_weight` (`yuma.py:605`) but nothing consumes or displays it.
- **Fix:** resolve the semantics once (compare Taoswap `stake` against
  on-chain alpha stake + root stake for a sample of validators; record the
  verdict in `yuma.py` + README), then state it in every report's stake
  line, e.g. "stake = alpha only (root TAO excluded; chain weights root
  stake × 0.18 in Yuma — not reflected here)" or the corrected equivalent.
  Do not ship stake shares with the question still open and undisclosed.

## D19 (medium) — only 1 of ~15 stake numbers carries the α label

- The single labelled instance: `report.py:40`, `"of {total} α staked by
  voters"`. Every other stake number says bare "stake" / "of voter stake":
  headline (`report.py:37`), cluster table "Stake share" (`report.py:80`),
  owner share (`report.py:61`), v2 "Stake share" (`report.py:116`), attack
  lines (`report.py:145,152,157`), board "Top-1 stake" (`webui.py:46`),
  replay "Top-1 stake" (`replay_ui.py:276`), alert text "of voter stake"
  (`replay_ui.py:226`). The `stake_concentration` total is **active** stake
  but `report.py:40` does not say "active" (the activity line at
  `report.py:52-53` clarifies denominators are over active stake — partial
  mitigation).
- **Fix:** define one stake glossary line and reuse it: e.g. every stake
  column/line reads "α stake (active voters)" once the D18 semantics are
  resolved; at minimum change `report.py:40` to "of {total} α (active
  voters)" and add "(α, active)" to the cluster/v2/board/replay headers.

## D20 (low) — "Miner incentive concentration" denominator is all neurons, not miners

- `emission_concentration` (`detectors.py:171-179`) computes over **all**
  neurons' incentive; `report.py:45-46` labels it "Miner incentive
  concentration" and reports `"{zero}/{neurons} neurons at zero incentive"`.
  Neurons include validators/owner with zero incentive, so the denominator
  mixes miners and non-miners (`lanes/06-detector-review.md:§3.4` flagged
  this). Minor because the line does print the neuron count, but the label
  overclaims.
- **Fix:** label it "Incentive concentration (all {n} neurons)" or restrict
  the computation to miners and say so.

## D21 (HIGH) — "mechanism 0 only" warning exists in 1 of 4 output paths

- Present in: Markdown report (`report.py:68-69`, from
  `detectors.py:291-293` `mechanism_warning`) and the JSON
  (`analysis_json` carries the full analysis dict, so the field is present
  as data).
- **Absent from:** HTML report (no "mechanism" string in `report.py:165-229`),
  subnet board (`webui.py` — no "mechanism" string), replay pages + replay
  index (`replay_ui.py` — no "mechanism" string), and the CLI `attack`
  command's JSON (prints only copy/boost dicts, `cli.py` attack branch —
  no mechanism field). A multi-mechanism subnet would be presented as "the
  subnet" on the three most judge-visible surfaces with no caveat.
- **Fix:** render `mechanism_warning` in `render_html` (banner under the
  title), in `webui.py` board rows, in `replay_ui.py` page header + index,
  and include `mechanism_count`/`mechanism_warning` in the CLI attack JSON.
  Add a test that renders all four surfaces with `mechanism_count=2` and
  asserts the warning appears in each.

## D22 (medium) — the mechanism guard has never fired on real data

- All **1,930/1,930** cached snapshots have `mechanism_count = 1`, so the
  warning path is untested in practice. `BUILD-LOG.md:136,144` records the
  guard as landed; multi-mech subnets (SN44/120/107) are held pending
  mechid-keyed snapshots (`snapshot.py:15-16`). Separately,
  `analyze_snapshot` reads `mechanism_count` from subnet meta only
  (`detectors.py:217`) and nothing checks the `mechid` field that neuron
  rows already carry — if Taoswap ever returned per-mechanism rows, they
  would be silently merged.
- **Fix:** add a synthetic `mechanism_count=2` fixture test through
  `analyze_snapshot` + all four renderers (see D21), and add a guard in
  `analyze_snapshot` that raises/flags when neuron rows carry more than one
  distinct `mechid`.

---

## Verified consistent (no action)

- **Epoch-index formula:** `block // tempo` is identical in `copylag.py:142`
  and `replay_ui.py:68`; tempo fallback (record tempo → subnet tempo) is
  identical in `detectors.py:216`, `copylag.py:98-102`, `replay_ui.py:59-61`,
  `yuma.py:385-386`.
- **Epoch = tempo as a duration:** 1 epoch = tempo blocks everywhere;
  `RevealPeriodEpochs` "in epochs (tempos)" (`yuma.py:470-471`) treats the
  units as the same, which matches chain semantics.
- **Kappa numeric default:** 0.5 uniformly (see D10).
- **Consensus labelling in the Yuma section:** "Recomputed Yuma
  (stake-weighted median at κ=…, clip, rank, incentive) … compared against
  the snapshot's stored on-chain consensus/incentive fields"
  (`report.py:127-133`) correctly separates recomputed-median from stored;
  the v2 "consensus baseline" is correctly labelled STORED per-neuron
  consensus (`copylag.py:33-36`); the v2 section itself is well labelled
  (`report.py:105-111`).
- **Effective-voter decomposition on replay pages:** table headers and chart
  label hard/soft/stake-only (`replay_ui.py:272-273,308-313`).
- **Disclaimer:** the signals-not-accusations disclaimer is present in md,
  HTML and replay pages.

## Top 3 most misleading (for the coordinator)

1. **Active-voter definition (D03 + D05).** Three cutoff rules (14×tempo vs
   stored 5000 vs factor-implied tempo×13.889) diverge 5× on SN18 and 20× on
   tempo-7200 subnets, and the "permit-holding" half is pure docstring —
   7% of voter rows are non-validators that pass the filter. Every
   denominator and the Yuma kappa threshold rest on this.
   **Fix:** `detectors.py` — add one `resolve_activity_cutoff()` source of
   truth (on-chain ActivityCutoff when fetched, else 14×tempo, rule recorded
   in output); wire `fetch_hyperparams` into `analyze_snapshot`/
   `validate_yuma` (`detectors.py:260`, `yuma.py:509`); add the
   `is_validator is False` exclusion to `split_active_voters`
   (`detectors.py:37-47`) with a flagged `non_validator` bucket; fix the
   `report.py:52` "≈14 tempos" label to print the rule actually used.
2. **Copy-lag v1 presented as a live signal (D14 + D15).** The md report
   shows v1 flags with no v1 label and no warning, and every replay
   timeline/alert is v1-only without saying so — while `copylag.py`
   documents v1 as detecting convergence, not copying.
   **Fix:** `report.py:97-102` → heading "Copy-lag v1 (superseded — see v2)"
   + one-line caveat; `replay.py:17` / `replay_ui.py` → rename to
   `copy_lag_v1_signals` / "Copy-lag v1 signal" + the same caveat in the
   "How to read" paragraph (`replay_ui.py:329-333`); preferred: switch
   timeline/alert counts to v2.
3. **Bare "consensus" on proxy numbers (D11).** "Target consensus share
   0.1651 → 0.1847" and "consensus cosine before/after" are stake-weighted
   *mean proxy* numbers, but read as real Yuma consensus once quoted without
   the section heading — and the Yuma/proxy JSON keys are identically named.
   **Fix:** `report.py:146,153,179` → "proxy-mean cosine" /
   "target proxy-mean share"; rename keys to
   `proxy_target_share_*` vs `yuma_target_share_*` in `attack.py:167-181,
   205-226` (+ `report.py`, `tests/test_integration.py:96-110`).

## Out of scope / noted, not counted

- `report.py:156` hardcodes κ=0.5 in display text (D09) — counted under kappa.
- The v2 report line hardcodes "Lag 1 epoch" (`report.py:106`) while
  `copy_lag_v2` defaults to `lag_epochs=1` — true today, but the lag is not
  tied to each subnet's fetched commit-reveal period (`RevealPeriodEpochs`),
  so on a CR-period-2 subnet the label and the detector would both be wrong
  in the same way. Worth a follow-up, not a terminology divergence today.
- `snapshot.py` block derivation (`_block_of`, first `updated_at_block`
  found) is a data-definition question, not terminology; not audited here.
