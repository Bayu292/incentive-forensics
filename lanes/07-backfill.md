# Lane 07 — Historical backfill feasibility (pre-8 Dec weight vectors)

Tested live 2026-12-08 08:58–09:05 UTC, read-only, no wallet/account/spend.
Pacing: ≥1.1–1.2 s between requests to each host (OTF ~1 req/s/IP per
`src/forensics/chain.py`); Taoswap limits are far higher (300–600/min per
`api.taoswap.org/llms.txt`) but were paced the same way.

## Verdict

**YES — backfill is feasible, via the archive node, not via Taoswap.**
`state_getStorage` at an old block hash on `https://archive.chain.opentensor.ai`
returns the exact `SubtensorModule.Weights` vector as of that block, proven
back to ~365 days (block 7,048,342 = 2025-12-07) and state queries succeed
(no pruning error) at block 1,000,000. Taoswap's weights endpoint is
current-only; its extrinsics route can reconstruct vectors only for
non-commit-reveal subnets and at far higher call cost. Archive storage is
the route; Taoswap is useful for block↔timestamp mapping and signer history.

## 1. Archive node — PROVEN

Key layout from `chain.py` (unchanged): prefix
`658faa38…e35ec4` = twox128("SubtensorModule") ++ twox128("Weights"),
then `netuid:u16 LE ++ uid:u16 LE` (Identity). Test subject: SN1 uid 26
(a current voter in the 8 Dec snapshot), key
`0x658faa385070e074c85bf6b568cf0555a1e7036061f484bc3048a64b64e35ec401001a00`.

Exact commands (head was block 9,676,342 at 08:58:49Z):

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"chain_getBlockHash","params":[9460342]}' \
  https://archive.chain.opentensor.ai
# -> {"result":"0x9bd42079d5e449185472a02dfa17afdbdd5f9db1a4e0197d16986ec3e105c843"}

curl -sS -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"state_getStorage","params":[
        "0x658faa385070e074c85bf6b568cf0555a1e7036061f484bc3048a64b64e35ec401001a00",
        "0x9bd42079d5e449185472a02dfa17afdbdd5f9db1a4e0197d16986ec3e105c843"]}' \
  https://archive.chain.opentensor.ai
# -> {"result":"0x107300bb2e8000885eba007e5cf800ffff"}
# SCALE Vec<(u16,u16)> decodes to [(115,11963),(128,24200),(186,23678),(248,65535)]
```

Depth sweep, SN1 uid 26 (offsets at ~7,200 blocks/day; dates via Taoswap
`/blocks/{n}/` where checked). Every row: HTTP 200, no error, vector differs
from today's, i.e. genuinely historical state:

| Approx age | Block | Entries | First entries (uid, weight) |
|---|---|---|---|
| now | 9,676,342 | 8 | (85,19786) (100,11144) (151,415) … (248,65535) |
| ~1 d | 9,669,142 | 8 | (5,10119) (85,22517) (151,422) … |
| ~7 d | 9,625,942 | 5 | (189,18099) (196,29975) (211,13743) (212,30896) (248,65535) |
| ~30 d (2026-11-08T08:50Z) | 9,460,342 | 4 | (115,11963) (128,24200) (186,23678) (248,65535) |
| ~90 d | 9,028,342 | 3 | (249,14931) (16,25476) (248,65535) |
| ~180 d | 8,380,342 | 1 | (248,65535) |
| ~365 d (2025-12-07T19:59Z) | 7,048,342 | 2 | (29,7170) (248,65535) |
| — | 5,000,000 | 1 | (26,65535) (self-weight era) |
| — | 1,000,000 | 0 | `result: null` — state queryable, key simply absent |

Contrast — the non-archive entrypoint prunes: same key+hash on
`https://entrypoint-finney.opentensor.ai` at block 9,460,342 returns
`{"error":{"code":4003,"message":"Client error: UnknownBlock: State already
discarded for 0x9bd4…c843"}}`. So backfill MUST use the archive endpoint;
`chain.py`'s current `SUBTENSOR_HTTP` (entrypoint-finney) cannot do it.
(HTTP POST works on the archive host; GET returns 405 "POST or OPTIONS is
required". No need for wss.)

### Enumerating all voters at an old block — PROVEN

`state_getKeysPaged(prefix(netuid), count, startKey, blockHash)`:

- SN1 @ 9,460,342 → 10 keys, uids `[26,28,30,52,138,203,226,248,252,253]`
  — identical voter set to the 8 Dec snapshot.
- SN64 @ 9,460,342 → 14 keys, uids `[1,6,46,59,61,71,84,147,158,205,220,225,234,252]`
  — also identical to 8 Dec. (Voter sets are stable over 30 d in this sample;
  still refresh keys periodically, see cost model.)
- `count` is capped: `count=10000` → error 4002 "count exceeds maximum
  value. value: 10000, max: 1000". Per-subnet prefixes return ≤~20 keys, so
  one call per subnet suffices; all-subnet enumeration (1,507 keys @ -30 d,
  2 pages of 1000+507) works but is not needed and hits the large-response
  problem below.

### Batch value fetch — PROVEN, with a size ceiling

`state_queryStorageAt([keys…], blockHash)` returns all vectors in one call:
SN1's 10 keys @ -30 d → 10 changes; SN1+SN64's 24 keys → 24 changes,
4,286 bytes, 2.19 s. JSON-RPC batch arrays also work (3× `state_getStorage`
in one POST → 3 results).

Ceiling found: one `state_queryStorageAt` for all 12 subnets (~126 keys)
failed repeatedly with `IncompleteRead` (response truncated ~55–63 KB read,
20–27 KB missing) through this VM's egress proxy; the 1,000-key page
(77 KB) also truncated on some attempts. Small calls (≤24 keys, few KB)
were reliable. **Chunk value fetches to ≤~24 keys/call** and retry with
backoff — occasional `RemoteDisconnected` also occurred on single calls
(~4 of ~45 archive calls) and always succeeded on retry. Latency per call:
1.25–3.5 s typical (archive state reads are slower than the 1 s pacing, so
serial throughput is ~0.3–0.5 calls/s; initiate at ≤1/s with small
concurrency if wall-clock matters, and back off on disconnects/429).

## 2. Taoswap — current-only weights; extrinsics partial

From `https://api.taoswap.org/llms.txt` (fetched 2026-12-08): 
`GET /metagraph/{netuid}/weights/` takes only `mechid`, `top`, `uid` — no
block/date parameter. Verified live: `…/metagraph/1/weights/?uid=26&block=9460342`
returns byte-identical current data (`updated_at_block: 9676364`) — the
unknown parameter is silently ignored. **No historical weights from Taoswap.**

`GET /v2/subnets/{netuid}/history/?days=3` returns daily aggregates
(emission, pool, `active_miners`, `total_validators`, HHI, …) — no weight
vectors. Useful context, not a backfill source.

Extrinsics route — works, but only where weights are plaintext:

- `GET /v2/extrinsics/?call=set_weights&netuid=64&from_block=9460000&to_block=9461000`
  → 38 results in 1,000 blocks (~274/day for SN64). List rows have
  `params: null`; the vector is only in the detail call
  `GET /v2/extrinsics/{block}-{idx}/` → `call_args` with `netuid`, `dests`,
  `weights`, `version_key` (proven on 9460342-25, a SN56 set_weights).
  So reconstruction = 1 list sweep + 1 detail call per extrinsic, then
  replay last-write-wins per signer — and signer→uid mapping at that time
  is still needed.
- Commit-reveal subnets (9 of our 12 in the 8 Dec snapshots; SN1 included)
  don't emit plaintext `set_weights`: SN1 `set_weights` in the same window
  → 0 results. They emit `commit_timelocked_mechanism_weights`, whose
  detail `call_args` carry `netuid`, `mecid`, and an encrypted `commit`
  blob (proven on 9460342-17) — not reconstructable from the extrinsic.
  The revealed vector lands in `Weights` storage, which is exactly what
  the archive route reads. Extrinsics are therefore a dead end for CR
  subnets and an expensive redundancy for the rest.
- What Taoswap IS good for in backfill: `GET /blocks/{n}/` gives
  hash + timestamp + `is_final` (block 9,460,342 → 2026-11-08T08:50:00Z,
  hash matches archive `chain_getBlockHash`), i.e. date→block mapping
  without binary-searching the archive; and signer-scoped extrinsic lists
  (`call=commit_timelocked_mechanism_weights&signer=…`, proven) give
  vote-timing history per hotkey for staleness analysis.

## 3. Cost model for a backfill run (12 subnets)

Per historical block, archive calls:
1× `chain_getBlockHash` (shared across subnets; or Taoswap `/blocks/`)
+ 12× `state_getKeysPaged` (one per subnet)
+ ~6× `state_queryStorageAt` (≤24 keys/chunk; ~126 voters total)
= **~19 calls/block**. Optimisation: voter sets were unchanged over 30 d
for SN1/SN64, so refresh keys daily and reuse → **~7 calls/block**
(1 hash + 6 value chunks) for intra-day blocks.

| Backfill shape | Blocks | Calls (~19/blk) | Calls (keys daily, ~7/blk) | Wall @1 call/s initiation |
|---|---|---|---|---|
| Daily × 180 d | 180 | ~3,420 | ~1,260 | ~0.4–1 h |
| Hourly (300 blk) × 30 d | 720 | ~13,680 | ~5,040 | ~1.4–3.8 h |
| Hourly × 30 d + daily × 150 d | 870 | ~16,530 | ~6,300 | ~1.8–4.6 h |
| 30-min (cron cadence) × 30 d | 1,440 | ~27,360 | ~10,080 | ~2.8–7.6 h |

Serial execution at observed 1.4–3.5 s latency roughly doubles–triples
those wall times; initiating ≤1/s with concurrency ~3 keeps the OTF pace
and lands near the right-hand column. Storage is trivial (weights-only
JSON per block is tens of KB; 720 blocks ≪ 100 MB even uncompressed).
Checkpoint per block and resume — disconnects/truncations are expected
noise, handled by retry-with-backoff as in `client.py`.

Recommended shape: **hourly for the last 30 d + daily back to ~180 d**
(~870 blocks). Tempo is ~99 blocks (~20 min) on SN1, so hourly sampling
captures most vector changes and copy-lag at hour granularity; daily-only
would alias staleness/copying signals. Going pre-180 d is technically
proven (365 d, even block 5M) but voter identity mapping (below) gets
weaker the further back uid ownership churns.

## 4. Caveats / open gaps (not proven here)

- **Identity mapping**: `Weights` gives uid→vector only. Hotkey/stake/
  vtrust at the old block are NOT in this map. Options: assume current
  uid→hotkey (risk: uid re-registration/reuse, grows with depth), derive
  signer history from Taoswap extrinsics, or read other SubtensorModule
  storage maps at the old hash (same archive technique, layouts untested
  in this lane). Detectors that only need uid-level vectors (copying,
  staleness) are unaffected; stake-weighted claims need this solved.
- **Stale vectors persist**: a key existing ≠ recently updated. Freshness
  needs a last-update source (storage map untested here, or Taoswap
  signer extrinsic timing). Treat "vector unchanged across samples" as
  the staleness signal until then — that is measurable from backfill alone.
- **Mechanisms**: all 12 snapshot subnets are `mechanism_count: 1` and the
  proven key has no mechid dimension (matches Taoswap mechid 0). The
  all-subnet key scan returned some keys that don't parse as
  netuid/uid u16 pairs, suggesting other subnets/mechanisms store weights
  differently — verify key length (36 bytes) and parse before trusting
  any subnet beyond the proven layout, and re-check mechanism_count
  historically.
- **Commit-reveal timing**: storage holds the revealed/applied vector;
  the commit happened earlier (timelocked). Backfilled timestamps are
  "vector in force at block B", not "validator decided at B" — fine for
  copying/staleness forensics, note it in methodology.
- Archive endpoint is a public OTF service with no SLA found; the
  disconnects/truncations above are the practical reliability envelope.
  No rate-limit response (429) was observed at ≤1 req/s pacing.

## Bottom line

Pre-8-Dec weight history is fully recoverable for all 12 tracked subnets
from the archive node at ~7–19 paced calls per sampled block, proven to
365 days. Taoswap cannot supply historical vectors (current-only endpoint;
CR extrinsics are encrypted) but complements with block timestamps and
signer timing. The one real gap is historical uid→hotkey/stake mapping.
