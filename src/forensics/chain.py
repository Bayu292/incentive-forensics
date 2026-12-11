"""Direct on-chain cross-check: SubtensorModule.Weights storage via HTTP JSON-RPC.

Storage layout (verified live 8 Dec 2026, block ~9,676,315):
  key = twox128("SubtensorModule") ++ twox128("Weights")
        ++ netuid:u16 LE (Identity hasher) ++ uid:u16 LE (Identity hasher)
  value = SCALE Vec<(miner_uid:u16, weight:u16)>
No wallet, unsigned read. OTF public endpoint ~1 req/s/IP: pace calls.
"""
from __future__ import annotations
import json, struct, time, urllib.error, urllib.request
from .client import (
    SUBTENSOR_HTTP, UA, _TransientRpcError, _check_rpc_envelope,
    _retry_after_seconds,
)
from .netuid import validate_netuid

WEIGHTS_PREFIX = bytes.fromhex(
    "658faa385070e074c85bf6b568cf0555"  # twox128("SubtensorModule")
    "a1e7036061f484bc3048a64b64e35ec4")  # twox128("Weights")

def weights_storage_key(netuid: int, uid: int) -> str:
    """Weights storage key for (netuid, uid). Both parts are u16: an
    out-of-range netuid/uid raises a clean ValueError (L4) instead of
    struct.error from struct.pack. Netuid 0 is refused by the shared
    validator (M1: 0 < netuid <= 65535); uid 0 is a valid miner uid."""
    netuid = validate_netuid(netuid)
    if isinstance(uid, bool) or not isinstance(uid, int) or not 0 <= uid <= 65535:
        raise ValueError(f"invalid uid (u16 0..65535): {uid!r}")
    return "0x" + (WEIGHTS_PREFIX + struct.pack("<HH", netuid, uid)).hex()

def _rpc(method: str, params: list, retries: int = 4) -> dict:
    """POST one JSON-RPC call to the live Finney endpoint.

    Retries are bounded (``retries`` attempts, 30s timeout each, sleeps
    2/4/6s): no path tight-loops or hangs forever. HTTP 429 honours
    Retry-After (capped at 120s); 5xx are retried with backoff; other
    HTTP errors fail fast. A JSON-RPC ``error`` envelope raises
    RuntimeError immediately (never silently treated as empty data),
    except code -32603 (internal error, e.g. node 'Request timeout'),
    which is retried within the same budget.
    """
    last = None
    for i in range(retries):
        try:
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
            req = urllib.request.Request(SUBTENSOR_HTTP, data=body,
                                         headers={**UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                time.sleep(_retry_after_seconds(e.headers))
            elif e.code in (500, 502, 503, 504):
                time.sleep(2 + 2 * i)
            else:
                raise RuntimeError(f"RPC {method} HTTP {e.code}: {e}") from e
            continue
        except Exception as e:
            last = e; time.sleep(2 + 2 * i)
            continue
        try:
            _check_rpc_envelope(d, method)
        except _TransientRpcError as e:  # -32603 internal error: retry
            last = e; time.sleep(2 + 2 * i)
            continue
        return d
    raise RuntimeError(f"RPC {method} failed: {last}")

def decode_weights_value(hexstr: str | None) -> list[tuple[int, int]]:
    """Decode a SCALE Vec<(miner_uid:u16, weight:u16)> storage value.

    Compact length modes 0 (1-byte, n<=63), 1 (2-byte, n<=16383) and 2
    (4-byte, n<=2**30-1) are supported; mode 3 (big-int length) never
    occurs for a Vec length and is refused. Malformed input raises
    ValueError — truncated payloads, truncated length headers and
    trailing bytes are never silently accepted or partially returned.
    A bare hex string (no ``0x``) is accepted; ``None``/empty means
    "key unset" and decodes to [].
    """
    if not hexstr: return []
    raw = bytes.fromhex(hexstr[2:] if hexstr.startswith("0x") else hexstr)
    if not raw: return []
    mode = raw[0] & 0b11
    if mode == 0: n, off = raw[0] >> 2, 1
    elif mode == 1:
        if len(raw) < 2:
            raise ValueError("truncated SCALE compact length: mode 1 needs 2 bytes")
        n, off = struct.unpack_from("<H", raw)[0] >> 2, 2
    elif mode == 2:
        if len(raw) < 4:
            raise ValueError("truncated SCALE compact length: mode 2 needs 4 bytes")
        n, off = struct.unpack_from("<I", raw)[0] >> 2, 4
    else: raise ValueError(f"unsupported compact mode {mode}")
    need = off + 4 * n
    if len(raw) < need:
        raise ValueError(f"truncated weights payload: declares {n} entries "
                         f"({need} bytes) but has {len(raw)}")
    if len(raw) > need:
        raise ValueError(f"trailing {len(raw) - need} byte(s) after {n} weight entries")
    return [struct.unpack_from("<HH", raw, off + 4 * i) for i in range(n)]

def onchain_weights(netuid: int, uid: int) -> list[tuple[int, int]]:
    res = _rpc("state_getStorage", [weights_storage_key(netuid, uid)])
    return decode_weights_value(res.get("result"))

def verify_voter(netuid: int, voter: dict) -> dict:
    """Compare one Taoswap voter row against raw chain storage."""
    chain = dict(onchain_weights(netuid, int(voter["uid"])))
    api = {int(e["uid"]): int(e["weight"]) for e in voter.get("entries") or []}
    return {"netuid": netuid, "uid": int(voter["uid"]),
            "chain_entries": len(chain), "api_entries": len(api),
            "exact_match": chain == api}

ARCHIVE_HTTP = "https://archive.chain.opentensor.ai"

def _rpc_at(url: str, method: str, params: list, retries: int = 4) -> dict:
    """_rpc against an arbitrary endpoint (archive node). Same retry /
    429 / 5xx / envelope rules as _rpc; 60s timeout per attempt."""
    last = None
    for i in range(retries):
        try:
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
            req = urllib.request.Request(url, data=body,
                                         headers={**UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                time.sleep(_retry_after_seconds(e.headers))
            elif e.code in (500, 502, 503, 504):
                time.sleep(2 + 2 * i)
            else:
                raise RuntimeError(f"RPC {method}@{url} HTTP {e.code}: {e}") from e
            continue
        except Exception as e:
            last = e; time.sleep(2 + 2 * i)
            continue
        try:
            _check_rpc_envelope(d, method, url)
        except _TransientRpcError as e:  # -32603 internal error: retry
            last = e; time.sleep(2 + 2 * i)
            continue
        return d
    raise RuntimeError(f"RPC {method}@{url} failed: {last}")

def block_hash(block: int) -> str:
    res = _rpc_at(ARCHIVE_HTTP, "chain_getBlockHash", [block])
    h = res["result"]
    if h is None:
        # The archive answers HTTP 200 with result null for blocks it does
        # not serve (it lags chain head by hours — measured 11 Dec 2026:
        # blocks >= 9,699,000 null while head was 9,700,271). Fail loudly
        # instead of passing null downstream, where it used to surface as
        # a cryptic KeyError: 'result' from the next call.
        raise RuntimeError(
            f"archive node has no block {block} (result null — node lags "
            f"chain head; use an older block)")
    return h

def historical_weights(netuid: int, block: int) -> dict[int, list[tuple[int, int]]]:
    """All voter weight vectors for a subnet at a historical block (archive node).
    Proven 8 Dec 2026 (lane 07), re-verified 11 Dec 2026 (R9): SN64 at
    block 9,676,284 matches the 8 Dec snapshot 14/14 exact.
    Keys are paged (1000/page) — a subnet with >1000 weight-setting
    voters used to be silently truncated to the first page — and
    queryStorageAt is chunked <=24 keys. Archive lag caveat: blocks
    within ~hours of chain head return null from the archive (see
    block_hash); use blocks older than ~1 day.
    Stake/hotkey at that block are NOT included (separate storage maps)."""
    netuid = validate_netuid(netuid)
    h = block_hash(block); time.sleep(1.2)
    prefix = "0x" + (WEIGHTS_PREFIX + struct.pack("<H", netuid)).hex()
    keys: list[str] = []
    start: str | None = None
    while True:
        page = _rpc_at(ARCHIVE_HTTP, "state_getKeysPaged",
                       [prefix, 1000, start, h])["result"]
        if page is None:
            raise RuntimeError(
                f"state_getKeysPaged returned null at block {block} "
                f"(archive node may lag chain head)")
        keys.extend(page)
        if len(page) < 1000:
            break
        # start_key is exclusive: resume after the last key of this page.
        start = page[-1]
        time.sleep(1.2)
    time.sleep(1.2)
    out: dict[int, list[tuple[int, int]]] = {}
    for i in range(0, len(keys), 24):
        chunk = keys[i:i + 24]
        res = _rpc_at(ARCHIVE_HTTP, "state_queryStorageAt", [chunk, h])["result"]
        changes = dict(res[0].get("changes") or []) if res else {}
        for k in chunk:
            uid = struct.unpack("<H", bytes.fromhex(k[2:])[-2:])[0]
            vec = decode_weights_value(changes.get(k))
            if vec: out[uid] = vec
        time.sleep(1.2)
    return out
