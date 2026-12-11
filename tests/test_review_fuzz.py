"""R19 edge-case fuzz review — adversarial edge tests (NEW FILE ONLY).

Scope: ``analyze_snapshot`` / ``yuma_epoch`` / ``copy_lag_v2`` /
``replay.timeline`` + ``alert_conditions`` / ``report`` rendering /
``inject_collusion_boost_yuma`` on degenerate and adversarial inputs, plus a
seeded randomized fuzz over the vector primitives.

Rules for this file (per the R19 brief):
* Tests assert the DESIRED robust behaviour. Nothing in src/ or in existing
  tests is fixed here.
* If a test FAILS, that is a FINDING for the coordinator: the test stays
  failing and is reported with the exact exception/behaviour — never
  silently skipped, xfailed, or weakened to pass.
* Synthetic records only; no network, no wallet, no TAO.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics.attack import inject_collusion_boost_yuma
from forensics.copylag import _epoch_map, copy_lag_v2
from forensics.detectors import (
    analyze_snapshot,
    cosine,
    effective_independent_voters,
    tv_distance,
    voter_vectors,
)
from forensics.replay import alert_conditions, timeline
from forensics.report import render_html, render_markdown
from forensics.yuma import yuma_epoch


# --------------------------------------------------------------------------- #
# Builders (same record shape as tests/test_detectors.py and
# tests/test_forensics_extra.py)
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


_UNSET = object()


def _hist_record(epoch, tempo=360, fvec=None, lvec=None, block=_UNSET,
                 consensus=None, lub_f=None, lub_l=None):
    """One copy-lag-v2 history snapshot in ``epoch``.

    Leader uid 1, follower uid 2, both active (last_update=10), both with
    last_update_block set so the follower's update is AFTER the leader's
    (ordering gate passes). ``consensus`` is the stored per-neuron consensus
    vector for the lagged-epoch baseline.
    """
    block = epoch * (tempo or 360) if block is _UNSET else block
    fvec = fvec if fvec is not None else {10: 0.5, 11: 0.5}
    lvec = lvec if lvec is not None else {10: 0.7, 11: 0.3}
    consensus = consensus if consensus is not None else {10: 0.7, 11: 0.3}
    lub_f = (block - 5) if (lub_f is None and block is not None) else lub_f
    lub_l = (block - 50) if (lub_l is None and block is not None) else lub_l
    return {
        "netuid": 99, "subnet_name": "TestNet", "block": block,
        "captured_at": "2026-12-08T00:00:00+00:00", "tempo": tempo,
        "metagraph": {"subnet": {"tempo": tempo, "mechanism_count": 1},
                      "neurons": [{"uid": m, "consensus": c, "incentive": c}
                                  for m, c in consensus.items()]},
        "weights": {"voters": [
            {"uid": 1, "stake": 1000, "last_update": 10,
             "last_update_block": lub_l,
             "entries": [{"uid": m, "share": x} for m, x in lvec.items()]},
            {"uid": 2, "stake": 100, "last_update": 10,
             "last_update_block": lub_f,
             "entries": [{"uid": m, "share": x} for m, x in fvec.items()]},
        ]},
    }


def _degenerate_records():
    """(id, record) pairs for the report-rendering sweep (§5)."""
    return [
        ("zero-voters", record([], neurons=(), name=None, block=None, tempo=None)),
        ("one-voter", record([(1, 100, {10: 1.0})])),
        ("all-zero-shares",
         {"netuid": 99, "subnet_name": "TestNet", "block": 12345,
          "captured_at": "2026-12-08T00:00:00+00:00", "tempo": 360,
          "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                        "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.6},
                                    {"uid": 1, "mechid": 0, "incentive": 0.4}]},
          "weights": {"voters": [{"uid": 1, "stake": 100, "last_update": 10,
                                  "entries": [{"uid": 9, "share": 0.0}]}]}}),
        ("zero-total-stake",
         record([(1, 0, {10: 1.0}), (2, 0, {11: 1.0})])),
        ("duplicate-uid-rows",
         {"netuid": 99, "subnet_name": "TestNet", "block": 12345,
          "captured_at": "2026-12-08T00:00:00+00:00", "tempo": 360,
          "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                        "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.6},
                                    {"uid": 1, "mechid": 0, "incentive": 0.4}]},
          "weights": {"voters": [
              {"uid": 1, "stake": 100, "last_update": 10,
               "entries": [{"uid": 10, "share": 1.0}]},
              {"uid": 1, "stake": 999, "last_update": 10,
               "entries": [{"uid": 11, "share": 1.0}]},
          ]}}),
        ("tempo-none", record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})], tempo=None)),
        ("block-none", record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})], block=None)),
    ]


# =========================================================================== #
# (1) analyze_snapshot on degenerate inputs
# =========================================================================== #
def test_analyze_zero_voters():
    a = analyze_snapshot(record([]))
    assert a["effective"]["voters"] == 0
    assert a["effective"]["effective_voters"] == 0.0
    assert a["pairs_total"] == 0
    assert a["activity"]["active_voters"] == 0
    assert a["copy_lag"] == []
    assert a["yuma"]["n_active_voters"] == 0


def test_analyze_one_voter():
    a = analyze_snapshot(record([(1, 100, {10: 1.0})]))
    assert a["effective"]["voters"] == 1
    assert a["effective"]["effective_voters"] == 1.0
    assert a["pairs_total"] == 0
    assert a["clusters_099"] == []


def test_analyze_voters_with_empty_entries():
    rec = record([(1, 100, {}), (2, 100, {10: 1.0})])
    a = analyze_snapshot(rec)
    assert a["effective"]["voters"] == 2
    assert a["pairs_total"] == 1
    assert a["top_pairs"][0]["cosine"] == 0.0  # empty vector ~ nothing
    assert a["effective"]["clusters"] == 2     # empty voter must not cluster


def test_analyze_all_zero_shares():
    rec = {"netuid": 99, "subnet_name": "TestNet", "block": 12345,
           "captured_at": "2026-12-08T00:00:00+00:00", "tempo": 360,
           "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                         "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.6},
                                     {"uid": 1, "mechid": 0, "incentive": 0.4}]},
           "weights": {"voters": [{"uid": 1, "stake": 100, "last_update": 10,
                                   "entries": [{"uid": 9, "share": 0.0}]}]}}
    a = analyze_snapshot(rec)
    assert a["effective"]["voters"] == 1
    assert a["yuma"]["n_active_voters"] == 1
    assert a["yuma"]["tv_incentive"] == pytest.approx(0.5)  # computed {9: 0} vs stored


def test_analyze_duplicate_uid_rows():
    rec = {"netuid": 99, "subnet_name": "TestNet", "block": 12345,
           "captured_at": "2026-12-08T00:00:00+00:00", "tempo": 360,
           "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                         "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.6},
                                     {"uid": 1, "mechid": 0, "incentive": 0.4}]},
           "weights": {"voters": [
               {"uid": 1, "stake": 100, "last_update": 10,
                "entries": [{"uid": 10, "share": 1.0}]},
               {"uid": 1, "stake": 999, "last_update": 10,
                "entries": [{"uid": 11, "share": 1.0}]},
           ]}}
    a = analyze_snapshot(rec)
    # Duplicate uid rows collapse to one voter vector (last wins, pinned).
    assert a["effective"]["voters"] == 1
    assert a["effective"]["effective_voters"] == 1.0
    assert a["pairs_total"] == 0
    assert a["distinct_vectors"] == 1


def test_analyze_zero_total_stake():
    a = analyze_snapshot(record([(1, 0, {10: 1.0}), (2, 0, {11: 1.0})]))
    assert a["effective"]["voters"] == 2
    assert a["effective"]["effective_voters"] == 0.0  # pinned quirk: no stake -> 0
    assert a["yuma"]["n_active_voters"] == 2
    assert a["yuma"]["total_stake"] if "total_stake" in a["yuma"] else True


def test_analyze_tempo_none():
    a = analyze_snapshot(record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})], tempo=None))
    assert a["tempo"] is None
    assert a["activity"]["cutoff_blocks"] == 5000  # activity_cutoff_blocks(None)
    assert all(s["epochs_since_update"] is None for s in a["staleness"])


def test_analyze_tempo_zero():
    a = analyze_snapshot(record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})], tempo=0))
    assert a["tempo"] == 0
    assert a["activity"]["cutoff_blocks"] == 5000  # 0 is falsy -> default
    assert all(s["epochs_since_update"] is None for s in a["staleness"])


def test_analyze_block_none():
    a = analyze_snapshot(record([(1, 100, {10: 1.0})], block=None))
    assert a["block"] is None
    assert a["netuid"] == 99


def test_analyze_missing_neurons():
    rec = record([(1, 100, {10: 1.0})])
    rec["metagraph"] = {"subnet": {"tempo": 360, "mechanism_count": 1}}
    a = analyze_snapshot(rec)
    assert a["emission"]["neurons"] == 0
    assert a["operators"]["owner_uids"] == []
    assert a["effective"]["voters"] == 1


def test_analyze_missing_metagraph():
    # FINDING (expected to fail at review time): analyze_snapshot does
    # record["metagraph"] directly, so a record without metagraph raises
    # KeyError instead of degrading gracefully like the .get() accessors
    # elsewhere (operator_annotations, validate_yuma, emission).
    rec = record([(1, 100, {10: 1.0})])
    del rec["metagraph"]
    a = analyze_snapshot(rec)
    assert a["netuid"] == 99
    assert a["emission"]["neurons"] == 0


def test_analyze_mechanism_count_2():
    rec = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])
    rec["metagraph"]["subnet"]["mechanism_count"] = 2
    a = analyze_snapshot(rec)
    assert a["mechanism_count"] == 2
    assert a["mechanism_warning"] is not None
    assert "mechanism 0 only" in a["mechanism_warning"]


def test_analyze_netuid_zero_raises():
    with pytest.raises(ValueError, match="netuid 0"):
        analyze_snapshot(record([(1, 100, {10: 1.0})], netuid=0))


# =========================================================================== #
# (2) yuma_epoch edges
# =========================================================================== #
def test_yuma_empty_vectors():
    out = yuma_epoch({}, {})
    assert out == {"consensus": {}, "incentive": {}, "rank": {}, "vtrust": {},
                   "total_stake": 0.0, "kappa": 0.5, "voters": [], "miners": []}
    # Stakes for uids not in vectors are ignored, not an error.
    out2 = yuma_epoch({}, {5: 100.0})
    assert out2["total_stake"] == 0.0 and out2["voters"] == []


def test_yuma_single_voter():
    out = yuma_epoch({1: {10: 0.7, 11: 0.3}}, {1: 250.0})
    assert out["consensus"] == {10: 0.7, 11: 0.3}
    assert out["incentive"] == pytest.approx({10: 0.7, 11: 0.3})
    assert out["vtrust"] == {1: 1.0}
    assert sum(out["incentive"].values()) == pytest.approx(1.0)


@pytest.mark.parametrize("kappa", [0.01, 1.0])
def test_yuma_kappa_boundaries_ok(kappa):
    out = yuma_epoch({1: {10: 1.0}, 2: {10: 1.0}}, {1: 100.0, 2: 100.0}, kappa=kappa)
    assert out["kappa"] == kappa
    assert out["consensus"] == {10: 1.0}
    assert out["incentive"] == {10: 1.0}


@pytest.mark.parametrize("kappa", [0, -0.5, 1.5, 2.0])
def test_yuma_kappa_invalid_raises(kappa):
    with pytest.raises(ValueError, match="kappa must be in"):
        yuma_epoch({1: {10: 1.0}}, {1: 100.0}, kappa=kappa)


def test_yuma_zero_stakes():
    out = yuma_epoch({1: {10: 1.0}, 2: {11: 1.0}}, {1: 0.0, 2: 0.0})
    assert out["total_stake"] == 0.0
    assert out["consensus"] == {10: 0.0, 11: 0.0}
    assert out["incentive"] == {10: 0.0, 11: 0.0}
    assert out["vtrust"] == {1: 0.0, 2: 0.0}


def test_yuma_miners_in_one_vector_only():
    out = yuma_epoch({1: {10: 0.6, 11: 0.4}, 2: {10: 1.0}},
                     {1: 100.0, 2: 100.0}, kappa=0.5)
    assert out["miners"] == [10, 11]
    assert out["consensus"][11] == pytest.approx(0.4)  # only voter 1 weights it
    assert out["consensus"][10] == pytest.approx(1.0)
    assert sum(out["incentive"].values()) == pytest.approx(1.0)
    assert out["incentive"] == pytest.approx({10: 0.8, 11: 0.2})


def test_yuma_kappa_one_requires_unanimity():
    # kappa=1.0: the threshold is the whole stake, so consensus is the
    # MINIMUM weight across voters (last voter in descending order decides).
    out = yuma_epoch({1: {10: 0.8, 11: 0.2}, 2: {10: 0.4, 11: 0.6}},
                     {1: 100.0, 2: 100.0}, kappa=1.0)
    assert out["consensus"] == {10: 0.4, 11: 0.2}


# =========================================================================== #
# (3) copy_lag_v2 edges
# =========================================================================== #
def test_copylag_v2_empty_history():
    out = copy_lag_v2([])
    assert out["flagged"] == [] and out["below_threshold"] == []
    assert out["reason"] == "empty_history: no snapshots supplied"
    assert out["epochs_available"] == 0


def test_copylag_v2_single_record():
    out = copy_lag_v2([_hist_record(0)])
    assert out["flagged"] == []
    assert out["epochs_available"] == 1
    assert "insufficient_epochs" in out["reason"]


def test_copylag_v2_records_missing_block_or_tempo():
    r_no_block = _hist_record(0, block=None)
    r_no_tempo = _hist_record(1, tempo=None)
    r_no_weights = _hist_record(2)
    del r_no_weights["weights"]
    r_no_both = _hist_record(3, block=None, tempo=None)
    out = copy_lag_v2([r_no_block, r_no_tempo, r_no_weights, r_no_both])
    assert out["records_skipped_no_block_or_tempo"] == 4
    assert out["epochs_available"] == 0
    assert out["flagged"] == []
    assert "insufficient_epochs" in out["reason"]


def test_copylag_v2_non_consecutive_epochs():
    hist = [_hist_record(e) for e in (0, 1, 3, 4)]  # gap at epoch 2
    out = copy_lag_v2(hist)
    assert out["epochs_available"] == 4
    assert out["epochs_used"] == 0
    assert out["flagged"] == []
    assert "insufficient_epochs" in out["reason"]


def test_copylag_v2_reverse_order_identical():
    hist = [_hist_record(e) for e in range(4)]
    fwd = copy_lag_v2(hist)
    rev = copy_lag_v2(list(reversed(hist)))
    # A real calibration must have happened (not a trivial early return).
    assert fwd["epochs_used"] == 3
    assert fwd["margin"] == 0.0
    assert fwd["pairs_tested"] == 2
    assert fwd["reason"] == "no_pairs_above_margin: no ordered pair scored above the calibrated margin"
    assert rev == fwd  # history order must not change the verdict


def test_copylag_v2_duplicate_epoch_latest_wins():
    base = [_hist_record(e) for e in range(4)]
    dup = _hist_record(1, block=460)  # same epoch 1, later block, same vectors
    epoch_map, skipped = _epoch_map(base + [dup])
    assert skipped == 0
    assert epoch_map[1]["block"] == 460  # latest snapshot per epoch wins
    assert len(epoch_map) == 4           # duplicate epoch is NOT a 5th epoch
    out_dup = copy_lag_v2(base + [dup])
    out_base = copy_lag_v2(base)
    for key in ("flagged", "below_threshold", "margin", "epochs_used",
                "epochs_available", "pairs_tested", "reason"):
        assert out_dup[key] == out_base[key]


# =========================================================================== #
# (4) replay.timeline + alert_conditions on 0/1-record histories
# =========================================================================== #
def test_timeline_empty_history():
    assert timeline([]) == []


def test_timeline_single_record():
    rec = record([(1, 100, {10: 1.0}), (2, 100, {11: 1.0})])
    rows = timeline([rec])
    assert len(rows) == 1
    assert rows[0]["voters"] == 2
    assert rows[0]["effective_voters"] == 2.0
    assert rows[0]["pairs_total"] == 1


def test_timeline_single_degenerate_record():
    rows = timeline([record([], neurons=(), name=None, block=None, tempo=None)])
    assert len(rows) == 1
    assert rows[0]["voters"] == 0
    assert rows[0]["effective_voters"] == 0.0
    assert rows[0]["pairs_total"] == 0
    assert rows[0]["copy_lag_signals"] == 0


def test_alert_conditions_empty_and_single():
    assert alert_conditions([]) == []
    assert alert_conditions([record([(1, 100, {10: 1.0})])]) == []


def test_alert_conditions_two_degenerate_records():
    rec = record([], neurons=(), name=None, block=None, tempo=None)
    assert alert_conditions([rec, rec]) == []  # no crash, no phantom alert


# =========================================================================== #
# (5) report rendering on the degenerate analyses from (1)
# =========================================================================== #
@pytest.mark.parametrize("label,rec", _degenerate_records(),
                         ids=[label for label, _ in _degenerate_records()])
def test_render_markdown_degenerate(label, rec):
    a = analyze_snapshot(rec)
    md = render_markdown(rec, a)
    assert isinstance(md, str) and len(md) > 100
    assert md.startswith("# Incentive Forensics — SN99")
    assert "Signals, not accusations" in md


@pytest.mark.parametrize("label,rec", _degenerate_records(),
                         ids=[label for label, _ in _degenerate_records()])
def test_render_html_degenerate(label, rec):
    a = analyze_snapshot(rec)
    h = render_html(rec, a)
    assert isinstance(h, str) and len(h) > 100
    assert h.startswith("<!doctype html>")
    assert h.rstrip().endswith("</html>")
    assert "Signals, not accusations" in h


# =========================================================================== #
# (6) inject_collusion_boost_yuma: target absent + colluders >= voter count
# =========================================================================== #
def test_collusion_boost_yuma_target_absent():
    rec = record([(1, 1000, {10: 0.6, 11: 0.4}),
                  (2, 100, {10: 0.5, 11: 0.5}),
                  (3, 50, {12: 1.0})])
    out = inject_collusion_boost_yuma(rec, 999, colluders=3)
    assert out["colluders"] and set(out["colluders"]) == {1, 2, 3}
    assert out["yuma_target_share_before"] == 0.0  # 999 in no vector
    assert out["yuma_target_share_after"] == 1.0   # all-in on 999 moves it to 1.0


def test_collusion_boost_yuma_colluders_exceed_voter_count():
    rec = record([(1, 1000, {10: 0.6, 11: 0.4}),
                  (2, 100, {10: 0.5, 11: 0.5}),
                  (3, 50, {12: 1.0})])
    out = inject_collusion_boost_yuma(rec, 999, colluders=99)
    assert len(out["colluders"]) == 3  # capped at the voter count, no crash
    assert set(out["colluders"]) == {1, 2, 3}
    assert out["colluder_stake_share"] == pytest.approx(1.0)
    assert out["yuma_target_share_after"] == 1.0


# =========================================================================== #
# (7) Seeded randomized fuzz over the vector primitives
# =========================================================================== #
def test_randomized_fuzz_invariants():
    """~200 random voter sets through voter_vectors / cosine / tv_distance /
    effective_independent_voters.

    Invariants (seeded RNG 20261211, deterministic):
    * cosine in [-1, 1] modulo float error, never NaN;
    * TV distance in [0, 1], never NaN (vectors are simplex-normalised);
    * effective voters in [1, n] when total stake > 0, never NaN;
    * effective_stake_only / effective_soft in [1, n] when total stake > 0.
    """
    rng = random.Random(20261211)
    trials = 200
    stake_positive_trials = 0
    for _ in range(trials):
        n_voters = rng.randint(1, 8)
        n_miners = rng.randint(1, 6)
        voters = []
        for u in range(1, n_voters + 1):
            if rng.random() < 0.05:
                entries = {}  # empty-entries voter
            else:
                raw = [rng.random() for _ in range(n_miners)]
                tot = sum(raw)
                entries = {10 + j: (x / tot if tot > 0 else 0.0)
                           for j, x in enumerate(raw)}
            stake = 0.0 if rng.random() < 0.1 else rng.uniform(1, 1000)
            voters.append((u, stake, entries))
        w = weights(voters)
        vecs = voter_vectors(w)
        assert set(vecs) == set(range(1, n_voters + 1))
        total_stake = sum(s for _, s, _ in voters)
        if total_stake > 0:
            stake_positive_trials += 1
        uids = sorted(vecs)
        for i, a in enumerate(uids):
            for b in uids[i + 1:]:
                c = cosine(vecs[a], vecs[b])
                assert not math.isnan(c), f"cosine NaN: {vecs[a]} vs {vecs[b]}"
                assert -1.0 - 1e-9 <= c <= 1.0 + 1e-9, f"cosine out of range: {c}"
                t = tv_distance(vecs[a], vecs[b])
                assert not math.isnan(t), f"TV NaN: {vecs[a]} vs {vecs[b]}"
                assert -1e-9 <= t <= 1.0 + 1e-9, f"TV out of range: {t}"
        eff = effective_independent_voters(w)
        for key, val in eff.items():
            assert not (isinstance(val, float) and math.isnan(val)), f"NaN in {key}: {eff}"
        assert eff["voters"] == n_voters
        assert eff["clusters"] <= n_voters
        if total_stake > 0:
            assert 1.0 - 1e-9 <= eff["effective_voters"] <= n_voters + 1e-9, eff
            assert 1.0 - 1e-9 <= eff["effective_stake_only"] <= n_voters + 1e-9, eff
            assert 1.0 - 1e-9 <= eff["effective_soft"] <= n_voters + 1e-9, eff
    # The [1, n] branch must actually have been exercised, not vacuously true.
    assert stake_positive_trials >= 100, stake_positive_trials
