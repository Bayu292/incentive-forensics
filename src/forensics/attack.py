"""Attack-injection on real snapshot data: what breaks if validators copy/collude?

Consensus proxy = stake-weighted mean weight vector (documented simplification of
Yuma consensus: no clipping/bonds — labelled as proxy in every report).

Voter set (R8 fix, 2026-12-11): the proxy itself still runs over ALL voters
(labelled simplification), but leader / copier / colluder SELECTION and every
Yuma computation run over ACTIVE voters only (permit-holding + within the
activity cutoff, ``detectors.split_active_voters``; tempo from the record,
5000-block default when the record carries no tempo). Rationale: the chain
masks zombie stake out of consensus, so a zombie can neither move real Yuma
nor profitably copy — staging an attack with zombie colluders/copiers is
theatre, and feeding zombie stake into Yuma's kappa threshold can INVERT the
result: a bloc holding 100% of active stake, all-in on a zero-consensus
target, reports incentive 0.0 -> 0.0 when a zombie holding 67% of total stake
inflates the threshold, while true active-only Yuma reports 1.0 (pinned in
tests). On the 15 latest snapshots (2026-12-11, block ~9.7M) zombie stake is
only 0-1.7%, so the realised distortion is <= 0.0001 in the Yuma move — but
the construction was wrong, not just imprecise. The old "same voter set as
the proxy, so the ONLY difference is the consensus rule" justification is
therefore dropped: the Yuma line now differs from the proxy line in rule AND
voter set, and the set difference is quantified in-output
(``n_voters_active`` / ``n_voters_total`` / ``zombie_stake_share``).

Kappa crossing (R8, measured on the latest snapshots): for a target miner
nobody (or < kappa of active stake) supports, Yuma incentive stays EXACTLY
0.0 until colluder stake reaches kappa (0.5 of ACTIVE stake) and then jumps
to ~1.0 — the crossing is kappa itself, and crossing it flips the WHOLE
incentive vector (a > kappa bloc zeroes every other miner's consensus), not
just the target. For the report's top-miner target, which already has
consensus > 0, incentive moves at ANY colluder share (clipped rank still
counts), damped to roughly 20-50% of the proxy move at small shares — there
is no 51% threshold for an already-supported target. Sweep helper:
``collusion_stake_sweep``.

Copy profitability (R8): one-epoch consensus movement from copying is ~0 on
real data — the 3 smallest active copiers hold 0.1-5.2% of stake and usually
already run the leader's vector (5/14 multi-voter subnets: pre-copy cosine
1.0000, TV 0.0000; proxy TV move <= 0.0026 on all 15 latest snapshots).
Picking a maximally-divergent leader instead does NOT rescue the scenario
(proxy TV move still <= 0.0138): the binding constraint is copier STAKE, not
pre-copy similarity. Copying pays, if at all, through VALIDATOR TRUST: a
copier whose vector diverges from consensus has vtrust << 1 and copying the
consensus leader raises it toward 1.0 (e.g. SN18 +0.83 for one copier), and
vtrust feeds bond / dividend accrual over many epochs. ``inject_copy_attack``
therefore reports the one-epoch vtrust delta under real Yuma (active voters)
in ``copier_vtrust_before`` / ``copier_vtrust_after``. That delta is a
DIRECTIONAL signal, NOT a dividend number: dividends follow the bond EMA
over many epochs (``bonds_moving_avg``, bonds penalty), which this module
does not simulate — do not read a vtrust delta as profit, and do not read a
~0 consensus move as "copying is harmless". The pre-copy similarity fields
(``leader_copier_cosine_min`` / ``leader_copier_tv_max``) let the reader see
when the consensus-move part of the scenario is vacuous.
"""
from __future__ import annotations
import copy
from .detectors import cosine, split_active_voters, tv_distance, voter_vectors


def consensus_proxy(weights: dict, vecs: dict | None = None) -> dict[int, float]:
    vecs = vecs if vecs is not None else voter_vectors(weights)
    stake = {int(v["uid"]): float(v.get("stake") or 0) for v in weights.get("voters") or []}
    tot = sum(stake.get(u, 0) for u in vecs) or 1.0
    out: dict[int, float] = {}
    for uid, vec in vecs.items():
        w = stake.get(uid, 0) / tot
        for m, s in vec.items(): out[m] = out.get(m, 0.0) + w * s
    return out


def _top(vec: dict, n=10):
    return sorted(vec.items(), key=lambda kv: -kv[1])[:n]


def _clamp_count(n) -> int:
    """Attacker counts are non-negative: a negative slice (``[:-1]``) would
    silently select almost every voter instead of none (R8 bug)."""
    return max(0, int(n))


def _stake(weights: dict) -> dict[int, float]:
    return {int(v["uid"]): float(v.get("stake") or 0) for v in weights.get("voters") or []}


def _active(weights: dict, tempo) -> dict:
    """Active-only weights dict (chain activity cutoff). Voters with missing
    ``last_update`` are kept active by ``split_active_voters`` (flagged, never
    silently dropped)."""
    return split_active_voters(weights, tempo)["weights"]


def _voter_set_info(weights: dict, active_weights: dict) -> dict:
    total = sum(_stake(weights).values())
    zombie = sum(s for u, s in _stake(weights).items()
                 if u not in voter_vectors(active_weights))
    return {"n_voters_active": len(voter_vectors(active_weights)),
            "n_voters_total": len(voter_vectors(weights)),
            "zombie_stake_share": (zombie / total) if total > 0 else 0.0}


def inject_copy_attack(record: dict, copiers: int = 3) -> dict:
    """Smallest-stake ACTIVE validators copy the largest-stake ACTIVE
    validator's vector. The consensus move is reported alongside the
    pre-copy leader-vs-copier similarity and the copiers' one-epoch
    validator-trust delta under real Yuma — see the module docstring:
    the consensus move is ~0 on real data (vacuous by itself), the
    vtrust delta is the channel where copying can actually pay."""
    weights = record["weights"]
    copiers = _clamp_count(copiers)
    active_weights = _active(weights, record.get("tempo"))
    vecs = voter_vectors(weights)
    act_vecs = voter_vectors(active_weights)
    stake = _stake(weights)
    act_stake = _stake(active_weights)
    if len(act_vecs) < 2: return {"error": "need >=2 active voters"}
    leader = max(act_vecs, key=lambda u: act_stake.get(u, 0))
    followers = sorted((u for u in act_vecs if u != leader),
                       key=lambda u: act_stake.get(u, 0))[:copiers]
    before = consensus_proxy(weights, vecs)
    attacked = copy.deepcopy(vecs)
    for f in followers: attacked[f] = dict(vecs[leader])
    after = consensus_proxy(weights, attacked)
    moved = sorted(((m, after.get(m, 0) - before.get(m, 0)) for m in set(before) | set(after)),
                   key=lambda kv: -abs(kv[1]))[:10]
    # Pre-copy similarity: is the consensus-move part of this scenario
    # vacuous (copiers already run the leader's vector)?
    pre_cos = [cosine(vecs[leader], vecs[f]) for f in followers]
    pre_tv = [tv_distance(vecs[leader], vecs[f]) for f in followers]
    # One-epoch vtrust delta under real Yuma (active voters only).
    from .yuma import yuma_epoch
    vt_before = yuma_epoch(act_vecs, act_stake, 0.5)["vtrust"]
    attacked_active = copy.deepcopy(act_vecs)
    for f in followers: attacked_active[f] = dict(act_vecs[leader])
    vt_after = yuma_epoch(attacked_active, act_stake, 0.5)["vtrust"]
    total_active = sum(act_stake.values()) or 1.0
    return {"scenario": f"{len(followers)} smallest active validators copy leader uid {leader}",
            "leader": leader, "copiers": followers,
            "copier_stake_share": sum(stake.get(f, 0) for f in followers) / (sum(stake.values()) or 1),
            "copier_stake_share_active": sum(act_stake.get(f, 0) for f in followers) / total_active,
            "leader_copier_cosine_min": round(min(pre_cos), 6) if pre_cos else None,
            "leader_copier_cosine_mean": round(sum(pre_cos) / len(pre_cos), 6) if pre_cos else None,
            "leader_copier_tv_max": round(max(pre_tv), 6) if pre_tv else None,
            "copier_vtrust_before": {f: round(vt_before.get(f, 0.0), 6) for f in followers},
            "copier_vtrust_after": {f: round(vt_after.get(f, 0.0), 6) for f in followers},
            "copier_vtrust_mean_change": round(
                sum(vt_after.get(f, 0.0) - vt_before.get(f, 0.0) for f in followers) / len(followers), 6
            ) if followers else 0.0,
            "consensus_cosine_before_after": round(cosine(before, after), 6),
            "top_before": _top(before), "top_after": _top(after),
            "biggest_movers": [(m, round(d, 6)) for m, d in moved],
            **_voter_set_info(weights, active_weights)}


def inject_collusion_boost(record: dict, target_uid: int, colluders: int = 3) -> dict:
    """`colluders` smallest ACTIVE validators put 100% weight on one miner uid.
    Proxy (stake-weighted mean over ALL voters) — a labelled upper bound ONLY
    while colluder stake is below kappa, not a Yuma simulation: for a
    zero-consensus target real Yuma stays exactly 0 below kappa, but for an
    already-supported target (e.g. the top miner) Yuma moves at ANY colluder
    share, damped to roughly 20-50% of the proxy move — and ABOVE kappa Yuma
    can EXCEED the proxy (the median flips to the colluders' target), so the
    proxy is not an upper bound there (see ``inject_collusion_boost_yuma`` /
    ``collusion_stake_sweep``). The stale "~0 below kappa" claim this
    docstring used to carry was wrong for the top-miner target (R7)."""
    weights = record["weights"]
    colluders = _clamp_count(colluders)
    active_weights = _active(weights, record.get("tempo"))
    vecs = voter_vectors(weights)
    act_vecs = voter_vectors(active_weights)
    stake = _stake(weights)
    act_stake = _stake(active_weights)
    chosen = sorted(act_vecs, key=lambda u: act_stake.get(u, 0))[:colluders]
    before = consensus_proxy(weights, vecs)
    attacked = copy.deepcopy(vecs)
    for c in chosen: attacked[c] = {target_uid: 1.0}
    after = consensus_proxy(weights, attacked)
    # Two identical empty consensuses (0 voters) are identical, not maximally
    # dissimilar: detectors.cosine returns 0.0 for empty inputs.
    cos = 1.0 if not before and not after else cosine(before, after)
    total_active = sum(act_stake.values()) or 1.0
    return {"scenario": f"{len(chosen)} smallest active validators all-in on miner uid {target_uid}",
            "colluders": chosen,
            "colluder_stake_share": sum(stake.get(c, 0) for c in chosen) / (sum(stake.values()) or 1),
            "colluder_stake_share_active": sum(act_stake.get(c, 0) for c in chosen) / total_active,
            "proxy_target_share_before": round(before.get(target_uid, 0.0), 6),
            "proxy_target_share_after": round(after.get(target_uid, 0.0), 6),
            "consensus_cosine_before_after": round(cos, 6),
            **_voter_set_info(weights, active_weights)}


def inject_collusion_boost_yuma(record: dict, target_uid: int, colluders: int = 3,
                               kappa: float = 0.5) -> dict:
    """Same scenario as inject_collusion_boost, but the target's incentive is
    computed under real Yuma (stake-weighted median at kappa + clip) over
    ACTIVE voters only — that is what the chain runs. The colluder SET is
    shared with the proxy version (smallest active validators), but the
    voter SET is not: the proxy mean runs over all voters, Yuma over active
    voters only, so the two lines differ in rule AND voter set. The set
    difference is quantified in-output (``zombie_stake_share``); on current
    snapshots it moves the Yuma number by <= 0.0001, but with a large-stake
    zombie it can invert the result outright (see module docstring), so
    running Yuma on all voters "for comparability" is not defensible.

    Kappa crossing: for a target with ~0 baseline consensus the incentive
    stays exactly 0 until colluder stake reaches kappa of ACTIVE stake,
    then jumps; for an already-supported target (e.g. the top miner) it
    moves at any colluder share. Use ``collusion_stake_sweep`` to find the
    crossing instead of reading it off one 3-colluder point."""
    from .yuma import yuma_epoch
    weights = record["weights"]
    colluders = _clamp_count(colluders)
    active_weights = _active(weights, record.get("tempo"))
    act_vecs = voter_vectors(active_weights)
    stake = _stake(weights)
    act_stake = _stake(active_weights)
    chosen = sorted(act_vecs, key=lambda u: act_stake.get(u, 0))[:colluders]
    before = yuma_epoch(act_vecs, act_stake, kappa)["incentive"].get(target_uid, 0.0)
    attacked = copy.deepcopy(act_vecs)
    for c in chosen: attacked[c] = {target_uid: 1.0}
    after = yuma_epoch(attacked, act_stake, kappa)["incentive"].get(target_uid, 0.0)
    total_active = sum(act_stake.values()) or 1.0
    return {"scenario": f"{len(chosen)} smallest active validators all-in on miner uid {target_uid} (Yuma median+clip, kappa={kappa})",
            "colluders": chosen,
            "colluder_stake_share": sum(stake.get(c, 0) for c in chosen) / (sum(stake.values()) or 1),
            "colluder_stake_share_active": sum(act_stake.get(c, 0) for c in chosen) / total_active,
            "yuma_target_share_before": round(before, 6),
            "yuma_target_share_after": round(after, 6),
            "kappa": kappa,
            **_voter_set_info(weights, active_weights)}


def collusion_stake_sweep(record: dict, target_uid: int,
                          shares: tuple = (0.01, 0.05, 0.10, 0.25, 0.40, 0.51),
                          kappa: float = 0.5) -> dict:
    """Stake-sweep curve (lane-06 §6 item 2): smallest-active-first colluders
    greedily accumulated until their ACTIVE-stake share reaches each level in
    ``shares``; target-miner share under the proxy vs real Yuma at each level.
    Reports the ACHIEVED share and colluder count per level (stake is
    discrete, so the achieved share overshoots — e.g. 40% asked can land at
    100% on a 9-active-voter subnet whose owner holds 74%). The kappa
    crossing is the first level where the Yuma move becomes nonzero for a
    zero-consensus target; for an already-supported target the Yuma move is
    nonzero from the first level. Returns one row per level plus the
    baseline shares."""
    from .yuma import yuma_epoch
    weights = record["weights"]
    active_weights = _active(weights, record.get("tempo"))
    vecs = voter_vectors(weights)
    act_vecs = voter_vectors(active_weights)
    stake = _stake(weights)
    act_stake = _stake(active_weights)
    total_active = sum(act_stake.values()) or 1.0
    proxy_before = consensus_proxy(weights, vecs)
    yuma_before = yuma_epoch(act_vecs, act_stake, kappa)["incentive"].get(target_uid, 0.0)
    ordered = sorted(act_vecs, key=lambda u: act_stake.get(u, 0))
    rows = []
    for level in shares:
        chosen, acc = [], 0.0
        for u in ordered:
            if acc >= float(level) * total_active and chosen:
                break
            chosen.append(u)
            acc += act_stake.get(u, 0)
        attacked = copy.deepcopy(vecs)
        for c in chosen: attacked[c] = {target_uid: 1.0}
        proxy_after = consensus_proxy(weights, attacked).get(target_uid, 0.0)
        attacked_active = copy.deepcopy(act_vecs)
        for c in chosen: attacked_active[c] = {target_uid: 1.0}
        yuma_after = yuma_epoch(attacked_active, act_stake, kappa)["incentive"].get(target_uid, 0.0)
        rows.append({"target_share": float(level),
                     "achieved_share_active": round(acc / total_active, 6),
                     "n_colluders": len(chosen), "colluders": chosen,
                     "proxy_before": round(proxy_before.get(target_uid, 0.0), 6),
                     "proxy_after": round(proxy_after, 6),
                     "proxy_move": round(proxy_after - proxy_before.get(target_uid, 0.0), 6),
                     "yuma_before": round(yuma_before, 6),
                     "yuma_after": round(yuma_after, 6),
                     "yuma_move": round(yuma_after - yuma_before, 6)})
    return {"target_uid": int(target_uid), "kappa": kappa,
            "n_voters_active": len(act_vecs), "n_voters_total": len(vecs),
            "proxy_before": round(proxy_before.get(target_uid, 0.0), 6),
            "yuma_before": round(yuma_before, 6),
            "rows": rows,
            **{k: v for k, v in _voter_set_info(weights, active_weights).items()
               if k == "zombie_stake_share"}}
