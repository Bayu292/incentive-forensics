# Lane 15 — Data retention: snapshot store to 12 Jan 2027

Scope: `build/src/forensics/snapshot.py`, `build/data/manifest.jsonl`, `build/data/snapshots/`
(12 subnets `[64,4,51,1,8,13,22,18,3,9,19,41]`, cron every 30 min, gzipped JSON per
(netuid, block) + append-only manifest). Measured 8 Dec 2026 on the only run present so far
(08:53–08:54 UTC, blocks ~9,676,254–9,676,314). No code changed by this lane.

## Verdict

**Storage is a non-problem; irreplaceability is the problem.** Keeping every raw snapshot
until the 12 Jan 2027 22:59 WIB deadline costs ≈ **0.75 GB** — under 1% of the 86 GB free on
the workspace volume. Do **not** trade forensic completeness for dedupe savings. The real
risks are (1) the time series cannot be re-collected if lost (history starts 8 Dec; archive
backfill is unproven per README) while `data/` is gitignored and exists in exactly one place,
and (2) manifest/write-path integrity gaps that can silently corrupt or gap the series.
Fix backup + atomicity + gap visibility; treat compaction as a post-submission/demo-bundle
concern only.

## Measured baseline (1 run, 12 files)

| Metric | Value |
|---|---|
| gz per run (12 subnets) | **441,886 B** (431.5 KiB), avg 36,824 B/subnet, min 18,453 (SN3, 1 voter), max 55,863 (SN22) |
| Raw JSON per run | 2,871,770 B (gzip ratio 5.0–9.8×; `gzip.open` default level 9 — already maximal, recompressing at level 9 saves ~0.1%) |
| Manifest | 2,769 B / 12 lines = **231 B/line** |
| On disk (`du`) | 456K total |
| Composition (raw) | metagraph = 66–100% of payload; weights (the forensic core) = 0–34%. Detectors use metagraph only for incentive concentration (`detectors.py:88`); everything else is weights + voter stake |
| Neurons/voters | 256 neurons almost everywhere (SN18: 257); 1–17 voters; weight entries 4 (SN3) to 1,971 (SN22) |

## Projection to deadline

Formula: `441,886 B/run × 48 runs/day × days`. 8 Dec 08:53 UTC → 12 Jan 15:59 UTC
(22:59 WIB) = 35.3 days ≈ **1,694 runs**.

| Horizon | Runs | Files | Snapshots gz | Manifest |
|---|---|---|---|---|
| Per day | 48 | 576 | 21.2 MB/day | 0.13 MB/day |
| Per week | 336 | 4,032 | 148.5 MB | 0.93 MB |
| To submit target ~10 Jan | ~1,600 | ~19,200 | ~707 MB | ~4.4 MB |
| **To deadline 12 Jan 22:59 WIB** | **~1,694** | **~20,328** | **≈749 MB (714 MiB)** | **≈4.7 MB** |

Sensitivity: payload scales with voter count × entries, not neurons (capped ~256). Even if
average size grows 2× (more voters/entries on every subnet), total ≈1.5 GB; 3× ≈2.2 GB —
still trivial vs 86 GB free. Per-subnet unit cost for planning expansion:
**≈1.77 MB/day/subnet, ≈62 MB/subnet to deadline** (e.g. doubling to 24 subnets ≈1.5 GB).
Filesystem overhead is negligible (files are 18–56 KB, well above one 4 KB block each;
~20k files across 12 dirs is fine for ext4-style filesystems and for `glob`).

The binding constraint is **read-side memory, not disk**: `load_snapshots()` parses *every*
file for a netuid into RAM. By 12 Jan that is ~1,694 files ≈ 405 MB raw JSON per subnet
(4.86 GB raw across all 12), and parsed Python objects run several× that. `webui.py` /
`cli.py` calling it per subnet will get slow/heavy long before disk matters. Retention fix:
add a manifest-driven index (latest-N / since-block / one-per-epoch selection) and stream
instead of load-all — needed for the demo regardless of compaction.

## Dedupe / compaction strategy (unchanged weights)

Why whole-file dedupe can never fire today: the payload hash includes `captured_at`
(microsecond timestamp) and metagraph floats (price, emission, stake) that move every
block, so `digest` and filename are unique by construction and the `if not path.exists()`
guard in `take_snapshot()` is effectively dead code. Dedupe must key on **content subsets**:

1. **Canonical weights hash (add to manifest, keep writing raw).** Hash only
   `{voter_uid: sorted [(entry_uid, weight_u16)]}` — exclude derived `share` floats,
   voter `stake`/`vtrust`, identity blobs. This is the exact input the detectors consume.
   Most subnets have tempo 360 blocks (~72 min at 12 s/block, assumption to confirm), so
   at 30-min cadence roughly 2 of 3 consecutive runs should carry identical weight
   vectors; SN18 (tempo 1800, ~6 h) ~11/12, SN19 (tempo 7200, ~24 h) ~47/48, SN1
   (tempo 99, ~20 min) rarely. Note every voter's `updated_at_block` in the sample equals
   the snapshot `block`, i.e. Taoswap appears to stamp the current epoch block — so
   `block` unchanged ⇒ weights almost certainly unchanged, a cheap pre-check before hashing.
2. **Do not skip writes on unchanged weights before submission.** Skipping would save at
   most ~0.5 GB but destroys the metagraph/stake time series (stake drift between epochs
   is itself a staleness/collusion signal) and creates ambiguity in gap analysis. Instead
   record `weights_hash` + `weights_changed: bool` in the manifest so analysis can
   collapse duplicates logically ("one row per distinct weight state, with first/last
   seen") while raw evidence stays complete.
3. **Compaction tiers, only if/when needed:**
   - *Slim record* (drop metagraph neuron fields detectors never read; keep
     uid/hotkey/coldkey/stake/vtrust/consensus/incentive/dividends/emission/is_validator/
     last_update + full weights): measured 320,176 B/run gz = **27.5% saving**
     (≈542 MB to deadline). Weights-only would be 83,523 B/run (≈141 MB) but loses
     incentive concentration — not recommended as the retained form.
   - *Daily bundle for demo/repo:* one `tar` of each UTC day's 576 files (~21 MB) +
     manifest slice; judges load a curated subset (e.g. latest + epoch-collapsed series),
     never the full 20k files. `zstd` is not installed on the VM (checked); `xz`/`tar` are.
     Gzip-9 is already in use, so bundling is about file count, not bytes.
   - *Post-deadline:* freeze raw store read-only, keep slim + epoch-collapsed series as
     the long-term artifact, archive raw to backup (below) before any deletion.

## Manifest integrity — current state and gaps

Verified today: all 12 manifest lines parse, every referenced file exists, `bytes` matches
file size, and recomputed `sha256(decompressed payload)[:12]` matches `sha256_12` for
12/12. Gaps, in priority order:

1. **Non-atomic snapshot write.** `gzip.open(path, "wb")` writes directly to the final
   name; a crash/kill mid-write leaves a corrupt `.json.gz` that `load_snapshots()` will
   choke on (no per-file error handling — one bad file breaks the whole subnet history).
   Fix: write to `*.tmp` in the same dir, `fsync`, `os.replace()` to final name; make
   `load_snapshots` skip-and-report unreadable files.
2. **No lock against overlapping cron runs.** One run took ~62 s; worst case (30 s timeout
   × 3 retries × 2 fetches × 12 subnets) exceeds the 30-min interval, and two writers
   appending to `manifest.jsonl` without locking/`fsync` can interleave or tear lines.
   Fix: lockfile (`flock`-style, stdlib `fcntl`) in `snapshot_once.py`; append manifest
   with flush+`fsync`.
3. **Errors are invisible in the manifest.** `take_all()` returns `{"error": ...}` dicts
   that only reach cron stdout; the manifest records successes only, so a gap cannot be
   distinguished from cron-down vs subnet-error vs (future) dedupe-skip. Fix: append an
   error/gap entry per failed netuid (`{"netuid":…, "captured_at":…, "error":…}`).
4. **Hash strength/scope.** `sha256_12` is 48 bits of the *uncompressed* payload
   (accidental-collision risk at 20k files is negligible, birthday bound ~16M), but it is
   not tamper-evident: manifest has no chaining, no full hash, no checksum of itself, and
   gzip header mtime makes file bytes non-reproducible so the file itself can't be hashed
   against the manifest. Fix (cheap, do with #1): store full `sha256` of payload **and**
   of the `.gz` file bytes, plus `prev_manifest_sha256` chain field per line; add
   `"schema": 2`. A daily `manifest.jsonl` copy in backup (below) anchors history even
   without chaining.
5. **Duplicate manifest lines possible.** Entry is appended even if the file already
   existed; harmless now (filenames never repeat) but any retry logic must dedupe on
   `(netuid, block, sha256)` before appending.

None of these need a format migration that breaks existing readers if new fields are
additive; the 12 existing lines stay valid under schema-2 readers that treat missing
fields as unknown.

## Backup

Current state: **single copy.** `build/.gitignore` excludes `data/snapshots/` and
`data/manifest.jsonl`, and `build/` is not inside a git repo on this VM — so neither git
nor a repo clone preserves the series, despite the README's "survives VM replacement"
framing (true only while this workspace volume persists). The series is the one asset
that cannot be regenerated: every missed/lost day is permanently missing history, and
free-API historical depth is unproven.

Recommended (cost ≈ 21 MB/day, trivial):
- **Daily incremental copy off the VM** of `data/` (rsync is installed) to a second
  location Bayu controls (e.g. the Altare VPS or Drive), run after a cron snapshot,
  excluding `*.tmp`; verify by manifest line count + spot hash check on the copy.
- **Weekly frozen tarball** `forensics-data-YYYYMMDD.tar` (~150 MB/week, growing to
  ~750 MB final) with its own sha256 recorded outside the tarball; keep at least the
  latest two.
- **Pre-submission freeze (by ~10 Jan):** final tarball + manifest + a `SHA256SUMS` file,
  one copy with the submission artifacts, so the demo/report numbers are reproducible
  from exactly the data judges can be shown.
- Restore drill once before January: unpack a weekly tarball elsewhere, run
  `load_snapshots` + one report, confirm counts match the manifest. Untested backup =
  no backup.
- Alerting tie-in: a daily check that manifest grew by ~576 lines (48×12) and newest
  `captured_at` is <1 h old catches cron death, API outage, and disk-full in one probe;
  silence here is the failure mode that quietly eats the time series.

## Bottom line for the parent

Keep all raw snapshots (≈0.75 GB to 12 Jan, 2–3× headroom still fine); add
`weights_hash`/`weights_changed` for logical dedupe instead of skipping writes; fix
atomic write + lock + error entries + full/chained hashes in `snapshot.py`; start daily
off-VM backup now because the data is gitignored, single-copy, and irreplaceable; plan a
manifest-indexed streaming reader before `load_snapshots()` load-all (~405 MB raw/subnet
by deadline) becomes the demo bottleneck.
