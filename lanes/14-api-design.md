# Lane 14 — API design: Incentive Forensics REST surface

Status: design only (no server code yet). Grounded in `src/forensics/*.py` as of
8 Dec 2026: `detectors.analyze_snapshot`, `attack.inject_copy_attack` /
`inject_collusion_boost`, `chain.verify_voter`, `snapshot.load_snapshots` +
`data/manifest.jsonl`, `report.render_markdown/html`, `webui.build_index`.
Current data reality: 12 subnets (`DEFAULT_NETUIDS = [64,4,51,1,8,13,22,18,3,9,19,41]`),
**one snapshot each** (blocks ~9,676,254–9,676,314), 1–17 voters/subnet,
18–56 KB gzipped per snapshot, ~8.4 KB report JSON. History endpoints are
designed for the cron-accumulated series; today they return a single point.

## 1. Design principles

1. **Read-only, no wallet, no auth for reads.** Matches the tool's identity
   (`__init__.py`: "Read-only, $0, no wallet"). The only write is an
   admin-gated snapshot refresh (§3.9). No API key required — judges and
   subnet owners must never hit a signup wall. Optional keys only ever
   *raise* quota (§6).
2. **Snapshot-addressed = immutable.** A snapshot is identified by
   `(netuid, block, sha256_12)` (the manifest already stores all three).
   Anything addressed by an exact block is cacheable forever; only
   `latest` pointers are mutable. This is the whole caching strategy (§5).
3. **Signals, not accusations — in the envelope, not just the docs.** Every
   response carries `meta.disclaimer` (verbatim `report.DISCLAIMER`) and
   attack responses additionally carry `meta.proxy_note` (stake-weighted
   mean, no Yuma clipping/bonds). API consumers scraping JSON get the
   framing whether they read the docs or not.
4. **Same JSON as the static export.** `reports/sn{netuid}-b{block}.json`
   (`{"analysis": …, "copy_attack": …}`) and the API report resource share
   one schema, so the static demo (`webui.py`: "judges hit cached data
   only — zero live API calls") and the live API can never drift. The API
   is an enhancement layer; the demo must keep working with the API down.
5. **Upstream is the scarce resource, not our CPU.** Taoswap (no key) and
   the OTF subtensor endpoint (~1 req/s/IP per `chain.py`) are protected
   by serving from the local snapshot store by default. Live upstream
   calls happen only on refresh and on-chain verify, both rate-limited
   and single-flighted (§6). A request must never fan out to Taoswap.
6. **Stdlib-only server.** `client.py` is stdlib-only "so snapshots survive
   VM replacement"; the server follows suit (`http.server.ThreadingHTTPServer`
   + a hand-maintained `openapi.yaml` served statically). Zero install,
   $0 hosting, one process. FastAPI would auto-generate OpenAPI but adds a
   dependency chain for ~10 GET routes — rejected for v1; the route
   handlers are pure functions over dicts, so a later port is mechanical.

## 2. Conventions

- Base path `/api/v1`. Breaking changes → `/api/v2`; additive fields are
  not breaking. `meta.api_version` + `meta.tool_version` (`__version__`)
  on every response; cache keys include tool version (§5).
- JSON by default; report resource also serves `text/markdown` and
  `text/html` via `Accept` or `?format=json|md|html` (existing renderers).
- **Envelope** for all JSON success responses:

```json
{
  "data": { },
  "meta": {
    "netuid": 64, "block": 9676284, "captured_at": "2026-12-08T08:53:23+00:00",
    "snapshot_sha256_12": "a68d0bf58a54", "age_seconds": 412, "stale": false,
    "cache": "hit", "api_version": "1", "tool_version": "0.1.0",
    "disclaimer": "Signals, not accusations: …",
    "links": { "self": "/api/v1/subnets/64/report?block=9676284",
               "snapshots": "/api/v1/subnets/64/snapshots" }
  }
}
```

- **Errors**: RFC 9457 `application/problem+json`
  (`type`, `title`, `status`, `detail`, `instance`, plus `code` slug).
  Codes: `subnet_no_snapshots` (404), `snapshot_not_found` (404),
  `validator_not_found` (404), `invalid_parameter` (400/422),
  `insufficient_voters` (422 — maps `inject_copy_attack`'s
  `{"error": "need >=2 voters"}`, which must never surface as a 200),
  `refresh_in_progress` (409), `rate_limited` (429 + `Retry-After`),
  `upstream_unavailable` (502), `no_data_yet` (503).
- **Block addressing** (shared query param on subnet resources):
  `?block=latest` (default), `?block=9676284` (exact; 404 if absent), or
  `?at_or_before=9676300` (newest snapshot ≤ that block — the replay
  primitive). Response `meta.block` always states what was actually served.
- **Validation**: `netuid`/`uid` are u16 (0–65535, per the storage-key
  layout in `chain.py`); `threshold ∈ (0, 1]`; `limit ∈ [1, 500]`;
  attack counts capped at 64 and at the voter count. Ints are parsed as
  ints before touching any path or upstream URL — no path traversal, no SSRF.
- **Numeric hygiene**: shares/cosines rounded to 6 dp in API output
  (detectors already round pairs/copy-lag; stake/emission floats do not —
  normalize at the API layer, not in detectors, so CLI output is unchanged).
  Attack tuples (`top_before`, `biggest_movers`) are normalized to objects:
  `{"uid": 12, "share": 0.041}` / `{"uid": 12, "delta": -0.003}` — never
  bare `[uid, value]` arrays.
- `X-Request-Id` on every response; structured one-line access log
  (route, netuid, block, cache hit/miss, ms). No request bodies logged.

## 3. Endpoints

### 3.1 Meta / board

| Route | Purpose | Backed by |
|---|---|---|
| `GET /api/v1/healthz` | liveness; no data access | — |
| `GET /api/v1/meta` | tool version, tracked netuids, snapshot counts, newest block per subnet, upstream sources | manifest index |
| `GET /api/v1/subnets` | decision-diversity board: one summary row per tracked subnet, sorted by effective/nominal ratio ascending (worst first — same sort as `webui.build_index`) | precomputed summaries (§5) |
| `GET /api/v1/openapi.json` · `GET /api/v1/docs` | OpenAPI 3.1 spec + static docs page | static files |

`GET /subnets` row = the `webui` card shape: `netuid, name, block, voters,
effective_voters, clusters, pairs_ge_099, pairs_total, top1_stake_share,
verdict, snapshots, captured_at`. `?sort=ratio|netuid|effective` optional.

### 3.2 Subnet report (the headline resource)

```
GET /api/v1/subnets/{netuid}/report?block=latest&threshold=0.99&format=json
```

Returns `data = {analysis, copy_attack, verdict}` where `analysis` is
exactly `analyze_snapshot(record, history)` (stake concentration,
effective voters, `clusters_099`, top pairs, pair counts, staleness,
emission concentration, copy-lag vs previous snapshot) and `copy_attack`
is the default `inject_copy_attack(record, 3)` — identical payload to
today's `reports/*.json`, plus `verdict` (`report.verdict_line`).
`format=md|html` returns `render_markdown` / `render_html` verbatim.

Example (real data, SN64 Chutes @ block 9,676,284): 14 voters,
`effective_voters = 1.0`, 1 cluster, 91/91 pairs ≥ 0.99 cosine,
top-1 stake share 0.283. That one response is the demo.

Note: `threshold` is **not** currently a parameter of `analyze_snapshot`
(0.99 is baked into `clusters_099`, pair counts, and the effective-voter
default). v1 accepts `threshold` only on the clusters/pairs endpoints
(§3.4); report stays 0.99 until `analyze_snapshot(record, history,
threshold=0.99)` is threaded through — listed as a build gap in §8.

### 3.3 Snapshots & history replay

```
GET /api/v1/subnets/{netuid}/snapshots?from_block=&to_block=&limit=100&cursor=
GET /api/v1/subnets/{netuid}/snapshots/{block}            → manifest entry + record summary
GET /api/v1/subnets/{netuid}/snapshots/{block}/raw        → the .json.gz, as stored
GET /api/v1/subnets/{netuid}/history?from_block=&to_block=&stride=1&include=copy_lag
GET /api/v1/subnets/{netuid}/replay?from_block=&to_block=&stride=1
```

- `snapshots` lists manifest entries (netuid, block, captured_at, bytes,
  neurons, voters, sha256_12) newest-first, cursor-paginated on
  `(block, captured_at)`. Cheap: served from the in-memory manifest index,
  never by globbing/loading gz files (today's `load_snapshots` loads
  *every* snapshot — fine for CLI, not for a server; §8).
- `snapshots/{block}/raw` serves the stored gzip with
  `Content-Encoding: gzip` + immutable caching. This is the evidence
  download: anyone can re-run the detectors offline on the exact bytes.
- `history` is the **time series**: one compact point per snapshot —
  `{block, captured_at, voters, effective_voters, clusters,
  largest_cluster_stake_share, pairs_ge_099, pairs_total, top1_stake_share,
  emission_top10_share, verdict}` — the charting feed (effective-voter
  collapse over time is the story). `stride` downsamples; range capped at
  500 points (422 with a "increase stride" hint beyond that).
- `replay` is the **full forensic replay**: per snapshot in range, the
  complete `analysis` object **plus copy-lag computed against the previous
  snapshot in the series** (not just the last pair). This is the endpoint
  that answers "when did these validators start moving together?"
  Response: `{points: [{block, captured_at, analysis, copy_lag}], events: [...]}`.
  `events` are derived, threshold-crossing markers so clients don't diff
  raw series themselves:
  - `effective_voters_drop` (≥ 20% vs previous point),
  - `cluster_formed` / `cluster_grew` (multi-member cluster appears/gains stake share ≥ 5 pp),
  - `copy_lag_signal` (new uid in copy-lag output),
  - `staleness_breach` (voter crosses ≥ 1 epoch stale).
  Events carry `block`, `type`, and the uids involved — still signals,
  same disclaimer.
  - Build gap: `detectors.copy_lag(snapshots)` only compares
    `snapshots[-2] → snapshots[-1]`. Replay needs it generalized to
    consecutive windows — a small refactor: `copy_lag_pair(prev, cur)`,
    with `copy_lag` kept as the two-snapshot wrapper so CLI/report are
    untouched (§8).
  - Cost guard: replay is the most expensive read (one `analyze_snapshot`
    per point; pairwise similarity is O(V²·support) — trivial at today's
    V ≤ 17, ~32k pairs worst-case at V = 256). Mitigated by precomputing
    per-snapshot analysis at ingest (§5) so replay is assembly, not
    computation; sync cap 200 points, beyond that 422 + stride hint
    (async jobs are out of scope for v1).

### 3.4 Clusters & pairs

```
GET /api/v1/subnets/{netuid}/clusters?block=latest&threshold=0.99&min_size=2
GET /api/v1/subnets/{netuid}/pairs?block=latest&min_cosine=0.95&limit=50&offset=0
GET /api/v1/subnets/{netuid}/validators/{uid}?block=latest
```

- `clusters`: `similarity_clusters(weights, threshold)` filtered by
  `min_size`, plus the matching `effective_independent_voters(weights,
  threshold)` summary so a client can sweep threshold (0.90 / 0.95 / 0.99 /
  0.999) and watch effective voters move — the sensitivity view the static
  report can't offer. Members enriched with stake + hotkey (join from
  `weights.voters`) so the UI needn't cross-reference staleness rows.
- `pairs`: `pairwise_similarity` filtered/sorted/paginated
  (`a, b, cosine, jaccard, stake_a, stake_b`). Default `min_cosine=0.95`,
  `limit=50` — the full matrix is V(V−1)/2 rows and nobody needs all of it.
- `validators/{uid}`: one voter's forensic card — stake, hotkey,
  staleness row, cluster membership at 0.99, top-5 most-similar peers,
  weight-vector support size + top-10 miner entries, copy-lag status vs
  previous snapshot. All derivable from existing functions; 404 if the uid
  isn't a voter in that snapshot.

### 3.5 Attack injection

```
POST /api/v1/subnets/{netuid}/attacks
{ "type": "copy",      "block": 9676284, "copiers": 3 }
{ "type": "collusion", "block": 9676284, "target_uid": 12, "colluders": 3 }
```

- One route, discriminated union on `type` — mirrors the two functions in
  `attack.py` and leaves room for future scenarios (`stale_freeze`,
  `sybil_split`) without new routes. `block` defaults to latest; pinning
  it makes the simulation reproducible/shareable.
- POST despite being a pure simulation: parameters are structured, and
  POST keeps URLs clean; the operation is idempotent and side-effect-free,
  and results are memoized server-side (§5). For link-sharing, the default
  scenario (copy, 3 copiers, latest) is already inside the report payload.
- Response `data` = the function's dict, normalized (§2), plus
  `meta.proxy_note`. `copiers`/`colluders` validated `1..min(64, voters)`;
  copy attack with < 2 voters → 422 `insufficient_voters`.
- Deliberately **not** offered: arbitrary user-supplied weight vectors.
  Simulations run on real snapshot data only — that's the credibility
  claim ("attack injection on real mainnet data"), and it removes an
  abuse/compute surface.

### 3.6 On-chain verification

```
GET /api/v1/subnets/{netuid}/validators/{uid}/verify
```

`chain.verify_voter` — compares the Taoswap voter row against raw
`SubtensorModule.Weights` storage. Response adds `block_delta`
(snapshot block vs current chain head) and a `warning` when they differ
materially. **Honest limitation**: `onchain_weights` reads *current*
storage (`state_getStorage` with no block hash), so verify is only
meaningful against a recent snapshot. v1 therefore only verifies the
latest snapshot and says so; pinning via `state_getStorage(key, blockHash)`
is a noted extension (§8), not silently implied. This is the one read
endpoint that touches upstream — strictest rate tier (§6).

### 3.7 Refresh (admin write)

```
POST /api/v1/subnets/{netuid}/snapshots        Authorization: Bearer <admin token>
→ 202 {job: "queued"|"running", netuid}  ·  409 if one is already running for that netuid
```

Triggers `take_snapshot(netuid)` out-of-band (cron remains the primary
cadence). Token from env, never in repo. Single-flight per netuid +
global upstream pacing (§6); on completion, latest/board caches invalidate
(§5). No public/anonymous refresh — that would be a free Taoswap-amplification
button. Response is 202, not the snapshot: Taoswap fetch + analysis is
seconds-scale and clients poll `GET …/snapshots?limit=1`.

## 4. Endpoint summary

| Route | Cost class | Cache class |
|---|---|---|
| `GET /healthz`, `/meta`, `/openapi.json`, `/docs` | trivial | static / 60 s |
| `GET /subnets` (board) | cheap (precomputed) | latest (§5) |
| `GET /subnets/{n}/report` | cheap (precomputed) | latest or immutable if block-pinned |
| `GET /subnets/{n}/snapshots[/{block}[/raw]]` | cheap | immutable (list: latest) |
| `GET /subnets/{n}/history` | cheap (precomputed points) | range-dependent |
| `GET /subnets/{n}/replay` | expensive | range-dependent |
| `GET /subnets/{n}/clusters`, `/pairs`, `/validators/{uid}` | medium | latest or immutable |
| `POST /subnets/{n}/attacks` | medium (memoized) | server memo only |
| `GET /subnets/{n}/validators/{uid}/verify` | upstream | 30 s max |
| `POST /subnets/{n}/snapshots` (admin) | upstream | — |

## 5. Caching & TTL strategy

Three layers, keyed everywhere by `(netuid, block, sha256_12, params,
tool_version)`:

**L1 — in-process.** Manifest index in memory (reloaded on mtime change —
cron appends without restarting the server). Parsed-snapshot LRU
(cap ~64 entries; gz is 18–56 KB, parsed JSON a few MB worst case) and
analysis memo LRU (~512 entries). Single-flight locks per cache key so a
cold key under concurrency computes once.

**L2 — precompute at ingest.** When a snapshot lands (cron or refresh),
compute and persist alongside it: `analysis`, default copy attack,
clusters @ 0.95/0.99, board row, history point. This generalizes what
`cli.py report` already writes to `reports/`. Reads then assemble, never
compute — replay/history become O(points) JSON joins. Precompute failure
must not fail ingest; fall back to compute-on-read and log.

**L3 — HTTP / CDN.** `ETag` = hash of the cache key; `If-None-Match` → 304.

| Resource | `Cache-Control` | Rationale |
|---|---|---|
| Block-pinned report/clusters/pairs/validator, `snapshots/{block}`, `/raw` | `public, max-age=31536000, immutable` | content-addressed by sha; can never change |
| `latest` report/board/clusters | `public, max-age=60, stale-while-revalidate=300, stale-if-error=86400` | snapshot cadence is minutes-to-hours; 60 s freshness is plenty, SWR hides recompute, stale-if-error keeps the demo alive through upstream/server trouble |
| `history`/`replay` with fixed `to_block` | `public, max-age=86400` (+ ETag) | closed range; only tool-version changes alter output |
| `history`/`replay` open-ended | as `latest` | grows with each snapshot |
| `POST /attacks` | `no-store` (server memo instead) | POST responses aren't shared-cacheable by default; memo key = canonical params hash |
| `verify` | `public, max-age=30` | chain head moves every block; result is a point-in-time check |
| errors | `no-store` (except 404 snapshot: `max-age=60`, negative caching against block-guessing scans) | |

- **Invalidation** is pointer-only: a new snapshot invalidates `latest`
  keys and the board; immutable keys are never invalidated. Tool upgrades
  bump `tool_version` in every key (old entries age out of LRU naturally).
- **Staleness signalling**: `meta.age_seconds` + `meta.stale`
  (age > 1 h default, configurable) and `Warning: 110` when serving
  stale-if-error. Stale data is served, never hidden — a forensic tool
  that 503s during an outage is worse than one that labels its age.
- Compression: gzip (stdlib) on JSON > 1 KB; `Vary: Accept, Accept-Encoding`.
  Report JSON is ~8 KB; board/history similar. No brotli (dependency).

## 6. Rate limiting & upstream protection

**Client-facing** (token bucket per IP; `RateLimit-Limit/Remaining/Reset`
headers on every response, `Retry-After` on 429):

| Tier | Routes | Sustained | Burst |
|---|---|---|---|
| cheap | board, report, snapshots, history, meta | 60/min | 120 |
| medium | clusters, pairs, validator, attacks | 30/min | 60 |
| expensive | replay | 10/min | 20 |
| upstream | verify | 5/min | 10 |
| admin | refresh | 1/netuid/5 min (plus single-flight) | — |

These are generous for humans/dashboards, tight enough that scraping the
whole corpus goes through `/raw` + immutable caching (which is *welcome* —
evidence should spread; CDN absorbs it). Optional API key raises a client
to 10× — never required, no key = full functionality. Body cap 16 KB on
POST; per-request timeout 10 s (replay 30 s).

**Upstream-facing** (the limits that actually protect the project):

- Taoswap: only refresh/cron calls it — 2 GETs per snapshot
  (metagraph + weights). Global pacer: ≥ 1.2 s between subnet snapshots
  (existing `take_all(pause_s=1.2)`, "well under 600/min"), max 1 refresh
  in flight globally. On 429, honor `Retry-After` capped at 120 s
  (existing `client._get_json` behavior) and surface `upstream_unavailable`
  rather than queueing unboundedly.
- Subtensor RPC: ~1 req/s/IP (per `chain.py`) → global semaphore(1) +
  ≥ 1.1 s spacing across *all* verify calls, queue depth cap 8, then
  429 with `Retry-After`. Verify results cached 30 s per (netuid, uid) so
  a popular validator doesn't re-hit chain per viewer.
- No endpoint accepts a URL, host, or arbitrary netuid-list fan-out:
  one request touches at most one subnet and at most one upstream call.

## 7. OpenAPI sketch (3.1, abridged)

Full spec ships as `openapi.yaml` beside the server; this is the contract
skeleton — paths, parameters, and the schemas clients code against.

```yaml
openapi: 3.1.0
info:
  title: Incentive Forensics API
  version: 1.0.0
  description: >
    Weight-copying / collusion / staleness forensics for Bittensor subnets,
    replayed over historical metagraph snapshots. Read-only, no wallet.
    Signals, not accusations.
servers: [{ url: /api/v1 }]
paths:
  /subnets:
    get:
      summary: Decision-diversity board (all tracked subnets, worst ratio first)
      responses: { '200': { $ref: '#/components/responses/Board' } }
  /subnets/{netuid}/report:
    get:
      summary: Full forensic report for one snapshot
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { $ref: '#/components/parameters/Block' }
        - { name: format, in: query, schema: { enum: [json, md, html], default: json } }
      responses:
        '200': { $ref: '#/components/responses/Report' }
        '404': { $ref: '#/components/responses/Problem' }
  /subnets/{netuid}/snapshots:
    get:
      summary: List snapshots (manifest entries, newest first)
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { name: from_block, in: query, schema: { type: integer } }
        - { name: to_block,   in: query, schema: { type: integer } }
        - { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 500, default: 100 } }
        - { name: cursor, in: query, schema: { type: string } }
      responses: { '200': { $ref: '#/components/responses/SnapshotList' } }
    post:
      summary: Trigger snapshot refresh (admin)
      security: [{ adminBearer: [] }]
      responses:
        '202': { description: Refresh queued/running }
        '409': { $ref: '#/components/responses/Problem' }
  /subnets/{netuid}/history:
    get:
      summary: Compact metric time series across snapshots
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { name: from_block, in: query, schema: { type: integer } }
        - { name: to_block,   in: query, schema: { type: integer } }
        - { name: stride, in: query, schema: { type: integer, minimum: 1, default: 1 } }
      responses: { '200': { $ref: '#/components/responses/History' } }
  /subnets/{netuid}/replay:
    get:
      summary: Full analysis per snapshot + copy-lag vs previous + derived events
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { name: from_block, in: query, schema: { type: integer } }
        - { name: to_block,   in: query, schema: { type: integer } }
        - { name: stride, in: query, schema: { type: integer, minimum: 1, default: 1 } }
      responses:
        '200': { $ref: '#/components/responses/Replay' }
        '422': { $ref: '#/components/responses/Problem' }   # range too wide; increase stride
  /subnets/{netuid}/clusters:
    get:
      summary: Similarity clusters + effective voters at a threshold
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { $ref: '#/components/parameters/Block' }
        - { name: threshold, in: query, schema: { type: number, exclusiveMinimum: 0, maximum: 1, default: 0.99 } }
        - { name: min_size, in: query, schema: { type: integer, minimum: 1, default: 2 } }
      responses: { '200': { $ref: '#/components/responses/Clusters' } }
  /subnets/{netuid}/pairs:
    get:
      summary: Pairwise validator weight-vector similarity
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { $ref: '#/components/parameters/Block' }
        - { name: min_cosine, in: query, schema: { type: number, minimum: 0, maximum: 1, default: 0.95 } }
        - { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 500, default: 50 } }
        - { name: offset, in: query, schema: { type: integer, minimum: 0, default: 0 } }
      responses: { '200': { $ref: '#/components/responses/Pairs' } }
  /subnets/{netuid}/validators/{uid}:
    get:
      summary: One validator's forensic card
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { name: uid, in: path, required: true, schema: { type: integer, minimum: 0, maximum: 65535 } }
        - { $ref: '#/components/parameters/Block' }
      responses:
        '200': { $ref: '#/components/responses/Validator' }
        '404': { $ref: '#/components/responses/Problem' }
  /subnets/{netuid}/validators/{uid}/verify:
    get:
      summary: Cross-check voter row against raw SubtensorModule.Weights storage (latest snapshot only)
      parameters:
        - { $ref: '#/components/parameters/Netuid' }
        - { name: uid, in: path, required: true, schema: { type: integer, minimum: 0, maximum: 65535 } }
      responses:
        '200': { $ref: '#/components/responses/Verify' }
        '429': { $ref: '#/components/responses/Problem' }
        '502': { $ref: '#/components/responses/Problem' }
  /subnets/{netuid}/attacks:
    post:
      summary: Attack injection on a real snapshot (consensus proxy)
      parameters: [{ $ref: '#/components/parameters/Netuid' }]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/AttackRequest' }
            examples:
              copy:      { value: { type: copy, copiers: 3 } }
              collusion: { value: { type: collusion, target_uid: 12, colluders: 3 } }
      responses:
        '200': { $ref: '#/components/responses/Attack' }
        '422': { $ref: '#/components/responses/Problem' }   # insufficient_voters / bad counts
components:
  securitySchemes:
    adminBearer: { type: http, scheme: bearer }
  parameters:
    Netuid: { name: netuid, in: path, required: true,
              schema: { type: integer, minimum: 0, maximum: 65535 } }
    Block:  { name: block, in: query,
              description: '"latest" (default) or an exact block number; or use at_or_before',
              schema: { oneOf: [{ const: latest }, { type: integer }] } }
  schemas:
    Envelope:
      type: object
      required: [data, meta]
      properties:
        data: { type: object }
        meta: { $ref: '#/components/schemas/Meta' }
    Meta:
      type: object
      properties:
        netuid: { type: integer }
        block: { type: integer }
        captured_at: { type: string, format: date-time }
        snapshot_sha256_12: { type: string }
        age_seconds: { type: integer }
        stale: { type: boolean }
        cache: { enum: [hit, miss, stale] }
        api_version: { type: string }
        tool_version: { type: string }
        disclaimer: { type: string }
        proxy_note: { type: string }        # attack responses only
        links: { type: object, additionalProperties: { type: string } }
    Problem:
      type: object
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
    Analysis:   # = detectors.analyze_snapshot output, verbatim field names
      type: object
      properties:
        netuid: { type: integer }
        subnet_name: { type: [string, 'null'] }
        block: { type: integer }
        captured_at: { type: string, format: date-time }
        tempo: { type: [integer, 'null'] }
        stake: { $ref: '#/components/schemas/StakeConcentration' }
        effective: { $ref: '#/components/schemas/EffectiveVoters' }
        clusters_099: { type: array, items: { $ref: '#/components/schemas/Cluster' } }
        top_pairs: { type: array, items: { $ref: '#/components/schemas/Pair' } }
        pairs_ge_099: { type: integer }
        pairs_ge_095: { type: integer }
        pairs_total: { type: integer }
        staleness: { type: array, items: { $ref: '#/components/schemas/StalenessRow' } }
        emission: { $ref: '#/components/schemas/EmissionConcentration' }
        copy_lag: { type: array, items: { $ref: '#/components/schemas/CopyLagSignal' } }
    Cluster:
      type: object
      properties:
        members: { type: array, items: { type: integer } }
        size: { type: integer }
        stake: { type: number }
        stake_share: { type: number }
    Pair:
      type: object
      properties:
        a: { type: integer }
        b: { type: integer }
        cosine: { type: number }
        jaccard: { type: number }
        stake_a: { type: number }
        stake_b: { type: number }
    EffectiveVoters:
      type: object
      properties:
        voters: { type: integer }
        clusters: { type: integer }
        effective_voters: { type: number }
        cluster_hhi: { type: number }
        largest_cluster_stake_share: { type: number }
    CopyLagSignal:
      type: object
      properties:
        uid: { type: integer }
        matches_prev_of: { type: integer }
        cosine_to_leader_prev: { type: number }
        cosine_to_own_prev: { type: number }
    AttackRequest:
      oneOf:
        - type: object
          required: [type]
          properties:
            type: { const: copy }
            block: { type: integer }
            copiers: { type: integer, minimum: 1, maximum: 64, default: 3 }
        - type: object
          required: [type, target_uid]
          properties:
            type: { const: collusion }
            block: { type: integer }
            target_uid: { type: integer, minimum: 0, maximum: 65535 }
            colluders: { type: integer, minimum: 1, maximum: 64, default: 3 }
    # StakeConcentration / EmissionConcentration / StalenessRow: field-for-field
    # mirrors of detectors.stake_concentration / emission_concentration / staleness.
  responses:
    Problem:
      description: RFC 9457 problem
      content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } }
    # Board / Report / SnapshotList / History / Replay / Clusters / Pairs /
    # Validator / Verify / Attack: Envelope with data typed per §3.
```

## 8. Build gaps (what the current code doesn't yet support)

1. **Snapshot index.** `load_snapshots` globs + decompresses *all* snapshots
   per call. Server needs: manifest index in memory + `load_snapshot(netuid,
   block)` single-file load + LRU. CLI keeps using `load_snapshots`.
2. **`copy_lag_pair(prev, cur)`** extraction (§3.3) for replay windows.
3. **`analyze_snapshot(..., threshold=0.99)`** threading (§3.2) if report-level
   threshold sweeps are wanted; clusters/pairs already take threshold.
4. **Precompute-on-ingest** hook in `take_snapshot` (or a post-cron step)
   writing analysis/board/history artifacts (§5 L2).
5. **Historical verify**: `state_getStorage(key, blockHash)` + block-hash
   lookup to verify pinned snapshots, not just latest (§3.6).
6. **Server itself**: `src/forensics/api.py` (stdlib `ThreadingHTTPServer`),
   `openapi.yaml`, token-bucket limiter, single-flight cache. Estimated
   ~600–800 lines incl. tests; handlers are thin wrappers over existing
   pure functions, so test surface = routing/validation/cache headers,
   with detector correctness already covered by `tests/test_detectors.py`.

## 9. Non-goals for v1

- No websockets/streaming (snapshot cadence doesn't justify it; poll
  `history` with ETag).
- No user accounts, saved reports, or alerting subscriptions (a
  `POST /alerts` webhook on `events` is the natural v2 — the replay event
  model in §3.3 is designed to feed it).
- No cross-subnet validator identity resolution (same hotkey across
  subnets) — valuable, but a data-model change, not an API tweak.
- No GraphQL. The resources are document-shaped; REST + the envelope is
  the right grain, and OpenAPI gives client generation for free.
