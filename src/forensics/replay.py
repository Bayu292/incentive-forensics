"""Replay timeline: detector series over accumulated snapshots + alert conditions.

Copy-lag is v2-driven (R20 D15, preferred fix): each row's ``copy_lag_signals``
counts the epoch-indexed consensus-baseline flags
(``detectors.analyze_snapshot(..., include_copy_lag_v2=True)``) for that
snapshot's prefix history. The v1 count survives only as the labelled legacy
column ``copy_lag_v1_signals`` — v1 detects convergence, not copying
(``copylag`` module docstring), so it must never drive an alert.
"""
from __future__ import annotations
from .detectors import analyze_snapshot

def _timeline_row(rec: dict, a: dict) -> dict:
    """One timeline row from an ``analyze_snapshot`` result.

    Carries the soft / stake-only effective-voter decomposition too: the
    analysis already computes both, so the replay UI reads them off the row
    instead of re-deriving them in a second pass over the history.
    """
    v2 = a.get("copy_lag_v2") or {}
    return {
        "block": rec.get("block"), "captured_at": rec.get("captured_at"),
        "voters": a["effective"]["voters"],
        "effective_voters": round(a["effective"]["effective_voters"], 4),
        "effective_soft": round(a["effective"]["effective_soft"], 4),
        "effective_stake_only": round(a["effective"]["effective_stake_only"], 4),
        "clusters": a["effective"]["clusters"],
        "largest_cluster_stake_share": round(a["effective"]["largest_cluster_stake_share"], 4),
        "pairs_ge_099": a["pairs_ge_099"], "pairs_total": a["pairs_total"],
        "top1_stake_share": round(a["stake"]["top1_share"], 4),
        # v2 flags drive the timeline/alerts; v1 is a labelled legacy count.
        "copy_lag_signals": len(v2.get("flagged") or []),
        "copy_lag_v1_signals": len(a["copy_lag"]),
        "stale_voters_ge_1epoch": sum(1 for s in a["staleness"]
                                      if (s["epochs_since_update"] or 0) >= 1),
    }

def timeline(history: list[dict]) -> list[dict]:
    rows = []
    for i, rec in enumerate(history):
        a = analyze_snapshot(rec, history[: i + 1], include_copy_lag_v2=True)
        rows.append(_timeline_row(rec, a))
    return rows

def alert_conditions(history: list[dict], eff_drop: float = 0.25) -> list[dict]:
    """Alert-worthy transitions between the last two snapshots (webhook-ready payloads).

    Each row is analysed with its TRUE prefix history: ``copy_lag`` is
    history-relative (a voter's current vector vs the previous snapshot's
    vectors), so analysing the previous row against a 2-record slice would
    zero its signal — a standing copy-lag would then re-fire on every
    snapshot instead of alerting once on appearance (R5: SN28 fired 47
    times under the sliced version vs 40 true transitions). Callers pass the
    full history; only the last two rows are compared.

    The copy-lag signal is v2 (epoch-indexed, consensus-baseline): the
    ``copy_lag_signal`` alert fires when the v2 flagged-pair count goes
    from 0 to >0. v1 never drives an alert (it detects convergence, not
    copying); its count is carried on the row only as a legacy column.
    """
    if len(history) < 2: return []
    prev = _timeline_row(history[-2], analyze_snapshot(history[-2], history[:-1],
                                                       include_copy_lag_v2=True))
    cur = _timeline_row(history[-1], analyze_snapshot(history[-1], history,
                                                      include_copy_lag_v2=True))
    alerts = []
    if prev["effective_voters"] and cur["effective_voters"] < prev["effective_voters"] * (1 - eff_drop):
        alerts.append({"type": "effective_voters_drop", "netuid": history[-1]["netuid"],
                       "from": prev["effective_voters"], "to": cur["effective_voters"],
                       "block": cur["block"]})
    if cur["largest_cluster_stake_share"] > prev["largest_cluster_stake_share"] + 0.10:
        alerts.append({"type": "cluster_stake_jump", "netuid": history[-1]["netuid"],
                       "from": prev["largest_cluster_stake_share"],
                       "to": cur["largest_cluster_stake_share"], "block": cur["block"]})
    # Transition-only (lane 13 §3/§7.3): a standing copy-lag signal must alert
    # once when it APPEARS, not re-fire on every snapshot while it persists.
    if prev["copy_lag_signals"] == 0 and cur["copy_lag_signals"] > 0:
        alerts.append({"type": "copy_lag_signal", "netuid": history[-1]["netuid"],
                       "count": cur["copy_lag_signals"], "block": cur["block"]})
    return alerts
