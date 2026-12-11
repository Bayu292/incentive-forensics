"""Validated Yuma epoch (lane-06 P0 item 1).

Real Yuma per epoch per mechanism, validated against the on-chain
``consensus`` / ``incentive`` / ``vtrust`` fields Taoswap stores per neuron:

* per-miner consensus = active-stake-weighted median at kappa (default 0.5):
  the highest weight level supported by >= kappa of active stake;
* every weight above consensus is clipped to it;
* rank = stake-weighted sum of clipped weights;
* incentive = rank normalised to sum 1;
* validator trust = fraction of a validator's weight surviving clipping.

Validation (``validate_yuma``) on the 12 first snapshots of 2026-12-08
(first capture per subnet, ``data/snapshots/sn<N>/``):

* same-snapshot comparison, kappa=0.5, shares as stored by Taoswap,
  active voters = permit-holding + ``last_update <= 14 * tempo``
  (``detectors.split_active_voters`` — the 8 Dec rule; since 11 Dec
  2026 the effective cutoff is factor x tempo / 1000, see
  ``detectors.resolve_activity_cutoff``; the 8 Dec TVs below are
  unchanged by the switch, verified: no first-snapshot voter falls in
  the 5000-vs-5040 / 25000-vs-25200 slivers):
  TV(incentive) < 0.01 on 10/12 subnets — SN64 0.0001, SN18 0.0068,
  SN8 0.0008, SN13 0.0024, SN1 0.0000, SN4 0.0000, SN9 0.0000,
  SN22 0.0080, SN41 0.0051, SN3 0.0000; SN19 0.0561, SN51 0.0327 FAIL.
  TV(consensus) mirrors this (SN19 0.0565, SN51 0.0351, all others <= 0.0093).
* The two failures are NOT a math error. In both, Taoswap's stored
  consensus vector equals one minority voter's vector exactly
  (SN19: voter uid 20, 1.0% stake, TV 0.0001; SN51: voters 41/72/250,
  7.8% combined stake, TV 0.0004) while the majority bloc (SN19: 97.4%
  stake; SN51: 92.2% stake) holds a different, newer vector. Whenever
  the majority bloc's vector changes between two consecutive snapshots,
  the stored fields at snapshot t match Yuma computed from the weights
  at snapshot t-1 (TV ~0.0001-0.0005) and NOT from the weights at t
  (e.g. SN19 idx9: prev 0.0001 vs now 0.0528; SN51 idx2: prev 0.0003 vs
  now 0.0283; SN64 idx4/6 and SN13 idx3/6 show the same pattern on
  smaller moves). I.e. Taoswap's stored consensus/incentive lag the
  weights endpoint by one weight-update step — consistent with
  commit-reveal (weights committed in epoch N are revealed/effective
  in epoch N+1; the weights endpoint shows the newest committed set,
  the metagraph shows the currently effective revealed set) and/or a
  slower metagraph cache. The median+clip math itself is validated:
  TV ~0.0001 whenever the weight set is stable across the lag window.
* Stake-field semantics, checked and ruled out as the cause: kappa
  sweep 0.3-0.7 changes nothing on SN19/SN51 (the dominant voter
  alone decides the median for most miners); the u16/65535 weight
  representation is WRONG for consensus (TV 0.14-2.54) while
  sum-normalised shares are right (TV <= 0.0093 on the 10 passing
  subnets) — Taoswap's stored consensus is the median of shares, not
  of raw u16 weights; the active-set filter barely moves TV (zombie
  stake is ~0 in these snapshots).

Review R1 (2026-12-11, Yuma math deep review — tests/test_yuma.py):

* kappa=1.0 float bug FIXED: the median loop's running stake sum could
  stick an ulp below threshold (one 1e16 stake swallows 1.0 stakes)
  and consensus collapsed to 0.0; the loop now always assigns at the
  last voter (mathematically cum == total_stake there) and total_stake
  uses math.fsum. Residual: a 1-ulp early trigger is still possible
  when cumulative stake sits within ~1e-16 of the threshold — a
  one-level wobble, inherent to floats, unfixable without exact
  arithmetic; the chain uses u64 fixed point and has no equivalent.
* Latest snapshots (2026-12-11 ~16:30Z, last file per subnet): the
  TV(incentive) < 0.01 bar passes 8/12 (SN3 0.5000, SN19 0.0369, SN41
  0.0200, SN51 0.0213 fail) — down from 10/12 on the 8 Dec first
  snapshots, but every failure is the lag family and the kappa sweep
  0.3-0.7 changes nothing (8/12 at every kappa), ruling kappa out.
  The lag is confirmed against earlier-epoch weights: SN19 stored
  matches Yuma on epoch-1345 weights at TV 0.0003 (latest epoch
  1347); SN51/SN41 match the previous epoch at TV 0.0021/0.0006.
  Stored fields are Yuma on the weight set frozen at the last epoch
  boundary; the weights endpoint shows the latest committed weights —
  the lag is one epoch, spanning dozens of snapshots on slow-tempo
  subnets (SN19 tempo 7200).
* validate_yuma diagnosis now distinguishes six patterns (audit over
  all 1,546 cached snapshots): full match; partial match (incentive
  passes, consensus differs — 48 snapshots, worst TV(consensus)
  0.0195 on SN8); incentive-only divergence (consensus matches Yuma
  at TV 0.0001 while incentive differs by up to 0.0188 — SN18,
  63/128 snapshots; the stored incentive reflects an older weight
  vintage than the stored consensus, and the stake-weighted MEAN proxy
  was tested and refuted as the cause: TV 0.0711 vs Yuma 0.0068 on
  the first snapshot, Yuma better on all 128); lag (both disagree,
  stored equals one voter's vector — confirmed on SN19/SN51/SN41/
  SN22 samples, unconfirmed but plausible on SN13's 4 firings where
  the tail dust set churns between snapshots); single-voter lag (SN3,
  23/128 snapshots where the sole voter moved and stored shows its
  previous vector).
* Deliberately NOT changed: shares-sum-to-1 is a documented
  precondition of yuma_epoch, verified on real data (max |sum-1| is
  1.1e-16 over all 12 latest snapshots, 0 voters off by >1e-9) and
  enforcement belongs in voter_vectors (detectors.py, lane-06 §3.4 —
  outside this review's ownership); the stake field's alpha-only vs
  alpha+root-TAO semantics stays unresolved from snapshot data (no
  alpha/tao split exists in it — voter stake == neuron stake exactly
  on all 12 latest snapshots, and near-zero TVs on 5 subnets validate
  the field as used); incentive is all zeros when rank_total is 0
  (nothing to normalise); validator_trust keeps its clipped<=raw
  precondition (returns >1 only on contract-violating input, which no
  in-repo caller can produce).

Hyperparameters (``fetch_hyperparams``) come from live SubtensorModule
storage, confirmed against runtime metadata v14 fetched 2026-12-11
(433,277 bytes, sha256 df0562612bef33d6...; full SCALE parse, 30 pallets,
320 SubtensorModule storage entries). All per-subnet maps below use the
Identity hasher for the netuid key — proven by calibration: Tempo on
SN64 decodes to u16 360 only under Identity (raw 0x6801);
Twox64Concat and Blake2_128Concat return no value. The one exception
is the commit-reveal period, which lives in ``RevealPeriodEpochs``
under Twox64Concat (u16 -> u64, period in epochs/tempos); there is NO
``CommitRevealPeriod`` storage item. Fetched values 2026-12-11
(see ``data/hyperparams-2026-12-11.json``):

* SN64 Chutes: tempo 360, kappa 32767 (0.5), CR enabled FALSE,
  CR period unset (CR off), bonds MA unset, min weights 1,
  activity cutoff 5000, immunity 5000.
* SN18 Zeus: tempo 1800, kappa 32767, CR enabled TRUE, CR period 1,
  bonds MA 180000, min weights 1, activity cutoff 5000, immunity 65535.
* SN8 Vanta: tempo 360, kappa 32767, CR enabled TRUE, CR period 1,
  bonds MA unset, min weights 1, activity cutoff 5000, immunity 1200.
* SN13 Data Universe: tempo 360, kappa 32767, CR enabled TRUE,
  CR period unset (defaults to 1), bonds MA unset, min weights 1,
  activity cutoff 5000, immunity 12000.
* All four: Kappa 32767, MinAllowedWeights 1, MaxAllowedValidators 64,
  BondsPenalty 65535, ActivityCutoffFactorMilli 13889, TaoWeight
  3320413933267719290 (= 0.18 * 2**64: root TAO stake weight 0.18).
  Rho and MechanismCountCurrent return no value on all four (unset);
  MinActivityCutoff / CommitRevealWeightsVersion likewise unset.

Two findings worth flagging: (1) SN64 — the flagship subnet — has
commit-reveal DISABLED, so lane-06's "CR is on by default" assumption
does not hold there and same-epoch similarity on SN64 is not
CR-protected. (2) ActivityCutoff reads 5000 on all four subnets while
ActivityCutoffFactorMilli is 13889 everywhere (tempo * 13.889 = 5000
at tempo 360 but 25000 at tempo 1800): the stored cutoff and the
factor-implied cutoff agree at tempo 360 and diverge at tempo 1800.
RESOLVED (R2, 11 Dec 2026): the chain enforces factor x tempo / 1000
(min(factor, 50000) — see detectors.resolve_activity_cutoff), NOT the
stored 5000 — effective SN18 25000, SN1 4950 (tempo 99, factor at the
50000 cap). ``validate_yuma`` and ``detectors.analyze_snapshot`` use
the effective cutoff (live hyperparams when fetchable, documented
fallback factor 13889 otherwise).

Stdlib only. Read-only network (subtensor HTTP JSON-RPC). No wallet,
no signing, no TAO.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import time
import urllib.request

from .client import SUBTENSOR_HTTP, UA
from .detectors import (
    resolve_activity_cutoff, split_active_voters, tv_distance, voter_vectors)
from .netuid import validate_netuid

# ---------------------------------------------------------------------------
# xxhash64 (pure Python; stdlib has no xxhash) + twox128
# ---------------------------------------------------------------------------

_P1 = 0x9E3779B185EBCA87
_P2 = 0xC2B2AE3D27D4EB4F
_P3 = 0x165667B19E3779F9
_P4 = 0x85EBCA77C2B2AE63
_P5 = 0x27D4EB2F165667C5
_M64 = 0xFFFFFFFFFFFFFFFF


def _rol(x: int, r: int) -> int:
    return ((x << r) | (x >> (64 - r))) & _M64


def xxhash64(data: bytes, seed: int = 0) -> int:
    """xxHash64 (XXH64) as specified by Yann Collet.

    Known vectors: xxh64(b"") == 0xEF46DB3751D8E999,
    xxh64(b"abc") == 0x44BC2CF5AD770999.
    """
    n = len(data)
    p = 0
    if n >= 32:
        v1 = (seed + _P1 + _P2) & _M64
        v2 = (seed + _P2) & _M64
        v3 = seed & _M64
        v4 = (seed - _P1) & _M64
        while p + 32 <= n:
            for i, v in enumerate((v1, v2, v3, v4)):
                k = struct.unpack_from("<Q", data, p + 8 * i)[0]
                v = (v + k * _P2) & _M64
                v = _rol(v, 31)
                v = (v * _P1) & _M64
                if i == 0:
                    v1 = v
                elif i == 1:
                    v2 = v
                elif i == 2:
                    v3 = v
                else:
                    v4 = v
            p += 32
        h = (_rol(v1, 1) + _rol(v2, 7) + _rol(v3, 12) + _rol(v4, 18)) & _M64
        for v in (v1, v2, v3, v4):
            v = (v * _P2) & _M64
            v = _rol(v, 31)
            v = (v * _P1) & _M64
            h ^= v
            h = (h * _P1 + _P4) & _M64
    else:
        h = (seed + _P5) & _M64
    h = (h + n) & _M64
    while p + 8 <= n:
        k = struct.unpack_from("<Q", data, p)[0]
        k = (k * _P2) & _M64
        k = _rol(k, 31)
        k = (k * _P1) & _M64
        h ^= k
        h = (_rol(h, 27) * _P1 + _P4) & _M64
        p += 8
    if p + 4 <= n:
        k = struct.unpack_from("<I", data, p)[0]
        h ^= (k * _P1) & _M64
        h = (_rol(h, 23) * _P2 + _P3) & _M64
        p += 4
    while p < n:
        h ^= (data[p] * _P5) & _M64
        h = (_rol(h, 11) * _P1) & _M64
        p += 1
    h ^= h >> 33
    h = (h * _P2) & _M64
    h ^= h >> 29
    h = (h * _P3) & _M64
    h ^= h >> 32
    return h


def twox128(data: bytes) -> bytes:
    """twox128 = xxh64(seed 0) LE ++ xxh64(seed 1) LE (Substrate)."""
    return struct.pack("<QQ", xxhash64(data, 0), xxhash64(data, 1))


PALLET_PREFIX = twox128(b"SubtensorModule")
# Cross-check against chain.py (verified live 8 Dec 2026):
# twox128("SubtensorModule") == 658faa385070e074c85bf6b568cf0555
# twox128("Weights")         == a1e7036061f484bc3048a64b64e35ec4
assert PALLET_PREFIX.hex() == "658faa385070e074c85bf6b568cf0555"
assert twox128(b"Weights").hex() == "a1e7036061f484bc3048a64b64e35ec4"


def storage_key(item: str, netuid: int, hasher: str = "Identity") -> str:
    """Substrate storage key for a SubtensorModule map keyed by netuid:u16.

    key = twox128("SubtensorModule") ++ twox128(item) ++ hasher(netuid LE).
    Hashers (Substrate StorageHasher): Identity (raw key bytes),
    Twox64Concat (xxh64(seed 0) LE ++ key), Blake2_128Concat
    (blake2b-128 ++ key). Metadata v14 (11 Dec 2026) says Identity for
    every per-subnet hyperparameter map below, except RevealPeriodEpochs
    (Twox64Concat); calibration on Tempo/SN64 (must decode to u16 360)
    confirms Identity and rejects the other two. The shared validator
    refuses netuid 0 (root) here too (M1: 0 < netuid <= 65535) — the
    root subnet has no miners/alpha, so no key for it is ever built by
    this tool; out-of-range / non-int netuids raise a clean ValueError
    (L4) instead of struct.error.
    """
    key_bytes = struct.pack("<H", validate_netuid(netuid))
    if hasher == "Identity":
        tail = key_bytes
    elif hasher == "Twox64Concat":
        tail = struct.pack("<Q", xxhash64(key_bytes, 0)) + key_bytes
    elif hasher == "Blake2_128Concat":
        tail = hashlib.blake2b(key_bytes, digest_size=16).digest() + key_bytes
    else:
        raise ValueError(f"unknown hasher {hasher!r}")
    return "0x" + (PALLET_PREFIX + twox128(item.encode()) + tail).hex()


def _rpc(method: str, params: list, retries: int = 4,
         timeout_s: float = 30) -> dict:
    last = None
    for i in range(retries):
        try:
            body = json.dumps(
                {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
            ).encode()
            req = urllib.request.Request(
                SUBTENSOR_HTTP, data=body,
                headers={**UA, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                return json.loads(r.read())
        except Exception as e:  # transient network/proxy; pace retries
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"RPC {method} failed: {last}")


def _decode(raw: str | None, fmt: str):
    """Decode a SCALE fixed-size storage value (``0x``-prefixed hex or None).

    Strict (R2): ``None`` means "key unset" and returns None; anything
    else must be a ``0x``-prefixed hex string of EXACTLY the size the
    format needs (u8 1, u16 2, u32 4, u64 8, bool 1 byte). Truncated
    payloads, trailing bytes, bare-hex strings without the ``0x`` prefix
    (``bytes.fromhex(raw[2:])`` used to silently eat their first two
    characters), odd-length or non-hex input all raise ValueError —
    never a silent wrong value or a silent None. Callers that treat a
    missing item as a fallback must catch ValueError and fall back
    explicitly (``fetch_hyperparams`` does).
    """
    if raw is None:
        return None
    if not isinstance(raw, str) or not raw.startswith("0x"):
        raise ValueError(
            f"storage value must be a 0x-prefixed hex string, got {raw!r}")
    try:
        b = bytes.fromhex(raw[2:])
    except ValueError:
        raise ValueError(f"storage value is not valid hex: {raw!r}") from None
    _SIZES = {"u8": 1, "u16": 2, "u32": 4, "u64": 8, "bool": 1}
    if fmt not in _SIZES:
        raise ValueError(f"unknown format {fmt!r}")
    need = _SIZES[fmt]
    if len(b) < need:
        raise ValueError(
            f"truncated storage value for {fmt}: {len(b)} byte(s), "
            f"need {need} ({raw!r})")
    if len(b) > need:
        raise ValueError(
            f"trailing {len(b) - need} byte(s) after {fmt} value ({raw!r})")
    if fmt == "u8":
        return b[0]
    if fmt == "u16":
        return struct.unpack("<H", b)[0]
    if fmt == "u32":
        return struct.unpack("<I", b)[0]
    if fmt == "u64":
        return struct.unpack("<Q", b)[0]
    return bool(b[0])  # fmt == "bool"


# ---------------------------------------------------------------------------
# Yuma epoch
# ---------------------------------------------------------------------------

def validator_trust(clipped: dict[int, float], raw: dict[int, float]) -> float:
    """Fraction of one validator's weight surviving clipping.

    clipped/miner and raw/miner are that validator's weights after and
    before clipping to consensus (assumes clipped[m] <= raw[m]).
    0.0 when the validator's raw weights sum to zero.
    """
    total = sum(raw.values())
    if total <= 0:
        return 0.0
    return sum(clipped.get(m, 0.0) for m in raw) / total


def yuma_epoch(vectors: dict[int, dict[int, float]],
               stakes: dict[int, float],
               kappa: float = 0.5) -> dict:
    """One real Yuma epoch over the given (already active) voters.

    vectors: validator uid -> {miner uid: share} (shares sum to 1 per
      validator; the chain's Yuma runs on these sum-normalised shares —
      validated: median-of-shares matches Taoswap's stored consensus,
      median-of-u16/65535 does not, see module docstring).
    stakes: validator uid -> active stake (alpha stake as reported by
      Taoswap; entries for uids not in ``vectors`` are ignored).
    kappa: stake fraction that must support a weight level for it to
      become consensus (chain default 0.5; ``Kappa`` storage is u16
      where 32767/65535 ~= 0.5).

    ONLY active voters may be passed in: the caller is responsible for
    the active set (permit-holding and within the activity cutoff —
    ``detectors.split_active_voters`` implements the chain rule).
    Inactive/zombie stake is masked out of consensus by the chain, so
    including it here would silently change every number.

    Returns {"consensus", "incentive", "rank", "vtrust",
    "total_stake", "kappa", "voters", "miners"} with per-miner
    consensus/incentive/rank and per-validator vtrust.

    Incentive sums to 1 whenever rank_total > 0; when every rank is 0
    (e.g. kappa=1.0 with disjoint voter support, so every consensus is
    0) incentive is all zeros — there is nothing to normalise, and a
    uniform split would invent emissions. Chain behaviour in that
    degenerate case is unverified; it cannot occur at the chain kappa
    0.5 on real vectors.
    """
    if not 0.0 < kappa <= 1.0:
        raise ValueError(f"kappa must be in (0, 1], got {kappa}")
    voters = sorted(vectors)
    # math.fsum: exactly rounded and order-independent, so the threshold
    # below never depends on uid order (plain sum() is order-sensitive
    # at the ulp level).
    total_stake = math.fsum(float(stakes.get(u, 0.0)) for u in voters)
    miners: set[int] = set()
    for vec in vectors.values():
        miners |= set(vec)
    miners = sorted(miners)
    consensus: dict[int, float] = {}
    if total_stake <= 0:
        consensus = {m: 0.0 for m in miners}
        rank = {m: 0.0 for m in miners}
        incentive = {m: 0.0 for m in miners}
        vtrust = {u: 0.0 for u in voters}
        return {"consensus": consensus, "incentive": incentive, "rank": rank,
                "vtrust": vtrust, "total_stake": 0.0, "kappa": kappa,
                "voters": voters, "miners": miners}
    threshold = kappa * total_stake
    for m in miners:
        # Highest weight level supported by >= kappa of active stake:
        # sort validators by weight desc, accumulate stake, stop at kappa.
        pts = sorted(
            ((float(vectors[u].get(m, 0.0)), float(stakes.get(u, 0.0)))
             for u in voters),
            reverse=True,
        )
        cum = 0.0
        cons = 0.0
        for i, (w, s) in enumerate(pts):
            cum += s
            # The last voter ALWAYS qualifies: mathematically cum after all
            # voters is total_stake >= threshold (kappa <= 1), so the
            # median is at worst the lowest weight level. Without this,
            # float rounding can leave cum an ulp below threshold at
            # kappa ~ 1.0 (e.g. one 1e16 stake swallows 1.0 stakes, cum
            # sticks at 1e16 < 1.0000000000000002e16) and consensus would
            # wrongly collapse to 0.0 (R1, 2026-12-11).
            if cum >= threshold or i == len(pts) - 1:
                cons = w
                break
        consensus[m] = cons
    rank = {
        m: sum(float(stakes.get(u, 0.0))
               * min(float(vectors[u].get(m, 0.0)), consensus[m])
               for u in voters)
        for m in miners
    }
    rank_total = sum(rank.values())
    incentive = ({m: rank[m] / rank_total for m in miners}
                 if rank_total > 0 else {m: 0.0 for m in miners})
    vtrust = {}
    for u in voters:
        raw = vectors[u]
        clipped = {m: min(float(w), consensus[m]) for m, w in raw.items()}
        vtrust[u] = validator_trust(clipped, raw)
    return {"consensus": consensus, "incentive": incentive, "rank": rank,
            "vtrust": vtrust, "total_stake": total_stake, "kappa": kappa,
            "voters": voters, "miners": miners}


# ---------------------------------------------------------------------------
# Validation against a Taoswap snapshot
# ---------------------------------------------------------------------------

def validate_yuma(record: dict, kappa: float | None = None,
                  hyperparams: dict | None = None) -> dict:
    """Run yuma_epoch over the record's active voters and compare with the
    Taoswap snapshot's stored per-neuron consensus/incentive fields.

    Active voters = ``detectors.split_active_voters`` (validators only,
    plus the chain-enforced effective activity cutoff — factor x tempo /
    1000, ``detectors.resolve_activity_cutoff``). ``hyperparams`` is a
    dict as returned by ``fetch_hyperparams`` (or a minimal dict carrying
    ``activity_cutoff_factor_milli``); when None the live hyperparameters
    are fetched once per netuid via the cached ``get_hyperparams`` and a
    fetch failure degrades to the documented fallback (default factor
    13889), noted on ``hyperparams_source`` — validation never breaks on
    a hyperparams failure. kappa defaults to 0.5 (the chain default);
    pass the fetched on-chain kappa to use the subnet's own.

    Returns TV distance for consensus and incentive, the fraction of
    miners with |computed - stored| < 0.01, the number of active voters,
    and a diagnostic: which single voter's vector (if any) the stored
    consensus equals — a near-zero TV there while Yuma TV is high is the
    signature of Taoswap's stored fields lagging the weights endpoint by
    one weight-update step (see module docstring), not of wrong math.

    Acceptance bar (lane-06 §6): TV(incentive) < 0.01 on >= 10/12
    subnets. This function reports the honest numbers; it does not fudge
    them. On the 2026-12-08 first snapshots the bar passes 10/12
    (SN19, SN51 fail on the lag artifact above).
    """
    netuid = int(record.get("netuid") or 0)
    if netuid == 0:
        raise ValueError("netuid 0 (root subnet) refused: root has no "
                         "miners/alpha; consensus semantics differ.")
    kappa = 0.5 if kappa is None else kappa
    weights = record.get("weights") or {}
    tempo = record.get("tempo") or (
        (record.get("metagraph") or {}).get("subnet") or {}).get("tempo")
    hp = hyperparams if isinstance(hyperparams, dict) else None
    hp_supplied = hp is not None
    if hp is None:
        try:
            hp = get_hyperparams(netuid)
        except Exception:
            hp = None
    split = split_active_voters(weights, tempo, hyperparams=hp)
    active = split["weights"]
    vectors = voter_vectors(active)
    stakes = {int(v["uid"]): float(v.get("stake") or 0)
              for v in active.get("voters") or []}
    result = yuma_epoch(vectors, stakes, kappa=kappa)
    neurons = (record.get("metagraph") or {}).get("neurons") or []
    stored_cons = {int(n["uid"]): float(n.get("consensus") or 0)
                   for n in neurons}
    stored_inc = {int(n["uid"]): float(n.get("incentive") or 0)
                  for n in neurons}
    stored_vt = {int(n["uid"]): float(n.get("vtrust") or 0)
                 for n in neurons}
    tv_cons = tv_distance(result["consensus"], stored_cons)
    tv_inc = tv_distance(result["incentive"], stored_inc)
    all_miners = set(result["consensus"]) | set(stored_cons)
    n = len(all_miners) or 1
    frac_cons = sum(1 for m in all_miners
                    if abs(result["consensus"].get(m, 0.0)
                           - stored_cons.get(m, 0.0)) < 0.01) / n
    frac_inc = sum(1 for m in all_miners
                   if abs(result["incentive"].get(m, 0.0)
                          - stored_inc.get(m, 0.0)) < 0.01) / n
    # vtrust check (validator-side): mean |computed - stored| over voters.
    vt_diffs = [abs(result["vtrust"].get(u, 0.0) - stored_vt.get(u, 0.0))
                for u in result["voters"]]
    mean_vt_diff = sum(vt_diffs) / len(vt_diffs) if vt_diffs else 0.0
    # Lag diagnostic: does stored consensus equal one voter's vector?
    best_uid, best_tv = None, None
    for u, vec in vectors.items():
        t = tv_distance(vec, stored_cons)
        if best_tv is None or t < best_tv:
            best_uid, best_tv = u, t
    # Diagnosis branches, in order (R1, 2026-12-11 — each branch is a
    # distinct observed pattern over the 1,546 cached snapshots, not a
    # guess):
    #   match:            tv_inc < 0.01 and tv_cons < 0.01
    #   partial match:    tv_inc < 0.01 but tv_cons >= 0.01
    #   incentive-only:   tv_cons < 0.01 but tv_inc >= 0.01 — consensus
    #                     already agrees with Yuma, so there is no
    #                     consensus lag to explain; only the incentive
    #                     reflects an older weight vintage
    #   lag:              both disagree and stored consensus equals one
    #                     current voter's vector
    #   single-voter lag: one active voter, whose stored fields show its
    #                     previous vector (stored can never equal a
    #                     *current* voter's vector here)
    #   investigate:      everything else
    #   empty:            no active voter vectors at all (weights missing,
    #                     or every voter stale / non-validator) — there is
    #                     nothing to validate; TV 0.0 here would read as a
    #                     "match", so say so explicitly instead
    if not vectors:
        diagnosis = (
            "no active voters in this record (weights missing, or every "
            "voter stale / non-validator): nothing to validate — empty "
            "analysis, not a match")
    elif tv_inc < 0.01 and tv_cons < 0.01:
        diagnosis = "stored consensus/incentive match Yuma on current weights"
    elif tv_inc < 0.01:
        diagnosis = (
            f"incentive matches Yuma on current weights "
            f"(TV {tv_inc:.4f}) but consensus differs "
            f"(TV {tv_cons:.4f}): a median-level difference on one or a "
            f"few miners that washes out after rank normalisation — the "
            f"acceptance bar (TV incentive < 0.01) still passes, but the "
            f"consensus field is not an exact match")
    elif tv_cons < 0.01:
        diagnosis = (
            f"consensus matches Yuma on current weights "
            f"(TV {tv_cons:.4f}) but incentive differs "
            f"(TV {tv_inc:.4f}): the stored incentive reflects a "
            f"different (older) weight vintage than the stored consensus "
            f"— the stake-weighted median is insensitive to the "
            f"intervening weight change while rank is not. Not a math "
            f"error in the median/clip; confirm against the previous "
            f"epoch's weights before treating it as live")
    elif best_tv is not None and best_tv < 0.01:
        diagnosis = (
            f"stored consensus equals voter {best_uid}'s vector "
            f"(TV {best_tv:.4f}) while Yuma-on-current-weights TV is "
            f"{tv_inc:.4f}: stored fields lag the weights endpoint by one "
            f"weight-update step (commit-reveal / metagraph cache), not a "
            f"math error — see module docstring")
    elif len(result["voters"]) == 1:
        diagnosis = (
            f"single active voter (uid {result['voters'][0]}); stored "
            f"fields differ from its current vector "
            f"(TV incentive {tv_inc:.4f}) — consistent with the same "
            f"one-step lag (stored = the voter's previous vector), which "
            f"no second voter exists to corroborate; confirm against the "
            f"previous snapshot before concluding a math error")
    else:
        best_txt = (f"{best_tv:.4f}" if best_tv is not None
                    else "n/a (no active voters)")
        diagnosis = (
            f"Yuma-on-current-weights disagrees with stored fields "
            f"(TV incentive {tv_inc:.4f}) and stored consensus matches no "
            f"single voter (best TV {best_txt}); investigate stake-field "
            f"semantics / kappa / active set before trusting either side — "
            f"or stored fields lag by one step and every voter has since "
            f"moved (check the previous snapshot's weights)")
    return {
        "netuid": netuid,
        "block": record.get("block"),
        "kappa": kappa,
        "n_active_voters": len(result["voters"]),
        "n_voters_total": len(weights.get("voters") or []),
        "n_inactive_voters": len(split["inactive"]),
        "n_non_validator_voters": len(split["non_validators"]),
        "activity_cutoff_blocks": split["cutoff_blocks"],
        "activity_cutoff_factor_milli": split["activity_cutoff_factor_milli"],
        "hyperparams_source": ("live" if (hp and hp.get("fetched"))
                               else "supplied" if hp_supplied else "fallback"),
        "hyperparams_fallbacks": sorted(hp.get("fallbacks") or [])
                                  if hp else ["all (hyperparams unavailable)"],
        "error": ("record is missing 'weights': empty validation"
                  if not record.get("weights") else None),
        "n_miners": len(all_miners),
        "tv_consensus": tv_cons,
        "tv_incentive": tv_inc,
        "frac_within_0.01_consensus": frac_cons,
        "frac_within_0.01_incentive": frac_inc,
        "mean_abs_vtrust_diff": mean_vt_diff,
        "passes_bar_tv_incentive_lt_0.01": tv_inc < 0.01,
        "stored_matches_voter_uid": best_uid,
        "stored_matches_voter_tv": best_tv,
        "diagnosis": diagnosis,
    }


# ---------------------------------------------------------------------------
# On-chain hyperparameters
# ---------------------------------------------------------------------------

# item -> (SCALE format, map-key hasher, human note). Names, hashers and
# types confirmed against runtime metadata v14 (fetched 2026-12-11,
# 433,277 bytes; 320 SubtensorModule storage entries). The commit-reveal
# period has NO "CommitRevealPeriod" item: it lives in RevealPeriodEpochs
# (Twox64Concat, u16 -> u64, period in epochs/tempos). The activity
# cutoff has two forms: ActivityCutoff (u16, blocks — the STORED legacy
# value, 5000 everywhere, NOT what the chain enforces) and
# ActivityCutoffFactorMilli (u32, milli-factor — the chain enforces
# min(factor, 50000) * tempo / 1000; see detectors.resolve_activity_cutoff).
# MinActivityCutoff is a chain-global plain u16 floor.
HYPERPARAM_SPEC: dict[str, tuple[str, str, str]] = {
    "Tempo": ("u16", "Identity", "blocks per epoch"),
    "Kappa": ("u16", "Identity", "u16 where 32767/65535 ~= 0.5"),
    "CommitRevealWeightsEnabled": ("bool", "Identity", "commit-reveal on/off"),
    "RevealPeriodEpochs": ("u64", "Twox64Concat",
                           "commit-reveal period in epochs (tempos)"),
    "BondsMovingAverage": ("u64", "Identity", "bond EMA window (blocks)"),
    "MinAllowedWeights": ("u16", "Identity", "min weights per validator"),
    "ActivityCutoff": ("u16", "Identity", "activity cutoff in blocks"),
    "ActivityCutoffFactorMilli": ("u32", "Identity",
                                  "activity-cutoff factor, milli (x/1000)"),
    "Rho": ("u16", "Identity", "rho (bond/immunity parameter)"),
    "BondsPenalty": ("u16", "Identity", "bond penalty"),
    "MaxAllowedValidators": ("u16", "Identity", "max validators"),
    "ImmunityPeriod": ("u16", "Identity", "immunity period (blocks)"),
    "MechanismCountCurrent": ("u8", "Twox64Concat", "mechanism count"),
}

# Plain (non-map) items.
_PLAIN_SPEC: dict[str, tuple[str, str]] = {
    "TaoWeight": ("u64", "root TAO stake weight in Yuma (u64 fixed point)"),
    "MinActivityCutoff": ("u16", "global min activity cutoff (blocks)"),
    "CommitRevealWeightsVersion": ("u16", "commit-reveal version"),
}

# Fallbacks used ONLY when the on-chain fetch fails for that item.
# Every fallback is flagged in the returned "fallbacks" list and in the
# per-item "sources" note — never silent. Values are the chain-observed
# ones from data/hyperparams-2026-12-11.json (SN64/18/8/13, 11 Dec 2026):
# BondsPenalty is 65535 on all four (R2 — the old fallback 0 was wrong);
# ActivityCutoffFactorMilli is 13889 on all four, so it is the default
# factor when the item itself is unreadable (subnets whose on-chain
# factor differs — e.g. SN1 at the 50000 cap — need a live fetch for the
# exact effective cutoff).
FALLBACKS: dict[str, object] = {
    "Tempo": 360,
    "Kappa": 32767,
    "CommitRevealWeightsEnabled": True,
    "RevealPeriodEpochs": 1,
    "BondsMovingAverage": 900000,
    "MinAllowedWeights": 1,
    "ActivityCutoff": None,  # stored legacy value; effective cutoff is
    # derived from the factor, never from this (see resolve_activity_cutoff)
    "ActivityCutoffFactorMilli": 13889,
    "Rho": 10,
    "BondsPenalty": 65535,
    "MaxAllowedValidators": 64,
    "ImmunityPeriod": 5000,
    "MechanismCountCurrent": 1,
    "TaoWeight": None,
    "MinActivityCutoff": None,
    "CommitRevealWeightsVersion": None,
}


def _build_hyperparams_result(netuid: int, values: dict,
                              current_block: int | None,
                              fetched_any: bool, sources: dict,
                              fallbacks: list,
                              time_budget_exceeded: bool = False) -> dict:
    """Derived conveniences shared by fetch_hyperparams and the offline
    fallback constructor: kappa (float), commit-reveal period (None when
    commit-reveal is disabled — never a fabricated period 1), and the
    chain-enforced effective activity cutoff (factor x tempo / 1000)."""
    tempo = values.get("Tempo") or 360
    kappa_u16 = values.get("Kappa")
    # Fallback kappa is exactly 0.5 by contract (never a silent
    # 32767/65535 approximation); on-chain kappa converts as u16/65535.
    kappa = 0.5 if "Kappa" in fallbacks else (
        (kappa_u16 / 65535.0) if isinstance(kappa_u16, int) else 0.5)
    enabled = values.get("CommitRevealWeightsEnabled")
    # CR period is None when commit-reveal is DISABLED: the stored
    # RevealPeriodEpochs (or its fallback 1) describes a mechanism that
    # is off, and reporting period 1 would fabricate it (R2; SN64 is
    # CR-off and its period is unset on-chain).
    period = None if enabled is False else values.get("RevealPeriodEpochs")
    factor = values.get("ActivityCutoffFactorMilli")
    activity_cutoff = resolve_activity_cutoff(tempo, factor)
    return {
        "netuid": netuid,
        "block": current_block,
        "fetched": fetched_any,
        "tempo": values.get("Tempo"),
        "kappa_u16": values.get("Kappa"),
        "kappa": kappa,
        "commit_reveal_enabled": enabled,
        "commit_reveal_period_epochs": period,
        "bonds_moving_average": values.get("BondsMovingAverage"),
        "min_allowed_weights": values.get("MinAllowedWeights"),
        "activity_cutoff": activity_cutoff,
        "activity_cutoff_blocks": activity_cutoff,
        "activity_cutoff_stored": values.get("ActivityCutoff"),
        "activity_cutoff_factor_milli": factor,
        "rho": values.get("Rho"),
        "bonds_penalty": values.get("BondsPenalty"),
        "max_allowed_validators": values.get("MaxAllowedValidators"),
        "immunity_period": values.get("ImmunityPeriod"),
        "mechanism_count": values.get("MechanismCountCurrent"),
        "tao_weight": values.get("TaoWeight"),
        "min_activity_cutoff": values.get("MinActivityCutoff"),
        "commit_reveal_version": values.get("CommitRevealWeightsVersion"),
        "sources": sources,
        "fallbacks": sorted(set(fallbacks)),
        "time_budget_exceeded": time_budget_exceeded,
    }


def _fallback_hyperparams(netuid: int) -> dict:
    """Offline fallback result: every item at its documented default,
    same shape as fetch_hyperparams' all-failed branch, fetched False.
    Used by get_hyperparams when the endpoint is unreachable (and by
    tests, via a stubbed _rpc)."""
    values = dict(FALLBACKS)
    sources = {item: (f"fallback default {FALLBACKS[item]!r} "
                      "(hyperparams fetch unavailable)")
               for item in list(HYPERPARAM_SPEC) + list(_PLAIN_SPEC)}
    fallbacks = list(HYPERPARAM_SPEC) + list(_PLAIN_SPEC)
    return _build_hyperparams_result(netuid, values, None, False,
                                     sources, fallbacks)


# In-process cache for get_hyperparams (one live fetch per netuid per
# process — analyze_snapshot is called once per snapshot in a replay
# timeline, and must not re-fetch 16 storage items every time).
_HYPERPARAMS_CACHE: dict[int, dict] = {}
# Memo of endpoint reachability (None = unprobed): once the probe has
# failed, every later get_hyperparams in the process degrades to the
# fallback immediately instead of paying the probe again.
_ENDPOINT_REACHABLE: bool | None = None


def clear_hyperparams_cache() -> None:
    """Drop the get_hyperparams cache + reachability memo (tests)."""
    _HYPERPARAMS_CACHE.clear()
    global _ENDPOINT_REACHABLE
    _ENDPOINT_REACHABLE = None


def get_hyperparams(netuid: int, fetch=None) -> dict:
    """Cached live hyperparams for one netuid, with offline fallback.

    ``fetch`` is the fetch function (tests pass a stub; None means the
    real ``fetch_hyperparams``). On any failure — endpoint unreachable
    (one cheap ``chain_getHeader`` probe, single attempt, so a dead
    network costs ~one call instead of sixteen retry budgets) or a fetch
    exception — returns the documented offline fallback (fetched False,
    every item flagged) and caches it. Never raises for network reasons;
    only a bad netuid raises ValueError. Callers that need a fresh live
    read call ``fetch_hyperparams`` directly.
    """
    netuid = validate_netuid(netuid)
    if netuid in _HYPERPARAMS_CACHE:
        return _HYPERPARAMS_CACHE[netuid]
    if fetch is not None:
        # Caller-supplied fetcher (tests / offline stubs): call it
        # directly, no reachability probe — a stub must not depend on
        # the live endpoint.
        try:
            try:
                result = fetch(netuid, pace_s=0.5)
            except TypeError:  # stub takes only (netuid)
                result = fetch(netuid)
        except Exception:
            result = _fallback_hyperparams(netuid)
        _HYPERPARAMS_CACHE[netuid] = result
        return result
    global _ENDPOINT_REACHABLE
    if _ENDPOINT_REACHABLE is False:
        result = _fallback_hyperparams(netuid)
        _HYPERPARAMS_CACHE[netuid] = result
        return result
    # Latency-gated reachability probe: one chain_getHeader, single
    # attempt, 5s timeout. A slow probe (>3s) means a degraded endpoint —
    # degrade to the fallback NOW instead of letting the 16-item fetch
    # burn its retry budget (a degraded endpoint made one fetch take
    # 5+ minutes on 12 Dec 2026). Only a fast probe earns a full fetch.
    _probe_start = time.monotonic()
    try:
        _rpc("chain_getHeader", [], retries=1, timeout_s=5)
    except Exception:
        _ENDPOINT_REACHABLE = False
        result = _fallback_hyperparams(netuid)
        _HYPERPARAMS_CACHE[netuid] = result
        return result
    if time.monotonic() - _probe_start > 3.0:
        _ENDPOINT_REACHABLE = False
        result = _fallback_hyperparams(netuid)
        _HYPERPARAMS_CACHE[netuid] = result
        return result
    _ENDPOINT_REACHABLE = True
    try:
        result = fetch_hyperparams(netuid, pace_s=0.5, retries=1,
                                   timeout_s=10, time_budget_s=30)
    except Exception:
        result = _fallback_hyperparams(netuid)
    if result.get("time_budget_exceeded"):
        # The endpoint degraded mid-fetch: do not pay the budget again
        # for the next netuid in this process.
        _ENDPOINT_REACHABLE = False
    _HYPERPARAMS_CACHE[netuid] = result
    return result


def fetch_hyperparams(netuid: int, pace_s: float = 0.8, retries: int = 4,
                      timeout_s: float = 30,
                      time_budget_s: float | None = None) -> dict:
    """Fetch a subnet's Yuma hyperparameters from live chain storage.

    Read-only state_getStorage calls against the public Finney HTTP
    endpoint (~1 req/s/IP: calls are paced). Each value carries a
    per-item source note; any item that could not be fetched falls back
    to the documented default (kappa 0.5, commit-reveal period 1 epoch,
    commit-reveal enabled, BondsPenalty 65535, factor 13889) and is
    listed in "fallbacks" — fallbacks are never silent. If the RPC is
    entirely unreachable, every item falls back and "fetched" is False.
    A malformed on-chain value (strict _decode ValueError) is treated
    like a missing item: fallback + flag, never a crash.

    ``retries`` / ``timeout_s`` bound each RPC call (defaults: patient,
    4 retries x 30s — the direct-call contract). ``time_budget_s``
    bounds the WHOLE fetch: once exceeded, the remaining items fall
    back unread and "time_budget_exceeded" is True (the cached auto
    path in ``get_hyperparams`` passes 30s so a degraded endpoint can
    never stall an analysis for minutes).

    Returns a dict with the raw values plus derived conveniences:
    kappa (float), commit_reveal_period_epochs (None when commit-reveal
    is disabled — never a fabricated period 1), activity_cutoff_blocks
    (the chain-enforced effective cutoff: min(factor, 50000) * tempo /
    1000 — NOT the stored ActivityCutoff 5000), sources, fallbacks.
    """
    netuid = validate_netuid(netuid)
    sources: dict[str, str] = {}
    fallbacks: list[str] = []
    values: dict[str, object] = {}
    fetched_any = False
    time_budget_exceeded = False
    _fetch_start = time.monotonic()
    try:
        current_block = int(_rpc("chain_getHeader", [], retries=retries,
                                 timeout_s=timeout_s)["result"]["number"], 16)
    except Exception:
        current_block = None

    def _fetch(key: str):
        """(value, source, ok) status triple (R2): ok is True iff the RPC
        returned a non-None storage value; source names where the value
        came from — "on-chain", "unset" (key has no value), or
        "rpc-error" (the call itself failed)."""
        nonlocal fetched_any
        try:
            res = _rpc("state_getStorage", [key], retries=retries,
                       timeout_s=timeout_s)
        except Exception:
            return None, "rpc-error", False
        raw = res.get("result")
        if raw is not None:
            fetched_any = True
            return raw, "on-chain", True
        return None, "unset", False

    def _read_item(item, fmt, key, note, hasher=None):
        """One storage item: on-chain value when fetch + strict decode
        both succeed, else the documented fallback (flagged). When the
        time budget is spent the item falls back unread."""
        nonlocal time_budget_exceeded
        if (time_budget_s is not None
                and time.monotonic() - _fetch_start > time_budget_s):
            time_budget_exceeded = True
            values[item] = FALLBACKS[item]
            fallbacks.append(item)
            sources[item] = (f"fallback default {FALLBACKS[item]!r} "
                             f"({note}); time budget {time_budget_s}s spent")
            return
        time.sleep(pace_s)
        raw, source, ok = _fetch(key)
        val = None
        if ok:
            try:
                val = _decode(raw, fmt)
            except ValueError:
                sources[item] = (
                    f"malformed on-chain value for SubtensorModule.{item} "
                    f"({note}); fell back to {FALLBACKS[item]!r}")
        if val is None:
            values[item] = FALLBACKS[item]
            fallbacks.append(item)
            if item not in sources:
                sources[item] = (f"fallback default {FALLBACKS[item]!r} "
                                 f"({note}); on-chain fetch {source}")
        else:
            values[item] = val
            where = (f"[{hasher} netuid key] " if hasher else "(plain) ")
            sources[item] = (f"on-chain SubtensorModule.{item} {where}"
                             f"({note})"
                             + (f" @ block {current_block}"
                                if current_block else " @ latest block"))

    for item, (fmt, hasher, note) in HYPERPARAM_SPEC.items():
        _read_item(item, fmt, storage_key(item, netuid, hasher), note, hasher)
    for item, (fmt, note) in _PLAIN_SPEC.items():
        _read_item(item, fmt,
                   "0x" + (PALLET_PREFIX + twox128(item.encode())).hex(), note)
    return _build_hyperparams_result(netuid, values, current_block,
                                     fetched_any, sources, fallbacks,
                                     time_budget_exceeded)
