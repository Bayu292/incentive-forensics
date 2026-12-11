# Test coverage audit — Incentive Forensics (R11)

**Date:** 2026-12-11 (freeze ~17:15 WIB)
**Auditor:** R11 review worker (REVIEW-ONLY — no files edited)
**Scope:** `~/workspace/bittensor-global/build`, `src/forensics/` + `tests/`
**Method:** read every module in `src/forensics/` and every test file; line
coverage measured with the stdlib `trace`/`sys.settrace` tracer (no
pytest-cov / `coverage` package installed); manual branch audit of every
`if`/`elif`/`else`, `try`/`except`, loop-exit and early-return in the code as
read. Baseline given in the brief (133 passed + 2 xfailed) was verified at
audit start and then **superseded by concurrent work — see §0**.

## §0. The tree moved during this audit — read this first

Sibling review/fix lanes were editing the same tree throughout this audit
(R1/R6/R8/R9/R10/R18/R19 fixes landing 16:23–17:13 WIB). Concretely:

- Suite grew **135 tests (7 files) → 252 tests (9 files)**. New files:
  `src/forensics/gap_alert.py` + `tests/test_gap_alert.py`,
  `tests/test_review_fuzz.py`.
- Rewritten mid-audit: `chain.py` (91→192 lines), `client.py` (44→101),
  `attack.py` (83→279), `detectors.py` (268→320), `snapshot.py` (92→134),
  `yuma.py` (610→723), `cli.py` (65→176), `copylag.py` (443→619),
  `report.py`, `replay.py`, `replay_ui.py`, `test_forensics_extra.py`
  (575→947), `test_integration.py` (166→406), `test_yuma.py` (305→415).
- At ~17:08 `src/forensics/copylag.py` was caught in a **broken intermediate
  state** (pass-1 rewritten to a two-pass design, the aggregate loop still
  referenced the deleted `rows` dict → `NameError` at copylag.py:475). A
  full-suite run in that window failed 13 tests (9× `test_copylag_v2.py`,
  2× `test_integration.py` KeyError via the contained v2 error dict, 2×
  `test_review_fuzz.py`). The sibling completed the rewrite by ~17:10.
- **Final full-suite run (freeze, ~17:10–17:12 WIB): 251 passed, 1 xfailed,
  0 failed** (91 s). `tests/test_integration.py` re-verified separately:
  38 passed (17:13–17:15).
- `replay.py` / `replay_ui.py` were rewritten again at 17:13:10 / 17:13:54,
  i.e. *after* the last green full run. Nothing in this report is guaranteed
  against post-freeze edits; re-run the suite before acting on it.

## §1. Coverage per module

Line coverage, stdlib tracer, full 9-file suite, measured 17:06–17:10 WIB
(**lower bounds** — see methodology note below). Total **70.9%
(1836/2590 statement lines)**.

| Module | Lines* | Hit | Pct | Verdict |
|---|---|---|---|---|
| `__init__.py` | 1 | 1 | 100.0% | — |
| `attack.py` | 164 | 159 | 97.0% | near-complete |
| `detectors.py` | 256 | 237 | 92.6% | good |
| `replay.py` | 38 | 35 | 92.1% | good |
| `gap_alert.py` | 163 | 149 | 91.4% | good |
| `client.py` | 65 | 55 | 84.6% | good |
| `snapshot.py` | 115 | 92 | 80.0% | ok |
| `cli.py` | 154 | 112 | 72.7% | gaps (see §4) |
| `replay_ui.py` | 308 | 223 | 72.4% | gaps |
| `report.py` | 222 | 158 | 71.2% | gaps |
| `yuma.py` | 438 | 303 | 69.2% | gaps |
| `chain.py` | 142 | 96 | 67.6% | gaps |
| `webui.py` | 57 | 35 | 61.4% | gaps |
| `copylag.py` | 467 | 181 | 38.8% | **stale number — see below** |

\* "Lines" = AST statement lines (my tracer's denominator), not `wc -l`.

**Methodology caveats (these move the numbers up, not down):**

1. **No pytest-cov / `coverage` installed** (venv + system Python both lack
   it; installing would need network). The tracer used `sys.settrace` and
   records a hit only on the *first* line of each statement. Continuation
   lines of multi-line statements (f-strings, dict literals, parenthesised
   calls) and comment lines inside statement spans are counted as "missed"
   even when they executed. E.g. most of `yuma.py`'s missed lines are the
   diagnosis f-string continuations (lines 504–506, 512–516, 522–523,
   529–531, 539–541) and comment lines (357–359, 376–393, 482–496) — the
   branches themselves *are* covered by the R1 tests. True coverage is
   higher than the table everywhere; treat the table as a floor.
2. **Mid-churn measurement.** Files were rewritten while the tracer ran, so
   some recorded line numbers belong to a superseded revision (notably
   `cli.py`, `report.py`, `copylag.py`). The `copylag.py` 38.8% figure is
   **not real coverage**: the run executed while the file raised `NameError`
   before its aggregate loop, so pass 2 never ran. The suite is green now;
   copylag coverage must be re-measured on the settled tree.
3. A single `F` seen in one killed tracer run did **not** reproduce in plain
   runs (38 passed for `test_integration.py` alone; 251+1 full suite) and is
   attributed to tracer interference under CPU contention (load avg ~10 from
   sibling lanes), not to a real failure.

**Genuinely unexecuted code (manual triage of the missed-line lists —
comments/continuations removed):**

- `yuma.py`: `xxhash64` `n >= 32` block (178–204); whole `_rpc` (269–284,
  incl. retry-exhaustion raise); whole `_decode` (291–302);
  `fetch_hyperparams` on-chain success path (645–723: `_fetch` success,
  per-item on-chain source strings, `ActivityCutoff` on-chain-int path,
  `kappa_u16` non-int branch). Note `yuma._rpc` is still the old
  catch-all version — unlike `chain._rpc` it has no 429/5xx distinction
  and no envelope check, so an RPC error envelope would silently fall back.
- `chain.py`: `_rpc` generic-exception retry/exhaustion (51–53, 60);
  **whole `_rpc_at`** (112–138); `block_hash` null raise tail (151);
  `historical_weights` null-page raise (172–174).
- `client.py`: `_check_rpc_envelope` non-dict branch (42); `_get_json`
  gzip branch (60), non-429 re-raise (70), generic-exception retry +
  final raise (71–74); direct `fetch_metagraph`/`fetch_weights` calls
  (77, 80 — only ever exercised via stubbed snapshot tests);
  `subtensor_block` final raise (101).
- `cli.py` (current 176-line version): `snapshot` live path (109–110);
  replay no-data stderr note (121–122); bare-`replay` full-index rebuild
  (133–134); replay `OSError` handler (135–137); `report`/`analyze`/`attack`
  tail incl. `--verify` loop (173–180). (Lines 146–159 also appear missed
  in the tracer output although R18 tests exercise them — tracer noise from
  the 17:11 rewrite; see caveat 2.)
- `copylag.py`: see §4 — the missed list is dominated by the aborted pass 2
  of the mid-rewrite run; branch gaps below are from the manual audit of the
  *current* 619-line file.
- `report.py`: v2 flagged-table branch (162–163), `margin is None` branch
  (137–138), v2-error branch, yuma-error branch (193–194); the rest of the
  missed list is f-string continuations (artifact).
- `replay_ui.py`: `_epoch_of` None return (67); `_svg_chart` empty branch
  (177); tempo multi-value branch (260, "changed mid-history"); 1-snapshot
  alerts note (282); no-alerts branch (285–286); `summaries` param path;
  `__main__` block (412–419). The large HTML-template missed ranges
  (299–336, 390–405) are multi-line f-string continuations (artifact) —
  the page *is* built by tests; the genuinely untested page variants are
  the ones listed here.
- `webui.py`: missed lines are almost all HTML-template continuations
  (artifact). Real gap: the `if not hist: continue` no-data-subnet branch
  is never exercised (all `build_index` tests use subnets with data), and
  `__main__` (61).
- `snapshot.py`: whole `_cleanup_stale_tmp` (39–49); `take_all` root-param
  error path (113–114).
- `detectors.py`: `split_active_voters` `cutoff_blocks` explicit-param
  branch is untested (all callers use the tempo default); tempo
  float-to-int coercion (248); mechanism-warning string continuation (296)
  is an artifact.
- `attack.py`: effectively complete (5 missed lines are all artifacts).
- `replay.py`: 3 missed lines are the `prev["effective_voters"]` falsy
  guard (20) and the `alert_conditions` tail (37–38) — custom `eff_drop`
  value untested.
- `gap_alert.py`: `_parse_ts` non-string (33) / `ValueError` (36–37);
  naive-`now` branch (86); `__main__` (207); the rest is artifacts.

## §2. The 2 xfails — verdict

The brief's baseline had 2 xfails. **One is now fixed, one is still valid.**

1. `tests/test_forensics_extra.py::test_decode_without_0x_prefix` —
   **FIXED, no longer an xfail.** `chain.decode_weights_value` now accepts
   bare hex (`hexstr[2:] if hexstr.startswith("0x") else hexstr`) and the
   test was converted to a plain passing test in the rewritten
   `test_forensics_extra.py`. Verified standalone: PASSED. The old
   `xfail(strict=True)` marker is gone with it.
2. `tests/test_forensics_extra.py::test_zero_voter_report_wording` —
   **still a valid xfail** (strict). Verified standalone: XFAIL as expected.
   The behaviour is unchanged: a 0-voter report still reads "Single voter"
   (`verdict_line`, `voters <= 1`) and stake still renders "of 1 α"
   (`stake_concentration`'s `or 1.0` total guard). If/when fixed, the
   strict marker will fail the suite until the marker is removed — which is
   the intended tripwire.

Final suite state: **exactly 1 xfail** (251 passed, 1 xfailed).

## §3. Tautologies / weak assertions

- `test_validate_yuma_runs_on_real_snapshots` (`test_yuma.py`): asserts only
  ranges (`0 ≤ TV ≤ 1`) and structure. Deliberate per its docstring
  ("asserts structure only — NOT the TV<0.01 bar"), but it would pass if
  `validate_yuma` returned all-zeros. Weak by design, not by accident.
- `test_analyze_v2_on_real_sn64_history` (`test_integration.py`): shape-only
  (`isinstance(v2["flagged"], list)`). Deliberate ("pin the shape, not the
  count"). Same caveat.
- `test_a_lag_plus_one_also_flags` (`test_copylag_v2.py`): **misleading
  name** — it asserts the pair is *not* flagged at lag 2 (negative control).
  Rename to `test_a_lag_plus_one_does_not_flag`.
- `test_storage_key_known_vector` / `test_storage_key_matches_yuma_storage_key`:
  the known-vector expectation is hand-derived from the same formula it
  tests; the cross-module test (chain vs yuma prefix) is the meaningful one.
- `test_real_manifest_reports_true_current_state` (`test_gap_alert.py`):
  `if status == "ok": gap_minutes <= 60` is true *by construction* (status
  derives from the gap), so it is a consistency check, not an independent
  assertion. Harmless.
- `test_gap_alert` synthetic tests pin exact `gap_minutes` floats (10.0,
  95.0) — fine (deterministic fixtures, no clock dependence).
- **No test depends on live network.** Verified by grep: every `_rpc`,
  `_get_json`, `urlopen` and fetcher path in tests is monkeypatched or
  stubbed (`yuma._rpc` stubbed to raise in the hyperparams test; snapshot
  fetchers stubbed; `chain._rpc`/`client` urlopen stubbed). All "real data"
  tests read cached snapshots from disk only. Two tests in the *old*
  file pinned QUIRK behaviour (silent trailing-byte drop, `struct.error`
  on truncation); both behaviours were **fixed** by the sibling rewrite and
  the tests now assert `ValueError` instead.

## §4. Real-data brittleness (tests that will rot)

Ordered by fragility. All read `data/snapshots/` (128–130 files/subnet at
freeze; cron keeps appending).

1. **Indexed-snapshot tests — most fragile.** `test_yuma.py` R1 tests use
   `load_snapshot(netuid, idx)`: SN18 idx10 (TV cons 0.0001 / TV inc 0.0188),
   SN8 idx24 (0.0069 / 0.0195), SN3 idx126 (TV 0.5). Any insertion,
   deletion or re-sort of snapshot files shifts indices and breaks them.
   Same risk class: none of the other real-data tests use indices.
2. **`flagged == []` / `below_threshold == []` pins on growing data.**
   `test_e_real_sn64_no_flags`, `test_e_real_sn18_no_flags`
   (`test_copylag_v2.py`): a future genuine flag (or near-miss) fails the
   suite. The comments acknowledge this ("observed 11 Dec 2026") but the
   assertions pin the zero. Also `margin > 0.1` (SN18) can drift as the
   null distribution grows; `saturated is True` (SN64) can flip if vectors
   diverge.
3. **`test_validate_yuma_all_twelve_first_snapshots`** hardcodes SN19
   `stored_matches_voter_uid == 20`, TV ≈ 0.0001 ± 0.001, SN51 TV ≈ 0.0004
   ± 0.001, and "lag" in the diagnosis for 19/51 (not 64). Depends on the
   *earliest* file per subnet — stable unless earliest files are ever
   pruned/rotated. It asserts nothing about the other 9 subnets' TVs.
4. **`test_yuma_collusion_moves_less_than_proxy_on_real_snapshot`**
   (`test_integration.py`): `yuma_move < 0.01` and `proxy_move > 0.0` on the
   *latest* SN64 snapshot — stake drift can flip either bound.
5. **Grow-safe (fine):** lower bounds only — `len(hist) >= 50` (SN64),
   `epochs_available >= 50/10`, `pairs_tested > 100/50`; structure-only
   replay/webui/report tests; `test_build_replay_page_real_sn64`
   (`n >= 2`, epochs sorted).

## §5. Missing test categories (prioritized gap list)

### P0 — must fix before submission

1. **Re-measure `copylag.py` coverage on the settled tree.** The 38.8%
   figure is a mid-rewrite artifact; the rewrite (two-pass + per-pair
   leave-one-out margins, `copylag.py` now 619 lines) changed observable
   behaviour: `entry["margin"]` is now the *per-pair* LOPO margin, not the
   global margin, and scoring is per-run, not pooled. The old tests pass
   against it, but **no test directly pins the LOPO math** — e.g. a case
   where the pooled p95 would flag but LOPO does not (or vice versa), and
   no test asserts the per-pair `margin` field differs across pairs.
   Also untested in the new design: explicit-`margin` path
   (`margin_used = float(margin)` — no test passes `margin=...` despite the
   docstring's margin-0.0 sensitivity note); `lag_epochs < 1` /
   `min_epochs < 1` `ValueError`; tail-cosine exact-tie break (min over
   tied tops); `_consensus_vector` malformed rows (uid `None`, non-finite,
   negative consensus); follower missing from the lagged epoch;
   missing `last_update_block` (epoch not counting toward persistence);
   dedupe across runs (same pair flagged in two runs); `"persistence"`
   gate failure (failures spread across different epochs);
   `margin_used is None` → `no_testable_pairs` reason; `tv_max` /
   `tail_cos_min` overrides.
2. **`yuma._rpc` + `_decode` + `fetch_hyperparams` success path:
   zero tests.** Unlike `chain._rpc` (now well tested with stubbed
   `urlopen`), `yuma._rpc` has no success test, no retry test, no
   exhaustion test, and `_decode` is never called by any test (it only
   runs via the untested fetch success path). `fetch_hyperparams` is
   tested *only* in the all-fail fallback mode. Add stubbed-`urlopen`
   tests mirroring the chain ones, incl. per-item partial failure and the
   `current_block is None` source-string branch. Note the dead-code smell:
   `if "ActivityCutoff" not in fallbacks: fallbacks.append(...)` is
   effectively unreachable (`_decode` returns int or None; None already
   appends the fallback).
3. **`chain._rpc_at` entirely untested** (archive-node path, 112–138) and
   `historical_weights` null-page raise (172–174) untested. The paging test
   covers the happy path only.
4. **Report rendering with flagged v2 pairs is untested.** No test renders
   a report from an analysis whose `copy_lag_v2["flagged"]` is non-empty
   (the flagged table, per-pair `Margin` column) or whose
   `below_threshold` is non-empty, or with a v2 error / yuma error. The
   only v2 render tests use real SN64 data (0 flagged). A synthetic
   analysis with a fabricated `flagged` entry would cover all four
   branches cheaply. Same gap in `render_html` (v2-error and
   yuma-unavailable branches).
5. **`xxhash64` `n >= 32` branch untested** (`yuma.py:178–204`). Every
   storage key hashed in production is < 32 bytes, so the multi-block
   loop, the 8-byte tail loop and the 4-byte branch never run. One test
   with a 32+/40-byte input + a known vector (or a cross-check against
   `hashlib` is impossible — xxhash isn't in stdlib; use a published
   vector) closes it.

### P1 — should fix

6. **CLI end-to-end gaps (R18 covered refusals/help/report/replay-explicit
   only).** Still untested: `snapshot` subcommand (live Taoswap — stub
   `take_all`); `analyze` subcommand; `attack` subcommand incl.
   `--boost-uid`; `report --verify N` (stub `verify_voter`); bare `replay`
   rebuilding the full index (the `else` branch, `cli.py:133–134`); replay
   with no cached snapshots for any subnet (stderr note, 121–122);
   `python -m forensics.cli` `__main__` entry.
7. **`webui.build_index` no-data-subnet branch** (`if not hist: continue`)
   never exercised — all index tests use subnets with data. One test with
   a fake empty subnet closes it. (`build_index` on all 15 subnets *is*
   now covered: `test_webui_index_renders_all_fifteen_subnets`.)
8. **Report rendering on all 15 subnets — not covered.** `render_markdown`
   / `render_html` are exercised on synthetic records + SN64-latest only.
   A loop over the 12 first snapshots (or all 15 latest) asserting
   render-does-not-crash + headline presence would catch per-subnet
   rendering failures (e.g. SN3's single voter, SN19/SN51 lag diagnoses).
9. **`replay_ui` untested branches:** no-alerts page variant (285–286);
   multi-tempo page variant (260, "changed mid-history"); `summaries`
   parameter of `build_replay_index`; `_svg_chart([])` empty branch (177
   — unreachable in practice, consider deleting or testing directly);
   `_epoch_of` None return (67); `_fmt_ts` short-string branch;
   `_effective_decomposition` empty-voter branches; `__main__` block.
10. **Client error paths:** `_get_json` gzip branch (60), non-429
    re-raise (70), generic-exception retry + final raise (71–74),
    `_check_rpc_envelope` non-dict branch (42), `subtensor_block` final
    raise (101). The 429/503 retry tests exist; the failure-exhaustion
    paths do not.

### P2 — nice to have

11. `snapshot._cleanup_stale_tmp` entirely untested; `take_all` `root`
    error path (113–114) untested; `load_snapshots` block-`None` sort-key
    branch untested.
12. `detectors.split_active_voters` explicit `cutoff_blocks` parameter
    untested (all callers use the tempo default); `copy_lag`
    `best[1] >= 0.95 but <= self_sim + 0.02` no-signal branch untested;
    `analyze_snapshot` v2-exception branch untested (hard to trigger by
    construction — acceptable to leave, but note it).
13. `replay.alert_conditions` custom `eff_drop` value untested;
    `prev["effective_voters"]` falsy guard (20) untested.
14. `gap_alert`: `_parse_ts` non-string/`ValueError` branches; naive-`now`
    branch (86); `__main__` (207).
15. **Stale documentation:** `tests/test_forensics_extra.py` header still
    says "DRAFT … do NOT treat this file as part of tests/ yet" and "Three
    PROPOSED behaviour changes are xfail" (now one xfail, file is in the
    suite). `copylag.py` module docstring still describes the old
    pooled-margin calibration while the code now uses per-pair LOPO
    margins — verify and update. `yuma.py` docstring's validation table
    still lists the old 12-subnet numbers only; the R1 diagnosis taxonomy
    (six branches) is documented in-code but not in the module docstring.

## §6. Coordinator wiring (`detectors.py` / `report.py` / `cli.py` / `webui.py` / `replay.py`)

- `analyze_snapshot` wiring is well covered: yuma key present, v2
  off-by-default / on-by-request, v2-always-a-dict shape consistency (R6),
  v1 containment with `copy_lag_error` (R6), corrupt-numeric survival (R6),
  no-input-mutation (R6), real-SN64 v2 run. The one untested wire is the
  v2-exception branch (copy_lag_v2 raising inside analyze) — unreachable
  in practice.
- `report.py` wiring: Yuma + v2 sections render on real SN64; attack
  lines render; HTML escaping tested. Missing: flagged-v2 rendering (§5.4).
- `cli.py` wiring: R18 tests cover help, refusals, report files, replay
  --out-dir + index safety, webui agreement. Missing: live subcommands
  (§5.6).
- `webui.py` wiring: all-15-subnet board now tested incl. sort order and
  no-external-URL/no-script invariants. Missing: no-data subnet (§5.7).
- `replay.py` wiring: `timeline` empty/single/degenerate covered;
  `alert_conditions` empty/single/degenerate covered; transition-only
  copy-lag rule pinned in two places. Missing: custom `eff_drop` (§5.13).

## Appendix — test inventory at freeze

9 files. Last full run (17:10–17:12 WIB): **251 passed, 1 xfailed, 0 failed**
(91 s). Per-file collection counts measured again at ~17:19 WIB total 270
(the tree was still being edited between the two measurements — counts are
moving; the 251+1 figure is the last green full run):

| File | Tests | Notes |
|---|---|---|
| `test_yuma.py` | 22 | xxhash/storage-key/median/clip/collusion/real-12/R1 diagnosis/fallbacks |
| `test_copylag_v2.py` | 20 | synthetic a–e + real SN64/SN18 + tail_cosine |
| `test_detectors.py` | 4 | cosine/cluster/copy-lag/attack happy paths |
| `test_forensics_extra.py` | 98 | chain decode+RPC, snapshot, report, edges, mechid, R8 attack |
| `test_integration.py` | 38 | wiring, R6 containment, R18 CLI, webui-15 |
| `test_p0_guards.py` | 10 | cutoff/zombie/netuid-0/owner/coldkey |
| `test_replay_ui.py` | 17 | synthetic page/alerts/decomposition/real SN64/index |
| `test_gap_alert.py` | 9 | synthetic manifest + live-manifest smoke |
| `test_review_fuzz.py` | 52 | R19 degenerate inputs + seeded fuzz (200 trials) |

Files created/rewritten by sibling lanes during this audit are listed in §0.
Coverage numbers in §1 are lower bounds from the 17:06–17:10 WIB
measurement window (stdlib tracer; multi-line-statement continuations
counted as missed; copylag figure invalidated by the mid-rewrite
`NameError`). Re-measure after the tree settles.
