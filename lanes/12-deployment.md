# Lane 12 — $0 Deployment Surface (Incentive Forensics)

Researched 2026-12-08. No accounts created. Constraint: **$0, no card, judges must never
hit Taoswap / OpenTensor (OTF) rate limits or a cold start.**

## TL;DR recommendation

**Primary: GitHub Pages** (repo already exists → zero new accounts, zero card).
**Mirror: Cloudflare Pages** if/when Bayu creates the account from his phone
(Cloudflare dashboard signup/login loops on Turnstile in the cloud browser — known
phone-route, see TOOLS.md 2026-11-30). **Emergency mirror: surge.sh** (one CLI command,
but needs a new email/password account + email verification). **Render free: do not use
for the judge-facing surface** — 15-min idle spin-down + ~1 min wake is exactly the
first-impression failure we are designing against; keep it only as a last-resort
dynamic-API option.

The real fix is architectural, not the host: **precompute everything, ship static
files, make zero live upstream calls from the browser.** Then any of these hosts works
and upstream rate limits become a collector-side concern only.

## Why static fits this build (measured 2026-12-08)

- `build/reports/` = **208 KB total** (index + 12 subnet HTML/JSON/MD reports).
- `build/data/` = **456 KB** for 12 gzipped metagraph snapshots (~24–43 KB each,
  256 neurons/subnet) + `manifest.jsonl` (netuid, block, captured_at, sha256_12).
- Judge traffic math: even 10,000 full page loads ≈ 2 GB — 2% of GitHub Pages' soft
  100 GB/mo, and a rounding error on Cloudflare/surge unmetered bandwidth.
- Nothing in the judge path needs a server: detectors, attack-injection, and reports
  all run at build/collect time in Python (`src/forensics/`).

## Host comparison (free, no card)

| Host | Card? | Static limits | Dynamic/API | Judge-risk |
|---|---|---|---|---|
| **GitHub Pages** | No | 1 GB site, soft 100 GB/mo bandwidth, soft 10 builds/hr (custom Actions workflow exempt), 10-min deploy timeout; public repo on Free plan | None (static only) | Lowest: account/repo already exist; soft limits enforced by warning/429, never a bill |
| **Cloudflare Pages** | No | Unlimited static bandwidth/requests, 500 builds/mo, 20,000 files/site, 25 MiB/file | Pages Functions share Workers Free: 100k req/day, 10 ms CPU/req; overage = Error 1027 until 00:00 UTC, static keeps serving, no bill | Best limits, but new account = Bayu phone-route (Turnstile); Cloudflare now steers new projects to Workers (same free static terms) |
| **surge.sh** | No | Unlimited projects, unmetered bandwidth, 450 MB / 10,100 files per project, free custom domain + auto cert; publish caps 30/domain/15 min, 200/day (live site keeps serving when capped) | None; no server build, redirects/password = $30 Pro | Fastest emergency mirror; **unverified account sites stop serving after ~90 min** until email verified — verify before sharing the link; SPA deep links need `200.html` |
| **Render free** | No (per Dec 2026 checks) | Static sites free; web service 512 MB / 0.1 CPU, 750 instance-hrs/mo/workspace, ~5 GB bandwidth | Full Python/Node API possible | **Avoid judge-facing**: spins down after 15 min idle, ~1 min cold start, ephemeral disk (files lost on spin-down/redeploy), hours exhausted = suspended till next month |

Sources checked 2026-12-08: GitHub Pages limits doc (docs.github.com), Cloudflare
Pages/Workers free-tier roundups cross-checked Nov–Dec 2026 (unlimited static,
100k/day Functions, 500 builds), surge free-tier limits (checked 7 Dec 2026),
Render free docs (15-min spin-down, 750 hrs). Free tiers move — re-verify the chosen
host's limits page on deploy day.

## Cached-snapshot architecture (judges never touch upstream)

```
[Collector — only component that talks upstream]
  cron (local / GitHub Actions schedule) every N hours
    → Taoswap api.taoswap.org (metagraph + weights, per netuid)
    → entrypoint-finney.opentensor.ai (block height)
    → data/snapshots/sn<id>/<ts>-b<block>-<sha12>.json.gz   (immutable)
    → data/manifest.jsonl append (netuid, block, captured_at, bytes, sha256_12)
    → detectors + attack-injection → reports/sn<id>-b<block>.{html,json,md}
    → reports/index.html regenerated with "data as of block X, <UTC time>"
[Publish]
  git push → GitHub Pages (Actions build)   [primary]
  same static folder → Cloudflare Pages / surge   [mirrors, optional]
[Judge browser]
  CDN static files only. Zero fetch() to Taoswap/OTF. Zero API keys. Zero cold start.
```

Design rules:

1. **No live calls in the browser, ever.** If a "refresh" affordance is wanted, it
   re-reads the static `manifest.json`/report JSON from the same CDN — never upstream.
   This also removes CORS, key-leak, and per-judge rate-limit multiplication
   (100 judges × 12 subnets = 1,200 upstream calls → 0).
2. **Collector is the only rate-limit surface.** Sequential per-netuid fetches with
   retry/backoff (already in `client.py`: 3 retries, gzip). One run = ~24 Taoswap
   calls (metagraph+weights × 12) + 1 block call. Hourly cadence = ~600 calls/day
   from one IP — trivially polite; even 15-min cadence is fine. On upstream failure:
   keep serving the last good snapshot, mark staleness in the UI, never publish a
   half-written run (write to temp, rename; only append manifest after all files land).
3. **Immutable, content-addressed artifacts.** Filenames already embed block +
   sha256_12 → safe for `Cache-Control: public, max-age=31536000, immutable` where
   the host allows header control (Cloudflare `_headers`; GitHub Pages doesn't allow
   custom headers — acceptable, CDN defaults + small files). Only `index.html` and
   `manifest.json` are mutable pointers; keep them small so stale-cache windows are
   harmless. (Surge free: no header control beyond CORS/HTTPS files.)
4. **Staleness is displayed, not hidden.** Every report + index shows block height
   and UTC capture time. Judges evaluating forensics prefer a reproducible,
   hash-pinned snapshot over a live-but-unverifiable number — frame it that way in
   the submission ("every figure reproducible from the pinned snapshot + manifest").
5. **Retention/pruning to stay under 1 GB.** ~400 KB/run → hourly ≈ 9.6 MB/day ≈
   290 MB/mo of raw snapshots. Publish only: latest report set + manifest + a daily
   rollup snapshot per subnet; keep the full hourly archive in the repo (or Actions
   artifacts) but out of the Pages artifact, or prune published snapshots to
   last-7-days + daily. Recompute before enabling hourly publishing.
6. **Reproducibility bundle.** Publish `manifest.jsonl` + derived report JSON
   alongside HTML so a judge can verify sha256_12 against the snapshot and re-run
   detectors offline from the repo. No secrets exist in this design — nothing to leak.

## Collector scheduling at $0

- **GitHub Actions `schedule:` cron on the public repo** — free, runs the collector +
  build + Pages deploy in one workflow; commits snapshots back (that commit activity
  also keeps the schedule alive). Caveats: cron start can lag minutes under load
  (irrelevant at hourly cadence); scheduled workflows on forks/inactive repos get
  disabled — check the Actions tab before the judging window.
- **Local cron on the VM/VPS** as backup collector pushing to the same repo — but a
  single writer only: pick one scheduler as primary to avoid manifest merge conflicts.
- Never schedule collection inside Render free (no free cron; spin-down kills it) or
  a browser tab.

## Deploy runbook (when Bayu gives the go — no step here creates an account)

1. Confirm repo is public (Pages on Free requires it) and contains no secrets
   (this design has none; still grep before first publish).
2. Add Pages workflow (build = copy `reports/` + `manifest.jsonl` + pruned
   snapshots into the artifact; no framework build needed) or publish from branch.
3. Enable Pages in repo settings (Bayu-side click if permissions require it),
   verify `https://<user>.github.io/<repo>/` loads index + one subnet report +
   report JSON, check "data as of block" banner is current.
4. Optional mirror: Bayu creates Cloudflare account on phone → Pages project from
   same repo/folder → verify; or `surge ./reports <name>.surge.sh` after email
   verification. Put primary + mirror URLs in the submission README.
5. Pre-judging checklist: fresh collector run < 24 h old, index links all 12
   subnets, no browser network calls to taoswap/opentensor (DevTools check),
   rollback = revert the publish commit (previous immutable reports still addressable).

## Failure modes covered

- Taoswap/OTF down or rate-limiting during judging → judges unaffected; banner ages,
  collector retries next cycle.
- Host soft-limit hit → GitHub warns/429s (no bill); mirror URL in README is the
  fallback. Cloudflare static is unmetered if mirror exists.
- Bad publish → revert commit; content-addressed filenames mean no cache poisoning.
- Collector host dies → site keeps serving last snapshot indefinitely (static);
  staleness banner makes the state honest rather than broken-looking.
