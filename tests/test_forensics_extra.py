"""DRAFT additional tests — lane 11 (tests surface). Coordinator integrates; do NOT
treat this file as part of tests/ yet.

Proposed integration: split by section into tests/test_chain.py,
tests/test_snapshot.py, tests/test_report.py, tests/test_edges.py
(or land whole as tests/test_forensics_extra.py). The sys.path line below works
from both lanes/ and tests/ (both are one level under build/), so no edit is
needed on move. Run draft as-is:  .venv/bin/python -m pytest lanes/11-tests-draft.py -q

Coverage added over tests/test_detectors.py (4 tests: cosine, cluster collapse,
copy-lag happy path, attack happy path):
  1. chain.py    — storage-key vectors, SCALE compact decode (1- and 2-byte
                   length modes, boundary 63/64), malformed payloads, verify_voter.
  2. snapshot.py — manifest.jsonl append/shape, sha256_12 vs filename vs payload,
                   gzip round-trip, load ordering, take_all error isolation,
                   data_dir env override. All fetchers monkeypatched: no network.
  3. report.py   — verdict thresholds incl. boundaries, markdown sections/tables/
                   caps/fallback lines, HTML escaping, analysis_json shape.
  4. edges       — 1 voter, 0 voters, empty/None entries, zero weights, zero stake,
                   share-fallback rules, duplicate uids, cluster transitivity,
                   staleness tempo=None/0, attack caps.
  5. mechid      — code is currently mech-blind: no module reads neuron `mechid`
                   or subnet `mechanism_count` (verified: all 12 live snapshots
                   are mechid=0 / mechanism_count=1, SN3 has exactly 1 voter).
                   Tests pin that behaviour + snapshot data fidelity, so a future
                   mechanism_count>1 subnet fails loudly here first.

Conventions: tests PIN current behaviour (regression net). Known quirks are
marked QUIRK. Three PROPOSED behaviour changes are xfail(strict=True): they
document the gap today and force a test update if/when the code is fixed.
"""
import gzip
import hashlib
import json
import math
import struct
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics import chain, client, snapshot
from forensics.attack import (collusion_stake_sweep, consensus_proxy,
                               inject_collusion_boost,
                               inject_collusion_boost_yuma, inject_copy_attack)
from forensics.chain import decode_weights_value, verify_voter, weights_storage_key
from forensics.detectors import (
    analyze_snapshot, copy_lag, cosine, effective_independent_voters,
    emission_concentration, jaccard_support, pairwise_similarity,
    similarity_clusters, stake_concentration, staleness, voter_vectors,
)
from forensics.report import DISCLAIMER, analysis_json, render_html, render_markdown, verdict_line


# --------------------------------------------------------------------------- #
# Fixtures / builders (same shape as tests/test_detectors.py:weights)
# --------------------------------------------------------------------------- #
def weights(voters):
    """voters: [(uid, stake, {miner_uid: share}), ...]"""
    return {"voters": [{"uid": u, "stake": s, "last_update": 10,
                        "entries": [{"uid": m, "share": x} for m, x in vec.items()]}
                       for u, s, vec in voters]}


def record(voters, neurons=((0, 0.6), (1, 0.4)), netuid=99, name="TestNet",
           block=12345, tempo=360):
    return {"netuid": netuid, "subnet_name": name, "block": block,
            "captured_at": "2026-12-08T00:00:00+00:00", "tempo": tempo,
            "metagraph": {"subnet": {"tempo": tempo, "mechanism_count": 1},
                          "neurons": [{"uid": u, "mechid": 0, "incentive": i}
                                      for u, i in neurons]},
            "weights": weights(voters)}


# =========================================================================== #
# 1. chain.py — storage key + SCALE decode
# =========================================================================== #
def test_storage_key_known_vector():
    # twox128("SubtensorModule") ++ twox128("Weights") ++ netuid u16 LE ++ uid u16 LE
    assert weights_storage_key(64, 1) == (
        "0x658faa385070e074c85bf6b568cf0555"
        "a1e7036061f484bc3048a64b64e35ec4" "4000" "0100")
    assert len(weights_storage_key(64, 1)) == 2 + 2 * (16 + 16 + 2 + 2)


def test_storage_key_matches_yuma_storage_key():
    # chain.weights_storage_key must be exactly yuma.storage_key("Weights")
    # (pallet prefix + twox128("Weights") + netuid Identity) with the uid
    # appended Identity (raw u16 LE). The two modules compute the prefix
    # independently (hardcoded hex vs live twox128) — a drift here would
    # silently read the wrong storage map.
    from forensics.yuma import storage_key as yuma_storage_key
    for netuid, uid in [(64, 1), (256, 65535), (18, 207)]:
        assert weights_storage_key(netuid, uid) == (
            "0x" + yuma_storage_key("Weights", netuid, "Identity")[2:]
            + struct.pack("<H", uid).hex())
    # Netuid 0 (root) is refused by the M1 validator, not keyed: the audit
    # prescribes 0 < netuid <= 65535 at weights_storage_key.
    with pytest.raises(ValueError):
        weights_storage_key(0, 0)


def test_storage_key_is_little_endian_and_field_ordered():
    # 256 = 0x0100 -> LE bytes 00 01; swapping netuid/uid must change the key.
    assert weights_storage_key(256, 1).endswith("00010100")
    assert weights_storage_key(1, 256).endswith("01000001")
    assert weights_storage_key(256, 1) != weights_storage_key(1, 256)
    assert weights_storage_key(1, 1).endswith("01000100")
    assert weights_storage_key(65535, 65535).endswith("ffffffff")


@pytest.mark.parametrize("netuid,uid", [(65536, 1), (1, 65536), (-1, 1), (1, -1)])
def test_storage_key_out_of_u16_range_raises(netuid, uid):
    # L4: out-of-range netuid/uid raises a clean ValueError, not
    # struct.error from struct.pack.
    with pytest.raises(ValueError):
        weights_storage_key(netuid, uid)


def _encode(pairs):
    """Reference SCALE Vec<(u16, u16)> encoder (compact length, modes 0/1)."""
    n = len(pairs)
    hdr = bytes([n << 2]) if n < 64 else struct.pack("<H", (n << 2) | 1)
    return "0x" + (hdr + b"".join(struct.pack("<HH", *p) for p in pairs)).hex()


@pytest.mark.parametrize("empty", [None, "", "0x", "0x00"])
def test_decode_empty_storage_is_empty_list(empty):
    # state_getStorage returns null for unset keys -> voter set no weights.
    assert decode_weights_value(empty) == []


def test_decode_single_and_typical_entries():
    assert decode_weights_value(_encode([(0, 65535)])) == [(0, 65535)]
    pairs = [(21, 65535), (207, 40576), (255, 1)]
    assert decode_weights_value(_encode(pairs)) == pairs


@pytest.mark.parametrize("n", [1, 15, 63, 64, 65, 200, 256, 1000, 16383])
def test_decode_compact_length_boundary(n):
    # 63 = last 1-byte compact length; 64 = first 2-byte; 16383 = last
    # 2-byte (0xFFFF >> 2). A full 256-neuron weight vector (n=256) must
    # round-trip — that is the realistic maximum.
    pairs = [(i % 256, 1000 + i) for i in range(n)]
    assert decode_weights_value(_encode(pairs)) == pairs


def test_decode_compact_mode_2():
    # Mode 2 (4-byte header) is the first length needing it: n = 16384.
    pairs = [(i % 256, i) for i in range(16384)]
    hdr = struct.pack("<I", (16384 << 2) | 2)
    payload = "0x" + (hdr + b"".join(struct.pack("<HH", *p) for p in pairs)).hex()
    assert decode_weights_value(payload) == pairs
    # A small mode-2 payload decodes too (header form, not length, decides).
    small = "0x" + (struct.pack("<I", (1 << 2) | 2)
                    + struct.pack("<HH", 7, 42)).hex()
    assert decode_weights_value(small) == [(7, 42)]


@pytest.mark.parametrize("mode_byte", [0x03, 0x07, 0x0b, 0x0f])
def test_decode_unsupported_compact_modes_raise(mode_byte):
    # Mode 3 (big-int length) never occurs for a Vec length; the decoder
    # must refuse rather than misparse.
    with pytest.raises(ValueError, match="unsupported compact mode"):
        decode_weights_value("0x" + bytes([mode_byte]).hex() + "00" * 8)


def test_decode_truncated_payload_raises():
    with pytest.raises(ValueError, match="truncated"):
        decode_weights_value("0x" + bytes([10 << 2]).hex() + "0100")


@pytest.mark.parametrize("payload", ["0x01", "0x02"])
def test_decode_truncated_length_header_raises(payload):
    # Mode 1 needs 2 header bytes, mode 2 needs 4; a lone first byte must
    # not be unpacked past the end of the buffer.
    with pytest.raises(ValueError, match="truncated"):
        decode_weights_value(payload)


def test_decode_trailing_bytes_raise():
    # Extra bytes after the declared entries mean corruption/misparse, not
    # a longer vector: refuse instead of silently dropping them.
    with pytest.raises(ValueError, match="trailing"):
        decode_weights_value(_encode([(7, 42)]) + "deadbeef")


def test_decode_odd_length_hex_raises():
    with pytest.raises(ValueError):
        decode_weights_value("0xabc")


def test_decode_without_0x_prefix():
    # Bare hex (no 0x) is accepted — previously it silently stripped the
    # first two hex chars and decoded garbage.
    assert decode_weights_value(_encode([(7, 42)])[2:]) == [(7, 42)]


def test_onchain_weights_passes_key_and_unwraps_result(monkeypatch):
    seen = {}
    monkeypatch.setattr(chain, "_rpc",
                        lambda m, p: seen.update(m=m, p=p) or {"result": _encode([(3, 9)])})
    assert chain.onchain_weights(64, 1) == [(3, 9)]
    assert seen == {"m": "state_getStorage", "p": [weights_storage_key(64, 1)]}
    monkeypatch.setattr(chain, "_rpc", lambda m, p: {"result": None})
    assert chain.onchain_weights(64, 1) == []


def test_verify_voter_exact_match_and_mismatch(monkeypatch):
    monkeypatch.setattr(chain, "onchain_weights", lambda n, u: [(10, 600), (11, 400)])
    voter = {"uid": "5", "entries": [{"uid": 11, "weight": 400}, {"uid": 10, "weight": 600}]}
    out = verify_voter(64, voter)  # order-insensitive, string uid coerced
    assert out == {"netuid": 64, "uid": 5, "chain_entries": 2,
                   "api_entries": 2, "exact_match": True}
    voter["entries"][0]["weight"] = 401
    assert verify_voter(64, voter)["exact_match"] is False


def test_verify_voter_empty_both_sides_and_none_entries(monkeypatch):
    monkeypatch.setattr(chain, "onchain_weights", lambda n, u: [])
    assert verify_voter(3, {"uid": 0, "entries": None})["exact_match"] is True
    assert verify_voter(3, {"uid": 0})["api_entries"] == 0


# --- §1b. RPC retry / envelope / archive paging (R9 chain review) ---
class _FakeResp:
    """Minimal urlopen response: JSON body + headers dict."""
    def __init__(self, payload, headers=None):
        self._payload = payload
        self.headers = headers or {}
    def read(self):
        return json.dumps(self._payload).encode()
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def _http_error(code, headers=None):
    return urllib.error.HTTPError("http://x", code, "err", headers or {}, None)


def _no_sleep(monkeypatch, module):
    """Replace module.time with a stub that records sleeps (never sleeps)."""
    import types
    seen = []
    monkeypatch.setattr(module, "time",
                        types.SimpleNamespace(sleep=lambda s: seen.append(s)))
    return seen


def test_rpc_error_envelope_raises_not_silent_empty(monkeypatch):
    # An error envelope used to flow into callers as "no result":
    # onchain_weights silently returned [] (looks like "no weights set").
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: _FakeResp(
                            {"jsonrpc": "2.0", "error": {"code": -32602,
                             "message": "Invalid params"}, "id": 1}))
    with pytest.raises(RuntimeError, match="error"):
        chain._rpc("state_getStorage", ["0x00"])
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: _FakeResp({"jsonrpc": "2.0", "id": 1}))
    with pytest.raises(RuntimeError, match="no result"):
        chain._rpc("state_getStorage", ["0x00"])


def test_rpc_internal_error_envelope_retried_but_bad_params_fails_fast(monkeypatch):
    # -32603 (internal error, e.g. archive 'Request timeout' under load)
    # is transient and retried; -32602 (invalid params) is permanent.
    _no_sleep(monkeypatch, chain)
    calls = {"n": 0}

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            return _FakeResp({"jsonrpc": "2.0", "error": {"code": -32603,
                              "message": "Internal error",
                              "data": "Request timeout"}, "id": 1})
        return _FakeResp({"result": "0x"})
    monkeypatch.setattr(urllib.request, "urlopen", flaky)
    assert chain._rpc("state_getStorage", ["0x00"]) == {"result": "0x"}
    assert calls["n"] == 3

    calls["n"] = 0
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: _FakeResp(
                            {"jsonrpc": "2.0", "error": {"code": -32602,
                             "message": "Invalid params"}, "id": 1}))
    with pytest.raises(RuntimeError, match="error"):
        chain._rpc("state_getStorage", ["0x00"])


def test_rpc_429_honours_retry_after_and_survives_garbage(monkeypatch):
    sleeps = _no_sleep(monkeypatch, chain)
    calls = {"n": 0}

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(429, {"Retry-After": "5"})
        return _FakeResp({"result": "0x"})
    monkeypatch.setattr(urllib.request, "urlopen", flaky)
    assert chain._rpc("state_getStorage", ["0x00"]) == {"result": "0x"}
    assert sleeps == [5] and calls["n"] == 2

    # HTTP-date Retry-After must not crash int(): fall back to 30s.
    sleeps.clear(); calls["n"] = 0
    def flaky_date(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
        return _FakeResp({"result": "0x"})
    monkeypatch.setattr(urllib.request, "urlopen", flaky_date)
    assert chain._rpc("state_getStorage", ["0x00"]) == {"result": "0x"}
    assert sleeps == [30]

    # Absurd Retry-After clamps at 120s (never an unbounded sleep).
    sleeps.clear(); calls["n"] = 0
    def flaky_huge(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(429, {"Retry-After": "600"})
        return _FakeResp({"result": "0x"})
    monkeypatch.setattr(urllib.request, "urlopen", flaky_huge)
    assert chain._rpc("state_getStorage", ["0x00"]) == {"result": "0x"}
    assert sleeps == [120]


def test_rpc_503_retried_then_succeeds_and_400_fails_fast(monkeypatch):
    _no_sleep(monkeypatch, chain)
    calls = {"n": 0}

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(503)
        return _FakeResp({"result": "0x"})
    monkeypatch.setattr(urllib.request, "urlopen", flaky)
    assert chain._rpc("state_getStorage", ["0x00"]) == {"result": "0x"}
    assert calls["n"] == 2

    calls["n"] = 0
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: (_ for _ in ()).throw(_http_error(400)))
    with pytest.raises(RuntimeError, match="HTTP 400"):
        chain._rpc("state_getStorage", ["0x00"])


def test_block_hash_null_result_raises(monkeypatch):
    # Archive returns HTTP 200 {"result": null} for blocks it does not
    # serve (it lags chain head by hours). Must fail loudly here, not pass
    # null downstream where it used to die as KeyError: 'result'.
    monkeypatch.setattr(chain, "_rpc_at", lambda u, m, p, retries=4: {"result": None})
    with pytest.raises(RuntimeError, match="has no block 123"):
        chain.block_hash(123)


def test_historical_weights_pages_beyond_1000_keys(monkeypatch):
    # A subnet with >1000 weight-setting voters used to be silently
    # truncated to the first getKeysPaged page. Fake 1002 keys over 2
    # pages and assert all are fetched, chunked <= 24 per queryStorageAt.
    _no_sleep(monkeypatch, chain)
    n_keys = 1002
    all_keys = ["0x" + (chain.WEIGHTS_PREFIX + struct.pack("<H", 64)
                        + struct.pack("<H", uid)).hex() for uid in range(n_keys)]
    seen_pages, seen_chunks = [], []

    def fake_rpc_at(url, method, params, retries=4):
        if method == "chain_getBlockHash":
            return {"result": "0x" + "ab" * 32}
        if method == "state_getKeysPaged":
            prefix, count, start, h = params
            assert count == 1000
            idx = all_keys.index(start) + 1 if start else 0
            page = all_keys[idx:idx + count]
            seen_pages.append((start, len(page)))
            return {"result": page}
        if method == "state_queryStorageAt":
            chunk, h = params
            seen_chunks.append(len(chunk))
            return {"result": [{"block": h, "changes": [[k, _encode([(0, 100)])]
                                                         for k in chunk]}]}
        raise AssertionError(method)
    monkeypatch.setattr(chain, "_rpc_at", fake_rpc_at)
    out = chain.historical_weights(64, 9676284)
    assert sorted(out) == list(range(n_keys))
    assert all(v == [(0, 100)] for v in out.values())
    assert len(seen_pages) == 2 and seen_pages[0][1] == 1000 and seen_pages[1][1] == 2
    assert seen_pages[1][0] == all_keys[999]  # start_key = last key, exclusive
    assert seen_chunks and max(seen_chunks) <= 24


def test_get_json_429_date_retry_after_falls_back_and_503_retried(monkeypatch):
    sleeps = _no_sleep(monkeypatch, client)
    calls = {"n": 0}

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
        if calls["n"] == 2:
            raise _http_error(503)
        return _FakeResp({"ok": True})
    monkeypatch.setattr(urllib.request, "urlopen", flaky)
    assert client._get_json("http://x") == {"ok": True}
    assert sleeps == [30, 4]  # 429 fallback 30s, then 503 backoff 2*(1+1)
    assert calls["n"] == 3


def test_subtensor_block_retries_transient_failure(monkeypatch):
    _no_sleep(monkeypatch, client)
    calls = {"n": 0}

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.URLError("proxy reset")
        return _FakeResp({"result": {"number": "0x940000"}})
    monkeypatch.setattr(urllib.request, "urlopen", flaky)
    assert client.subtensor_block() == 0x940000
    assert calls["n"] == 2


# =========================================================================== #
# 2. snapshot.py — manifest, round-trip, loading (no network: fetchers faked)
# =========================================================================== #
FAKE_META = {"subnet": {"name": "FakeNet", "tempo": 360, "mechanism_count": 1},
             "count": 3,
             "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.5, "updated_at_block": 111},
                         {"uid": 1, "mechid": 1, "incentive": 0.5, "updated_at_block": 111}]}
FAKE_WEIGHTS = {"count": 1,
                "voters": [{"uid": 0, "stake": 100.0, "last_update": 5,
                            "updated_at_block": 222,
                            "entries": [{"uid": 1, "weight": 65535, "share": 1.0}]}]}


@pytest.fixture
def fake_fetch(monkeypatch):
    monkeypatch.setattr(snapshot, "fetch_metagraph", lambda n: json.loads(json.dumps(FAKE_META)))
    monkeypatch.setattr(snapshot, "fetch_weights", lambda n: json.loads(json.dumps(FAKE_WEIGHTS)))


def test_data_dir_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("FORENSICS_DATA", str(tmp_path / "elsewhere"))
    assert snapshot.data_dir() == tmp_path / "elsewhere"
    monkeypatch.delenv("FORENSICS_DATA")
    assert snapshot.data_dir().name == "data"  # build/data next to src/


def test_block_of_prefers_voters_then_neurons_skips_falsy():
    assert snapshot._block_of(FAKE_META, FAKE_WEIGHTS) == 222  # voter row wins
    assert snapshot._block_of(FAKE_META, {"voters": [{"updated_at_block": 0}]}) == 111
    assert snapshot._block_of({"neurons": [{"updated_at_block": None}]}, {}) is None
    assert snapshot._block_of({}, {}) is None


def test_take_snapshot_writes_gzip_and_manifest_entry(fake_fetch, tmp_path):
    entry = snapshot.take_snapshot(64, root=tmp_path)
    path = tmp_path / entry["file"]
    assert entry["file"].startswith("snapshots/sn64/")
    assert path.exists() and entry["bytes"] == path.stat().st_size
    payload = gzip.decompress(path.read_bytes())
    # sha256_12 is over the uncompressed payload and is embedded in the filename.
    assert entry["sha256_12"] == hashlib.sha256(payload).hexdigest()[:12]
    assert entry["sha256_12"] in path.name and "-b222-" in path.name
    rec = json.loads(payload)
    assert (rec["netuid"], rec["subnet_name"], rec["tempo"], rec["block"]) == (64, "FakeNet", 360, 222)
    assert rec["neurons"] == 3 and rec["voters"] == 1  # API count fields, not len(rows)
    lines = (tmp_path / "manifest.jsonl").read_text().splitlines()
    assert len(lines) == 1 and json.loads(lines[0]) == entry


def test_take_snapshot_appends_manifest_and_is_file_idempotent(fake_fetch, tmp_path):
    first = snapshot.take_snapshot(64, root=tmp_path)
    second = snapshot.take_snapshot(64, root=tmp_path)
    lines = (tmp_path / "manifest.jsonl").read_text().splitlines()
    assert len(lines) == 2  # manifest is append-only, duplicates included (pin)
    if first["file"] == second["file"]:  # same second + same payload
        assert len(list((tmp_path / "snapshots/sn64").glob("*.json.gz"))) == 1


def test_take_snapshot_unknown_block_still_writes(fake_fetch, tmp_path, monkeypatch):
    monkeypatch.setattr(snapshot, "fetch_metagraph",
                        lambda n: {"subnet": {}, "count": 0, "neurons": []})
    monkeypatch.setattr(snapshot, "fetch_weights", lambda n: {"count": 0, "voters": []})
    entry = snapshot.take_snapshot(7, root=tmp_path)
    assert entry["block"] is None and "-bNone-" in entry["file"]  # QUIRK (pin)


def test_load_snapshots_missing_dir_and_ordering(tmp_path):
    assert snapshot.load_snapshots(64, root=tmp_path) == []
    d = tmp_path / "snapshots/sn64"; d.mkdir(parents=True)
    for name, blk, cap in [("c.json.gz", 300, "2026-01-03"), ("a.json.gz", 100, "2026-01-02"),
                           ("b.json.gz", 100, "2026-01-01")]:
        with gzip.open(d / name, "wt") as f:
            json.dump({"block": blk, "captured_at": cap}, f)
    (d / "notes.txt").write_text("ignored")
    got = [(r["block"], r["captured_at"]) for r in snapshot.load_snapshots(64, root=tmp_path)]
    assert got == [(100, "2026-01-01"), (100, "2026-01-02"), (300, "2026-01-03")]


def test_load_snapshots_skips_corrupt_file(tmp_path):
    # One corrupt file must not break the subnet series (fixed by a parallel
    # lane during drafting; originally this raised and killed the whole load).
    d = tmp_path / "snapshots/sn64"; d.mkdir(parents=True)
    (d / "bad.json.gz").write_bytes(b"not gzip")
    with gzip.open(d / "good.json.gz", "wt") as f:
        json.dump({"block": 5, "captured_at": "2026-01-01"}, f)
    assert [r["block"] for r in snapshot.load_snapshots(64, root=tmp_path)] == [5]


def test_take_all_isolates_per_subnet_errors(monkeypatch, tmp_path):
    # take_all appends error rows to data_dir()/manifest.jsonl — isolate it,
    # or the test pollutes the real snapshot manifest (it did, once).
    monkeypatch.setenv("FORENSICS_DATA", str(tmp_path))
    def flaky(n):
        if n == 4:
            raise RuntimeError("boom")
        return {"netuid": n}
    monkeypatch.setattr(snapshot, "take_snapshot", flaky)
    out = snapshot.take_all([64, 4, 1], pause_s=0)
    assert out[0] == {"netuid": 64} and out[2] == {"netuid": 1}
    assert out[1]["netuid"] == 4 and out[1]["error"] == "RuntimeError: boom"
    assert out[1]["captured_at"]  # error rows are timestamped + manifest-logged
    logged = [json.loads(ln) for ln in (tmp_path / "manifest.jsonl").read_text().splitlines()]
    assert logged == [out[1]]


def test_snapshot_roundtrip_preserves_mechid_verbatim(fake_fetch, tmp_path):
    # Data fidelity for future mech-aware detectors: mechid rows survive as-is.
    snapshot.take_snapshot(64, root=tmp_path)
    rec = snapshot.load_snapshots(64, root=tmp_path)[0]
    assert [n["mechid"] for n in rec["metagraph"]["neurons"]] == [0, 1]
    assert rec["metagraph"]["subnet"]["mechanism_count"] == 1


# =========================================================================== #
# 3. report.py — verdict, markdown, HTML, JSON
# =========================================================================== #
@pytest.mark.parametrize("voters,eff,word", [
    (0, 0.0, "Single voter"), (1, 1.0, "Single voter"),
    (10, 3.49, "LOW"), (10, 3.5, "MODERATE"),      # 0.35 boundary -> MODERATE
    (10, 6.49, "MODERATE"), (10, 6.5, "HEALTHY"),  # 0.65 boundary -> HEALTHY
    (2, 2.0, "HEALTHY"),
])
def test_verdict_line_thresholds(voters, eff, word):
    a = {"effective": {"voters": voters, "effective_voters": eff}}
    assert word in verdict_line(a)


RICH = record([(1, 1000, {10: .6, 11: .4}), (2, 500, {10: .6, 11: .4}),
               (3, 100, {12: 1.0})])


def test_markdown_full_report_sections():
    md = render_markdown(RICH, analyze_snapshot(RICH))
    assert md.startswith("# Incentive Forensics — SN99 TestNet\n")
    assert f"> {DISCLAIMER}" in md  # signals-not-accusations framing is mandatory
    assert "Block **12345**" in md and "3 weight-setting validators" in md
    assert "| 1, 2 | 2 | 93.8% |" in md            # cluster table (1500/1600)
    assert "| 1 | 2 | 1.0000 | 1.000 |" in md      # top pair row
    assert "1/3 pairs ≥0.99 cosine" in md
    assert "Copy attack" in md and "Collusion boost" in md
    assert "Copy-lag signals" not in md             # single snapshot: no section
    assert "forensics.chain.verify_voter" in md and md.endswith("\n")


def test_markdown_fallback_lines_when_nothing_flagged():
    rec = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])
    md = render_markdown(rec, analyze_snapshot(rec))
    assert "No multi-validator cluster at ≥0.99 cosine" in md
    assert "All voters updated within the current epoch window." in md


def test_markdown_stale_and_copy_lag_tables():
    prev = record([(1, 100, {10: .9, 11: .1}), (2, 50, {12: .9, 13: .1})], block=1)
    cur = record([(1, 100, {10: .5, 11: .5}), (2, 50, {10: .9, 11: .1})], block=2)
    cur["weights"]["voters"][1]["last_update"] = 720  # exactly 2 epochs at tempo 360
    md = render_markdown(cur, analyze_snapshot(cur, [prev, cur]))
    assert "| 2 | 2.00 | 50 |" in md
    assert "## Copy-lag v1 (superseded — see v2)" in md
    assert "| 2 | 1 | 1.0000 |" in md


def test_markdown_top_pairs_capped_at_8():
    voters = [(i, 100, {10: 1.0}) for i in range(6)]  # 15 pairs, all identical
    md = render_markdown(record(voters), analyze_snapshot(record(voters)))
    pair_rows = [ln for ln in md.splitlines()
                 if ln.startswith("| ") and ln.count("|") == 5 and "Cosine" not in ln]
    assert len(pair_rows) == 8


def test_one_voter_report():
    # Real case: SN3 snapshot of 8 Dec 2026 has exactly 1 voter.
    rec = record([(1, 100, {10: 1.0})])
    a = analyze_snapshot(rec)
    assert a["pairs_total"] == 0 and a["effective"]["effective_voters"] == 1.0
    md = render_markdown(rec, a)
    assert "Single voter — no independent validation signal" in md
    assert "0/0 pairs ≥0.99" in md
    assert "Copy attack" not in md and "Collusion boost" not in md  # error path
    assert "## Attack injection" in md  # header/proxy note still rendered (pin)


def test_zero_voter_report_renders_without_crash():
    rec = record([], neurons=(), name=None, block=None, tempo=None)
    md = render_markdown(rec, analyze_snapshot(rec))
    assert md.startswith("# Incentive Forensics — SN99\n")  # no "None" in title
    assert "0 weight-setting validators" in md


@pytest.mark.xfail(strict=True, reason="PROPOSED: 0 voters should not read "
                   "'Single voter'; stake total should not render as 1 α")
def test_zero_voter_report_wording():
    rec = record([], neurons=())
    md = render_markdown(rec, analyze_snapshot(rec))
    assert "Single voter" not in md and "of 1 α" not in md


def test_html_escapes_subnet_name():
    rec = record([(1, 100, {10: 1.0}), (2, 50, {11: 1.0})],
                 name='<script>alert(1)</script> & "Co"')
    html = render_html(rec, analyze_snapshot(rec))
    assert html.startswith("<!doctype html>")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html and "&amp;" in html
    assert "Signals, not accusations" in html
    assert "<table>" in html and "effective voters" in html
    assert html.rstrip().endswith("</html>")


def test_analysis_json_shape_and_tuple_serialisation():
    out = json.loads(analysis_json(RICH, analyze_snapshot(RICH)))
    assert set(out) == {"analysis", "copy_attack", "collusion_stake_sweep"}
    assert out["analysis"]["netuid"] == 99
    assert out["copy_attack"]["leader"] == 1
    assert isinstance(out["copy_attack"]["top_before"][0], list)  # tuple -> JSON list


# =========================================================================== #
# 4. Edges — empty weights, 1 voter, zero stake, duplicates, transitivity
# =========================================================================== #
@pytest.mark.parametrize("w", [{}, {"voters": []}, {"voters": None}])
def test_empty_weights_everywhere(w):
    assert voter_vectors(w) == {} and pairwise_similarity(w) == []
    assert similarity_clusters(w) == []
    eff = effective_independent_voters(w)
    assert eff == {"voters": 0, "clusters": 0, "effective_voters": 0.0,
                   "cluster_hhi": 0, "largest_cluster_stake_share": 0.0,
                   "effective_stake_only": 0.0, "effective_soft": 0.0}
    assert stake_concentration(w)["top1_share"] == 0
    assert stake_concentration(w)["total_stake"] == 1.0  # QUIRK: `or 1.0` guard
    assert staleness(w, 360) == [] and consensus_proxy(w) == {}


def test_one_voter_detectors():
    w = weights([(7, 250, {10: .7, 11: .3})])
    eff = effective_independent_voters(w)
    assert eff["voters"] == eff["clusters"] == 1 and eff["effective_voters"] == 1.0
    assert eff["largest_cluster_stake_share"] == 1.0
    assert pairwise_similarity(w) == []
    assert stake_concentration(w)["top1_share"] == 1.0
    assert copy_lag([{"weights": w}]) == []
    assert inject_copy_attack({"weights": w}, 3) == {"error": "need >=2 active voters"}
    boost = inject_collusion_boost({"weights": w}, 10, 3)  # colluders capped at 1
    assert boost["colluders"] == [7] and boost["proxy_target_share_after"] == 1.0


@pytest.mark.parametrize("entries", [[], None])
def test_empty_entries_voter_is_not_identical_to_another_empty(entries):
    # Two voters with no weights must NOT cluster as "copying" each other.
    w = {"voters": [{"uid": 1, "stake": 100, "entries": entries},
                    {"uid": 2, "stake": 100, "entries": entries}]}
    assert voter_vectors(w) == {1: {}, 2: {}}
    assert pairwise_similarity(w)[0]["cosine"] == 0.0
    assert effective_independent_voters(w)["clusters"] == 2


def test_zero_weights_and_zero_shares():
    w = {"voters": [{"uid": 1, "stake": 100,
                     "entries": [{"uid": 9, "weight": 0, "share": 0}]}]}
    assert voter_vectors(w) == {1: {9: 0.0}}
    assert cosine({9: 0.0}, {9: 1.0}) == 0.0
    assert jaccard_support({9: 0.0}, {9: 0.0}) == 0.0  # zero = not in support
    assert jaccard_support({}, {}) == 0.0


def test_share_fallback_to_raw_weights_only_when_all_shares_zero():
    raw = {"voters": [{"uid": 1, "entries": [{"uid": 9, "weight": 300, "share": 0},
                                             {"uid": 8, "weight": 100}]}]}
    assert voter_vectors(raw) == {1: {9: 0.75, 8: 0.25}}
    partial = {"voters": [{"uid": 1, "entries": [{"uid": 9, "weight": 300, "share": 0.25},
                                                 {"uid": 8, "weight": 100}]}]}
    # QUIRK (pin): one positive share blocks the fallback; missing share = 0.0.
    assert voter_vectors(partial) == {1: {9: 0.25, 8: 0.0}}


def test_duplicate_miner_and_voter_uids_last_wins():
    w = {"voters": [{"uid": 1, "stake": 100, "entries": [{"uid": 9, "share": .3},
                                                          {"uid": 9, "share": .7}]},
                    {"uid": 1, "stake": 999, "entries": [{"uid": 8, "share": 1.0}]}]}
    assert voter_vectors(w) == {1: {8: 1.0}}  # QUIRK (pin): silent overwrite
    assert pairwise_similarity(w) == []


def test_zero_stake_voters_effective_is_zero():
    w = weights([(1, 0, {10: 1.0}), (2, 0, {11: 1.0})])
    eff = effective_independent_voters(w)
    # QUIRK (pin): 2 real voters but stake shares all 0 -> effective 0.0,
    # which verdict_line would call LOW diversity. Flag before trusting on
    # a subnet whose API stake field is missing/zero.
    assert eff["voters"] == 2 and eff["effective_voters"] == 0.0
    assert consensus_proxy(w) == {10: 0.0, 11: 0.0}


def test_cluster_transitivity_via_union_find():
    # A~B and B~C at >=0.99 but A not~ C: still one cluster (chaining).
    def vec(deg):
        r = math.radians(deg)
        return {10: math.cos(r), 11: math.sin(r)}
    assert cosine(vec(0), vec(7)) >= 0.99 > cosine(vec(0), vec(14))
    w = weights([(1, 100, vec(0)), (2, 100, vec(7)), (3, 100, vec(14))])
    clusters = similarity_clusters(w, 0.99, tv_max=1.0)  # chaining under cosine-only
    assert len(clusters) == 1 and clusters[0]["members"] == [1, 2, 3]
    assert len(similarity_clusters(w, 0.999)) == 3  # threshold is honoured


def test_pairwise_sorted_desc_with_stakes():
    w = weights([(1, 300, {10: 1.0}), (2, 200, {10: 1.0}), (3, 100, {11: 1.0})])
    rows = pairwise_similarity(w)
    assert [(r["a"], r["b"]) for r in rows] == [(1, 2), (1, 3), (2, 3)]
    assert rows[0]["cosine"] == 1.0 and rows[0]["stake_a"] == 300.0
    assert rows[1]["cosine"] == 0.0 and rows[1]["jaccard"] == 0.0


@pytest.mark.parametrize("tempo", [None, 0])
def test_staleness_without_tempo(tempo):
    rows = staleness(weights([(1, 100, {10: 1.0})]), tempo)
    assert rows[0]["epochs_since_update"] is None  # no ZeroDivisionError


def test_staleness_ordering_and_missing_last_update():
    w = {"voters": [{"uid": 1, "stake": 1, "last_update": None, "entries": []},
                    {"uid": 2, "stake": 1, "last_update": 720, "entries": []},
                    {"uid": 3, "stake": 1, "last_update": 360, "entries": []}]}
    rows = staleness(w, 360)
    assert [r["uid"] for r in rows] == [2, 3, 1]  # stalest first, unknown last
    assert rows[1]["epochs_since_update"] == 1.0  # report flags >= 1 epoch


def test_concentration_known_values_and_oversized_topn():
    em = emission_concentration({"neurons": [{"incentive": x}
                                             for x in (0.5, 0.3, 0.2, 0.0)]})
    assert em["neurons"] == 4 and em["zero_incentive"] == 1
    assert em["top1_share"] == pytest.approx(0.5)
    assert em["top10_share"] == pytest.approx(1.0)  # top10 of 4 neurons
    assert emission_concentration({"neurons": []})["top1_share"] == 0
    st = stake_concentration(weights([(1, 60, {10: 1.0}), (2, 40, {11: 1.0})]))
    assert st["top3_share"] == 1.0 and st["hhi"] == pytest.approx(0.52)


def test_copy_lag_needs_two_snapshots_and_known_uid():
    prev = {"weights": weights([(1, 100, {10: 1.0})])}
    cur = {"weights": weights([(2, 100, {10: 1.0})])}  # uid 2 is new: skipped
    assert copy_lag([]) == [] and copy_lag([prev]) == []
    assert copy_lag([prev, cur]) == []
    same = {"weights": weights([(1, 100, {10: 1.0}), (2, 100, {10: 1.0})])}
    assert copy_lag([same, same]) == []  # matching own prev is not copy-lag


def test_attack_caps_and_zero_copiers():
    rec = record([(1, 1000, {10: 1.0}), (2, 100, {11: 1.0}), (3, 100, {12: 1.0})])
    atk = inject_copy_attack(rec, copiers=99)  # capped at voters-1
    assert sorted(atk["copiers"]) == [2, 3]
    atk0 = inject_copy_attack(rec, copiers=0)
    assert atk0["copiers"] == [] and atk0["consensus_cosine_before_after"] == 1.0
    boost = inject_collusion_boost(rec, 10, colluders=99)  # capped at all voters
    assert sorted(boost["colluders"]) == [1, 2, 3]
    assert boost["proxy_target_share_after"] == 1.0


def _voter(uid, stake, vec, last_update=10):
    return {"uid": uid, "stake": stake, "last_update": last_update,
            "entries": [{"uid": m, "share": x} for m, x in vec.items()]}


def test_attack_negative_counts_clamped_to_zero():
    # R8 bug: sorted(...)[:-1] selected almost every voter instead of none.
    rec = record([(1, 1000, {10: 1.0}), (2, 100, {11: 1.0}), (3, 100, {12: 1.0})])
    assert inject_copy_attack(rec, copiers=-1)["copiers"] == []
    assert inject_collusion_boost(rec, 10, colluders=-1)["colluders"] == []
    assert inject_collusion_boost_yuma(rec, 10, colluders=-1)["colluders"] == []
    assert inject_copy_attack(rec, copiers=-99)["consensus_cosine_before_after"] == 1.0


def test_attack_zero_voter_boost_cosine_is_one():
    # R8: two identical empty consensuses are identical, not maximally
    # dissimilar (detectors.cosine returns 0.0 for empty inputs).
    rec = {"weights": {"voters": []}}
    boost = inject_collusion_boost(rec, 10, 3)
    assert boost["colluders"] == [] and boost["consensus_cosine_before_after"] == 1.0
    assert boost["proxy_target_share_before"] == boost["proxy_target_share_after"] == 0.0
    yuma = inject_collusion_boost_yuma(rec, 10, 3)
    assert yuma["yuma_target_share_before"] == yuma["yuma_target_share_after"] == 0.0


def test_attack_zombie_colluders_excluded_and_no_threshold_inversion():
    # R8: a zombie holding 100/150 = 67% of total stake must neither be
    # picked as a colluder nor inflate Yuma's kappa threshold. The 3 active
    # voters hold 100% of ACTIVE stake: all-in on an absent target, real
    # Yuma must report incentive 1.0 (all-voter Yuma reported 0.0).
    voters = [_voter(1, 40.0, {10: 1.0}), _voter(2, 5.0, {10: 1.0}),
              _voter(3, 5.0, {10: 1.0}),
              _voter(4, 100.0, {10: 1.0}, last_update=999999)]
    rec = {"weights": {"voters": voters}, "tempo": 360}
    yuma = inject_collusion_boost_yuma(rec, 99, 3)
    assert sorted(yuma["colluders"]) == [1, 2, 3] and 4 not in yuma["colluders"]
    assert yuma["colluder_stake_share_active"] == pytest.approx(1.0)
    assert yuma["yuma_target_share_before"] == 0.0 and yuma["yuma_target_share_after"] == 1.0
    assert yuma["zombie_stake_share"] == pytest.approx(100 / 150)
    assert yuma["n_voters_active"] == 3 and yuma["n_voters_total"] == 4
    proxy = inject_collusion_boost(rec, 99, 3)
    assert sorted(proxy["colluders"]) == [1, 2, 3]
    assert proxy["proxy_target_share_after"] == pytest.approx(50 / 150)


def test_attack_zombie_copiers_excluded():
    # The smallest voters are zombies: the copy scenario must pick the
    # smallest ACTIVE copier instead of staging zombie theatre.
    voters = [_voter(1, 1000.0, {10: 1.0}),
              _voter(2, 1.0, {11: 1.0}, last_update=999999),
              _voter(3, 2.0, {12: 1.0}, last_update=999999),
              _voter(4, 100.0, {11: 1.0})]
    rec = {"weights": {"voters": voters}, "tempo": 360}
    atk = inject_copy_attack(rec, 2)
    assert atk["leader"] == 1 and atk["copiers"] == [4]
    assert atk["n_voters_active"] == 2 and atk["n_voters_total"] == 4


def test_attack_copy_reports_precopy_similarity_and_vtrust():
    # Divergent copier: pre-copy cosine 0 / TV 1, vtrust 0 -> 1 on copying
    # the leader — the consensus move stays ~0 (copier holds 9% of stake)
    # while the vtrust channel shows the real copying incentive.
    voters = [_voter(1, 1000.0, {10: 1.0}), _voter(4, 100.0, {11: 1.0})]
    rec = {"weights": {"voters": voters}, "tempo": 360}
    atk = inject_copy_attack(rec, 1)
    assert atk["copiers"] == [4]
    assert atk["leader_copier_cosine_min"] == 0.0
    assert atk["leader_copier_cosine_mean"] == 0.0
    assert atk["leader_copier_tv_max"] == 1.0
    assert atk["copier_vtrust_before"] == {4: 0.0}
    assert atk["copier_vtrust_after"] == {4: 1.0}
    assert atk["copier_vtrust_mean_change"] == 1.0
    assert atk["consensus_cosine_before_after"] < 1.0


def test_attack_copy_identical_vectors_flagged_vacuous():
    # Copiers already run the leader's vector: similarity fields must say so
    # in-output instead of letting cosine-before/after 1.0 speak alone.
    rec = record([(1, 1000, {10: 1.0}), (2, 100, {10: 1.0}), (3, 100, {10: 1.0})])
    atk = inject_copy_attack(rec, 2)
    assert atk["leader_copier_cosine_min"] == 1.0
    assert atk["leader_copier_tv_max"] == 0.0
    assert atk["copier_vtrust_mean_change"] == 0.0
    assert atk["consensus_cosine_before_after"] == 1.0


def test_attack_yuma_kappa_crossing_zero_target():
    # R8: 10 equal voters all on miner 10; target 99 is zero-consensus.
    # Below kappa the Yuma incentive is EXACTLY 0; at exactly kappa (5/10)
    # the median ties and incentive is 0.5; above kappa it is 1.0.
    voters = [(i, 100.0, {10: 1.0}) for i in range(1, 11)]
    rec = record(voters)
    assert inject_collusion_boost_yuma(rec, 99, 4)["yuma_target_share_after"] == 0.0
    assert inject_collusion_boost_yuma(rec, 99, 5)["yuma_target_share_after"] == 0.5
    assert inject_collusion_boost_yuma(rec, 99, 6)["yuma_target_share_after"] == 1.0
    # ...while the proxy credits the colluders' full share at every level.
    assert inject_collusion_boost(rec, 99, 4)["proxy_target_share_after"] == pytest.approx(0.4)


def test_attack_yuma_top_target_moves_below_kappa():
    # R8: an already-supported target moves at ANY colluder share — no 51%
    # threshold — because clipped rank still counts. 1 small colluder (10%
    # of stake) moves Yuma incentive 0.600 -> 0.625, damped vs proxy 0.64.
    rec = record([(1, 900.0, {10: 0.6, 11: 0.4}), (2, 100.0, {10: 0.6, 11: 0.4})])
    yuma = inject_collusion_boost_yuma(rec, 10, 1)
    assert yuma["yuma_target_share_before"] == pytest.approx(0.6)
    assert yuma["yuma_target_share_after"] == pytest.approx(0.625)
    proxy = inject_collusion_boost(rec, 10, 1)
    assert proxy["proxy_target_share_after"] == pytest.approx(0.64)
    assert 0.0 < yuma["yuma_target_share_after"] - yuma["yuma_target_share_before"] \
        < proxy["proxy_target_share_after"] - proxy["proxy_target_share_before"]


def test_collusion_stake_sweep_shape_and_crossing():
    # Greedy smallest-first overshoots discretely (1% asked -> 10% achieved
    # on equal stakes); Yuma stays 0 until the 51% row (achieved 60%).
    voters = [(i, 100.0, {10: 1.0}) for i in range(1, 11)]
    rec = record(voters)
    sweep = collusion_stake_sweep(rec, 99)
    assert sweep["target_uid"] == 99 and sweep["kappa"] == 0.5
    assert [r["target_share"] for r in sweep["rows"]] == [0.01, 0.05, 0.10, 0.25, 0.40, 0.51]
    assert [r["achieved_share_active"] for r in sweep["rows"]] == [
        pytest.approx(x) for x in (0.10, 0.10, 0.10, 0.30, 0.40, 0.60)]
    assert [r["yuma_move"] for r in sweep["rows"][:5]] == [0.0] * 5
    assert sweep["rows"][5]["yuma_move"] == pytest.approx(1.0)
    assert sweep["rows"][5]["proxy_move"] == pytest.approx(0.6)
    # Below kappa the proxy overstates (Yuma 0 < proxy); ABOVE kappa Yuma
    # can EXCEED the proxy — a >kappa bloc zeroes every other miner's
    # consensus, so incentive jumps to 1.0 while the mean only credits 60%.
    assert all(r["yuma_move"] <= r["proxy_move"] for r in sweep["rows"][:5])
    assert sweep["rows"][5]["yuma_move"] > sweep["rows"][5]["proxy_move"]


# =========================================================================== #
# 5. mechid — currently mech-blind; pin it so multi-mech subnets fail loudly
# =========================================================================== #
def test_emission_counts_mechid_rows_as_separate_neurons():
    # QUIRK (pin): same uid under mechid 0 and 1 counts as 2 neurons and both
    # incentives enter the shares. Correct only while mechanism_count == 1
    # (true for all 12 live snapshots, 8 Dec 2026). Revisit before onboarding
    # a mechanism_count > 1 subnet.
    meta = {"neurons": [{"uid": 0, "mechid": 0, "incentive": 0.5},
                        {"uid": 0, "mechid": 1, "incentive": 0.5},
                        {"uid": 1, "mechid": 0, "incentive": 0.0}]}
    em = emission_concentration(meta)
    assert em["neurons"] == 3 and em["top1_share"] == 0.5 and em["zero_incentive"] == 1


def test_analysis_is_mechid_blind():
    # Updated 8 Dec night (P0 guards): mechanism_count is now surfaced with a
    # "mechanism 0 only" warning; detector numbers themselves are unchanged
    # until per-mechanism support lands.
    base = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])
    flipped = json.loads(json.dumps(base))
    for n in flipped["metagraph"]["neurons"]:
        n["mechid"] = 1
    flipped["metagraph"]["subnet"]["mechanism_count"] = 2
    a_base, a_flip = analyze_snapshot(base), analyze_snapshot(flipped)
    assert a_base["mechanism_warning"] is None
    assert "mechanism 0 only" in a_flip["mechanism_warning"]
    for key in ("effective", "pairs_total", "clusters_099", "stake"):
        assert a_flip[key] == a_base[key]


def test_analysis_exposes_mechanism_count():
    rec = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])
    rec["metagraph"]["subnet"]["mechanism_count"] = 2
    assert analyze_snapshot(rec)["mechanism_count"] == 2


# =========================================================================== #
# 6. Lane C (12 Dec) — D11 key renames, M2 markdown sanitisation, M3 sweep
# =========================================================================== #
def test_attack_output_keys_are_proxy_yuma_prefixed():
    # D11: proxy and Yuma collusion boosts must not share identically-named
    # share keys — only the scenario string used to distinguish them.
    rec = record([(1, 900.0, {10: 0.6, 11: 0.4}), (2, 100.0, {10: 0.6, 11: 0.4})])
    proxy = inject_collusion_boost(rec, 10, 1)
    yuma = inject_collusion_boost_yuma(rec, 10, 1)
    assert proxy["proxy_target_share_before"] == pytest.approx(0.6)
    assert proxy["proxy_target_share_after"] == pytest.approx(0.64)
    assert yuma["yuma_target_share_before"] == pytest.approx(0.6)
    assert yuma["yuma_target_share_after"] == pytest.approx(0.625)
    assert "yuma_target_share_before" not in proxy
    assert "proxy_target_share_before" not in yuma


def test_markdown_subnet_name_markdown_injection_sanitised():
    # M2: an operator-controlled subnet name carrying a newline + markdown
    # must render as one clean heading — no injected heading, link or table
    # break. (The Yuma diagnosis / mechanism_warning interpolations need no
    # such treatment: both are code-generated from ints/floats only.)
    rec = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})],
                 name="Evil\n# [click](https://evil) | <b>")
    md = render_markdown(rec, analyze_snapshot(rec))
    assert md.splitlines()[0] == (
        "# Incentive Forensics — SN99 Evil clickhttps://evil  b")
    assert "# injected" not in md and "[click]" not in md
    assert "https://evil" in md  # text survives; the link syntax does not
    # The HTML path was already escaped (brackets survive there — they are
    # harmless in HTML — but no raw markup does).
    html_doc = render_html(rec, analyze_snapshot(rec))
    assert "<b>" not in html_doc and "&lt;b&gt;" in html_doc
    assert "[click]" in html_doc  # brackets are not HTML-special: fine here


def test_report_sweep_section_md_html_json():
    # Wiring: collusion_stake_sweep is a section of the md report, a line
    # of the HTML report, and a key of the JSON report — whenever attack
    # data is present (here: 3 voters, top miner 10).
    rec = record([(1, 1000, {10: .6, 11: .4}), (2, 500, {10: .6, 11: .4}),
                  (3, 100, {12: 1.0})])
    a = analyze_snapshot(rec)
    md = render_markdown(rec, a)
    assert "### Collusion stake sweep (smallest-first, top-miner target)" in md
    assert "| Target share | Achieved (active) | Colluders | Proxy move | Yuma move |" in md
    assert "Below κ the proxy overstates" in md
    html_doc = render_html(rec, a)
    assert "Collusion stake sweep" in html_doc
    assert "upper bound only while colluder stake is below κ" in html_doc
    out = json.loads(analysis_json(rec, a))
    sweep = out["collusion_stake_sweep"]
    assert sweep["target_uid"] == 10 and len(sweep["rows"]) == 6
    assert [r["target_share"] for r in sweep["rows"]] == [0.01, 0.05, 0.10, 0.25, 0.40, 0.51]
    # On this 3-voter record the smallest voter holds 100/1600 = 6.25% of
    # active stake, so the 1% row already achieves 6.25% and Yuma (top
    # miner already supported) moves at every level, damped vs proxy.
    assert sweep["rows"][0]["achieved_share_active"] == pytest.approx(0.0625)
    assert all(r["yuma_move"] <= r["proxy_move"] for r in sweep["rows"])


def test_report_sweep_absent_when_no_attack_data():
    # 1 voter: copy attack errors, so no sweep section and JSON sweep None
    # (the attack header + proxy note still render — pinned behaviour).
    rec = record([(1, 100, {10: 1.0})])
    a = analyze_snapshot(rec)
    assert "Collusion stake sweep" not in render_markdown(rec, a)
    assert "Collusion stake sweep" not in render_html(rec, a)
    assert json.loads(analysis_json(rec, a))["collusion_stake_sweep"] is None


def test_report_proxy_wording_is_below_kappa_only():
    # M3: the report must no longer present the proxy as a general upper
    # bound — it is one ONLY while colluder stake is below κ (above κ Yuma
    # can exceed it), and the stale "~0" phrasing is gone.
    rec = record([(1, 1000, {10: .6, 11: .4}), (2, 500, {10: .6, 11: .4}),
                  (3, 100, {12: 1.0})])
    md = render_markdown(rec, analyze_snapshot(rec))
    assert "an upper bound ONLY while colluder stake is below κ" in md
    assert "treat as an upper bound, not a Yuma simulation" not in md
    assert "clipped to ~0" not in md
    assert "damped, not zero" in md
    # D11: bare "consensus" on proxy numbers is reworded to proxy-mean.
    assert "target proxy-mean share" in md
    assert "proxy-mean cosine before/after" in md
    assert "target consensus share" not in md
    assert "consensus cosine before/after" not in md
