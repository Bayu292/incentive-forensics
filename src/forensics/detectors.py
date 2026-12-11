"""Forensic detectors over one snapshot (and across snapshots for copy-lag).

All outputs are *similarity signals* with evidence, never accusations: shared
weight vectors can be legitimate (same scoring model, owner defaults, public
benchmarks). The report layer keeps that framing.
"""
from __future__ import annotations
import math
from itertools import combinations

def _safe_number(value):
    """float(value), or None when value is None or unparseable (e.g. a
    corrupt string in a cached snapshot). Numeric strings still parse."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _safe_float(value, default: float = 0.0) -> float:
    """float(value) with the codebase's missing-value default (0.0) used
    for unparseable input too: one corrupt numeric field in a cached
    snapshot must not kill the whole analysis. Callers that already treat
    a missing field as 0 treat a corrupt field the same way; Yuma
    validation still reports the corruption via its own error key."""
    n = _safe_number(value)
    return default if n is None else n

# ---------------------------------------------------------------------------
# Activity cutoff — ONE source of truth (R2/R20, 2026-12-11).
#
# The chain enforces factor x tempo / 1000, where factor is the
# on-chain ActivityCutoffFactorMilli (u32, milli), capped at the chain
# MaxVal 50000 — NOT the stored ActivityCutoff (u16, 5000 everywhere).
# The two agree only at tempo 360 (13889 x 360 / 1000 = 5000); at tempo
# 1800 the enforced cutoff is 25,000 (the old code used 5,000 — 5x too
# small), and on SN1 (tempo 99, factor at the 50000 cap) it is 4,950.
# MaxVal 128 is a separate bound (max validators) — do not confuse it
# with the 50000 factor cap. Verified against fetch_hyperparams values
# (data/hyperparams-2026-12-11.json: factor 13889 on SN64/18/8/13).
# ---------------------------------------------------------------------------

#: Chain-observed default ActivityCutoffFactorMilli (13889 on all four
#: subnets fetched 11 Dec 2026). Used only when no factor was fetched;
#: a live fetch overrides it (notably SN1, whose factor is 50000).
ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT = 13889
#: Chain cap on the factor (MaxVal 50000, R2).
ACTIVITY_CUTOFF_FACTOR_MILLI_MAX = 50000
#: Stored ActivityCutoff value (5000, chain-wide). Returned only when no
#: tempo is known at all, so a tempo-less record keeps the old default.
ACTIVITY_CUTOFF_DEFAULT_BLOCKS = 5000


def resolve_activity_cutoff(tempo: int | None,
                            factor_milli: int | None = None) -> int:
    """The chain-enforced activity cutoff in blocks.

    ``min(factor_milli, 50000) * tempo // 1000`` (R2). ``factor_milli``
    is the on-chain ActivityCutoffFactorMilli; when it is unknown
    (``None``, or <= 0 / unparseable) the chain-observed default 13889
    is used. With no tempo at all the stored ActivityCutoff 5000 is
    returned, so tempo-less records keep the old default. The old
    14*tempo approximation (≈5040 at tempo 360) is retired: 13.889 is
    the real factor, so 13889*360//1000 = 5000, 13889*1800//1000 =
    25000, 50000*99//1000 = 4950.
    """
    if tempo:
        try:
            t = int(tempo)
        except (TypeError, ValueError):
            t = 0
        if t > 0:
            try:
                f = (ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT
                     if factor_milli is None else int(factor_milli))
            except (TypeError, ValueError):
                f = ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT
            if f <= 0:
                f = ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT
            return min(f, ACTIVITY_CUTOFF_FACTOR_MILLI_MAX) * t // 1000
    return ACTIVITY_CUTOFF_DEFAULT_BLOCKS


def activity_cutoff_blocks(tempo: int | None) -> int:
    """Backwards-compatible wrapper for :func:`resolve_activity_cutoff`
    with no fetched factor (chain-observed default 13889). The old
    14*tempo approximation is retired — see ``resolve_activity_cutoff``."""
    return resolve_activity_cutoff(tempo)


def _cutoff_factor_from(hyperparams: dict | None) -> int | None:
    """ActivityCutoffFactorMilli out of a hyperparams dict (as returned
    by ``yuma.fetch_hyperparams``), or None when absent/unparseable."""
    if not isinstance(hyperparams, dict):
        return None
    raw = hyperparams.get("activity_cutoff_factor_milli",
                          hyperparams.get("factor_milli"))
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def split_active_voters(weights: dict, tempo: int | None = None,
                        cutoff_blocks: int | None = None,
                        hyperparams: dict | None = None) -> dict:
    """Partition voters into active vs inactive (zombie) by weight recency.

    Active = a *validator* (``is_validator`` is not False — rows with
    ``is_validator`` absent are kept, for snapshots predating the field)
    whose blocks_since_update <= cutoff. Rows with ``is_validator is
    False`` are excluded from the voter set entirely (R20: 7.0% of
    voter-rows, 1,405/20,182, used to pass the filter) and reported in
    the ``non_validators`` bucket — flagged, never silently dropped.
    Missing last_update is kept active but flagged `unknown_recency`
    (never silently dropped on absent data).

    The cutoff is ``resolve_activity_cutoff(tempo, factor)`` where the
    factor comes from ``hyperparams`` when supplied, else the
    chain-observed default 13889; an explicit ``cutoff_blocks``
    overrides everything. Returns {"weights": active-only weights dict,
    "inactive": [...], "non_validators": [...], "unknown_recency":
    [uid...], "cutoff_blocks": int, "activity_cutoff_factor_milli":
    int, "cutoff_source": str}."""
    factor = _cutoff_factor_from(hyperparams)
    if cutoff_blocks is not None:
        cutoff = cutoff_blocks
        cutoff_source = "explicit cutoff_blocks override"
        factor_used = factor if factor is not None else ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT
    else:
        cutoff = resolve_activity_cutoff(tempo, factor)
        factor_used = (ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT
                       if factor is None else min(factor, ACTIVITY_CUTOFF_FACTOR_MILLI_MAX)
                       if factor > 0 else ACTIVITY_CUTOFF_FACTOR_MILLI_DEFAULT)
        cutoff_source = (
            "hyperparams factor "
            f"{factor_used} x tempo {tempo} / 1000" if tempo and factor is not None
            else "default factor 13889 x tempo "
                 f"{tempo} / 1000" if tempo
            else "stored ActivityCutoff default 5000 (no tempo)")
    voters = weights.get("voters") or []
    total_stake = sum(_safe_float(v.get("stake")) for v in voters) or 1.0
    active, inactive, unknown, non_validators = [], [], [], []
    for v in voters:
        if v.get("is_validator") is False:
            # Not a validator: excluded from the voter set (R20), but
            # reported with the same row shape as the inactive bucket.
            last = _safe_number(v.get("last_update"))
            non_validators.append({
                "uid": int(v["uid"]), "hotkey": v.get("hotkey"),
                "stake": _safe_float(v.get("stake")),
                "stake_share_all_voters": _safe_float(v.get("stake")) / total_stake,
                "blocks_since_update": last,
                "last_update_block": v.get("last_update_block")})
            continue
        last = _safe_number(v.get("last_update"))
        if last is None:
            unknown.append(int(v["uid"])); active.append(v)
        elif last <= cutoff:
            active.append(v)
        else:
            inactive.append({"uid": int(v["uid"]), "hotkey": v.get("hotkey"),
                             "stake": _safe_float(v.get("stake")),
                             "stake_share_all_voters": _safe_float(v.get("stake")) / total_stake,
                             "blocks_since_update": last,
                             "last_update_block": v.get("last_update_block")})
    return {"weights": {**weights, "voters": active},
            "inactive": sorted(inactive, key=lambda r: -r["blocks_since_update"]),
            "non_validators": sorted(non_validators, key=lambda r: -r["stake"]),
            "unknown_recency": unknown, "cutoff_blocks": cutoff,
            "activity_cutoff_factor_milli": factor_used,
            "cutoff_source": cutoff_source}

def operator_annotations(record: dict, active_weights: dict) -> dict:
    """Owner + same-coldkey annotation (lane-06 §2): owner-default similarity
    and one operator running several hotkeys are legitimate explanations that
    must be labelled, never read as copying."""
    neurons = (record.get("metagraph") or {}).get("neurons") or []
    owner_uids = sorted(int(n["uid"]) for n in neurons if n.get("is_owner"))
    coldkey_of = {int(n["uid"]): n.get("coldkey") for n in neurons if n.get("coldkey")}
    voters = active_weights.get("voters") or []
    voter_uids = [int(v["uid"]) for v in voters]
    total_stake = sum(_safe_float(v.get("stake")) for v in voters) or 1.0
    owner_voters = [u for u in voter_uids if u in owner_uids]
    owner_stake = sum(_safe_float(v.get("stake")) for v in voters
                      if int(v["uid"]) in owner_uids)
    by_coldkey: dict[str, list[int]] = {}
    for u in voter_uids:
        if coldkey_of.get(u):
            by_coldkey.setdefault(coldkey_of[u], []).append(u)
    return {"owner_uids": owner_uids, "owner_voter_uids": owner_voters,
            "owner_stake_share_active": owner_stake / total_stake if owner_voters else 0.0,
            "same_coldkey_groups": sorted(sorted(g) for g in by_coldkey.values()
                                          if len(g) > 1)}

def voter_vectors(weights: dict) -> dict[int, dict[int, float]]:
    """uid -> {miner_uid: share} using normalized share (falls back to weight)."""
    out = {}
    for v in weights.get("voters") or []:
        vec = {}
        for e in v.get("entries") or []:
            vec[int(e["uid"])] = _safe_float(e.get("share"))
        if not any(vec.values()):  # share missing: normalize raw u16 weights
            raw = {int(e["uid"]): _safe_float(e.get("weight")) for e in v.get("entries") or []}
            tot = sum(raw.values()) or 1.0
            vec = {k: x / tot for k, x in raw.items()}
        out[int(v["uid"])] = vec
    return out

def cosine(a: dict, b: dict) -> float:
    if not a or not b: return 0.0
    dot = sum(x * b.get(k, 0.0) for k, x in a.items())
    na = math.sqrt(sum(x * x for x in a.values()))
    nb = math.sqrt(sum(x * x for x in b.values()))
    return dot / (na * nb) if na and nb else 0.0

def jaccard_support(a: dict, b: dict) -> float:
    sa = {k for k, v in a.items() if v > 0}; sb = {k for k, v in b.items() if v > 0}
    return len(sa & sb) / len(sa | sb) if sa | sb else 0.0

def pairwise_similarity(weights: dict) -> list[dict]:
    vecs = voter_vectors(weights)
    stake = {int(v["uid"]): _safe_float(v.get("stake")) for v in weights.get("voters") or []}
    rows = []
    for a, b in combinations(sorted(vecs), 2):
        rows.append({"a": a, "b": b, "cosine": round(cosine(vecs[a], vecs[b]), 6),
                     "jaccard": round(jaccard_support(vecs[a], vecs[b]), 6),
                     "stake_a": stake.get(a, 0), "stake_b": stake.get(b, 0)})
    return sorted(rows, key=lambda r: -r["cosine"])

def tv_distance(a: dict, b: dict) -> float:
    """Total-variation distance on the simplex: 0 identical, 1 disjoint."""
    keys = set(a) | set(b)
    return 0.5 * sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)

def similarity_clusters(weights: dict, threshold: float = 0.99, tv_max: float = 0.02) -> list[dict]:
    """Union-find clusters: edge iff cosine >= threshold AND TV distance <= tv_max.
    Cosine alone mis-clusters sparse vectors sharing one dominant miner
    (SN13 counterexample: cos 0.9996, TV 0.30, Jaccard 0.004)."""
    vecs = voter_vectors(weights)
    stake = {int(v["uid"]): _safe_float(v.get("stake")) for v in weights.get("voters") or []}
    parent = {u: u for u in vecs}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b in combinations(sorted(vecs), 2):
        if cosine(vecs[a], vecs[b]) >= threshold and tv_distance(vecs[a], vecs[b]) <= tv_max:
            parent[find(a)] = find(b)
    groups: dict[int, list[int]] = {}
    for u in vecs: groups.setdefault(find(u), []).append(u)
    total_stake = sum(stake.values()) or 1.0
    clusters = []
    for members in groups.values():
        s = sum(stake.get(u, 0) for u in members)
        clusters.append({"members": sorted(members), "size": len(members),
                         "stake": s, "stake_share": s / total_stake})
    return sorted(clusters, key=lambda c: -c["stake"])

def effective_independent_voters(weights: dict, threshold: float = 0.99) -> dict:
    """Stake-weighted effective voter count after collapsing near-identical vectors.
    1/sum(cluster_stake_share^2) — the subnet's real decision diversity."""
    clusters = similarity_clusters(weights, threshold)
    hhi = sum(c["stake_share"] ** 2 for c in clusters)
    vecs = voter_vectors(weights)
    stake = {int(v["uid"]): _safe_float(v.get("stake")) for v in weights.get("voters") or []}
    tot = sum(stake.get(u, 0) for u in vecs) or 1.0
    _hhi_s = sum((stake.get(u, 0) / tot) ** 2 for u in vecs)
    eff_stake = (1.0 / _hhi_s) if _hhi_s else 0.0
    denom = sum(stake.get(i, 0) * stake.get(j, 0) * (1.0 - tv_distance(vecs[i], vecs[j]))
                for i in vecs for j in vecs)
    eff_soft = (tot * tot / denom) if denom else 0.0
    return {"voters": sum(c["size"] for c in clusters), "clusters": len(clusters),
            "effective_voters": (1.0 / hhi if hhi else 0.0), "cluster_hhi": hhi,
            "effective_stake_only": eff_stake, "effective_soft": eff_soft,
            "largest_cluster_stake_share": max((c["stake_share"] for c in clusters), default=0.0)}

def staleness(weights: dict, tempo: int | None) -> list[dict]:
    """Blocks since each voter's last weight update, in epochs (tempo blocks)."""
    rows = []
    for v in weights.get("voters") or []:
        last = _safe_number(v.get("last_update"))  # corrupt recency -> None
        rows.append({"uid": int(v["uid"]), "hotkey": v.get("hotkey"),
                     "stake": _safe_float(v.get("stake")),
                     "blocks_since_update": last,
                     "epochs_since_update": (last / tempo if last is not None and tempo else None),
                     "last_update_block": v.get("last_update_block")})
    return sorted(rows, key=lambda r: -(r["blocks_since_update"] or 0))

def emission_concentration(metagraph: dict) -> dict:
    neurons = metagraph.get("neurons") or []
    inc = sorted((_safe_float(n.get("incentive")) for n in neurons), reverse=True)
    tot = sum(inc) or 1.0
    shares = [x / tot for x in inc]
    return {"neurons": len(neurons), "top1_share": shares[0] if shares else 0,
            "top5_share": sum(shares[:5]), "top10_share": sum(shares[:10]),
            "hhi": sum(s * s for s in shares),
            "zero_incentive": sum(1 for x in inc if x == 0)}

def stake_concentration(weights: dict) -> dict:
    stakes = sorted((_safe_float(v.get("stake")) for v in weights.get("voters") or []), reverse=True)
    tot = sum(stakes) or 1.0
    shares = [s / tot for s in stakes]
    return {"voters": len(stakes), "total_stake": tot,
            "top1_share": shares[0] if shares else 0, "top3_share": sum(shares[:3]),
            "hhi": sum(s * s for s in shares)}

def copy_lag(snapshots: list[dict]) -> list[dict]:
    """Across >=2 snapshots: follower whose current vector matches a leader's
    PREVIOUS vector better than its own previous vector (temporal copy signal)."""
    if len(snapshots) < 2: return []
    def _active(rec):
        tempo = rec.get("tempo") or ((rec.get("metagraph") or {}).get("subnet") or {}).get("tempo")
        return split_active_voters(rec["weights"], tempo)["weights"]
    prev = voter_vectors(_active(snapshots[-2]))
    cur = voter_vectors(_active(snapshots[-1]))
    out = []
    for uid, vec in cur.items():
        if uid not in prev: continue
        self_sim = cosine(vec, prev[uid])
        best = None
        for other, ovec in prev.items():
            if other == uid: continue
            s = cosine(vec, ovec)
            if best is None or s > best[1]: best = (other, s)
        if best and best[1] > self_sim + 0.02 and best[1] >= 0.95:
            out.append({"uid": uid, "matches_prev_of": best[0],
                        "cosine_to_leader_prev": round(best[1], 6),
                        "cosine_to_own_prev": round(self_sim, 6)})
    return sorted(out, key=lambda r: -r["cosine_to_leader_prev"])

def analyze_snapshot(record: dict, history: list[dict] | None = None,
                     include_copy_lag_v2: bool = False,
                     hyperparams: dict | None = None) -> dict:
    """include_copy_lag_v2: run the epoch-indexed consensus-baseline detector
    (copylag.copy_lag_v2). Off by default: it is O(epochs x pairs) over the
    full history, so the per-snapshot replay timeline leaves it off and the
    CLI turns it on once for the latest snapshot. When on, copy_lag_v2 is
    always a dict (with a "reason" when the history cannot support a test);
    when off it is None. Yuma validation is always on (one pass over active
    voters). A corrupt numeric field (stake/share/incentive/tempo/...) in a
    cached record degrades to the missing-value default instead of raising;
    a copy_lag failure is contained to [] with the error on copy_lag_error.

    Activity cutoff: the chain-enforced effective cutoff
    (``resolve_activity_cutoff`` — factor x tempo / 1000). ``hyperparams``
    is a dict as returned by ``yuma.fetch_hyperparams`` (or a minimal
    dict carrying ``activity_cutoff_factor_milli``); when it is None the
    live hyperparameters are fetched once per netuid via the cached
    ``yuma.get_hyperparams`` and a fetch failure degrades to the
    documented fallback (default factor 13889), noted on
    ``activity["hyperparams_source"]`` — analysis never breaks on a
    hyperparams failure. Pass a dict (or a stubbed fetch) in tests: no
    test may depend on the live network.
    A record missing ``weights`` or ``metagraph`` degrades to an empty
    analysis with the missing key named on the top-level ``error`` key
    (M4 / R19 test_analyze_missing_metagraph) instead of raising KeyError.
    Lazy imports: yuma/copylag import this module, so a top-level import
    would be circular."""
    if int(record.get("netuid") or 0) == 0:
        raise ValueError("netuid 0 (root subnet) refused: root has no miners/alpha; "
                         "'voters' there are emission-allocation preferences, not "
                         "validation weights — similarity semantics differ (lane-06 §2).")
    # M4: missing top-level keys degrade to an empty analysis, never KeyError.
    missing = [k for k in ("weights", "metagraph") if not record.get(k)]
    error = (f"record is missing {', '.join(repr(k) for k in missing)}: "
             "empty analysis for the missing part (no voters / no neurons)"
             if missing else None)
    weights = record.get("weights") or {}
    meta = record.get("metagraph") or {}  # missing metagraph degrades to
    # empty (0 neurons, tempo from the record, mechanism_count 1) instead
    # of raising KeyError — same .get() pattern as operator_annotations
    # and validate_yuma; R19 fuzz finding test_analyze_missing_metagraph.
    tempo = record.get("tempo") or (meta.get("subnet") or {}).get("tempo")
    if tempo is not None and not isinstance(tempo, (int, float)):
        tempo = _safe_number(tempo)  # corrupt tempo -> None -> cutoff default
    if isinstance(tempo, float) and tempo.is_integer():
        tempo = int(tempo)
    mech_count = (meta.get("subnet") or {}).get("mechanism_count") or 1
    if not isinstance(mech_count, (int, float)):
        mech_count = _safe_number(mech_count)
    mech_count = int(mech_count) if mech_count else 1
    # Effective activity cutoff (R2/R20): fetch live hyperparams once per
    # netuid (cached); a fetch failure degrades to the documented fallback
    # and is noted on hyperparams_source — never a hard failure.
    hp = hyperparams if isinstance(hyperparams, dict) else None
    hp_source = "caller-supplied" if hp is not None else None
    if hp is None:
        try:
            from .yuma import get_hyperparams
            hp = get_hyperparams(int(record["netuid"]))
            hp_source = "live" if hp.get("fetched") else "fallback"
        except Exception:
            hp = None
            hp_source = "fallback (hyperparams fetch failed)"
    split = split_active_voters(weights, tempo, hyperparams=hp)
    active = split["weights"]
    ops = operator_annotations(record, active)
    pairs = pairwise_similarity(active)
    clusters = [c for c in similarity_clusters(active, 0.99) if c["size"] > 1]
    for c in clusters:
        c["includes_owner"] = any(u in ops["owner_uids"] for u in c["members"])
        c["same_coldkey"] = any(set(g) <= set(c["members"])
                                for g in ops["same_coldkey_groups"])
    try:
        from .yuma import validate_yuma
        yuma_result = validate_yuma(record, hyperparams=hp)
    except Exception as e:  # validation must never break the analysis
        yuma_result = {"error": f"{type(e).__name__}: {e}"}
    # v1 copy-lag is unguarded in copy_lag itself (a history record missing
    # "weights" raises KeyError): contain it like v2 so one corrupt history
    # record cannot kill the analysis. The list type is preserved (timeline
    # does len() on it); the failure is reported on the sibling key.
    try:
        copy_lag_result = copy_lag(history or [record])
        copy_lag_error = None
    except Exception as e:
        copy_lag_result = []
        copy_lag_error = f"{type(e).__name__}: {e}"
    v2_result = None
    if include_copy_lag_v2:
        # Always call when requested (even for empty/None history): the
        # result shape is then always a dict with a "reason" ("empty_history"
        # / "insufficient_epochs"), never None — callers can rely on
        # v2["flagged"]. copy_lag_v2 itself returns in ~0ms on <3 epochs
        # (epoch-map early return), so no extra epochs<3 guard is needed
        # here; the expensive pairwise loop only runs on >= 3 usable epochs.
        try:
            from .copylag import copy_lag_v2
            v2_result = copy_lag_v2(history or [])
        except Exception as e:
            v2_result = {"error": f"{type(e).__name__}: {e}", "flagged": []}
    return {
        "netuid": record["netuid"], "subnet_name": record.get("subnet_name"),
        "block": record.get("block"), "captured_at": record.get("captured_at"),
        "tempo": tempo,
        "error": error,
        "mechanism_count": mech_count,
        "mechanism_warning": (f"mechanism_count={mech_count} > 1: this analysis covers "
                              "mechanism 0 only (per-mechanism support pending)"
                              if mech_count > 1 else None),
        "activity": {"cutoff_blocks": split["cutoff_blocks"],
                     "activity_cutoff_factor_milli": split["activity_cutoff_factor_milli"],
                     "cutoff_source": split["cutoff_source"],
                     "hyperparams_source": hp_source,
                     "active_voters": len(active.get("voters") or []),
                     "inactive_voters": split["inactive"],
                     "non_validators": split["non_validators"],
                     "n_non_validators": len(split["non_validators"]),
                     "unknown_recency_uids": split["unknown_recency"]},
        "operators": ops,
        "stake": stake_concentration(active),
        "effective": effective_independent_voters(active),
        "clusters_099": clusters,
        "top_pairs": pairs[:10],
        "pairs_ge_099": sum(1 for p in pairs if p["cosine"] >= 0.99),
        "pairs_ge_09999": sum(1 for p in pairs if p["cosine"] >= 0.9999),
        "pairs_exact": sum(1 for p in pairs if p["cosine"] >= 1.0 - 1e-9 and p["jaccard"] == 1.0),
        "distinct_vectors": len({tuple(sorted((k, round(v, 9)) for k, v in vec.items()))
                                 for vec in voter_vectors(active).values()}),
        "pairs_ge_095": sum(1 for p in pairs if p["cosine"] >= 0.95),
        "pairs_total": len(pairs),
        "staleness": staleness(weights, tempo),
        "emission": emission_concentration(meta),
        "copy_lag": copy_lag_result,
        "copy_lag_error": copy_lag_error,
        "copy_lag_v2": v2_result,
        "yuma": yuma_result,
    }
