import gzip
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from forensics.detectors import (
    analyze_snapshot, cosine, resolve_activity_cutoff, similarity_clusters,
    effective_independent_voters, copy_lag, split_active_voters)
from forensics.attack import inject_copy_attack, inject_collusion_boost

BUILD = Path(__file__).resolve().parents[1]


def load_first_snapshot(netuid: int) -> dict:
    files = sorted((BUILD / "data" / "snapshots" / f"sn{netuid}").glob("*.json.gz"))
    assert files, f"no cached snapshot for SN{netuid}"
    with gzip.open(files[0]) as f:
        return json.load(f)

def weights(voters):
    return {"voters": [{"uid": u, "stake": s, "last_update": 10,
                        "entries": [{"uid": m, "share": x} for m, x in vec.items()]}
                       for u, s, vec in voters]}

def test_cosine_identical_and_orthogonal():
    assert cosine({1: 1.0}, {1: 1.0}) == 1.0
    assert cosine({1: 1.0}, {2: 1.0}) == 0.0

def test_cluster_collapse_reduces_effective_voters():
    w = weights([(1, 100, {10: .6, 11: .4}), (2, 100, {10: .6, 11: .4}),
                 (3, 100, {12: .5, 13: .5})])
    eff = effective_independent_voters(w)
    assert eff["voters"] == 3 and eff["clusters"] == 2
    assert eff["effective_voters"] < 2.0  # 1/( (2/3)^2+(1/3)^2 ) = 1.8
    assert similarity_clusters(w)[0]["members"] == [1, 2]

def test_copy_lag_detects_temporal_copy():
    prev = {"weights": weights([(1, 100, {10: .9, 11: .1}), (2, 50, {12: .9, 13: .1})])}
    cur = {"weights": weights([(1, 100, {10: .5, 11: .5}), (2, 50, {10: .9, 11: .1})])}
    hits = copy_lag([prev, cur])
    assert hits and hits[0]["uid"] == 2 and hits[0]["matches_prev_of"] == 1

def test_attack_injection_moves_consensus():
    rec = {"weights": weights([(1, 1000, {10: 1.0}), (2, 100, {11: 1.0}),
                               (3, 100, {12: 1.0}), (4, 100, {13: 1.0})])}
    atk = inject_copy_attack(rec, 3)
    assert atk["leader"] == 1 and atk["consensus_cosine_before_after"] < 1.0
    boost = inject_collusion_boost(rec, 99, 3)
    assert boost["proxy_target_share_after"] > boost["proxy_target_share_before"] == 0.0


# ---------------------------------------------------------------------------
# R2/R20 (11 Dec 2026): effective cutoff + is_validator exclusion
# ---------------------------------------------------------------------------

def test_resolve_activity_cutoff_pinned_values():
    # Pinned against the real fetched hyperparams
    # (data/hyperparams-2026-12-11.json: factor 13889 on SN64/18/8/13).
    assert resolve_activity_cutoff(1800, 13889) == 25000  # SN18
    assert resolve_activity_cutoff(99, 50000) == 4950     # SN1, factor capped
    assert resolve_activity_cutoff(360, 13889) == 5000
    assert resolve_activity_cutoff(7200, 13889) == 100000


def test_analyze_uses_effective_cutoff_from_hyperparams():
    # Synthetic record, tempo 1800: default-factor cutoff is 25000, so a
    # voter at last_update 20000 is active; with SN1-style hyperparams
    # (tempo 99, factor 50000 -> 4950) the same record at tempo 99 drops it.
    rec = {"netuid": 99, "tempo": 1800, "metagraph": {"subnet": {"tempo": 1800}},
           "weights": weights([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])}
    for v in rec["weights"]["voters"]:
        v["last_update"] = 20000
    a = analyze_snapshot(rec, hyperparams={"activity_cutoff_factor_milli": 13889})
    assert a["activity"]["cutoff_blocks"] == 25000
    assert a["activity"]["active_voters"] == 2
    assert a["activity"]["hyperparams_source"] == "caller-supplied"
    rec99 = {**rec, "tempo": 99, "metagraph": {"subnet": {"tempo": 99}}}
    a99 = analyze_snapshot(rec99, hyperparams={"activity_cutoff_factor_milli": 50000})
    assert a99["activity"]["cutoff_blocks"] == 4950
    assert a99["activity"]["active_voters"] == 0
    assert a99["yuma"]["activity_cutoff_blocks"] == 4950


def test_non_validator_exclusion_on_real_snapshots():
    # First snapshots, offline (cached data): every is_validator False
    # row lands in the non_validators bucket and none stays active.
    # R20 counted 1,405/20,182 (7.0%) non-validator voter-rows across
    # the corpus passing the old filter.
    for netuid, expected_uids in [(8, [2, 19, 170]), (18, [35, 166]),
                                  (19, [100, 145, 161]), (1, [248]),
                                  (13, [162])]:
        rec = load_first_snapshot(netuid)
        split = split_active_voters(rec["weights"], rec.get("tempo"))
        assert sorted(r["uid"] for r in split["non_validators"]) == expected_uids
        active_uids = {v["uid"] for v in split["weights"]["voters"]}
        assert not (set(expected_uids) & active_uids)
        assert split["cutoff_blocks"] == resolve_activity_cutoff(rec.get("tempo"))
