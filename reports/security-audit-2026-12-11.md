# Security Audit — Bittensor "Incentive Forensics" (REVIEW worker R14)

- **Date:** 2026-12-11 (audit run 23:43–00:56 WIB; report timestamped 2026-12-11 per brief)
- **Scope:** `~/workspace/bittensor-global/build` — all of `src/forensics/`, `snapshot_once.py`, `pyproject.toml`, plus `data/`, `reports/`, `lanes/`, `tests/` (grep-level) and the live `.venv`
- **Method:** full read of every `src/forensics/*.py` module, secret-pattern grep over the whole tree (excluding `.venv`/`__pycache__`/`*.gz` bodies, which were sampled instead), outbound-endpoint enumeration, HTML-escape trace, path-traversal proof (sandboxed, cleaned up), snapshot-content census over all 1,930 snapshot files, and two full pytest runs
- **Rules:** REVIEW-ONLY — no file in the tree was edited, nothing pushed, no TAO spent/staked, no wallet connected, no signing. Only read-only public API/RPC reads were used to verify behaviour (none were needed beyond the stored snapshots).
- **⚠ Moving-tree caveat:** other workers edited the tree *during* this audit. `client.py`, `chain.py`, `snapshot.py`, `detectors.py` and `attack.py` were all rewritten mid-audit and two new files appeared (`src/forensics/gap_alert.py`, `tests/test_review_fuzz.py`, `tests/test_gap_alert.py`). Line numbers below refer to the tree as finally read (~00:56 WIB 12 Dec 2026). The first pytest run matched the brief baseline exactly; the final run reflects the grown tree (see §7).

## Verdict

| Severity | Count |
|---|---|
| Critical | **0** |
| High | **1** |
| Medium | **4** |
| Low | **8** |
| Info / verified-clean | — |

**Wallet/signing verdict: NONE — confirmed.** There is no private key, seed phrase, mnemonic, API key, password or token anywhere in `build/`; no code path signs, sends a transaction, stakes, or connects a wallet; the `bittensor` SDK is installed in `.venv` but is never imported by runtime code or tests (see §1, §5).

## High

### H1 — Snapshot store contains validator axon IPs + self-published identities, and the `.gitignore` that would exclude them is not yet in force
- **Evidence:**
  - Census over all 1,930 snapshot files in `data/snapshots/sn*/`: **84,206 neuron rows carry a non-null public `ip` + `port`** (e.g. sn1 uid 111 → `192.0.2.10:8091`, uid 253 → `198.51.100.20:8001`) and **34,672 rows carry a non-null `identity`** with subkeys `name, url, github, image, image_thumb, discord, description, additional, x_id` (e.g. a voter identity `{name: "ExampleValidator", x_id: "examplevalidator", discord: "~", url: "https://example.invalid/..."}`).
  - *Redaction note (12 Dec 2026, pre-push): the example IPs/identity above were replaced with RFC 5737 documentation addresses and a synthetic identity — the audit originally quoted two real validator axon IPs and a real self-published identity here, which must not ship in a public repo (H1). The counts (84,206 / 34,672) are unchanged.
  - `src/forensics/snapshot.py:63-73` stores the Taoswap `metagraph` and `weights` payloads **verbatim** — no field stripping at capture time. Neuron fields stored include `ip`, `port`, `coldkey`, `hotkey`, `identity` (full object).
  - `.gitignore` lists `data/snapshots/` and `data/manifest.jsonl`, but **there is no git repository under `~/workspace/bittensor-global/` at all** (no `.git` found; `git rev-parse` fails), so the ignore rules currently protect nothing. If the tree is published/copied as-is, or a repo is initialised without that `.gitignore`, the full IP/identity history ships with it.
  - Mitigating factor (verified): the *published* artefacts are clean — `reports/*.md` and `reports/*.html` contain no IPs, identities, hotkeys or SS58 strings (grep-verified), and `reports/*.json` contain no IPs or identities, only hotkeys (see L5). `reports/*.html`/`*.json` are gitignored; `reports/*.md` are **not** gitignored, but are clean.
- **Why High, not Critical:** axon IPs and on-chain identities are public-by-design on Bittensor (validators advertise them to the network; Taoswap republishes them). The exposure is a *bulk republication* risk (1,930 files of historical IP↔hotkey↔identity mapping, including for validators who may have rotated IPs), not a secret leak. It becomes a real privacy incident only if the `data/` tree is published.
- **Fix (before first push):** strip `ip`, `port` and `identity` (keep at most `identity.name` if the UI needs it) at capture in `take_snapshot`, or keep `data/` out of the public repo and verify `.gitignore` is honoured by an initialised repo before the first push. Do not rely on the current `.gitignore` file alone — no repo exists yet.

## Medium

### M1 — Write-side path traversal via unvalidated `netuid` (library level; CLI is protected)
- **Evidence:**
  - `src/forensics/snapshot.py:54-55` — `snap_dir = root / "snapshots" / f"sn{netuid}"` followed by `snap_dir.mkdir(parents=True, exist_ok=True)`. No `int()` cast, no range check, no `/`/`..` rejection.
  - `src/forensics/replay_ui.py:236` + `:251`/`:337` — same pattern for `reports/replay-sn{netuid}.html` with `mkdir(parents=True)`.
  - `src/forensics/snapshot.py:118-120` — `load_snapshots` uses the same interpolation (read side — see note below).
  - **Proof (sandboxed, cleaned up):** calling `take_snapshot` with a `netuid` containing `../` segments wrote the snapshot `.gz` **outside the data root** (into a sibling directory), and the manifest entry recorded the escaped relative path. The `mkdir(parents=True)` is what makes the traversal real: the intermediate directories are created, then `..` resolves.
  - **Why only Medium:** every in-repo caller passes ints — CLI uses `argparse type=int` (`src/forensics/cli.py:18-27`, `replay`/`report`/`attack` subcommands), `snapshot_once.py:16` uses `int(x)`, `gap_alert.py` parses `--netuids` with `int(x)`. There is no remote/untrusted input reaching these functions today; exploitation requires a future caller (web UI, API, notebook) to pass a raw string. `struct.pack("<H", netuid)` in `chain.py:20` would also raise `struct.error` for out-of-range ints, but only after the path is built.
  - **Read side is NOT exploitable in practice:** `load_snapshots` never calls `mkdir`, and `pathlib` keeps the literal `sn..` component, so `glob("*.json.gz")` on a non-existent intermediate directory returns `[]` (verified live). Only the write paths (`take_snapshot`, `build_replay_page`, `build_replay_index` via `_reports_dir`) traverse.
  - **Fix:** `netuid = int(netuid)` + `0 < netuid <= 65535` guard at the top of `take_snapshot`, `load_snapshots`, `build_replay_page`, `build_replay_index`, `historical_weights`, `weights_storage_key`. One shared validator beats four copies.

### M2 — Markdown injection via operator-controlled `subnet_name` in the Markdown renderer
- **Evidence:** `src/forensics/report.py:25` — `f"# Incentive Forensics — SN{a['netuid']} {a.get('subnet_name') or ''}"`. `subnet_name` comes from the Taoswap subnet identity (`snapshot.py:63`), i.e. it is **operator-controlled** by whoever registered the subnet. A name containing a newline or Markdown (`\n# Pwned\n[click](https://evil)`) injects headings/links into the published `reports/sn*.md` files (which, unlike `.html`/`.json`, are **not** gitignored).
- **Contrast — HTML is safe:** the same value is `html.escape()`d in `report.py:168` (title), `webui.py:27`, `replay_ui.py:379/385`. Only the Markdown path is unescaped. `render_markdown` also interpolates `yuma['diagnosis']` (`report.py`, Yuma section) and `mechanism_warning` — both are code-generated from ints/floats, so the subnet name is the only attacker-influenced string in the Markdown output.
- **Fix:** strip newlines and Markdown metacharacters from `subnet_name` at render (or at capture), e.g. `re.sub(r"[\r\n#\[\]()<>|]", "", name)`.

### M3 — Forensic claim falsified: the "proxy is an upper bound" statement is wrong at majority collusion (failing test)
- **Evidence:** `tests/test_forensics_extra.py::test_collusion_stake_sweep_shape_and_crossing` **FAILS** on the current tree: `assert all(r["proxy_move"] >= r["yuma_move"] for r in sweep["rows"])` fails at the 51% row, where `proxy_move == 0.6` but `yuma_move == 1.0` (`src/forensics/attack.py:226` `collusion_stake_sweep`, values at `:269`/`:272`).
- **Impact:** `src/forensics/report.py` (attack-injection section) tells readers the consensus proxy "OVERSTATES small-bloc collusion impact; treat as an upper bound, not a Yuma simulation." That statement is false once colluders pass κ — there Yuma moves *more* than the proxy (median flips to the colluders' target). Published reports therefore overstate the bound's generality.
- **Fix:** correct the sweep (or the proxy) so the invariant holds, or narrow the report wording to "proxy is an upper bound only while colluder stake is below κ".

### M4 — `analyze_snapshot` crashes with `KeyError` on a record missing `metagraph` (failing fuzz test)
- **Evidence:** `tests/test_review_fuzz.py::test_analyze_missing_metagraph` **FAILS**: `src/forensics/detectors.py:239` — `weights, meta = record["weights"], record["metagraph"]` raises `KeyError: 'metagraph'`. The function docstring (`detectors.py`, `analyze_snapshot`) claims "a corrupt numeric field … degrades to the missing-value default instead of raising", but a missing top-level key is not handled.
- **Impact:** snapshot records are network-derived (Taoswap API) and hand-editable on disk. One malformed-but-valid-JSON file breaks `analyze`/`report`/`replay` for the whole subnet series (the CLI takes `history[-1]`, so a single bad latest snapshot blocks the report). Availability/robustness only — local tool, no remote exploit — but it contradicts the module's own graceful-degradation contract and the `load_snapshots` "one corrupt file must not break the series" principle (`snapshot.py:118+`, now with a loud `logger.warning` on skip).
- **Fix:** `record.get("weights") or {}` / `record.get("metagraph") or {}` with a clear error/empty-analysis return, matching the documented degradation behaviour.

## Low

### L1 — Unescaped data-derived strings in replay HTML (defence-in-depth)
- **Evidence:** `src/forensics/replay_ui.py:71` `_fmt_ts()` returns `str(ts)` unescaped, interpolated raw at `:271` (`<td>{_fmt_ts(r['captured_at'])}</td>`) and in the meta paragraph. `_svg_chart` epoch labels and `_alert_change_text` outputs are ints/floats only (safe). `captured_at` is generated locally as ISO-8601 (`snapshot.py`), so exploitation requires a tampered snapshot file — but the replay pages are generated from cached files that anyone with repo access can edit.
- **Fix:** wrap `_fmt_ts(...)` in `html.escape(...)` at the two interpolation sites.

### L2 — Manifest append is non-atomic (concurrent runs can interleave lines)
- **Evidence:** `src/forensics/snapshot.py:90` and `:111` — plain `open(manifest.jsonl, "a")` + single `write`. Two concurrent `snapshot_once.py` runs can interleave a line. Impact is bounded: `gap_alert.py:39-56` (`_read_manifest`) skips and counts malformed lines instead of crashing.
- **Fixed during this audit (noted, no action):** the sibling tmp-file collision — old code used one shared `.tmp` name per target — was fixed mid-audit by another worker: `snapshot.py:77-87` now uses PID-unique tmp names (`fname + f".{os.getpid()}.tmp"`) plus `_cleanup_stale_tmp` (`:33-50`, removes `*.tmp` older than 600 s). Verified present in the final tree.

### L3 — Unpinned dev dependencies; large unused SDK in `.venv`
- **Evidence:** `pyproject.toml:11` `dependencies = []` (runtime is stdlib-only — good) but `pyproject.toml:14` `dev = ["pytest", "bittensor==11.3.8", "substrate-interface"]` — `pytest` and `substrate-interface` are **unpinned**, so a fresh install can pull a compromised latest. `.venv` has `bittensor 11.3.8`, `bittensor-core 0.1.15`, `substrate-interface 1.9.0`, `pytest 9.2.0` installed, yet **no file in `src/` or `tests/` imports `bittensor` or `substrate`** (grep-verified) — the SDK is dead weight in the dev environment and its transitive tree (Crypto, cffi, ckzg, etc.) is the only third-party code present.
- **Fix:** pin `pytest` and `substrate-interface` (or drop `bittensor`/`substrate-interface` from dev extras entirely if nothing uses them — they appear to be vestigial).

### L4 — `struct.pack("<H", netuid)` raises unhandled `struct.error` for out-of-range netuids
- **Evidence:** `src/forensics/chain.py:20` (`weights_storage_key`), `chain.py:147` (`historical_weights` prefix), `src/forensics/yuma.py` (`storage_key`, `<H` pack). `netuid > 65535`, negative, or non-int raises instead of a clean `ValueError`. Crash-only, no security impact; same `int()` guard as M1 covers it.

### L5 — Published report JSONs contain validator SS58 hotkeys
- **Evidence:** `src/forensics/detectors.py:56` and `:173` put `v.get("hotkey")` into `inactive` and `staleness` rows, which `analysis_json` (`report.py`) dumps verbatim into `reports/sn*.json` (1–13 hotkey occurrences per file, e.g. `sn1-b9676284.json` has 10). Hotkeys are public identifiers by design (not secrets, not coldkeys — **no coldkey, IP or identity string appears in any report file**, grep-verified), and `reports/*.json` is gitignored. Noted for completeness: if report JSONs are ever published, hotkeys are the only key material in them, and they are public.

### L6 — Operator-controlled write targets are by design (no action)
- `src/forensics/cli.py:50-55` — `--out` accepts an arbitrary path and writes `.md`/`.html`/`.json` there. `src/forensics/snapshot.py:17-19` — `FORENSICS_DATA` env var redirects the whole data dir. Both are operator-controlled CLI/env behaviour, not vulnerabilities. Noted so a future web/API wrapper does not expose them raw (see M1).

### L7 — Hyperparameter provenance file carries a truncated hash
- **Evidence:** `data/hyperparams-2026-12-11.json` records the runtime-metadata sha256 as `"df0562612bef33d6..."` — truncated, so the 433,277-byte metadata blob it claims to describe cannot be re-verified. Cosmetic; re-record the full hex digest.

### L8 — `__pycache__` bytecode present (exempt per brief, noted)
- Compiled `.pyc` files exist under `src/forensics/__pycache__/`, `tests/__pycache__/`, `lanes/__pycache__/`. They are byte-compiled copies of the same audited source; no secrets found in them. No action.

## Verified clean (no finding)

### (1) Wallet / secrets — CLEAN
- Secret-pattern scan over the whole tree (excluding `.venv`/`__pycache__`/`*.gz`): **zero** hits for `sk-…`, `ghp_…`, `xox…`, `AKIA…`, `BEGIN … PRIVATE KEY`, mnemonics/seed phrases, passwords, API keys or bearer tokens. The only near-hits are benign: `lanes/18-risk-register.md:72` mentions "seed phrase" as a *payout red-flag warning*, and `lanes/07-backfill.md:33-38` contains a public block hash `0x9bd4…` (a chain value, not a key).
- No code path signs, sends, stakes, or connects a wallet: no `bittensor`/`substrate` import in `src/` or `tests/`; no `eval`/`exec`/`subprocess`/`pickle`/`yaml.load` anywhere; the only crypto-adjacent code is pure-Python xxhash (`yuma.py:110-170`) and SCALE decoding (`chain.py:50-75`, `yuma.py:240-260`).
- The `bittensor==11.3.8` SDK is installed in `.venv` but **never imported** — the runtime is stdlib-only (`urllib`, `json`, `hashlib`, `struct`, `gzip`, `math`, `statistics`).

### (2) Outbound network — CLEAN, read-only, 3 endpoints
| Endpoint | Used by | Calls | Auth | State-changing? |
|---|---|---|---|---|
| `https://api.taoswap.org` | `client.py:5,66,69` | `GET /metagraph/{netuid}/`, `GET /metagraph/{netuid}/weights/` | none | No (GET) |
| `https://entrypoint-finney.opentensor.ai` | `client.py:6,80`, `chain.py:33`, `yuma.py:226` | POST JSON-RPC `chain_getHeader`, `state_getStorage` | none | No (read-only RPC methods) |
| `https://archive.chain.opentensor.ai` | `chain.py:98,128,156,172` | POST JSON-RPC `chain_getBlockHash`, `state_getKeysPaged`, `state_queryStorageAt` | none | No (read-only RPC methods) |

- No `state_submitExtrinsic`, no `sign`, no `author_submit*`, no POST with any payload beyond a JSON-RPC read body. All three hosts are public, unauthenticated endpoints. Retry/429 handling is bounded (`client.py:9-30` `_retry_after_seconds` caps at 120 s; `chain.py:22-48` bounded retries, 30–60 s timeouts; 5xx retried, other HTTP errors fail fast). JSON-RPC envelopes are now validated (`client.py:34-46` `_check_rpc_envelope`) — an `error` envelope raises instead of being silently treated as empty data (this fixed a prior silent-`[]` bug noted in the docstring).
- No other URLs are contacted by code. (URLs appearing in `lanes/*.md` are documentation links only — docs, papers, competitor sites — plus one *design-only* Telegram endpoint, see below.)

### (3) Injection / escaping (HTML) — CLEAN except M2 (Markdown) and L1
- Every user-influenced string interpolated into HTML is escaped: `report.py:168` (title), `:178` (attack scenario), `:198` (v2 error), `:208` (captured_at), `:210` (disclaimer), `:212` (verdict); `webui.py:27` (subnet name), `:30` (verdict), `:43` (disclaimer); `replay_ui.py:246-247` (title), `:290-291` (alert labels/change text), `:300/302` (title), `:305-306` (tempo/epoch text), `:379/385/388` (index rows + page href), `:399` (disclaimer). All other HTML interpolations are ints/floats (uids, blocks, shares, cosines).
- No f-string-to-HTML path bypasses `html.escape`. The only unescaped data-derived HTML is L1 (`_fmt_ts`, locally generated timestamps).

### (4) Filesystem safety — see M1, L2; otherwise sound
- Snapshot publish is atomic (`snapshot.py:80-87`: PID-unique tmp + `tmp.replace(path)`); corrupt snapshots are skipped with a logged warning (`snapshot.py:118+`); the manifest reader tolerates partial final lines (`gap_alert.py:39-56`).
- `src/forensics/gap_alert.py` (new module, 207 lines) is read-only: it reads `manifest.jsonl` only, makes no network calls, writes nothing. Its `--root`/`--netuids` args are `Path`/`int()`-parsed (`gap_alert.py:180-190`).

### (5) Supply chain — see L3; runtime risk is nil
- Runtime `dependencies = []` (`pyproject.toml:11`); the only pinned third-party package is `bittensor==11.3.8` in **dev** extras, and it is not imported at runtime or in tests. The live risk is therefore confined to the dev venv, not the shipped tool.

### (6) Data / privacy — see H1 (store) and L5 (reports)
- What Taoswap returns per neuron (verified from stored snapshots): `uid, mechid, stake, vtrust, consensus, dividends, incentive, emission*, daily_rewards*, token, coldkey, hotkey, identity{name,url,github,image,image_thumb,discord,description,additional,x_id}, ip, port, block_at_registration, registration_cost, type, status, is_validator, is_owner, updated_at_block, last_update, last_update_block, delegate_take, childkey_take`. The `identity` fields are the validator's own self-published on-chain identity; `ip`/`port` are the public axon endpoint. Nothing in the snapshots is a private credential — the issue is bulk republication (H1), not a secret.
- Reports expose only derived statistics + validator hotkeys (L5). No IPs, no identities, no coldkeys in any `reports/*` file (grep-verified across `.md`/`.html`/`.json`).
- **Design-only note:** `lanes/13-alerts.md:658-662` proposes a future Telegram alert (`https://api.telegram.org/bot<token>/sendMessage`, token from env, never in logs, `parse_mode: HTML` with all values escaped). It is a planning doc — **no code implements it** — but any future implementation must follow its own redaction/escaping rules, since alert text will carry subnet names (see M2).

### No webhook / exfiltration path
- `replay.py:24` calls alert payloads "webhook-ready" but **no code sends anything** (no `requests.post`, no `urlopen` with a webhook URL, no `send()`). Alerts cannot leak data anywhere today.

## Tests

- **Run 1 (audit start, tree as briefed): `133 passed, 2 xfailed` in 57.84 s — matches the baseline exactly.**
- **Run 2 (final tree, after concurrent edits grew the suite): `214 passed, 2 failed, 1 xfailed` in 110.19 s.** The 2 failures reproduce in isolation and are the M3 and M4 findings above:
  1. `tests/test_forensics_extra.py::test_collusion_stake_sweep_shape_and_crossing` — proxy/yuma bound invariant broken (M3).
  2. `tests/test_review_fuzz.py::test_analyze_missing_metagraph` — `KeyError: 'metagraph'` (M4).
- No test failure relates to secrets, network, signing or escaping.

## Recommended fix order (before submit)

1. **H1** — strip `ip`/`port`/`identity` at capture, or confirm the public repo excludes `data/` (initialise the repo and verify `.gitignore` *before* the first push).
2. **M1** — `int()` + range guard on `netuid` in `take_snapshot`/`load_snapshots`/`build_replay_page`/`build_replay_index`.
3. **M2** — sanitise `subnet_name` in `render_markdown`.
4. **M3 + M4** — fix the sweep invariant / report wording, and the missing-`metagraph` crash (both already have failing tests pointing at them).
5. **L3** — pin `pytest` and `substrate-interface`, or drop the unused SDK from dev extras.

---
*Audit by REVIEW worker R14. No files edited, nothing pushed, no wallet touched. Line numbers refer to the tree as read 2026-12-11 ~23:43 → 12 Dec ~00:56 WIB; the tree was being edited concurrently, so re-verify line numbers if the tree has moved again.*
