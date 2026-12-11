"""Copy-lag v2 (consensus-baseline) — lane-06 review §5, fixing v1 (§3.3).

Why v1 is broken (review §3.3): ``detectors.copy_lag`` compares only the last
two snapshots with no tempo/reveal alignment and no consensus baseline, and
fires when a follower matches a leader's previous vector better than its own
previous vector. When scores are static, everyone's vector matches everyone's
previous vector, so the argmax over ~10-60 leaders is a multiple-comparisons
winner's-curse — and a validator running the shared reference model matches
the leader's previous vector *because both match the same scores*. v1 detects
convergence, not copying.

v2 formula (review §5), for follower f, leader l, lag L = commit-reveal
period epochs (default 1; callers can test L and L+1), over K >= 3
consecutive epochs::

    score(f, l) = median_t [ cos(w_f(t), w_l(t-L))
                             - max( cos(w_f(t), w_f(t-L)),
                                    cos(w_f(t), consensus(t-L)) ) ]

Flag only if ALL hold:
  * score > margin (margin calibrated from the subnet's own pairwise
    excess-similarity null — see _calibrate_margin — with a per-pair
    leave-one-out decision margin so a pair is never judged against a
    null containing its own excesses);
  * TV(w_f(t), w_l(t-L)) <= tv_max in >= K-1 of K epochs;
  * tail cosine >= tail_cos_min in >= K-1 of K epochs (tail cosine drops
    the shared top miner, renormalizes, recomputes cosine — copiers match
    the tail, independent validators who agree on the obvious winner do not);
  * follower's last_update_block is AFTER the leader's reveal block in each
    counted epoch (ordering check via voters' last_update_block; an epoch
    with missing block data does not count toward persistence);
  * persistence: the per-epoch gates (TV, tail, ordering) jointly hold in
    >= K-1 of K epochs.

Consensus baseline: the STORED per-neuron ``consensus`` field from the
lagged epoch's snapshot (record["metagraph"]["neurons"], consensus per miner
uid, normalized to sum 1) — chain-grounded, no recomputation. A shared-model
validator fails the consensus-baseline subtraction; a true lagged copier
passes it. That subtraction is the whole ballgame.

Epoch handling: epoch = block // tempo (tempo from record["tempo"] or the
metagraph subnet tempo; records without block/tempo/weights are skipped).
Snapshots are grouped by epoch, keeping the LATEST snapshot per epoch
(30-min cadence vs ~72-min tempo means ~2-3 snapshots per epoch on SN64).
Only maximal runs of consecutive epoch indices are tested; an epoch t is
usable when t-L is also in the history and the lagged epoch carries
consensus data (otherwise that epoch pair is skipped and noted).

The old v1 ``copy_lag`` in detectors.py is left untouched; integration
happens later by the coordinator.
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from statistics import median

from .detectors import cosine, split_active_voters, tv_distance, voter_vectors


# ---------------------------------------------------------------- helpers

def _percentile(sorted_values: list[float], q: float) -> float | None:
    """Linear-interpolation percentile (numpy 'linear' method), stdlib-only."""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(sorted_values[int(pos)])
    return float(sorted_values[lo] * (hi - pos) + sorted_values[hi] * (pos - lo))


def _value_at_rank_excluding(sorted_values: list[float],
                             excluded_groups: list[list[float]],
                             rank: int) -> float:
    """Value at 0-based `rank` in `sorted_values` with the multiset union
    of `excluded_groups` (each a sorted list) removed. Removal takes the
    earliest occurrences of each duplicated value, so the count of removed
    elements among ``sorted_values[:j+1]`` is exact and the rank mapping
    is well-defined. Fixed-point iteration: j = rank + (# removed at or
    before j). Counts over the groups are summed bisect calls, so no
    merged exclusion list is ever materialized."""
    total_excluded = sum(len(g) for g in excluded_groups)
    j = rank
    for _ in range(total_excluded + 2):
        v = sorted_values[j]
        lt = sum(bisect_left(g, v) for g in excluded_groups)
        eq_total = (sum(bisect_right(g, v) for g in excluded_groups) - lt)
        left = bisect_left(sorted_values, v)
        copies_up_to_j = (j + 1) - left
        d = lt + min(eq_total, copies_up_to_j)
        j_new = rank + d
        if j_new == j:
            return float(sorted_values[j])
        j = j_new
    return float(sorted_values[j])


def _percentile_excluding(sorted_values: list[float],
                          excluded_groups: list[list[float]],
                          q: float) -> float | None:
    """Percentile of `sorted_values` with the union of `excluded_groups`
    removed. Same linear interpolation as _percentile, on the reduced
    list. Used for the leave-one-out margin: a pair must be judged
    against a null that does not contain its own excesses (see
    copy_lag_v2 calibration). Returns None when nothing remains after
    the exclusion.
    """
    m = len(sorted_values) - sum(len(g) for g in excluded_groups)
    if m <= 0:
        return None
    pos = q * (m - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    vlo = _value_at_rank_excluding(sorted_values, excluded_groups, lo)
    if lo == hi:
        return vlo
    vhi = _value_at_rank_excluding(sorted_values, excluded_groups, hi)
    return float(vlo * (hi - pos) + vhi * (pos - lo))


def _dot_cos(a: dict, na: float, b: dict, nb: float) -> float:
    """cosine(a, b) with precomputed norms — identical arithmetic to
    detectors.cosine (same dot-product order), minus the repeated norm
    recomputation. cosine() recomputes each vector's norm once per partner;
    on an n-voter epoch that is O(n) redundant norm passes per vector."""
    if not a or not b or not na or not nb:
        return 0.0
    dot = sum(x * b.get(k, 0.0) for k, x in a.items())
    return dot / (na * nb)


def tail_cosine(a: dict, b: dict) -> float:
    """Cosine after dropping the shared top miner and renormalizing.

    The shared top miner is the miner dominating the pair jointly
    (argmax over miners of a_m + b_m). Copiers match the tail; independent
    validators who agree on the obvious winner but score the tail
    themselves do not (lane-06 §3.1). If either vector has no tail left
    (e.g. both are singletons on the same miner) there is no tail evidence
    at all, so return 0.0 — a head-only match must not pass a tail gate.

    Exact tie for the top: with u16-quantized shares two miners can tie
    exactly on a_m + b_m, and which one is dropped can flip the 0.99 gate
    (observed: 0.8953 vs 0.9921 on the same pair, and 0.6285 vs 0.9901).
    When the head is ambiguous, take the LEAST favourable reading — the
    minimum tail cosine over the tied candidates — so a flag never rests
    on an arbitrary tie-break. A unique top is unaffected.
    """
    if not a or not b:
        return 0.0
    joint = {k: a.get(k, 0.0) + b.get(k, 0.0) for k in set(a) | set(b)}
    top_val = max(joint.values())
    tops = [k for k, v in joint.items() if v == top_val]
    if len(tops) == 1:
        return _tail_cosine_drop(a, b, tops[0])
    return min(_tail_cosine_drop(a, b, t) for t in tops)


def _tail_cosine_drop(a: dict, b: dict, drop) -> float:
    """Tail cosine after dropping one miner `drop` and renormalizing."""
    ta = {k: v for k, v in a.items() if k != drop}
    tb = {k: v for k, v in b.items() if k != drop}
    sa = sum(ta.values())
    sb = sum(tb.values())
    if sa <= 0 or sb <= 0:
        return 0.0
    ta = {k: v / sa for k, v in ta.items()}
    tb = {k: v / sb for k, v in tb.items()}
    return cosine(ta, tb)


def _record_tempo(record: dict) -> int | None:
    tempo = record.get("tempo")
    if tempo is None:
        tempo = ((record.get("metagraph") or {}).get("subnet") or {}).get("tempo")
    return int(tempo) if tempo else None


def _consensus_vector(record: dict) -> dict[int, float] | None:
    """Stored per-neuron consensus from the snapshot, normalized to sum 1.

    Returns None when the record carries no usable consensus data (no
    neurons, or all consensus values zero/missing) — the caller then skips
    that epoch pair and notes it. Malformed neuron rows (no uid) are
    skipped instead of crashing the run, and negative or non-finite
    consensus values are treated as zero: on-chain consensus is in
    [0, 1], so a negative value is corrupt data, and an unclamped negative
    would otherwise normalize into a vector with negative shares.
    """
    neurons = (record.get("metagraph") or {}).get("neurons") or []
    vec: dict[int, float] = {}
    for n in neurons:
        uid = n.get("uid")
        if uid is None:
            continue
        c = n.get("consensus")
        if c is None:
            continue
        c = float(c)
        if not math.isfinite(c):
            continue
        if c < 0:
            c = 0.0
        vec[int(uid)] = c
    total = sum(vec.values())
    if total <= 0:
        return None
    return {k: v / total for k, v in vec.items()}


def _epoch_map(history: list[dict]) -> tuple[dict[int, dict], int]:
    """Group snapshots by epoch (block // tempo), latest snapshot per epoch.

    Returns ({epoch: record}, n_skipped). Records without block, tempo, or
    weights are skipped (counted, never silently treated as an epoch).
    """
    by_epoch: dict[int, dict] = {}
    skipped = 0
    for rec in history:
        if not isinstance(rec, dict):
            skipped += 1
            continue
        block = rec.get("block")
        tempo = _record_tempo(rec)
        if block is None or tempo is None or not rec.get("weights"):
            skipped += 1
            continue
        epoch = int(block) // int(tempo)
        prev = by_epoch.get(epoch)
        if prev is None or int(block) >= int(prev.get("block") or 0):
            by_epoch[epoch] = rec
    return by_epoch, skipped


def _consecutive_runs(epochs: list[int]) -> list[list[int]]:
    """Maximal runs of consecutive epoch indices, in ascending order."""
    runs: list[list[int]] = []
    for e in sorted(epochs):
        if runs and e == runs[-1][-1] + 1:
            runs[-1].append(e)
        else:
            runs.append([e])
    return runs


def _epoch_data(record: dict) -> dict:
    """Active-voter vectors, stakes and last-update blocks for one epoch."""
    tempo = _record_tempo(record)
    active = split_active_voters(record["weights"], tempo)["weights"]
    voters = active.get("voters") or []
    vecs = voter_vectors(active)
    stake = {int(v["uid"]): float(v.get("stake") or 0) for v in voters}
    lub = {int(v["uid"]): v.get("last_update_block") for v in voters}
    return {"vectors": vecs, "stake": stake, "last_update_block": lub,
            "total_stake": sum(stake.values()) or 1.0}


def _round(x: float, ndigits: int = 6) -> float:
    return round(float(x), ndigits)


# ---------------------------------------------------------------- main

def copy_lag_v2(history: list[dict], lag_epochs: int = 1, min_epochs: int = 3,
                margin: float | None = None, tv_max: float = 0.02,
                tail_cos_min: float = 0.99) -> dict:
    """Flag lagged weight-copying pairs with a consensus baseline (§5).

    history: snapshot records (any order; epoch-indexed internally).
    lag_epochs L: lag in epochs (default 1 = one commit-reveal period).
    min_epochs: minimum consecutive counted epochs per pair (default 3).
    margin: explicit score threshold; when None it is calibrated from the
      subnet's own pairwise excess-similarity null (95th percentile).
    tv_max / tail_cos_min: TV and tail-cosine gates (defaults 0.02 / 0.99).

    Returns a dict with the calibrated margin, per-flagged-pair evidence,
    below-threshold near-misses (score passes but another gate fails), and
    a summary (epochs available/used, pairs tested). ``flagged`` is [] with
    a ``reason`` when the history cannot support a test (too few epochs,
    no consensus data, no testable pairs) — an empty result is an honest
    result, not an error.
    """
    if lag_epochs < 1:
        raise ValueError("lag_epochs must be >= 1")
    if min_epochs < 1:
        raise ValueError("min_epochs must be >= 1")

    result: dict = {
        "lag_epochs": lag_epochs, "min_epochs": min_epochs,
        "tv_max": tv_max, "tail_cos_min": tail_cos_min,
        "margin": margin, "margin_explicit": margin is not None,
        "margin_calibration": None,
        "epochs_available": 0, "epochs_used": 0, "epochs_used_by_run": [],
        "epochs_skipped_no_consensus": [],
        "records_skipped_no_block_or_tempo": 0,
        "pairs_tested": 0, "pair_epoch_evaluations": 0,
        "flagged": [], "below_threshold": [],
        "stake_weighted_exposure": 0.0,
        "reason": None,
    }

    if not history:
        result["reason"] = "empty_history: no snapshots supplied"
        return result

    epoch_map, n_skipped = _epoch_map(history)
    result["records_skipped_no_block_or_tempo"] = n_skipped
    result["epochs_available"] = len(epoch_map)
    if len(epoch_map) < 2:
        result["reason"] = (f"insufficient_epochs: only {len(epoch_map)} distinct "
                            f"epoch(s) in history, need >= 2 to form a lagged pair")
        return result

    # Consensus baseline per epoch (cached); None = unusable as a lagged epoch.
    consensus = {e: _consensus_vector(rec) for e, rec in epoch_map.items()}
    data = {e: _epoch_data(rec) for e, rec in epoch_map.items()}

    # Usable epochs per consecutive run: t with t-L present and consensus(t-L).
    runs = _consecutive_runs(list(epoch_map))
    qualifying: list[dict] = []
    for run in runs:
        usable: list[int] = []
        for t in run:
            lagged = t - lag_epochs
            if lagged not in epoch_map:
                continue
            if consensus.get(lagged) is None:
                result["epochs_skipped_no_consensus"].append(
                    {"epoch": t, "lagged_epoch": lagged})
                continue
            usable.append(t)
        if len(usable) >= min_epochs:
            qualifying.append({"epoch_start": run[0], "epoch_end": run[-1],
                               "epochs_used": usable})
    result["epochs_used_by_run"] = qualifying
    result["epochs_used"] = sum(len(r["epochs_used"]) for r in qualifying)
    if not qualifying:
        longest = max((len(r) for r in runs), default=0)
        result["reason"] = (
            f"insufficient_epochs: longest consecutive run has {longest} epoch(s) "
            f"with {result['epochs_used']} usable lagged epoch(s) across runs, "
            f"need >= {min_epochs} consecutive usable epochs (lag {lag_epochs})")
        return result

    # ---- pass 1: per-epoch excesses only (cheap: one dot product per
    # ordered pair, norms precomputed once per epoch). TV and tail-cosine
    # are O(support) dict work and are only ever needed for pairs whose
    # median excess beats the margin, so they are deferred to pass 2 —
    # on a 64-voter x 60-epoch history that is most of the runtime.
    # counted[(run_idx, f, l)] = per-epoch tuples for COUNTED epochs only
    # (all three vectors present AND both last_update_blocks present; an
    # epoch missing block data does not count toward persistence).
    # excess_by_pair[(f, l)] = every per-epoch excess for the pair (all
    # epochs, all runs — the calibration null, including epochs whose
    # blocks are missing, since ordering is irrelevant to the null).
    # Rows are kept PER RUN: a pair is scored within each maximal
    # consecutive run separately (median over that run's epochs only).
    # Pooling rows across runs diluted a real signal — a copier active in
    # run 1 and idle in run 2 scored a pooled median below the margin and
    # vanished from both lists — and let `epochs` span a gap the detector
    # claims is consecutive.
    counted: dict[tuple[int, int, int], list[dict]] = {}
    excess_by_pair: dict[tuple[int, int], list[float]] = {}
    null_excess: list[float] = []
    raw_lagged_cosines: list[float] = []
    pair_epochs = 0
    pairs_with_rows: set[tuple[int, int]] = set()
    for run_idx, run in enumerate(qualifying):
        for t in run["epochs_used"]:
            lagged = t - lag_epochs
            cur, lag = data[t], data[lagged]
            base = consensus[lagged]
            assert base is not None
            norm_base = math.sqrt(sum(x * x for x in base.values()))
            norms_cur = {u: math.sqrt(sum(x * x for x in v.values()))
                         for u, v in cur["vectors"].items()}
            norms_lag = {u: math.sqrt(sum(x * x for x in v.values()))
                         for u, v in lag["vectors"].items()}
            for f, fvec in cur["vectors"].items():
                f_lub = cur["last_update_block"].get(f)
                if f not in lag["vectors"]:
                    continue
                fvec_lag = lag["vectors"][f]
                nf = norms_cur[f]
                cos_self = _dot_cos(fvec, nf, fvec_lag, norms_lag[f])
                cos_cons = _dot_cos(fvec, nf, base, norm_base)
                for l, lvec in lag["vectors"].items():
                    if l == f:
                        continue
                    cos_lead = _dot_cos(fvec, nf, lvec, norms_lag[l])
                    excess = cos_lead - max(cos_self, cos_cons)
                    null_excess.append(excess)
                    raw_lagged_cosines.append(cos_lead)
                    excess_by_pair.setdefault((f, l), []).append(excess)
                    l_lub = lag["last_update_block"].get(l)
                    if f_lub is None or l_lub is None:
                        # Missing block data: epoch does not count toward
                        # persistence for this pair (but still calibrates
                        # the similarity null — ordering is irrelevant to it).
                        continue
                    counted.setdefault((run_idx, f, l), []).append({
                        "epoch": t,
                        "cos_to_leader_lagged": cos_lead,
                        "cos_to_self_lagged": cos_self,
                        "cos_to_consensus_lagged": cos_cons,
                        "excess": excess,
                        "fvec": fvec, "lvec": lvec,
                        "follower_last_update_block": f_lub,
                        "leader_last_update_block": l_lub,
                    })
                    pairs_with_rows.add((f, l))
                    pair_epochs += 1
    result["pair_epoch_evaluations"] = pair_epochs
    result["pairs_tested"] = len(pairs_with_rows)

    # ---- margin calibration.
    # The score is an EXCESS over the follower's own lagged vector and the
    # consensus baseline, so its null must be the distribution of that same
    # excess across all ordered pairs in the subnet — a raw-cosine
    # percentile lives on a different scale (near 1.0 in saturated subnets)
    # and would make the flag condition vacuous. We therefore take the 95th
    # percentile of the pooled per-epoch excess scores; the raw pairwise
    # cosine p95 in the lagged epochs is reported alongside for transparency
    # (and as the saturation diagnostic: >= 0.99 means the subnet's vectors
    # are near-identical, so consensus ~= every leader and any excess is
    # noise-level — flags there are weak evidence).
    #
    # LEAVE-ONE-OUT: the headline margin above is the pooled p95, but
    # no pair is ever judged against a null containing its OWN excesses.
    # Each candidate pair (f, l) gets margin_pair = max(0, p95 of the
    # null with that pair's ROW AND COLUMN removed — every pair sharing
    # the follower f or the leader l). Without this the null is
    # self-contaminating: with 3-4 voters a real copier contributes 4 of
    # 24-48 null values (8-17%), its own score BECOMES the p95, and the
    # strict score > margin test can never fire — the copier silently
    # vanishes from both lists. Row-and-column (not just the pair
    # itself) matters because a second copier of the same leader would
    # otherwise survive in the null and mask the first: with pair-only
    # exclusion, two copiers in a 4-voter subnet still leave the other's
    # 4 large excesses in a 44-value null, p95 lands exactly on the
    # copier's score (0.447368), and neither flags. Excluding the
    # leader's column removes that leakage too. With >= 6 voters the
    # contamination is < 5% and the pooled p95 already sits below the
    # copier's score, so the leave-one-out margin only ever LOWERS the
    # bar toward the honest null.
    null_sorted = sorted(null_excess)
    raw_sorted = sorted(raw_lagged_cosines)
    null_p95 = _percentile(null_sorted, 0.95)
    raw_p95 = _percentile(raw_sorted, 0.95)
    if margin is None:
        # Floor at 0: an excess of 0 means the leader's lagged vector
        # predicts the follower no better than the follower's own past
        # vector or the consensus baseline, so a non-positive margin would
        # flag pure baseline-matching — exactly the shared-model false
        # positive v2 exists to kill (the null is usually centered
        # negative, since self-similarity dominates for most pairs, so an
        # unfloored p95 can be negative). The p95 calibration only ever
        # RAISES the bar above 0, when the subnet's null has a fat
        # positive tail. The floor itself cannot hide a real copier: a
        # copier's median excess is positive by construction, and the
        # floor only binds when the pooled p95 is negative, i.e. when the
        # subnet's background excesses are all at or below zero.
        margin_used = max(0.0, null_p95) if null_p95 is not None else None
    else:
        margin_used = float(margin)
    result["margin"] = _round(margin_used) if margin_used is not None else None
    result["margin_calibration"] = {
        "method": ("max(0, 95th percentile) of the pooled per-epoch excess "
                   "score cos(f(t), l(t-L)) - max(cos(f(t), f(t-L)), "
                   "cos(f(t), consensus(t-L))) over all ordered pairs "
                   "(f != l) in the usable lagged epochs; floored at 0 so a "
                   "pair that merely matches the baseline is never flagged"),
        "decision_margin": ("per-pair leave-one-out: each candidate pair "
                            "(f, l) is judged against max(0, p95) of the "
                            "null with that pair's row and column removed — "
                            "every ordered pair sharing follower f or leader "
                            "l (_percentile_excluding); the headline 'margin' "
                            "above is the pooled p95 for reference"),
        "null_n": len(null_excess),
        "null_p50": _round(_percentile(null_sorted, 0.50))
                    if null_sorted else None,
        "null_p95": _round(null_p95) if null_p95 is not None else None,
        "margin_floor": 0.0,
        "raw_pairwise_cosine_p95_lagged": _round(raw_p95)
                                          if raw_p95 is not None else None,
        "saturated": bool(raw_p95 is not None and raw_p95 >= 0.99),
        "note": ("saturated=True means the lagged-epoch pairwise cosines "
                 "sit at >= 0.99: consensus is near-identical to every "
                 "leader, so excess scores are noise-level and any flag is "
                 "weak evidence — read the score magnitude, not just the "
                 "flag."),
    }
    if margin_used is None:
        result["reason"] = ("no_testable_pairs: no ordered (follower, leader) "
                            "pair had vectors in both a counted epoch and its "
                            "lagged epoch")
        return result

    # ---- pass 2 + aggregate per (run, pair), flag / near-miss.
    # TV / tail-cosine / ordering are computed here, only for pairs whose
    # median excess beats their own leave-one-out margin.
    flagged: list[dict] = []
    below: list[dict] = []
    excess_sorted = {p: sorted(v) for p, v in excess_by_pair.items()}
    pairs_by_follower: dict[int, list[tuple[int, int]]] = {}
    pairs_by_leader: dict[int, list[tuple[int, int]]] = {}
    for p in excess_by_pair:
        pairs_by_follower.setdefault(p[0], []).append(p)
        pairs_by_leader.setdefault(p[1], []).append(p)
    for (run_idx, f, l), tuples in sorted(counted.items()):
        k = len(tuples)
        if k < min_epochs:
            continue
        score = median([x["excess"] for x in tuples])
        if margin is None and score <= 0.0:
            # Calibrated decision margins are floored at 0, so a
            # non-positive median excess can never beat one — skip the
            # leave-one-out margin computation for the (usually large)
            # majority of pairs. (Not applied with an explicit margin,
            # which the caller may set negative.)
            continue
        if margin is None:
            # Leave-one-out margin: null minus the pair's row and column.
            groups = [excess_sorted[p] for p in
                      set(pairs_by_follower.get(f, ()))
                      | set(pairs_by_leader.get(l, ()))]
            lopo = _percentile_excluding(null_sorted, groups, 0.95)
            margin_pair = max(0.0, lopo) if lopo is not None else margin_used
        else:
            margin_pair = margin_used
        if score <= margin_pair:
            continue
        rs = [{
            "epoch": x["epoch"],
            "cos_to_leader_lagged": x["cos_to_leader_lagged"],
            "cos_to_self_lagged": x["cos_to_self_lagged"],
            "cos_to_consensus_lagged": x["cos_to_consensus_lagged"],
            "excess": x["excess"],
            "tv": tv_distance(x["fvec"], x["lvec"]),
            "tail_cosine": tail_cosine(x["fvec"], x["lvec"]),
            "ordering_ok": (int(x["follower_last_update_block"])
                            > int(x["leader_last_update_block"])),
            "follower_last_update_block": int(x["follower_last_update_block"]),
            "leader_last_update_block": int(x["leader_last_update_block"]),
        } for x in tuples]
        tv_ok = sum(1 for r in rs if r["tv"] <= tv_max)
        tail_ok = sum(1 for r in rs if r["tail_cosine"] >= tail_cos_min)
        ord_ok = sum(1 for r in rs if r["ordering_ok"])
        all_ok = sum(1 for r in rs if r["tv"] <= tv_max
                     and r["tail_cosine"] >= tail_cos_min and r["ordering_ok"])
        latest = max(r["epoch"] for r in rs)
        stake_share = (data[latest]["stake"].get(f, 0.0)
                       / data[latest]["total_stake"])
        entry = {
            "follower_uid": f, "leader_uid": l,
            "score": _round(score), "margin": _round(margin_pair),
            "epochs_counted": k,
            "epochs": [r["epoch"] for r in rs],
            "epoch_start": min(r["epoch"] for r in rs),
            "epoch_end": latest,
            "tv_median": _round(median([r["tv"] for r in rs])),
            "tail_cosine_median": _round(median([r["tail_cosine"] for r in rs])),
            "tv_per_epoch": {r["epoch"]: _round(r["tv"]) for r in rs},
            "tail_cosine_per_epoch": {r["epoch"]: _round(r["tail_cosine"])
                                      for r in rs},
            "gate_counts": {"tv_ok": tv_ok, "tail_ok": tail_ok,
                            "ordering_ok": ord_ok, "all_ok": all_ok,
                            "epochs_counted": k},
            "follower_stake_share": _round(stake_share),
            "per_epoch": [{kk: (_round(vv) if isinstance(vv, float) else vv)
                           for kk, vv in r.items()} for r in rs],
        }
        failed = []
        if tv_ok < k - 1:
            failed.append("tv")
        if tail_ok < k - 1:
            failed.append("tail_cosine")
        if ord_ok < k:
            failed.append("ordering")
        if all_ok < k - 1:
            failed.append("persistence")
        if not failed:
            flagged.append(entry)
        else:
            entry["failed_gates"] = failed
            entry["reason"] = (f"score {entry['score']} > margin "
                               f"{entry['margin']} but gate(s) failed: "
                               + ", ".join(failed))
            below.append(entry)

    # Dedupe across runs by (follower, leader): keep the highest score.
    best: dict[tuple[int, int], dict] = {}
    for e in flagged:
        key = (e["follower_uid"], e["leader_uid"])
        if key not in best or e["score"] > best[key]["score"]:
            best[key] = e
    flagged = sorted(best.values(), key=lambda e: -e["score"])
    best_below: dict[tuple[int, int], dict] = {}
    for e in below:
        key = (e["follower_uid"], e["leader_uid"])
        if key not in best_below or e["score"] > best_below[key]["score"]:
            best_below[key] = e
    below = sorted(best_below.values(), key=lambda e: -e["score"])

    result["flagged"] = flagged
    result["below_threshold"] = below
    seen_followers: dict[int, float] = {}
    for e in flagged:
        seen_followers.setdefault(e["follower_uid"], e["follower_stake_share"])
    result["stake_weighted_exposure"] = _round(sum(seen_followers.values()))
    if not flagged and not below:
        result["reason"] = ("no_pairs_above_margin: no ordered pair scored "
                            "above the calibrated margin")
    return result
