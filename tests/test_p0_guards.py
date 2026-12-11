"""P0 hardening tests (8 Dec night): active-voter filter, owner/mechid/netuid-0
guards, same-coldkey annotation. Lane-06 detector review §2/§7 items 2+5."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics.detectors import (
    activity_cutoff_blocks, analyze_snapshot, copy_lag, operator_annotations,
    resolve_activity_cutoff, split_active_voters,
)
from forensics.report import render_markdown

VEC = {10: 0.6, 11: 0.4}


def voter(uid, stake, vec, last_update=10):
    return {"uid": uid, "stake": stake, "last_update": last_update,
            "hotkey": f"hk{uid}",
            "entries": [{"uid": m, "share": x} for m, x in vec.items()]}


def record(voters, neurons=None, netuid=99, tempo=360, mech=1):
    if neurons is None:
        neurons = [{"uid": u, "mechid": 0, "incentive": 0.1} for u in range(12)]
    return {"netuid": netuid, "subnet_name": "TestNet", "block": 12345,
            "captured_at": "2026-12-08T00:00:00+00:00", "tempo": tempo,
            "metagraph": {"subnet": {"tempo": tempo, "mechanism_count": mech},
                          "neurons": neurons},
            "weights": {"voters": voters}}


def test_cutoff_scales_with_tempo():
    # R2/R20 (11 Dec 2026): the chain-enforced cutoff is
    # min(factor, 50000) * tempo / 1000 with the chain-observed default
    # factor 13889 — NOT the retired 14*tempo approximation (5040 /
    # 100800). SN18: 13889*1800//1000 = 25000; SN1: 50000*99//1000 = 4950.
    assert activity_cutoff_blocks(360) == 5000
    assert activity_cutoff_blocks(7200) == 100000
    assert activity_cutoff_blocks(None) == 5000
    assert activity_cutoff_blocks(0) == 5000


def test_zombie_excluded_from_detectors_and_reported():
    rec = record([voter(1, 100, VEC), voter(2, 100, VEC),
                  voter(3, 900, VEC, last_update=7_000_000)])
    a = analyze_snapshot(rec)
    assert a["activity"]["active_voters"] == 2
    assert [i["uid"] for i in a["activity"]["inactive_voters"]] == [3]
    assert a["activity"]["inactive_voters"][0]["stake_share_all_voters"] == pytest.approx(900 / 1100)
    assert a["pairs_total"] == 1  # zombie forms no pairs
    assert a["effective"]["voters"] == 2
    assert a["stake"]["total_stake"] == 200  # active denominator
    md = render_markdown(rec, a)
    assert "1 inactive voter(s) excluded" in md and "masked by chain" in md


def test_missing_last_update_kept_and_flagged():
    v = voter(1, 100, VEC); v["last_update"] = None
    split = split_active_voters({"voters": [v, voter(2, 100, VEC)]}, 360)
    assert split["unknown_recency"] == [1]
    assert len(split["weights"]["voters"]) == 2
    assert split["inactive"] == []


def test_cutoff_boundary_inclusive():
    # Effective cutoff at tempo 360 is 5000 (13889*360//1000), so the
    # boundary is 5000/5001 (was 5040/5041 under the retired 14*tempo).
    split = split_active_voters(
        {"voters": [voter(1, 1, VEC, last_update=5000),
                    voter(2, 1, VEC, last_update=5001)]}, 360)
    assert [v["uid"] for v in split["weights"]["voters"]] == [1]
    assert [i["uid"] for i in split["inactive"]] == [2]


def test_netuid_zero_refused():
    with pytest.raises(ValueError, match="root subnet"):
        analyze_snapshot(record([voter(1, 100, VEC)], netuid=0))


def test_mechanism_warning_label():
    a = analyze_snapshot(record([voter(1, 100, VEC), voter(2, 50, VEC)], mech=3))
    assert a["mechanism_count"] == 3
    assert "mechanism 0 only" in a["mechanism_warning"]
    a1 = analyze_snapshot(record([voter(1, 100, VEC)]))
    assert a1["mechanism_warning"] is None


def test_owner_annotation_and_cluster_tag():
    neurons = [{"uid": u, "mechid": 0, "incentive": 0.1,
                "is_owner": u == 1, "coldkey": f"ck{u}"} for u in range(12)]
    rec = record([voter(1, 800, VEC), voter(2, 200, VEC)], neurons=neurons)
    a = analyze_snapshot(rec)
    assert a["operators"]["owner_uids"] == [1]
    assert a["operators"]["owner_voter_uids"] == [1]
    assert a["operators"]["owner_stake_share_active"] == pytest.approx(0.8)
    assert a["clusters_099"][0]["includes_owner"] is True
    md = render_markdown(rec, a)
    assert "Owner is an active voter (uid 1" in md
    assert "(incl. owner)" in md


def test_same_coldkey_group_annotated():
    neurons = [{"uid": u, "mechid": 0, "incentive": 0.1,
                "coldkey": "ck-shared" if u in (1, 2) else f"ck{u}"}
               for u in range(12)]
    rec = record([voter(1, 100, VEC), voter(2, 100, VEC),
                  voter(3, 100, {10: 0.1, 11: 0.9})], neurons=neurons)
    a = analyze_snapshot(rec)
    assert a["operators"]["same_coldkey_groups"] == [[1, 2]]
    assert a["clusters_099"][0]["same_coldkey"] is True
    assert "Same-operator hotkeys" in render_markdown(rec, a)


def test_operator_annotations_no_owner_no_coldkey():
    rec = record([voter(1, 100, VEC)])
    ops = operator_annotations(rec, rec["weights"])
    assert ops == {"owner_uids": [], "owner_voter_uids": [],
                   "owner_stake_share_active": 0.0, "same_coldkey_groups": []}


def test_copy_lag_ignores_zombies():
    prev = record([voter(1, 100, VEC), voter(2, 100, {10: 0.1, 11: 0.9})])
    cur = record([voter(1, 100, {10: 0.1, 11: 0.9}),
                  voter(2, 100, {10: 0.1, 11: 0.9}, last_update=9_000_000)])
    # uid1 now matches zombie uid2's prev vector, but uid2 is inactive in cur;
    # uid1 itself is active in both, so signal may fire vs prev set — assert
    # only that the zombie never appears as the follower.
    assert all(r["uid"] != 2 for r in copy_lag([prev, cur]))


# ---------------------------------------------------------------------------
# R2/R20 (11 Dec 2026): effective activity cutoff + is_validator exclusion
# ---------------------------------------------------------------------------

def test_resolve_activity_cutoff_effective_values():
    # Pinned against the real fetched hyperparams
    # (data/hyperparams-2026-12-11.json): factor 13889 everywhere fetched.
    assert resolve_activity_cutoff(1800, 13889) == 25000  # SN18, was 5000 (5x too small)
    assert resolve_activity_cutoff(360, 13889) == 5000
    assert resolve_activity_cutoff(7200, 13889) == 100000
    # SN1: tempo 99, factor at the 50000 MaxVal cap.
    assert resolve_activity_cutoff(99, 50000) == 4950
    # Factor above the cap is clamped, not honoured.
    assert resolve_activity_cutoff(99, 60000) == 4950
    assert resolve_activity_cutoff(1800, 999999) == 90000  # 50000*1800//1000
    # No factor fetched: chain-observed default 13889.
    assert resolve_activity_cutoff(360) == 5000
    assert resolve_activity_cutoff(1800) == 25000
    assert resolve_activity_cutoff(99) == 1375  # 13889*99//1000 (SN1 fallback)
    # Degenerate factor values fall back to the default, never to 0.
    assert resolve_activity_cutoff(360, 0) == 5000
    assert resolve_activity_cutoff(360, -5) == 5000
    assert resolve_activity_cutoff(360, "junk") == 5000
    # No tempo at all: the stored ActivityCutoff default 5000.
    assert resolve_activity_cutoff(None) == 5000
    assert resolve_activity_cutoff(0) == 5000
    assert resolve_activity_cutoff(None, 50000) == 5000


def test_split_uses_hyperparams_factor():
    hp = {"activity_cutoff_factor_milli": 50000, "fetched": True}
    split = split_active_voters(
        {"voters": [voter(1, 1, VEC, last_update=4900),
                    voter(2, 1, VEC, last_update=5000)]}, 99, hyperparams=hp)
    assert split["cutoff_blocks"] == 4950
    assert split["activity_cutoff_factor_milli"] == 50000
    assert [v["uid"] for v in split["weights"]["voters"]] == [1]
    assert [i["uid"] for i in split["inactive"]] == [2]
    # Explicit cutoff_blocks still wins over hyperparams.
    split = split_active_voters(
        {"voters": [voter(1, 1, VEC, last_update=4900)]}, 99,
        cutoff_blocks=100, hyperparams=hp)
    assert split["cutoff_blocks"] == 100


def _voter_with_validator(uid, stake, vec, last_update=10, is_validator=True):
    v = voter(uid, stake, vec, last_update=last_update)
    v["is_validator"] = is_validator
    return v


def test_non_validator_rows_excluded_and_reported():
    # R20: is_validator False rows must not pass the voter filter, but
    # must be reported in their own bucket — never silently dropped.
    voters = [
        _voter_with_validator(1, 100, VEC),
        _voter_with_validator(2, 100, VEC, is_validator=False),  # fresh, would pass recency
        _voter_with_validator(3, 900, VEC, last_update=7_000_000, is_validator=False),
        _voter_with_validator(4, 100, VEC),  # no is_validator key at all
    ]
    del voters[3]["is_validator"]  # missing field: kept as a validator
    split = split_active_voters({"voters": voters}, 360)
    assert [v["uid"] for v in split["weights"]["voters"]] == [1, 4]
    # non_validators is stake-desc (uid 3 holds 900 of 1200 stake).
    assert [r["uid"] for r in split["non_validators"]] == [3, 2]
    assert split["non_validators"][0]["stake"] == 900
    assert split["non_validators"][1]["stake"] == 100
    assert split["non_validators"][1]["stake_share_all_voters"] == pytest.approx(100 / 1200)
    assert split["inactive"] == []  # the stale non-validator is NOT double-counted


def test_non_validator_exclusion_counts_in_analyze():
    # 20 voters, 3 non-validators (15%): active set drops by exactly 3
    # and the bucket reports them; pairs/effective counts use validators only.
    voters = [_voter_with_validator(u, 100, VEC, is_validator=(u > 3))
              for u in range(1, 21)]
    a = analyze_snapshot(record(voters))
    assert a["activity"]["active_voters"] == 17
    assert a["activity"]["n_non_validators"] == 3
    assert sorted(r["uid"] for r in a["activity"]["non_validators"]) == [1, 2, 3]
    assert a["effective"]["voters"] == 17
    assert a["yuma"]["n_non_validator_voters"] == 3
    assert a["yuma"]["n_voters_total"] == 20


def test_analyze_missing_weights_degrades_gracefully():
    rec = record([voter(1, 100, VEC)])
    del rec["weights"]
    a = analyze_snapshot(rec)
    assert a["error"] is not None and "'weights'" in a["error"]
    assert a["activity"]["active_voters"] == 0
    assert a["pairs_total"] == 0
    assert a["yuma"]["n_active_voters"] == 0


def test_analyze_missing_metagraph_names_the_error():
    rec = record([voter(1, 100, VEC)])
    del rec["metagraph"]
    a = analyze_snapshot(rec)
    assert a["error"] is not None and "'metagraph'" in a["error"]
    assert a["emission"]["neurons"] == 0
    assert a["activity"]["active_voters"] == 1
