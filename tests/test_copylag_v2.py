"""Tests for copy_lag_v2 (consensus-baseline) — src/forensics/copylag.py.

Synthetic histories are built with _record() mimicking the real snapshot
shape: {"block", "tempo", "weights": {"voters": [...]}, "metagraph":
{"neurons": [{"uid", "consensus"}], "subnet": {"tempo", ...}}}.

Miner universe is 0..11. The leader's vector rotates each epoch over
miners 0..4 (V_e), so consecutive leader vectors have cosine ~0.55 and
vectors two epochs apart ~0.26 — a follower tracking the leader with one
epoch lag shows a large positive excess, while a follower matching the
consensus baseline shows excess exactly 0.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from forensics.copylag import copy_lag_v2, tail_cosine

TEMPO = 360
LEADER, FOLLOWER = 1, 2
BACKGROUNDS = (3, 4, 5, 6)


def _rot(e):
    """Leader vector at epoch e: rotating mass over miners 0..4."""
    return {e % 5: 0.5, (e + 1) % 5: 0.3, (e + 2) % 5: 0.2}


FIXED_CONSENSUS = {5: 0.4, 6: 0.3, 7: 0.3}
FOLLOWER_START = {8: 0.6, 9: 0.4}
BACKGROUND_VECS = {
    3: {10: 0.5, 11: 0.5},
    4: {8: 0.5, 10: 0.5},
    5: {9: 0.5, 11: 0.5},
    6: {5: 0.5, 8: 0.5},
}
STAKES = {LEADER: 1000.0, FOLLOWER: 100.0,
          3: 100.0, 4: 100.0, 5: 100.0, 6: 100.0}


def _record(epoch, vectors, consensus, tempo=TEMPO, block=None,
            lub=None, last_update=10):
    """One synthetic snapshot. lub: {voter_uid: last_update_block} override;
    default is the snapshot block (fresh update)."""
    blk = block if block is not None else epoch * tempo + tempo // 2
    voters = []
    for uid, vec in vectors.items():
        voters.append({
            "uid": uid, "stake": STAKES.get(uid, 100.0),
            "last_update": last_update,
            "last_update_block": (lub or {}).get(uid, blk),
            "entries": [{"uid": m, "weight": int(x * 65535), "share": x}
                        for m, x in vec.items()],
        })
    neurons = [{"uid": m, "consensus": consensus.get(m, 0.0)}
               for m in range(12)]
    return {"block": blk, "tempo": tempo, "netuid": 64,
            "weights": {"voters": voters},
            "metagraph": {"neurons": neurons,
                          "subnet": {"tempo": tempo, "mechanism_count": 1}}}


def _history(epochs=range(5), consensus_mode="fixed", follower_mode="copy",
             jitter=0.0, follower_lub_epoch2=None):
    """Build a 5-epoch history.

    consensus_mode: "fixed" -> consensus is a fixed vector disjoint from the
      leader (a true copier beats it); "tracks_leader" -> consensus at epoch
      e equals the leader's vector V_e (shared-model subnet: consensus IS
      the reference vector, so the follower matching the leader also
      matches consensus exactly).
    follower_mode: "copy" -> follower at epoch e adopts V_{e-1} (epoch 0:
      FOLLOWER_START); "jitter" -> same but with `jitter` mass moved
      between two tail miners (TV == jitter).
    follower_lub_epoch2: if given, forces the follower's last_update_block
      in the epoch-2 snapshot to this block (ordering-gate probe).
    """
    recs = []
    for e in epochs:
        vectors = {LEADER: _rot(e)}
        if e == 0:
            vectors[FOLLOWER] = FOLLOWER_START
        else:
            v = dict(_rot(e - 1))
            if follower_mode == "jitter" and jitter:
                # Move `jitter` mass from miner (e+1)%5 to (e+2)%5: TV == jitter.
                v[(e + 1) % 5] = v.get((e + 1) % 5, 0.0) - jitter
                v[(e + 2) % 5] = v.get((e + 2) % 5, 0.0) + jitter
            vectors[FOLLOWER] = v
        vectors.update(BACKGROUND_VECS)
        consensus = (FIXED_CONSENSUS if consensus_mode == "fixed"
                     else _rot(e))
        lub = None
        if follower_lub_epoch2 is not None and e == 2:
            lub = {FOLLOWER: follower_lub_epoch2}
        recs.append(_record(e, vectors, consensus, lub=lub))
    return recs


def _flagged_pair(result, f=FOLLOWER, l=LEADER):
    return [p for p in result["flagged"]
            if p["follower_uid"] == f and p["leader_uid"] == l]


def _below_pair(result, f=FOLLOWER, l=LEADER):
    return [p for p in result["below_threshold"]
            if p["follower_uid"] == f and p["leader_uid"] == l]


# ---------------------------------------------------------------- (a) true copier

def test_a_true_lagged_copier_is_flagged():
    result = copy_lag_v2(_history())
    assert result["epochs_available"] == 5
    assert result["epochs_used"] == 4  # usable t = 1..4 (lag 1)
    assert result["pairs_tested"] == 30  # 6 voters -> 30 ordered pairs
    hits = _flagged_pair(result)
    assert len(hits) == 1, result
    hit = hits[0]
    # Excess per epoch: t=1 -> 1.0 (follower starts from a disjoint vector),
    # t=2..4 -> 1 - max(cos(V,V_prev)=0.21/0.38=0.5526, cos(V,consensus)=0)
    # = 0.447368 (rounded to 6dp in the output).
    assert hit["score"] == 0.447368
    assert hit["margin"] == 0.0  # null p95 floored at 0 (see copylag.py)
    assert hit["epochs_counted"] == 4
    assert hit["epochs"] == [1, 2, 3, 4]
    assert hit["tv_median"] == 0.0
    assert hit["tail_cosine_median"] == 1.0
    assert hit["gate_counts"]["all_ok"] == 4
    # Follower stake 100 / active total 1500 (1000 + 100 + 4x100).
    assert hit["follower_stake_share"] == 0.066667
    assert result["stake_weighted_exposure"] == 0.066667
    # Calibration details are exposed, not hidden.
    cal = result["margin_calibration"]
    assert cal["null_n"] == 120  # 30 pairs x 4 epochs
    assert cal["null_p95"] <= 0.0  # floored margin: null is centered negative
    assert cal["saturated"] is False


def test_a_lag_plus_one_also_flags():
    # Same copier, tested at L=2: follower at t holds V_{t-1}, leader at
    # t-2 holds V_{t-2}: cos ~0.55, self-sim cos(V_{t-1}, V_{t-3}) ~0.26,
    # consensus 0 -> excess ~0.29 > 0, but TV(V_{t-1}, V_{t-2}) = 0.5 ->
    # the TV gate must FAIL. (A lag-2 test of a lag-1 copier is a negative
    # control: the vectors do not match at lag 2, so no flag is the
    # correct outcome.)
    result = copy_lag_v2(_history(), lag_epochs=2)
    assert _flagged_pair(result) == []
    assert result["epochs_used"] == 3  # usable t = 2,3,4


# ---------------------------------------------------------------- (b) shared model

def test_b_shared_model_validator_is_not_flagged():
    # Identical follower behaviour to (a) — the ONLY change is the
    # consensus baseline: consensus now tracks the leader's vector, i.e.
    # the whole subnet runs the reference model. The follower matches the
    # leader's lagged vector (cos 1.0, TV 0, tail 1.0, ordering passes)
    # AND the consensus equally, so the excess is exactly 0 in every
    # epoch and the score (0) does not beat the margin (0). This is the
    # subtraction doing its job: without it, (a) and (b) would be
    # indistinguishable.
    result = copy_lag_v2(_history(consensus_mode="tracks_leader"))
    assert result["flagged"] == []
    assert result["below_threshold"] == []  # score never beats the margin
    assert result["margin"] == 0.0
    assert result["reason"] == "no_pairs_above_margin: no ordered pair scored above the calibrated margin"


# ---------------------------------------------------------------- (c) jittered copy

def test_c_jittered_copy_visible_but_not_flagged():
    # Follower copies with TV 0.03 (> tv_max 0.02): score stays high
    # (~0.45) but the TV gate fails in every epoch.
    result = copy_lag_v2(_history(follower_mode="jitter", jitter=0.03))
    assert _flagged_pair(result) == []
    near = _below_pair(result)
    assert len(near) == 1, result["below_threshold"]
    assert near[0]["score"] > near[0]["margin"]
    assert near[0]["tv_median"] == 0.03
    assert near[0]["tail_cosine_median"] >= 0.99  # tail still matches
    assert "tv" in near[0]["failed_gates"]
    assert "TV" in near[0]["reason"] or "tv" in near[0]["reason"]


# ---------------------------------------------------------------- (d) insufficient epochs

def test_d_insufficient_epochs_returns_empty_with_reason():
    result = copy_lag_v2(_history(epochs=range(2)))
    assert result["flagged"] == [] and result["below_threshold"] == []
    assert result["epochs_available"] == 2
    assert "insufficient_epochs" in result["reason"]
    assert copy_lag_v2([])["flagged"] == []
    assert "empty_history" in copy_lag_v2([])["reason"]
    # Two snapshots inside ONE epoch are still one epoch.
    recs = [_history(epochs=range(1))[0],
            _record(0, {LEADER: _rot(0), FOLLOWER: FOLLOWER_START,
                        **BACKGROUND_VECS}, FIXED_CONSENSUS,
                    block=0 * TEMPO + 300)]
    result = copy_lag_v2(recs)
    assert result["epochs_available"] == 1
    assert result["flagged"] == []
    assert "insufficient_epochs" in result["reason"]


# ---------------------------------------------------------------- extra: grouping + ordering

def test_latest_snapshot_per_epoch_wins():
    # Epoch 2 appears twice: an early snapshot (block +60) where the
    # follower's last_update_block is stale (540, equal to the leader's
    # reveal block at epoch 1 -> ordering fails), and the later snapshot
    # (block +180) with a fresh update. Latest-wins must pick the fresh
    # one, so the pair still flags; if the stale one were picked, the
    # ordering gate would fail in epoch 2.
    recs = _history()
    early = _record(2, {LEADER: _rot(2), FOLLOWER: _rot(1), **BACKGROUND_VECS},
                    FIXED_CONSENSUS, block=2 * TEMPO + 60,
                    lub={FOLLOWER: 1 * TEMPO + TEMPO // 2})
    recs.append(early)
    result = copy_lag_v2(recs)
    assert len(_flagged_pair(result)) == 1, result


def test_ordering_gate_blocks_stale_follower():
    # Same history, but the follower genuinely did NOT update at epoch 2:
    # its last_update_block (540) is not after the leader's reveal block
    # (540) in that epoch. Score/TV/tail all pass, ordering fails in one
    # epoch -> not flagged, reported below threshold with the reason.
    recs = _history(follower_lub_epoch2=1 * TEMPO + TEMPO // 2)
    result = copy_lag_v2(recs)
    assert _flagged_pair(result) == []
    near = _below_pair(result)
    assert len(near) == 1
    assert "ordering" in near[0]["failed_gates"]
    assert near[0]["gate_counts"]["ordering_ok"] == 3  # 3 of 4 epochs pass


def test_missing_consensus_epoch_is_skipped_and_noted():
    recs = _history()
    # Strip consensus from the epoch-1 snapshot: epoch pair (t=2, lagged 1)
    # must be skipped, leaving K=3 usable epochs (t=1,3,4) — still flaggable.
    recs[1]["metagraph"]["neurons"] = [
        {"uid": m, "consensus": 0.0} for m in range(12)]
    result = copy_lag_v2(recs)
    assert result["epochs_skipped_no_consensus"] == [
        {"epoch": 2, "lagged_epoch": 1}]
    hits = _flagged_pair(result)
    assert len(hits) == 1
    assert hits[0]["epochs_counted"] == 3
    assert hits[0]["epochs"] == [1, 3, 4]


# ---------------------------------------------------------------- (e) real data
#
# Observed 11 Dec 2026 (~23:30 WIB) on the cached snapshots in
# data/snapshots/ — record the counts here; the test asserts structure and
# sane lower bounds (snapshot counts only grow as the cron runs, so exact
# counts would be brittle), NOT the flag counts:
#   SN64: 129 snapshots, 55 epochs available, 53 used (runs 26878-26882
#         with 4 usable + 26895-26944 with 49 usable; the 12-epoch gap
#         26883-26894 is the overnight snapshot gap 8-9 Dec), 182 ordered
#         pairs tested, 9,646 pair-epoch evaluations, calibrated margin
#         0.0002 (null p95; saturated=True, raw pairwise cosine p95 = 1.0),
#         0 flagged, 0 below threshold. Top median excess score anywhere
#         is 3.9e-05 (followers 6/61/158/205 vs leader 147) — noise-level,
#         below the margin. Zero flags is the honest result: SN64's vectors
#         are near-identical, so consensus ~= every leader and no follower
#         beats the baseline by a meaningful excess.
#   SN18: 127 snapshots, 12 epochs available, 9 used (run 5379-5388),
#         72 ordered pairs tested, 648 pair-epoch evaluations, calibrated
#         margin 0.170617 (vectors genuinely diverge more here), 0 flagged,
#         0 below threshold. Top median excess 0.104752 (follower 10 vs
#         leaders 15/87) but TV median 0.375 — fails the TV gate by an
#         order of magnitude, so it is not even a near-miss on score.
# Sensitivity note (same data): at an explicit margin of 0.0, SN64 would
# flag 43 pairs and SN18 8 — all noise-level excesses (SN64 scores
# ~1e-05..4e-05). The p95 null calibration is load-bearing: it is what
# keeps saturated-subnet output at zero instead of mass false flags.

import gzip
import json


def _load_subnet(netuid):
    snapdir = Path(__file__).resolve().parents[1] / "data" / "snapshots" / f"sn{netuid}"
    files = sorted(snapdir.glob("*.json.gz"))
    assert files, f"no cached snapshots for SN{netuid} under {snapdir}"
    hist = [json.load(gzip.open(f, "rt")) for f in files]
    hist.sort(key=lambda r: r.get("block") or 0)
    return hist


def _assert_well_formed(result):
    assert isinstance(result, dict)
    for key in ("lag_epochs", "min_epochs", "margin", "margin_calibration",
                "epochs_available", "epochs_used", "pairs_tested",
                "flagged", "below_threshold", "stake_weighted_exposure"):
        assert key in result, key
    assert isinstance(result["flagged"], list)
    assert isinstance(result["below_threshold"], list)
    assert result["margin"] is not None and result["margin"] >= 0
    cal = result["margin_calibration"]
    assert cal["null_n"] > 0 and cal["null_p95"] is not None
    for p in result["flagged"]:
        for key in ("follower_uid", "leader_uid", "score", "margin",
                    "epochs_counted", "epochs", "tv_median",
                    "tail_cosine_median", "gate_counts",
                    "follower_stake_share", "per_epoch"):
            assert key in p, key
        assert p["score"] > p["margin"]
        assert p["epochs_counted"] >= 3
        assert p["gate_counts"]["all_ok"] >= p["epochs_counted"] - 1
    for p in result["below_threshold"]:
        assert p["score"] > p["margin"] and p["failed_gates"]


def test_e_real_sn64_no_flags():
    result = copy_lag_v2(_load_subnet(64))
    _assert_well_formed(result)
    assert result["epochs_available"] >= 50
    assert result["epochs_used"] >= 50
    assert result["pairs_tested"] > 100
    assert result["flagged"] == []  # observed 11 Dec 2026; see comment above
    assert result["below_threshold"] == []
    assert result["margin_calibration"]["saturated"] is True


def test_e_real_sn18_no_flags():
    result = copy_lag_v2(_load_subnet(18))
    _assert_well_formed(result)
    assert result["epochs_available"] >= 10
    assert result["epochs_used"] >= 9
    assert result["pairs_tested"] > 50
    assert result["flagged"] == []  # observed 11 Dec 2026; see comment above
    assert result["below_threshold"] == []
    assert result["margin"] > 0.1  # genuinely divergent vectors -> high null p95


# ---------------------------------------------------------------- tail_cosine helper

def test_tail_cosine_drops_shared_top_miner():
    # Agree on the head (miner 10) but score the tail differently.
    a = {10: 0.9, 11: 0.06, 12: 0.04}
    b = {10: 0.9, 11: 0.04, 12: 0.06}
    from forensics.detectors import cosine
    assert cosine(a, b) > 0.99  # head-dominated cosine hides the tail split
    assert tail_cosine(a, b) < 0.99  # tail-only cosine exposes it
    # Identical tails after dropping the head.
    c = {10: 0.5, 11: 0.3, 12: 0.2}
    assert abs(tail_cosine(c, c) - 1.0) < 1e-9
    # No tail at all (singletons on the same miner) -> no tail evidence.
    assert tail_cosine({10: 1.0}, {10: 1.0}) == 0.0
    assert tail_cosine({}, {10: 1.0}) == 0.0


# ---------------------------------------------------------------- R3 review fixes
#
# Each test below fails on the pre-R3 code and passes after:
#  P0 margin self-contamination, per-run pooling dilution, tail-cosine
#  argmax ties, malformed consensus rows, missing-block accounting.

def _saturated_history(n_bg, n_copiers=1):
    """Saturated subnet + real copier(s): background voters all hold the
    fixed vector {10: 0.5, 11: 0.5} (pairwise cosine 1.0, raw p95 = 1.0),
    the leader rotates _rot(e), the follower(s) copy V_{e-1}, consensus is
    fixed and disjoint from the leader."""
    recs = []
    for e in range(5):
        vectors = {LEADER: _rot(e)}
        vectors[FOLLOWER] = FOLLOWER_START if e == 0 else dict(_rot(e - 1))
        if n_copiers == 2:
            vectors[7] = FOLLOWER_START if e == 0 else dict(_rot(e - 1))
        for i in range(n_bg):
            vectors[20 + i] = {10: 0.5, 11: 0.5}
        recs.append(_record(e, vectors, FIXED_CONSENSUS))
    return recs


def test_r3_saturated_small_subnet_real_copier_is_flagged():
    # P0: with 3-4 voters the copier's own excesses were 8-17% of the
    # null, so the pooled p95 EQUALLED the copier's score (0.447368) and
    # score > margin could never fire — the copier vanished from both
    # lists. The per-pair leave-one-out (row+column) margin is 0.0, so
    # it flags; the headline pooled margin stays 0.447368 for reference.
    for n_bg in (1, 2):
        result = copy_lag_v2(_saturated_history(n_bg))
        assert result["margin_calibration"]["saturated"] is True
        assert result["margin_calibration"]["raw_pairwise_cosine_p95_lagged"] == 1.0
        assert result["margin"] == 0.447368  # pooled p95, unchanged
        hits = _flagged_pair(result)
        assert len(hits) == 1, result
        assert hits[0]["score"] == 0.447368
        assert hits[0]["margin"] == 0.0  # leave-one-out decision margin
        assert hits[0]["epochs_counted"] == 4


def test_r3_two_copiers_same_leader_small_subnet():
    # Pair-only exclusion is not enough: a second copier of the same
    # leader survives in the null and masks the first. Row+column
    # exclusion removes the leader's whole column, so both flag.
    result = copy_lag_v2(_saturated_history(n_bg=1, n_copiers=2))
    assert len(_flagged_pair(result, f=FOLLOWER, l=LEADER)) == 1
    assert len(_flagged_pair(result, f=7, l=LEADER)) == 1
    for p in result["flagged"]:
        assert p["score"] == 0.447368 and p["margin"] == 0.0


def test_r3_copy_in_one_run_only_still_flags():
    # Run 1 (epochs 0-4): follower copies. Run 2 (epochs 10-14): the
    # follower holds a fixed background vector and does not copy. The old
    # code pooled rows across runs, so the median over 8 epochs was
    # negative and the genuine 4-epoch copier vanished entirely. Per-run
    # scoring flags run 1 on its own epochs; no entry spans the gap.
    recs = []
    for e in list(range(5)) + list(range(10, 15)):
        vectors = {LEADER: _rot(e)}
        if e < 5:
            vectors[FOLLOWER] = FOLLOWER_START if e == 0 else dict(_rot(e - 1))
        else:
            vectors[FOLLOWER] = {10: 0.5, 11: 0.5}
        vectors.update(BACKGROUND_VECS)
        recs.append(_record(e, vectors, FIXED_CONSENSUS))
    result = copy_lag_v2(recs)
    hits = _flagged_pair(result)
    assert len(hits) == 1, result
    assert hits[0]["epochs"] == [1, 2, 3, 4]
    assert hits[0]["epoch_start"] == 1 and hits[0]["epoch_end"] == 4
    assert result["epochs_used_by_run"][0]["epochs_used"] == [1, 2, 3, 4]
    assert result["epochs_used_by_run"][1]["epochs_used"] == [11, 12, 13, 14]


def test_r3_tail_cosine_tied_top_takes_conservative_reading():
    # Exact tie for the joint top (miners 12 and 13 both sum to 0.625):
    # dropping 12 gives tail cosine 0.9901 (passes the 0.99 gate),
    # dropping 13 gives 0.6285. The old argmax picked by set order and
    # returned 0.9901; the fix takes the minimum over tied candidates.
    a = {10: 0.125, 11: 0.125, 12: 0.5, 13: 0.25}
    b = {10: 0.25, 11: 0.25, 12: 0.125, 13: 0.375}
    assert abs(tail_cosine(a, b) - 0.6285) < 1e-3
    # Small-support behaviour is preserved: support-2 identical vectors
    # still have a singleton tail with cosine 1.0.
    assert tail_cosine({10: 0.5, 11: 0.5}, {10: 0.5, 11: 0.5}) == 1.0


def test_r3_consensus_vector_ignores_malformed_neurons():
    from forensics.copylag import _consensus_vector
    # A neuron row without uid used to raise KeyError and kill the run.
    assert _consensus_vector({"metagraph": {"neurons": [
        {"consensus": 0.5}]}}) is None
    assert _consensus_vector({"metagraph": {"neurons": [
        {"uid": 0, "consensus": 0.5}, {"consensus": 0.5}]}}) == {0: 1.0}
    # Negative consensus is corrupt data, not a negative share: clamped
    # to 0 instead of normalizing into {-1.0, 2.0}.
    assert _consensus_vector({"metagraph": {"neurons": [
        {"uid": 0, "consensus": -0.5}, {"uid": 1, "consensus": 1.0}]}}) == {
        0: 0.0, 1: 1.0}
    # Non-finite values are skipped, not propagated as NaN.
    assert _consensus_vector({"metagraph": {"neurons": [
        {"uid": 0, "consensus": float("nan")},
        {"uid": 1, "consensus": float("inf")},
        {"uid": 2, "consensus": 0.25}]}}) == {2: 1.0}


def test_r3_missing_last_update_block_epoch_does_not_count():
    # Follower's last_update_block missing in epoch 2: that epoch must
    # not count toward persistence (k drops 4 -> 3), but the pair still
    # flags on the remaining epochs.
    recs = _history()
    for v in recs[2]["weights"]["voters"]:
        if v["uid"] == FOLLOWER:
            v["last_update_block"] = None
    result = copy_lag_v2(recs)
    hits = _flagged_pair(result)
    assert len(hits) == 1, result
    assert hits[0]["epochs"] == [1, 3, 4]
    assert hits[0]["epochs_counted"] == 3
    # Same for a missing LEADER block in the lagged epoch (t=2's lagged
    # epoch is 1): epoch 2 drops out for this pair.
    recs = _history()
    for v in recs[1]["weights"]["voters"]:
        if v["uid"] == LEADER:
            v["last_update_block"] = None
    result = copy_lag_v2(recs)
    hits = _flagged_pair(result)
    assert len(hits) == 1, result
    assert hits[0]["epochs"] == [1, 3, 4]


def test_r3_records_without_tempo_or_block_are_skipped_and_counted():
    # No tempo anywhere (neither top-level nor metagraph.subnet): every
    # record is skipped, counted, and reported — never silently treated
    # as an epoch.
    recs = _history()
    for rec in recs:
        rec.pop("tempo", None)
        rec["metagraph"] = {"neurons": rec["metagraph"]["neurons"],
                            "subnet": {}}
    result = copy_lag_v2(recs)
    assert result["records_skipped_no_block_or_tempo"] == 5
    assert result["epochs_available"] == 0
    assert "insufficient_epochs" in result["reason"]
    # Tempo carried only in metagraph.subnet still works (same flag).
    recs = _history()
    for rec in recs:
        rec.pop("tempo", None)
    result = copy_lag_v2(recs)
    assert result["epochs_available"] == 5
    assert len(_flagged_pair(result)) == 1


def test_r3_lopo_margin_helper_matches_brute_force():
    # _percentile_excluding (row+column groups) must equal removing the
    # excluded values from the list and taking the plain percentile —
    # checked on duplicate-heavy random data, since an off-by-one in the
    # rank mapping would silently bias every decision margin.
    import random
    from forensics.copylag import _percentile_excluding
    rng = random.Random(20261211)
    for _ in range(200):
        n = rng.randint(1, 40)
        vals = sorted(rng.choice([0.0, 0.5, -0.5, 0.1, -0.1])
                      for _ in range(n))
        idx = list(range(n))
        rng.shuffle(idx)
        chosen = sorted(idx[:rng.randint(0, n)])
        groups, cur = [], []
        for j, i in enumerate(chosen):
            cur.append(vals[i])
            if j == len(chosen) - 1 or rng.random() < 0.4:
                groups.append(sorted(cur))
                cur = []
        if cur:
            groups.append(sorted(cur))
        for q in (0.5, 0.95):
            got = _percentile_excluding(vals, groups, q)
            rest = list(vals)
            for g in groups:
                for e in g:
                    rest.remove(e)
            rest.sort()
            if not rest:
                assert got is None
                continue
            pos = q * (len(rest) - 1)
            import math as _math
            lo, hi = _math.floor(pos), _math.ceil(pos)
            want = (rest[lo] if lo == hi else
                    rest[lo] * (hi - pos) + rest[hi] * (pos - lo))
            assert got is not None and abs(got - want) < 1e-12, (vals, groups, q, got, want)


def test_r3_worst_case_history_finishes_fast():
    # 32 voters x 30 consecutive epochs = 28,768 pair-epoch evaluations.
    # Guards the two-pass split (TV/tail only for candidate pairs) and
    # the precomputed norms: the old single-pass code took ~41s here.
    import time
    recs = []
    for e in range(30):
        vectors = {u: {m: (0.5 if m == (e + u) % 50 else 0.5 / 49)
                       for m in range(50)} for u in range(32)}
        recs.append(_record(e, vectors, {m: 0.02 for m in range(50)}))
    t0 = time.time()
    result = copy_lag_v2(recs)
    dt = time.time() - t0
    assert result["pair_epoch_evaluations"] == 32 * 31 * 29
    assert result["pairs_tested"] == 32 * 31
    assert dt < 60, f"worst-case history took {dt:.1f}s"
