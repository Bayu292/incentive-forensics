"""Replay UI tests: synthetic histories + real cached SN64 (read-only).

Synthetic histories are fabricated records in the shape of real snapshots:
small voter sets, 6 epochs. Epochs 100-102 have two distinct 50/50 clusters
(effective voters 2.00, largest cluster 50%); epochs 103-105 collapse to one
identical vector (effective 1.00, largest cluster 100%) — a forced
effective-voter drop, cluster jump, copy-lag signal, and kappa breach.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics.detectors import analyze_snapshot
from forensics.replay import alert_conditions, timeline
from forensics.snapshot import load_snapshots
from forensics import replay_ui
from forensics.replay_ui import (
    _per_epoch_rows, _svg_chart, build_all_replay, build_replay_index,
    build_replay_page, replay_alerts_full,
)

TEMPO = 360


def _weights(voters):
    return {"voters": [{"uid": u, "stake": s, "last_update": lu,
                        "entries": [{"uid": m, "share": x} for m, x in vec.items()]}
                       for u, s, lu, vec in voters]}


def _record(block, voters, netuid=99, name="TestNet"):
    return {"netuid": netuid, "subnet_name": name, "block": block,
            "captured_at": "2026-12-08T00:00:00+00:00", "tempo": TEMPO,
            "metagraph": {"subnet": {"tempo": TEMPO, "mechanism_count": 1},
                          "neurons": [{"uid": 0, "incentive": 0.6},
                                      {"uid": 1, "incentive": 0.4}]},
            "weights": _weights(voters)}


A = {10: 0.6, 11: 0.4}   # vector family 1
B = {12: 0.6, 13: 0.4}   # vector family 2 (disjoint support from A)


def _split_epochs():
    """Epochs 100-102: two 50/50 clusters; 103-105: one cluster."""
    return [(1, 1000, 10, A), (2, 1000, 10, A),
            (3, 1000, 10, B), (4, 1000, 10, B)]


def _collapsed_epochs(stale_uid4=False):
    lu4 = 720 if stale_uid4 else 10  # 720 blocks = 2 epochs stale at tempo 360
    return [(1, 1000, 10, A), (2, 1000, 10, A),
            (3, 1000, 10, A), (4, 1000, lu4, A)]


def synthetic_history():
    hist = []
    for k, blk in enumerate([36000, 36360, 36720]):       # epochs 100-102
        hist.append(_record(blk, _split_epochs()))
    for blk in [37080, 37440, 37800]:                     # epochs 103-105
        hist.append(_record(blk, _collapsed_epochs()))
    # 7th snapshot, same epoch as the 6th (37810 // 360 == 105): latest wins.
    late = _record(37810, [(1, 1100, 10, A), (2, 1000, 10, A),
                           (3, 1000, 10, A), (4, 1000, 720, A)])
    hist.append(late)
    return hist


def _timeline_section(html_text: str) -> str:
    start = html_text.index("Decision-diversity timeline")
    end = html_text.index('id="alerts"')
    return html_text[start:end]


def _epoch_cells(section: str) -> list[int]:
    return [int(x) for x in re.findall(r"<tr><td>(\d+)</td>", section)]


# --------------------------------------------------------------------------- #
# Synthetic page
# --------------------------------------------------------------------------- #
def test_build_replay_page_synthetic(tmp_path, monkeypatch):
    monkeypatch.setattr(replay_ui, "load_snapshots", lambda n: synthetic_history())
    out = build_replay_page(99, out=tmp_path / "replay-sn99.html")
    assert out.exists()
    text = out.read_text()
    # Epoch rows present, in order, one per epoch (7 snapshots -> 6 epochs).
    assert _epoch_cells(_timeline_section(text)) == [100, 101, 102, 103, 104, 105]
    # Latest snapshot per epoch wins: epoch 105 shows block 37810, not 37800.
    assert "<td>37810</td>" in _timeline_section(text)
    assert "<td>37800</td>" not in _timeline_section(text)
    # Chart + alerts section present.
    assert "<svg" in text and "polyline" in text
    assert 'id="alerts"' in text
    assert "Effective voters dropped" in text
    assert "2.00 → 1.00" in text
    # Kappa flag: largest-cluster share 100% in collapsed epochs exceeds 0.5.
    assert "κ 0.5" in text
    # Decomposition columns: early rows hard 2.00, stake-only 4.00.
    assert "<strong>2.00</strong>" in text and "<td>4.00</td>" in text
    # Stale voter in the epoch-105 row (uid 4, 2 epochs stale).
    assert _timeline_section(text).count("<td>1</td>") >= 1
    # Disclaimer framing + how-to-read note.
    assert "Signals, not accusations" in text
    assert "How to read this" in text
    # Snapshot count in header.
    assert "7 cached snapshots" in text
    # v2-driven page: v2 column header + exact legacy-v1 label (R20 D14/D15).
    assert "Copy-lag v2" in text
    assert "Copy-lag v1 (legacy)" in text
    assert "Legacy v1 detector (superseded — see v2)" in text


def test_build_replay_page_single_snapshot_insufficient_history(tmp_path, monkeypatch):
    monkeypatch.setattr(replay_ui, "load_snapshots",
                        lambda n: synthetic_history()[:1])
    out = build_replay_page(99, out=tmp_path / "replay-sn99.html")
    text = out.read_text()
    assert _epoch_cells(_timeline_section(text)) == [100]
    assert "<svg" in text  # single-point chart still renders
    assert "Insufficient history" in text


def test_build_replay_page_no_snapshots(tmp_path, monkeypatch):
    monkeypatch.setattr(replay_ui, "load_snapshots", lambda n: [])
    out = build_replay_page(99, out=tmp_path / "replay-sn99.html")
    assert out.exists()
    assert "No cached snapshots for SN99" in out.read_text()


# --------------------------------------------------------------------------- #
# Alerts over the full history
# --------------------------------------------------------------------------- #
def test_replay_alerts_full_drop():
    alerts = replay_alerts_full(synthetic_history())
    drops = [a for a in alerts if a["type"] == "effective_voters_drop"]
    assert len(drops) == 1
    d = drops[0]
    assert (d["from"], d["to"]) == (2.0, 1.0)
    assert d["block"] == 37080 and d["epoch"] == 103
    jumps = [a for a in alerts if a["type"] == "cluster_stake_jump"]
    assert len(jumps) == 1 and (jumps[0]["from"], jumps[0]["to"]) == (0.5, 1.0)
    # v2, not v1: the epoch-103 "copy-lag" was voters 3/4 adopting the shared
    # vector A — convergence, not copying — so the consensus baseline clears
    # it and no copy-lag alert fires. One transition, two conditions.
    lags = [a for a in alerts if a["type"] == "copy_lag_signal"]
    assert len(lags) == 0
    assert len(alerts) == 2


def test_timeline_uses_v2_signals_not_v1():
    """The timeline column is v2-driven: on the shared-model collapse
    history v1 fires (2 signals at epoch 103) while v2 flags nothing — the
    rows must show 0, proving the column is v2, not v1. The legacy column
    still carries the v1 count for the record."""
    rows = timeline(synthetic_history())
    assert [r["copy_lag_signals"] for r in rows] == [0] * 7
    assert [r["copy_lag_v1_signals"] for r in rows] == [0, 0, 0, 2, 0, 0, 0]


def test_timeline_flags_true_v2_copier():
    """The v2-positive fixture: a follower beating its own lagged vector AND
    the lagged consensus over >=3 epochs flags under v2 — on the 4th
    snapshot only (v2 needs 3 usable epochs), while v1 fires from the 2nd."""
    hist = v2_lagging_follower_history()
    rows = timeline(hist)
    assert [r["copy_lag_signals"] for r in rows] == [0, 0, 0, 1]
    assert [r["copy_lag_v1_signals"] for r in rows] == [0, 1, 1, 1]
    alerts = replay_alerts_full(hist, rows=rows)
    lags = [a for a in alerts if a["type"] == "copy_lag_signal"]
    assert len(lags) == 1 and lags[0]["block"] == 37080 and lags[0]["count"] == 1
    assert len(alerts) == 1  # no drop/jump fires: eff and clusters are flat


def test_replay_alerts_full_matches_alert_conditions():
    """Walking precomputed rows == calling alert_conditions per PREFIX.

    Prefixes, not 2-record sliding windows: the previous row's copy-lag
    signal needs its own predecessor, so a windowed call zeroes it and a
    standing signal re-fires on every snapshot (R5: SN28 produced 47
    copy-lag alerts from windowed calls vs 40 true transitions).
    """
    hist = synthetic_history()
    expected = []
    for i in range(len(hist) - 1):
        expected.extend(alert_conditions(hist[:i + 2]))

    def key(a):
        return (a["type"], a["block"],
                a.get("from"), a.get("to"), a.get("count"))

    assert [key(a) for a in replay_alerts_full(hist)] == [key(a) for a in expected]


# Persistent copy-lag fixture: uid 2 lags uid 1 by exactly one snapshot.
# Leader rotates through disjoint vectors V1..V4; the follower always holds
# the leader's PREVIOUS vector, so the v1 copy-lag signal stands for three
# consecutive snapshots (rows 2-4) while effective voters stay flat at 3.0.
_LAG_V = [{10 + 2 * k: 0.6, 11 + 2 * k: 0.4} for k in range(5)]  # V0..V4
_LAG_W = {20: 1.0}


def lagging_follower_history():
    snaps = [
        [(1, 1000, 10, _LAG_V[1]), (2, 1000, 10, _LAG_V[0]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[2]), (2, 1000, 10, _LAG_V[1]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[3]), (2, 1000, 10, _LAG_V[2]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[4]), (2, 1000, 10, _LAG_V[3]), (3, 1000, 10, _LAG_W)],
    ]
    return [_record(blk, voters) for blk, voters in
            zip([36000, 36360, 36720, 37080], snaps)]


# v2-positive version of the same lagging follower: the stored consensus is
# {20: 1.0} (uid 3's vector, never the leader's), so the follower beats BOTH
# its own lagged vector and the lagged consensus; last_update_block puts the
# follower's update after the leader's reveal in every epoch. v2 needs >=3
# consecutive usable epochs, so the flag appears only on the 4th snapshot —
# while v1 (no consensus baseline, no epoch gate) fires from the 2nd.
def v2_lagging_follower_history():
    snaps = [
        [(1, 1000, 10, _LAG_V[1]), (2, 1000, 10, _LAG_V[0]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[2]), (2, 1000, 10, _LAG_V[1]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[3]), (2, 1000, 10, _LAG_V[2]), (3, 1000, 10, _LAG_W)],
        [(1, 1000, 10, _LAG_V[4]), (2, 1000, 10, _LAG_V[3]), (3, 1000, 10, _LAG_W)],
    ]
    out = []
    for blk, voters in zip([36000, 36360, 36720, 37080], snaps):
        rec = _record(blk, voters)
        rec["metagraph"]["neurons"] = (
            [{"uid": m, "incentive": 0.0, "consensus": 0.0} for m in range(10, 20)]
            + [{"uid": 20, "incentive": 0.0, "consensus": 1.0}])
        # Leader reveals first, follower updates after, uid 3 last.
        for v, off in zip(rec["weights"]["voters"], (200, 100, 50)):
            v["last_update_block"] = blk - off
        out.append(rec)
    return out


def test_replay_alerts_full_v1_standing_signal_cleared_by_v2():
    """A copy-lag signal standing for 3 snapshots under v1 alerts zero times
    under v2: the fixture carries no stored consensus data, so v2 cannot
    run a test (honest 0, not a negative) — and the v1 rows still show the
    standing signal in the legacy column."""
    hist = lagging_follower_history()
    rows = timeline(hist)
    assert [r["copy_lag_signals"] for r in rows] == [0, 0, 0, 0]
    assert [r["copy_lag_v1_signals"] for r in rows] == [0, 1, 1, 1]
    assert [r["effective_voters"] for r in rows] == [3.0, 3.0, 3.0, 3.0]
    alerts = replay_alerts_full(hist, rows=rows)
    assert [a for a in alerts if a["type"] == "copy_lag_signal"] == []
    assert len(alerts) == 0  # no drop/jump fires: eff and clusters are flat


def test_alert_conditions_v2_copier_fires_once_on_appearance():
    """Same standing signal through alert_conditions, v2-driven: nothing
    fires on the 2- and 3-snapshot prefixes (v2 needs >=3 usable epochs),
    then exactly one alert on appearance (prefix :4)."""
    hist = v2_lagging_follower_history()
    assert alert_conditions(hist[:2]) == []
    assert alert_conditions(hist[:3]) == []
    lags = [a for a in alert_conditions(hist[:4]) if a["type"] == "copy_lag_signal"]
    assert len(lags) == 1 and lags[0]["block"] == 37080 and lags[0]["count"] == 1


def test_replay_alerts_full_matches_alert_conditions_v2_copier():
    hist = v2_lagging_follower_history()
    expected = []
    for i in range(len(hist) - 1):
        expected.extend(alert_conditions(hist[:i + 2]))

    def key(a):
        return (a["type"], a["block"], a.get("count"))

    assert [key(a) for a in replay_alerts_full(hist)] == [key(a) for a in expected]


def test_replay_alerts_full_matches_alert_conditions_real_sn28_slice():
    """Real-data pin: SN28's first 15 snapshots contain a 2-snapshot
    standing copy-lag run (rows 12-13) under v1 — the shape the synthetic
    history cannot produce, and the exact case where windowed equivalence
    broke. Under v2 the standing signal clears (consensus baseline), so the
    v2 rows are 0 while the legacy v1 column still shows the run."""
    hist = load_snapshots(28)[:15]
    assert len(hist) == 15
    rows = timeline(hist)
    assert rows[12]["copy_lag_v1_signals"] > 0 and rows[13]["copy_lag_v1_signals"] > 0
    assert rows[12]["copy_lag_signals"] == 0 and rows[13]["copy_lag_signals"] == 0
    expected = []
    for i in range(len(hist) - 1):
        expected.extend(alert_conditions(hist[:i + 2]))

    def key(a):
        return (a["type"], a["block"],
                a.get("from"), a.get("to"), a.get("count"))

    assert [key(a) for a in replay_alerts_full(hist, rows=rows)] == \
        [key(a) for a in expected]


def test_replay_alerts_full_insufficient_history():
    assert replay_alerts_full([]) == []
    assert replay_alerts_full(synthetic_history()[:1]) == []


# --------------------------------------------------------------------------- #
# Timeline rows carry the decomposition (no second pass)
# --------------------------------------------------------------------------- #
def test_timeline_rows_carry_decomposition():
    """Rows carry soft / stake-only effective voters straight from the
    analysis (R5: the old light re-derivation pass is gone — the numbers
    were already computed by analyze_snapshot)."""
    for rec in synthetic_history():
        a = analyze_snapshot(rec)
        rows = timeline([rec])
        # Rows carry the values rounded to 4dp, like every other row field.
        assert rows[0]["effective_soft"] == round(
            a["effective"]["effective_soft"], 4)
        assert rows[0]["effective_stake_only"] == round(
            a["effective"]["effective_stake_only"], 4)


def test_per_epoch_rows_use_timeline_decomposition(tmp_path, monkeypatch):
    """Epoch collapse reads the decomposition off the row — no record
    re-derivation (monkeypatched load proves the values come from rows)."""
    monkeypatch.setattr(replay_ui, "load_snapshots", lambda n: synthetic_history())
    out = build_replay_page(99, out=tmp_path / "replay-sn99.html")
    text = out.read_text()
    # Early rows: hard 2.00, soft 2.00, stake-only 4.00 (from the row values).
    assert "<strong>2.00</strong>" in text and "<td>4.00</td>" in text


def test_svg_chart_epoch_scaled_not_ordinal():
    """Epoch gaps must show as gaps: epochs [100, 101, 145] put the middle
    point ~1/45 across, not centred (R5: SN1 has gaps up to 44 epochs)."""
    rows = [{
        "epoch": e, "effective_voters": v, "block": 36000 + i * 360,
        "captured_at": "2026-12-08T00:00:00+00:00", "voters": 4,
        "effective_soft": 1.0, "effective_stake_only": 4.0, "clusters": 2,
        "largest_cluster_stake_share": 0.5, "pairs_ge_099": 0, "pairs_total": 6,
        "top1_stake_share": 0.25, "copy_lag_signals": 0,
        "stale_voters_ge_1epoch": 0,
    } for i, (e, v) in enumerate([(100, 2.0), (101, 1.5), (145, 1.0)])]
    svg = _svg_chart(rows)
    pts = re.search(r'points="([^"]*)"', svg).group(1)
    xs = [float(p.split(",")[0]) for p in pts.split()]
    # ml=56, pw=688: epoch-scaled middle x ≈ 56 + 688/45 ≈ 71.3; ordinal would be 400.
    assert xs[0] == pytest.approx(56.0)
    assert xs[1] == pytest.approx(56 + 688 / 45, abs=0.2)
    assert xs[2] == pytest.approx(744.0)
    # Ordinal fallback still applies when an epoch is unknown.
    rows[1]["epoch"] = None
    svg2 = _svg_chart(rows)
    pts2 = re.search(r'points="([^"]*)"', svg2).group(1)
    xs2 = [float(p.split(",")[0]) for p in pts2.split()]
    assert xs2[1] == pytest.approx(400.0)


def test_svg_chart_y_labels_differ_on_tiny_range():
    """Y-axis labels must not collide: SN19's real range (1.0203–1.0236)
    printed '1.02' at both ends with fixed 2dp."""
    rows = [{
        "epoch": 1343 + i, "effective_voters": v, "block": 9676294 + i * 7200,
        "captured_at": "2026-12-08T00:00:00+00:00", "voters": 4,
        "effective_soft": 1.0, "effective_stake_only": 4.0, "clusters": 2,
        "largest_cluster_stake_share": 0.5, "pairs_ge_099": 0, "pairs_total": 6,
        "top1_stake_share": 0.25, "copy_lag_signals": 0,
        "stale_voters_ge_1epoch": 0,
    } for i, v in enumerate([1.0236, 1.0203, 1.0204, 1.0207, 1.0207])]
    svg = _svg_chart(rows)
    labels = re.findall(r'text-anchor="end">([\d.]+)</text>', svg)
    assert len(labels) == 2 and labels[0] != labels[1]
    assert labels == ["1.0239", "1.0200"]


def test_per_epoch_rows_exact_boundary_block():
    """A block exactly on an epoch boundary (block == epoch * tempo) belongs
    to the NEW epoch (floor semantics) — untested on real data (no cached
    block lands exactly on a boundary for SN1/SN19)."""
    hist = [
        _record(35999, _split_epochs()),   # epoch 99 (35999 // 360)
        _record(36000, _split_epochs()),   # epoch 100, exactly on boundary
        _record(36360, _split_epochs()),   # epoch 101
    ]
    rows = timeline(hist)
    ep = _per_epoch_rows(hist, rows)
    assert [r["epoch"] for r in ep] == [99, 100, 101]
    assert [r["block"] for r in ep] == [35999, 36000, 36360]


# --------------------------------------------------------------------------- #
# Real cached data — SN64, read-only
# --------------------------------------------------------------------------- #
def test_build_replay_page_real_sn64(tmp_path):
    n = len(load_snapshots(64))
    assert n >= 2
    out = build_replay_page(64, out=tmp_path / "replay-sn64.html")
    text = out.read_text()
    assert f"{n} cached snapshots" in text
    assert "SN64" in text and "Chutes" in text
    epochs = _epoch_cells(_timeline_section(text))
    assert len(epochs) >= 1
    assert epochs == sorted(epochs)  # ascending, no duplicates
    assert "<svg" in text and 'id="alerts"' in text
    assert "Signals, not accusations" in text


# --------------------------------------------------------------------------- #
# Index
# --------------------------------------------------------------------------- #
def test_build_replay_index(tmp_path, monkeypatch):
    def fake_load(n):
        return {64: synthetic_history(),
                8: synthetic_history()[:1],
                3: []}.get(n, [])
    monkeypatch.setattr(replay_ui, "load_snapshots", fake_load)
    out = build_replay_index([64, 8, 3], out=tmp_path / "replay-index.html")
    text = out.read_text()
    assert "replay-sn64.html" in text and "replay-sn8.html" in text
    assert "replay-sn3.html" not in text  # no data -> listed, not linked
    assert "No cached snapshots" in text
    assert "7" in text  # SN64 snapshot count
    assert "insufficient history" in text  # SN8, 1 snapshot
    # SN64 full-history alert count (2: drop + jump; the v1 copy-lag alert
    # is cleared by the v2 switch) is shown.
    assert ">2<" in text or ">2 <" in text or "<td>2</td>" in text


def test_build_all_replay_matches_individual_builds(tmp_path, monkeypatch):
    """One-pass batch build renders byte-identical pages + index to building
    each file separately (R5: the index used to re-analyse every history)."""
    def fake_load(n):
        return {64: synthetic_history(),
                8: synthetic_history()[:1],
                3: []}.get(n, [])
    monkeypatch.setattr(replay_ui, "load_snapshots", fake_load)
    a_dir, b_dir = tmp_path / "a", tmp_path / "b"
    paths = build_all_replay([64, 8, 3], out_dir=a_dir)
    assert [p.name for p in paths] == [
        "replay-sn64.html", "replay-sn8.html", "replay-sn3.html",
        "replay-index.html"]
    for n in (64, 8, 3):
        assert (a_dir / f"replay-sn{n}.html").read_text() == \
            build_replay_page(n, out=b_dir / f"replay-sn{n}.html").read_text()
    assert (a_dir / "replay-index.html").read_text() == \
        build_replay_index([64, 8, 3],
                           out=b_dir / "replay-index.html").read_text()


# --------------------------------------------------------------------------- #
# Lane C (12 Dec) — M1 netuid validation, L1 timestamp escaping
# --------------------------------------------------------------------------- #
def test_build_replay_page_v2_alert_label(tmp_path, monkeypatch):
    """The v2 alert label renders on a page whose history actually fires a
    v2 copy-lag alert (the v2-positive fixture)."""
    monkeypatch.setattr(replay_ui, "load_snapshots",
                        lambda n: v2_lagging_follower_history())
    text = build_replay_page(99, out=tmp_path / "replay-sn99.html").read_text()
    assert "Copy-lag v2 signal" in text
    assert "1 voter(s) with a copy-lag v2 signal" in text


@pytest.mark.parametrize("bad", ["../etc", "64/../../etc", "1; rm -rf", "-1",
                                 0, -5, 65536, True, 1.5, None])
def test_build_replay_page_rejects_bad_netuid(tmp_path, bad):
    """M1: a netuid that is not a plain 0..65535 int (0 = root, refused)
    must raise ValueError before any path is built — never a traversal."""
    with pytest.raises(ValueError):
        build_replay_page(bad, out=tmp_path / "x.html")
    assert not (tmp_path / "x.html").exists()


@pytest.mark.parametrize("bad", [["../etc"], [64, "x"], [0], [70000]])
def test_build_replay_index_rejects_bad_netuid(tmp_path, bad):
    with pytest.raises(ValueError):
        build_replay_index(bad, out=tmp_path / "replay-index.html")


def test_build_replay_page_accepts_digit_string_netuid(tmp_path, monkeypatch):
    """validate_netuid accepts pure-digit strings: '64' builds the SN64 page."""
    monkeypatch.setattr(replay_ui, "load_snapshots",
                        lambda n: synthetic_history() if int(n) == 99 else [])
    out = build_replay_page("99", out=tmp_path / "replay-sn99.html")
    assert out.exists() and "7 cached snapshots" in out.read_text()


def test_build_replay_page_escapes_captured_at(tmp_path, monkeypatch):
    """L1: captured_at is data-derived (tampered snapshot file) — the page
    must show it escaped, never as raw markup, in both the table cell and
    the meta paragraph."""
    hist = synthetic_history()
    for rec in hist:
        rec["captured_at"] = "<script>alert(1)</script>"
    monkeypatch.setattr(replay_ui, "load_snapshots", lambda n: hist)
    text = build_replay_page(99, out=tmp_path / "replay-sn99.html").read_text()
    # _fmt_ts truncates to 19 chars + " UTC"; the truncation must still be
    # escaped, in the table cell and in the meta paragraph alike.
    assert "<script" not in text
    assert "&lt;script&gt;alert(1)&lt;/s UTC" in text
