"""Tests for the validated Yuma epoch (src/forensics/yuma.py).

Validation numbers recorded here are the HONEST observed values on the
first snapshots captured 2026-12-08 (data/snapshots/sn<N>/, first file
per subnet), kappa=0.5, active voters only. Same-snapshot comparison:

    SN    TV(consensus)  TV(incentive)  frac |d|<0.01 (inc)  passes TV<0.01
    1     0.0000         0.0000         1.00               yes
    3     0.0000         0.0000         1.00               yes
    4     0.0000         0.0000         1.00               yes
    8     0.0010         0.0008         1.00               yes
    9     0.0000         0.0000         1.00               yes
    13    0.0034         0.0027         1.00               yes
    18    0.0001         0.0068         1.00               yes
    19    0.0565         0.0561         0.99               NO (lag artifact)
    22    0.0093         0.0080         1.00               yes
    41    0.0055         0.0051         1.00               yes
    51    0.0351         0.0327         1.00               NO (lag artifact)
    64    0.0001         0.0001         1.00               yes

Acceptance bar (lane-06 §6: TV(incentive) < 0.01 on >= 10/12 subnets):
10/12 pass. The two failures are the documented lag artifact —
Taoswap's stored consensus/incentive equal one minority voter's vector
(SN19: voter 20, TV 0.0001; SN51: voters 41/72/250, TV 0.0004) while
the majority bloc holds a newer vector; stored fields at snapshot t
match Yuma on weights at t-1 (TV ~0.0001-0.0005). The tests below
assert that validate_yuma RUNS and returns well-formed metrics on real
snapshots; they deliberately do NOT assert the 10/12 bar as a pass
threshold, so a future snapshot set with different lag behaviour
cannot silently flip the suite.

Review R1 (2026-12-11) — latest snapshots (last file per subnet,
2026-12-11 ~16:30Z), kappa=0.5: the bar passes 8/12 (SN1 0.0004,
SN4 0.0000, SN8 0.0005, SN9 0.0000, SN13 0.0048, SN18 0.0030, SN22
0.0098, SN64 0.0052 pass; SN3 0.5000, SN19 0.0369, SN41 0.0200, SN51
0.0213 fail). Every failure is the lag family and the kappa sweep
0.3-0.7 changes nothing (8/12 at every kappa). New diagnosis
branches pin the patterns: SN18 incentive-only divergence (idx10),
SN8 partial match (idx24), SN3 single-voter lag (idx126).
"""
from __future__ import annotations

import gzip
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from forensics import yuma
from forensics.yuma import (
    fetch_hyperparams,
    storage_key,
    twox128,
    validate_yuma,
    validator_trust,
    xxhash64,
    yuma_epoch,
)

BUILD = Path(__file__).resolve().parents[1]


def load_first_snapshot(netuid: int) -> dict:
    files = sorted((BUILD / "data" / "snapshots" / f"sn{netuid}").glob("*.json.gz"))
    assert files, f"no cached snapshot for SN{netuid}"
    with gzip.open(files[0]) as f:
        return json.load(f)


def load_snapshot(netuid: int, idx: int) -> dict:
    """Load the idx-th cached snapshot for a subnet (sorted by filename).

    Fixed non-negative indices only: new captures append at the end, so an
    index keeps referring to the same snapshot. Used by the R1 diagnosis
    tests, which pin specific snapshots whose diagnosis branch is known.
    """
    files = sorted((BUILD / "data" / "snapshots" / f"sn{netuid}").glob("*.json.gz"))
    assert files, f"no cached snapshot for SN{netuid}"
    with gzip.open(files[idx]) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# xxhash64 / twox128 / storage keys
# ---------------------------------------------------------------------------

def test_xxhash64_known_vectors():
    assert xxhash64(b"") == 0xEF46DB3751D8E999
    assert xxhash64(b"abc") == 0x44BC2CF5AD770999
    # seed sensitivity: different seeds, different digests
    assert xxhash64(b"abc", 1) != xxhash64(b"abc", 0)


def test_twox128_matches_chain_constants():
    # Values already verified live against chain storage (chain.py).
    assert twox128(b"SubtensorModule").hex() == "658faa385070e074c85bf6b568cf0555"
    assert twox128(b"Weights").hex() == "a1e7036061f484bc3048a64b64e35ec4"
    assert twox128(b"Tempo").hex() != twox128(b"Kappa").hex()


def test_storage_key_matches_chain_weights_prefix():
    from forensics.chain import WEIGHTS_PREFIX

    assert yuma.PALLET_PREFIX + twox128(b"Weights") == WEIGHTS_PREFIX
    # Tempo key on SN64: prefix ++ twox128("Tempo") ++ netuid LE (Identity).
    key = storage_key("Tempo", 64, "Identity")
    assert key == "0x" + (
        yuma.PALLET_PREFIX + twox128(b"Tempo") + struct.pack("<H", 64)
    ).hex()
    # Hashers change the key tail.
    assert storage_key("Tempo", 64, "Twox64Concat") != key
    assert storage_key("Tempo", 64, "Blake2_128Concat") != key
    assert storage_key("Tempo", 64, "Twox64Concat") != storage_key(
        "Tempo", 64, "Blake2_128Concat")
    with pytest.raises(ValueError):
        storage_key("Tempo", 64, "NoSuchHasher")


# ---------------------------------------------------------------------------
# Median at kappa
# ---------------------------------------------------------------------------

def test_median_at_kappa_basic():
    # Voters hold 0.5 / 0.3 / 0.2 of stake; weights for miner 7: .8 / .5 / .2.
    vectors = {1: {7: 0.8}, 2: {7: 0.5}, 3: {7: 0.2}}
    stakes = {1: 0.5, 2: 0.3, 3: 0.2}
    out = yuma_epoch(vectors, stakes, kappa=0.5)
    assert out["consensus"][7] == pytest.approx(0.8)  # 0.8 supported by 0.5
    out = yuma_epoch(vectors, stakes, kappa=0.6)
    assert out["consensus"][7] == pytest.approx(0.5)  # need 0.5+0.3 to reach .6
    out = yuma_epoch(vectors, stakes, kappa=0.9)
    assert out["consensus"][7] == pytest.approx(0.2)


def test_median_single_voter_and_ties():
    assert yuma_epoch({1: {5: 0.7}}, {1: 1.0})["consensus"][5] == pytest.approx(0.7)
    vectors = {1: {5: 0.7}, 2: {5: 0.7}, 3: {5: 0.7}}
    assert yuma_epoch(vectors, {1: 1.0, 2: 2.0, 3: 3.0})["consensus"][5] == pytest.approx(0.7)


def test_median_kappa_one_float_boundary():
    # R1 (2026-12-11): with kappa=1.0 the running stake sum can stick an
    # ulp below threshold — one 1e16 stake swallows the 1.0 stakes, so
    # naive cum stays at 1e16 < 1.0000000000000002e16 and consensus
    # wrongly collapsed to 0.0. Mathematically cum after all voters IS
    # total_stake >= threshold, so the median at kappa=1.0 is the lowest
    # weight level among positive-stake voters (0.1), and the incentive
    # follows it (1.0 on the only miner).
    vectors = {1: {7: 0.1}, 2: {7: 0.5}, 3: {7: 0.9}}
    stakes = {1: 1.0, 2: 1.0, 3: 1e16}
    out = yuma_epoch(vectors, stakes, kappa=1.0)
    assert out["consensus"][7] == pytest.approx(0.1)
    assert out["incentive"][7] == pytest.approx(1.0)
    # Just below 1 the threshold rounds down to <= 1e16, so the median is
    # the big voter's level instead — the boundary is a float artefact of
    # the threshold itself, not of the accumulation (which the fix covers).
    out = yuma_epoch(vectors, stakes, kappa=0.9999999999999999)
    assert out["consensus"][7] == pytest.approx(0.9)


def test_median_zero_stake_and_bad_kappa():
    out = yuma_epoch({1: {5: 0.7}}, {1: 0.0})
    assert out["consensus"][5] == 0.0
    assert out["incentive"][5] == 0.0
    assert out["total_stake"] == 0.0
    assert yuma_epoch({}, {})["consensus"] == {}
    with pytest.raises(ValueError):
        yuma_epoch({1: {5: 0.7}}, {1: 1.0}, kappa=0.0)
    with pytest.raises(ValueError):
        yuma_epoch({1: {5: 0.7}}, {1: 1.0}, kappa=1.5)


# ---------------------------------------------------------------------------
# Clipping, vtrust, normalisation
# ---------------------------------------------------------------------------

def test_clip_behavior_and_vtrust():
    # Majority (0.6 stake) says 0.2; minority (0.4) says 0.9 -> consensus 0.2,
    # minority is clipped 0.9 -> 0.2 and keeps only 0.2/0.9 of its weight.
    vectors = {1: {9: 0.2}, 2: {9: 0.9}}
    stakes = {1: 0.6, 2: 0.4}
    out = yuma_epoch(vectors, stakes)
    assert out["consensus"][9] == pytest.approx(0.2)
    assert out["rank"][9] == pytest.approx(0.6 * 0.2 + 0.4 * 0.2)
    assert out["vtrust"][1] == pytest.approx(1.0)
    assert out["vtrust"][2] == pytest.approx(0.2 / 0.9)
    assert validator_trust({9: 0.2}, {9: 0.9}) == pytest.approx(0.2 / 0.9)
    assert validator_trust({}, {}) == 0.0
    assert validator_trust({9: 0.0}, {9: 0.0}) == 0.0


def test_incentive_normalises_to_one():
    vectors = {
        1: {10: 0.5, 11: 0.3, 12: 0.2},
        2: {10: 0.4, 11: 0.4, 12: 0.2},
        3: {10: 0.6, 11: 0.2, 12: 0.2},
    }
    stakes = {1: 0.5, 2: 0.3, 3: 0.2}
    out = yuma_epoch(vectors, stakes)
    assert sum(out["incentive"].values()) == pytest.approx(1.0)
    assert all(v >= 0.0 for v in out["incentive"].values())
    assert set(out["incentive"]) == {10, 11, 12}
    assert out["total_stake"] == pytest.approx(1.0)
    # V1 is never clipped (vtrust 1.0); V2 loses 0.1 on miner 11
    # (consensus 0.3 < its 0.4) and V3 loses 0.1 on miner 10
    # (consensus 0.5 < its 0.6): both keep 0.9 of their weight.
    assert out["vtrust"][1] == pytest.approx(1.0)
    assert out["vtrust"][2] == pytest.approx(0.9)
    assert out["vtrust"][3] == pytest.approx(0.9)


def test_incentive_sums_to_one_and_zero_rank_is_all_zero():
    # R1: incentive sums to 1 whenever rank_total > 0 — and is all zeros
    # (sum 0, not 1) when every rank is 0. kappa=1.0 with disjoint voter
    # support makes every consensus 0, hence every rank 0: there is
    # nothing to normalise, and a uniform split would invent emissions.
    # Cannot occur at the chain kappa 0.5 on real vectors.
    vectors = {1: {10: 1.0, 11: 0.0}, 2: {10: 0.0, 11: 1.0}}
    out = yuma_epoch(vectors, {1: 0.5, 2: 0.5}, kappa=1.0)
    assert out["consensus"] == {10: 0.0, 11: 0.0}
    assert out["rank"] == {10: 0.0, 11: 0.0}
    assert out["incentive"] == {10: 0.0, 11: 0.0}
    assert sum(out["incentive"].values()) == 0.0
    # All-zero shares are the same degenerate case, at any kappa.
    out = yuma_epoch({1: {10: 0.0}, 2: {10: 0.0}}, {1: 0.5, 2: 0.5})
    assert out["incentive"] == {10: 0.0}
    assert sum(out["incentive"].values()) == 0.0


# ---------------------------------------------------------------------------
# Lane-06 collusion case: below kappa, Yuma moves ~0, mean proxy moves
# ---------------------------------------------------------------------------

def _mean_proxy_incentive(vectors, stakes):
    """Stake-weighted MEAN of shares, normalised — the old (wrong) proxy."""
    miners = set()
    for vec in vectors.values():
        miners |= set(vec)
    tot = sum(stakes.values())
    mean = {m: sum(stakes[u] * vectors[u].get(m, 0.0) for u in vectors) / tot
            for m in miners}
    s = sum(mean.values()) or 1.0
    return {m: v / s for m, v in mean.items()}


def test_collusion_below_kappa_moves_yuma_by_zero():
    # Honest 90% stake all-in on miner A; colluder (10% stake) all-in on
    # target miner B, which has zero honest support.
    honest = {1: {100: 1.0}, 2: {100: 1.0}}
    stakes = {1: 0.6, 2: 0.3, 3: 0.1}
    colluding = {**honest, 3: {200: 1.0}}
    base = yuma_epoch(honest, {1: 0.6, 2: 0.3})
    assert base["incentive"].get(200, 0.0) == 0.0
    attacked = yuma_epoch(colluding, stakes)
    assert attacked["incentive"].get(200, 0.0) == pytest.approx(0.0, abs=1e-12)
    assert attacked["vtrust"][3] == pytest.approx(0.0)  # fully clipped
    # The mean proxy, by contrast, hands the colluder exactly its stake.
    proxy = _mean_proxy_incentive(colluding, stakes)
    assert proxy[200] == pytest.approx(0.1)
    assert proxy[200] - 0.0 > 0.05  # proxy overstates the attack by ~10pp


def test_kappa_crossing_moves_consensus():
    # Same setup, colluder now holds 51% of stake: the median flips and
    # the target takes the majority of incentive — the crossing IS kappa.
    vectors = {1: {100: 1.0}, 2: {100: 1.0}, 3: {200: 1.0}}
    stakes = {1: 0.25, 2: 0.24, 3: 0.51}
    out = yuma_epoch(vectors, stakes)
    assert out["consensus"][200] == pytest.approx(1.0)
    # The colluder also gives miner 100 a zero weight, so consensus[100]
    # is 0 and ALL of miner 100's rank is clipped away: the target takes
    # the whole incentive (1.0), not just the colluder's 0.51 stake.
    assert out["consensus"][100] == pytest.approx(0.0)
    assert out["incentive"][200] == pytest.approx(1.0)
    assert out["incentive"][100] == pytest.approx(0.0)
    # Just below kappa (49%) the target still gets nothing.
    out = yuma_epoch(vectors, {1: 0.26, 2: 0.25, 3: 0.49})
    assert out["incentive"][200] == pytest.approx(0.0, abs=1e-12)


# ---------------------------------------------------------------------------
# Validation against real cached snapshots (read-only)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("netuid", [64, 18, 8])
def test_validate_yuma_runs_on_real_snapshots(netuid):
    """Runs validate_yuma on real cached snapshots and returns metrics.

    Deliberately asserts structure only — NOT the TV<0.01 bar — so the
    numbers stay honest. Observed TV(incentive) on these three first
    snapshots: SN64 0.0001, SN18 0.0068, SN8 0.0008.
    """
    record = load_first_snapshot(netuid)
    res = validate_yuma(record)
    assert res["netuid"] == netuid
    assert res["kappa"] == 0.5
    assert res["n_active_voters"] >= 1
    assert 0.0 <= res["tv_consensus"] <= 1.0
    assert 0.0 <= res["tv_incentive"] <= 1.0
    assert 0.0 <= res["frac_within_0.01_incentive"] <= 1.0
    assert 0.0 <= res["frac_within_0.01_consensus"] <= 1.0
    assert isinstance(res["passes_bar_tv_incentive_lt_0.01"], bool)
    assert res["diagnosis"]  # non-empty diagnostic string


def test_validate_yuma_all_twelve_first_snapshots():
    """Full 12-subnet run; records the honest per-subnet outcome.

    Observed: TV(incentive) < 0.01 on 10/12; SN19 (0.0561) and SN51
    (0.0327) fail on the documented one-step lag artifact (stored
    consensus equals a minority voter's vector: SN19 voter 20 TV 0.0001,
    SN51 voters 41/72/250 TV 0.0004). No threshold is asserted here.
    """
    results = {}
    for netuid in [1, 3, 4, 8, 9, 13, 18, 19, 22, 41, 51, 64]:
        res = validate_yuma(load_first_snapshot(netuid))
        results[netuid] = res
        assert 0.0 <= res["tv_incentive"] <= 1.0
        assert 0.0 <= res["tv_consensus"] <= 1.0
        assert res["n_miners"] > 0
    # The lag diagnosis must fire exactly on the two failing subnets.
    assert "lag" in results[19]["diagnosis"]
    assert "lag" in results[51]["diagnosis"]
    assert results[19]["stored_matches_voter_uid"] == 20
    assert results[19]["stored_matches_voter_tv"] == pytest.approx(0.0001, abs=1e-3)
    assert results[51]["stored_matches_voter_tv"] == pytest.approx(0.0004, abs=1e-3)
    assert "lag" not in results[64]["diagnosis"]


def test_validate_yuma_incentive_only_divergence():
    """R1: SN18 idx10 — consensus already matches Yuma (TV 0.0001) while
    incentive differs (TV 0.0188). The old code mislabelled this "lag":
    stored consensus equals voter 56's vector — vacuously, since it also
    equals Yuma. The stored incentive reflects an older weight vintage
    than the stored consensus (the median is insensitive to the
    intervening weight change while rank is not). The stake-weighted
    MEAN proxy was tested as the alternative explanation and refuted
    (TV 0.0711 vs stored, vs Yuma 0.0068, on the first snapshot; Yuma
    explains stored incentive better on all 128 SN18 snapshots).
    """
    res = validate_yuma(load_snapshot(18, 10))
    assert res["tv_consensus"] == pytest.approx(0.0001, abs=1e-3)
    assert res["tv_incentive"] == pytest.approx(0.0188, abs=1e-3)
    assert "lag" not in res["diagnosis"]
    assert "consensus matches Yuma" in res["diagnosis"]
    assert "incentive differs" in res["diagnosis"]


def test_validate_yuma_partial_match_consensus_differs():
    """R1: SN8 idx24 — incentive passes the bar (TV 0.0069) but consensus
    does not (TV 0.0195, concentrated in the head miners). The old code
    claimed "stored consensus/incentive match Yuma on current weights".
    """
    res = validate_yuma(load_snapshot(8, 24))
    assert res["tv_incentive"] == pytest.approx(0.0069, abs=1e-3)
    assert res["tv_consensus"] == pytest.approx(0.0195, abs=1e-3)
    assert res["passes_bar_tv_incentive_lt_0.01"] is True
    assert "incentive matches Yuma" in res["diagnosis"]
    assert "consensus differs" in res["diagnosis"]


def test_validate_yuma_single_voter_lag_suspect():
    """R1: SN3 idx126 — sole voter uid 204 swapped miner 14 -> 165 at the
    same 0.5 share; stored fields still show the old vector (TV 0.5).
    With one voter Yuma IS that voter's vector, so stored can never equal
    a *current* voter's vector when it lags — the old code fell through
    to "investigate stake-field semantics" on all 23 such SN3 snapshots.
    """
    res = validate_yuma(load_snapshot(3, 126))
    assert res["n_active_voters"] == 1
    assert res["tv_incentive"] == pytest.approx(0.5, abs=1e-3)
    assert "single active voter" in res["diagnosis"]
    assert "investigate stake-field semantics" not in res["diagnosis"]


def test_validate_yuma_no_active_voters_diagnosis_has_no_none():
    """R1: all voters stale -> no active voters -> stored_matches_voter_tv
    is None; the diagnosis must not print a bare 'None'."""
    record = load_snapshot(64, 0)
    stale = {**record["weights"], "voters": [
        {**v, "last_update": 10 ** 9} for v in record["weights"]["voters"]]}
    record = {**record, "weights": stale}
    res = validate_yuma(record)
    assert res["n_active_voters"] == 0
    assert res["stored_matches_voter_tv"] is None
    assert "None" not in res["diagnosis"]


def test_validate_yuma_refuses_root():
    record = load_first_snapshot(64)
    record = {**record, "netuid": 0}
    with pytest.raises(ValueError):
        validate_yuma(record)


# ---------------------------------------------------------------------------
# fetch_hyperparams: flagged fallbacks (offline, RPC stubbed to fail)
# ---------------------------------------------------------------------------

def test_fetch_hyperparams_fallbacks_are_flagged(monkeypatch):
    def _boom(*args, **kwargs):
        raise RuntimeError("no network in test")

    monkeypatch.setattr(yuma, "_rpc", _boom)
    out = fetch_hyperparams(64, pace_s=0)
    assert out["fetched"] is False
    assert out["kappa"] == 0.5
    assert out["commit_reveal_enabled"] is True
    assert out["commit_reveal_period_epochs"] == 1
    assert out["tempo"] == 360
    assert out["bonds_moving_average"] == 900000
    assert out["min_allowed_weights"] == 1
    # Every item fell back, and each fallback is named in the return value.
    assert "Kappa" in out["fallbacks"]
    assert "RevealPeriodEpochs" in out["fallbacks"]
    assert "CommitRevealWeightsEnabled" in out["fallbacks"]
    assert "fallback" in out["sources"]["Kappa"]
    assert "fallback" in out["sources"]["RevealPeriodEpochs"]
    # Derived effective cutoff from tempo fallback: the chain-observed
    # default factor 13889 x tempo 360 / 1000 = 5000 (was the retired
    # 14 * tempo = 5040 approximation). The stored ActivityCutoff is
    # NOT used for the effective cutoff.
    assert out["activity_cutoff_blocks"] == 5000
    assert out["activity_cutoff_factor_milli"] == 13889
    assert out["activity_cutoff_stored"] is None
    # BondsPenalty fallback is the chain-observed 65535 (R2), not 0.
    assert out["bonds_penalty"] == 65535


# ---------------------------------------------------------------------------
# R2/R20 (11 Dec 2026): strict _decode, effective cutoff, BondsPenalty
# fallback, CR-period None, netuid validation, hyperparams wiring.
# All offline: _rpc is stubbed, no test depends on the live network.
# ---------------------------------------------------------------------------

def test_decode_strict_rejects_truncated_and_trailing():
    # Truncated payloads: fewer bytes than the format needs.
    for raw, fmt in [("0x68", "u16"), ("0x", "u16"), ("0x01", "u32"),
                     ("0x01020304050607", "u64"), ("0x", "bool"),
                     ("0x", "u8")]:
        with pytest.raises(ValueError):
            yuma._decode(raw, fmt)
    # Trailing bytes: more bytes than the format needs.
    for raw, fmt in [("0x680100", "u16"), ("0x0102030405", "u32"),
                     ("0x010000000000000000", "u64"), ("0x0102", "u8"),
                     ("0x0100", "bool")]:
        with pytest.raises(ValueError):
            yuma._decode(raw, fmt)
    # Bare-hex garbage: no 0x prefix — the old code silently ate the
    # first two characters (bytes.fromhex(raw[2:])) and decoded wrong.
    for raw in ["6801", "01", ""]:
        with pytest.raises(ValueError):
            yuma._decode(raw, "u16")
    # Odd-length / non-hex input.
    for raw in ["0x6", "0xzz", "0x680g"]:
        with pytest.raises(ValueError):
            yuma._decode(raw, "u16")
    # Unknown format.
    with pytest.raises(ValueError):
        yuma._decode("0x01", "u128")
    # Non-string input.
    with pytest.raises(ValueError):
        yuma._decode(1234, "u16")
    # None still means "key unset".
    assert yuma._decode(None, "u16") is None


def test_decode_exact_lengths_ok():
    assert yuma._decode("0x6801", "u16") == 360
    assert yuma._decode("0x01000000", "u32") == 1
    assert yuma._decode("0x0100000000000000", "u64") == 1
    assert yuma._decode("0x01", "u8") == 1
    assert yuma._decode("0x01", "bool") is True
    assert yuma._decode("0x00", "bool") is False


def _canned_rpc_factory(*, cr_enabled=False, tempo=1800, factor=13889,
                        tempo_raw="0x0807"):
    """Stub _rpc answering chain_getHeader + state_getStorage from canned
    values. BondsPenalty is left unset (result None) so the test pins its
    65535 fallback."""
    import struct as _struct

    canned = {}
    for item, (fmt, hasher, _note) in yuma.HYPERPARAM_SPEC.items():
        canned[yuma.storage_key(item, 64, hasher)] = None
    for item, (_fmt, _note) in yuma._PLAIN_SPEC.items():
        canned["0x" + (yuma.PALLET_PREFIX + twox128(item.encode())).hex()] = None
    vals = {
        "Tempo": tempo_raw, "Kappa": "0xff7f",
        "CommitRevealWeightsEnabled": "0x01" if cr_enabled else "0x00",
        "RevealPeriodEpochs": "0x0100000000000000",
        "BondsMovingAverage": "0x" + _struct.pack("<Q", 180000).hex(),
        "MinAllowedWeights": "0x0100",
        "ActivityCutoff": "0x8813",  # stored 5000 — NOT the enforced value
        "ActivityCutoffFactorMilli": "0x" + _struct.pack("<I", factor).hex(),
        "Rho": "0x0a00",
        "MaxAllowedValidators": "0x4000",
        "ImmunityPeriod": "0xffff",
        "MechanismCountCurrent": "0x01",
        "TaoWeight": "0x" + _struct.pack("<Q", 3320413933267719290).hex(),
    }
    for item, raw in vals.items():
        spec = yuma.HYPERPARAM_SPEC.get(item)
        if spec is None:
            key = "0x" + (yuma.PALLET_PREFIX + twox128(item.encode())).hex()
        else:
            key = yuma.storage_key(item, 64, spec[1])
        canned[key] = raw

    def _fake_rpc(method, params, retries=4, timeout_s=30):
        if method == "chain_getHeader":
            return {"result": {"number": "0x1000"}}
        if method == "state_getStorage":
            return {"result": canned.get(params[0])}
        raise AssertionError(f"unexpected method {method}")

    return _fake_rpc


def test_fetch_hyperparams_effective_cutoff_and_cr_none(monkeypatch):
    # CR disabled (SN64-style): period is None, never a fabricated 1 —
    # even though RevealPeriodEpochs decodes to 1 on-chain. Effective
    # cutoff is factor x tempo / 1000 = 13889 x 1800 / 1000 = 25000,
    # while the stored ActivityCutoff (5000) is reported separately.
    monkeypatch.setattr(yuma, "_rpc", _canned_rpc_factory(cr_enabled=False))
    out = fetch_hyperparams(64, pace_s=0)
    assert out["fetched"] is True
    assert out["tempo"] == 1800
    assert out["activity_cutoff_factor_milli"] == 13889
    assert out["activity_cutoff_blocks"] == 25000
    assert out["activity_cutoff_stored"] == 5000
    assert out["commit_reveal_enabled"] is False
    assert out["commit_reveal_period_epochs"] is None
    assert out["bonds_penalty"] == 65535  # storage item absent -> fallback
    assert "BondsPenalty" in out["fallbacks"]
    assert "ActivityCutoff" not in out["fallbacks"]  # stored value read fine
    assert "on-chain" in out["sources"]["ActivityCutoffFactorMilli"]


def test_fetch_hyperparams_cr_enabled_period_one(monkeypatch):
    # CR enabled: the stored RevealPeriodEpochs 1 is honoured.
    monkeypatch.setattr(yuma, "_rpc", _canned_rpc_factory(cr_enabled=True))
    out = fetch_hyperparams(64, pace_s=0)
    assert out["commit_reveal_enabled"] is True
    assert out["commit_reveal_period_epochs"] == 1


def test_fetch_hyperparams_factor_capped_at_50000(monkeypatch):
    # SN1-style: factor above the 50000 MaxVal cap is clamped.
    monkeypatch.setattr(
        yuma, "_rpc",
        _canned_rpc_factory(cr_enabled=True, tempo=99, factor=60000,
                            tempo_raw="0x6300"))
    out = fetch_hyperparams(64, pace_s=0)
    assert out["tempo"] == 99
    assert out["activity_cutoff_factor_milli"] == 60000
    assert out["activity_cutoff_blocks"] == 4950  # 50000*99//1000


def test_fetch_hyperparams_malformed_value_falls_back(monkeypatch):
    # A truncated on-chain Tempo ("0x68" for u16) and a bare-hex Kappa
    # ("ff7f", no 0x) are malformed: strict _decode raises, fetch falls
    # back for those items (flagged, "malformed" in sources), never crashes.
    def _fake_rpc(method, params, retries=4, timeout_s=30):
        if method == "chain_getHeader":
            return {"result": {"number": "0x1000"}}
        key = params[0]
        if key == yuma.storage_key("Tempo", 64, "Identity"):
            return {"result": "0x68"}          # truncated u16
        if key == yuma.storage_key("Kappa", 64, "Identity"):
            return {"result": "ff7f"}          # bare hex, no 0x
        return {"result": None}

    monkeypatch.setattr(yuma, "_rpc", _fake_rpc)
    out = fetch_hyperparams(64, pace_s=0)
    assert out["tempo"] == 360            # fallback
    assert out["kappa"] == 0.5            # fallback
    assert "Tempo" in out["fallbacks"] and "Kappa" in out["fallbacks"]
    assert "malformed" in out["sources"]["Tempo"]
    assert "malformed" in out["sources"]["Kappa"]
    # The RPC *did* return values (they were malformed, not missing), so
    # "fetched" is True even though both items fell back.
    assert out["fetched"] is True


def test_fetch_hyperparams_time_budget(monkeypatch):
    # A 0s time budget makes every item fall back unread and flags it —
    # the auto path can never stall an analysis on a degraded endpoint.
    monkeypatch.setattr(yuma, "_rpc", _canned_rpc_factory(cr_enabled=True))
    out = fetch_hyperparams(64, pace_s=0, time_budget_s=0)
    assert out["time_budget_exceeded"] is True
    assert out["fetched"] is False
    assert out["activity_cutoff_blocks"] == 5000
    assert "Tempo" in out["fallbacks"]
    assert "time budget" in out["sources"]["Tempo"]


def test_storage_key_validates_netuid():
    # L4: out-of-range / non-int netuids raise a clean ValueError from
    # validate_netuid instead of struct.error from struct.pack; netuid 0
    # (root) is refused too (M1: 0 < netuid <= 65535).
    for bad in (70000, -1, "x", "../", 0, True, 1.5, None):
        with pytest.raises(ValueError):
            yuma.storage_key("Tempo", bad)
    with pytest.raises(ValueError):
        fetch_hyperparams(0, pace_s=0)
    with pytest.raises(ValueError):
        fetch_hyperparams(70000, pace_s=0)
    # Valid netuids still work, including digit strings.
    assert yuma.storage_key("Tempo", "64") == yuma.storage_key("Tempo", 64)


def test_chain_keys_validate_netuid():
    from forensics.chain import historical_weights, weights_storage_key

    for bad in (70000, -1, "x", 0, None):
        with pytest.raises(ValueError):
            weights_storage_key(bad, 1)
        with pytest.raises(ValueError):
            historical_weights(bad, 1)
    # Bad uid in weights_storage_key is a clean ValueError too (L4).
    for bad_uid in (70000, -1, "x", True):
        with pytest.raises(ValueError):
            weights_storage_key(64, bad_uid)
    assert weights_storage_key(64, 1).startswith("0x")


def test_get_hyperparams_fallback_when_rpc_down(monkeypatch):
    # get_hyperparams never raises for network reasons: endpoint probe
    # fails -> documented offline fallback, cached on repeat calls.
    yuma.clear_hyperparams_cache()

    def _boom(*args, **kwargs):
        raise RuntimeError("no network in test")

    monkeypatch.setattr(yuma, "_rpc", _boom)
    out = yuma.get_hyperparams(64)
    assert out["fetched"] is False
    assert out["activity_cutoff_blocks"] == 5000
    assert out["bonds_penalty"] == 65535
    assert out["commit_reveal_period_epochs"] == 1  # CR fallback enabled
    assert out["activity_cutoff_factor_milli"] == 13889
    assert yuma.get_hyperparams(64) is out  # cached
    yuma.clear_hyperparams_cache()
    # A stub fetch that raises degrades the same way (no probe involved).
    out2 = yuma.get_hyperparams(64, fetch=_boom)
    assert out2["fetched"] is False
    assert out2["activity_cutoff_blocks"] == 5000
    yuma.clear_hyperparams_cache()
    # A stub fetch that succeeds is honoured as-is.
    out3 = yuma.get_hyperparams(
        64, fetch=lambda netuid, pace_s=0.5: {"fetched": True,
                                              "activity_cutoff_factor_milli": 50000,
                                              "fallbacks": []})
    assert out3["fetched"] is True
    assert out3["activity_cutoff_factor_milli"] == 50000
    yuma.clear_hyperparams_cache()


def test_validate_yuma_uses_hyperparams_cutoff(monkeypatch):
    # Synthetic record, tempo 1800, voters at last_update 20000: with a
    # factor-1000 hyperparams dict the effective cutoff is 1800 and both
    # voters are inactive; with the default fallback (factor 13889 ->
    # 25000, RPC stubbed down) both are active and the fallback is noted.
    yuma.clear_hyperparams_cache()
    rec = {"netuid": 64, "tempo": 1800,
           "metagraph": {"subnet": {"tempo": 1800}, "neurons": []},
           "weights": {"voters": [
               {"uid": 1, "stake": 100, "last_update": 20000,
                "entries": [{"uid": 10, "share": 1.0}]},
               {"uid": 2, "stake": 100, "last_update": 20000,
                "entries": [{"uid": 10, "share": 1.0}]},
           ]}}
    res = validate_yuma(rec, hyperparams={"activity_cutoff_factor_milli": 1000})
    assert res["activity_cutoff_blocks"] == 1800
    assert res["n_active_voters"] == 0
    assert res["hyperparams_source"] == "supplied"
    assert "no active voters" in res["diagnosis"]

    def _boom(*args, **kwargs):
        raise RuntimeError("no network in test")

    monkeypatch.setattr(yuma, "_rpc", _boom)
    yuma.clear_hyperparams_cache()
    res = validate_yuma(rec)  # no hyperparams arg: live fetch attempted, fails
    assert res["activity_cutoff_blocks"] == 25000
    assert res["n_active_voters"] == 2
    assert res["hyperparams_source"] == "fallback"
    assert res["hyperparams_fallbacks"]  # the fallback is named, never silent
    yuma.clear_hyperparams_cache()


def test_validate_yuma_missing_weights_empty_analysis(monkeypatch):
    # M4 for validate_yuma: a record without weights returns an empty
    # validation with a clear error key instead of raising KeyError.
    yuma.clear_hyperparams_cache()

    def _boom(*args, **kwargs):
        raise RuntimeError("no network in test")

    monkeypatch.setattr(yuma, "_rpc", _boom)
    res = validate_yuma({"netuid": 64, "tempo": 360, "metagraph": {"neurons": []}})
    assert res["error"] is not None and "'weights'" in res["error"]
    assert res["n_active_voters"] == 0
    assert "no active voters" in res["diagnosis"]
    yuma.clear_hyperparams_cache()
