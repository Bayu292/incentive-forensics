"""Read-only data clients. Stdlib only so snapshots survive VM replacement."""
from __future__ import annotations
import json, time, urllib.request, urllib.error

TAOSWAP = "https://api.taoswap.org"
SUBTENSOR_HTTP = "https://entrypoint-finney.opentensor.ai"
UA = {"User-Agent": "incentive-forensics/0.1 (+hackathon research, read-only)"}

def _retry_after_seconds(headers, default: int = 30, cap: int = 120) -> int:
    """Parse a Retry-After header into a bounded sleep (seconds).

    Non-numeric values (HTTP-date form, garbage) fall back to ``default``
    instead of raising — a 429 must back off, never crash the caller.
    Negative values clamp to 0; anything above ``cap`` clamps to ``cap``.
    """
    try:
        wait = int(headers.get("Retry-After", str(default)))
    except (TypeError, ValueError, AttributeError):
        return default
    return max(0, min(wait, cap))


class _TransientRpcError(RuntimeError):
    """A JSON-RPC error envelope that is worth retrying (code -32603,
    internal error — e.g. the archive node answering 'Request timeout'
    when it is busy). Raised by _check_rpc_envelope; RPC callers catch
    it, back off and retry within their normal retry budget."""


def _check_rpc_envelope(d: dict, method: str, url: str | None = None) -> None:
    """Validate a JSON-RPC response envelope, raising RuntimeError on an
    error object or a missing result.

    Without this, an error envelope (e.g. unknown block, bad key) flows
    into callers as a dict without "result": onchain_weights silently
    returned [] (looks like "voter set no weights") and historical
    fetches died with a cryptic KeyError: 'result'. Code -32603
    (internal error) raises _TransientRpcError so callers can retry it.
    """
    where = f"{method}@{url}" if url else method
    if not isinstance(d, dict):
        raise RuntimeError(f"RPC {where} returned non-object: {str(d)[:200]}")
    if "error" in d:
        err = d["error"]
        if isinstance(err, dict) and err.get("code") == -32603:
            raise _TransientRpcError(f"RPC {where} error: {err}")
        raise RuntimeError(f"RPC {where} error: {err}")
    if "result" not in d:
        raise RuntimeError(f"RPC {where} response has no result: {str(d)[:200]}")


def _get_json(url: str, timeout: int = 30, retries: int = 3) -> dict:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={**UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    import gzip; raw = gzip.decompress(raw)
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:  # respect rate limit, never tight-loop
                time.sleep(_retry_after_seconds(e.headers))
                continue
            if e.code in (500, 502, 503, 504):  # transient server-side
                time.sleep(2 * (attempt + 1))
                continue
            raise
        except Exception as e:  # transient network/proxy
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after {retries}: {last}")

def fetch_metagraph(netuid: int) -> dict:
    return _get_json(f"{TAOSWAP}/metagraph/{netuid}/")

def fetch_weights(netuid: int) -> dict:
    return _get_json(f"{TAOSWAP}/metagraph/{netuid}/weights/")

def subtensor_block() -> int:
    """Cross-check current block via subtensor HTTP JSON-RPC (no wallet, unsigned).

    Retried (3 attempts, backoff) like the other RPC paths — previously a
    single attempt, so any transient proxy/endpoint hiccup failed the call.
    """
    last = None
    for attempt in range(3):
        try:
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "chain_getHeader", "params": []}).encode()
            req = urllib.request.Request(SUBTENSOR_HTTP, data=body,
                                         headers={**UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
            _check_rpc_envelope(d, "chain_getHeader", SUBTENSOR_HTTP)
            return int(d["result"]["number"], 16)
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"chain_getHeader failed after 3 attempts: {last}")
