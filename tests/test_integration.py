"""Integration tests for the 11 Dec P0 hardening: Yuma epoch validation,
copy-lag v2, and replay UI wired into analyze/report/CLI/webui.

Covers the coordinator's wiring (not the workers' modules, which have their
own test files): analyze_snapshot keys, report rendering, Yuma-vs-proxy
collusion on real data, transition-only copy-lag alerts, webui replay links,
and the `replay` CLI subcommand.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics.attack import (inject_collusion_boost,
                              inject_collusion_boost_yuma)
from forensics.detectors import analyze_snapshot
from forensics.replay import alert_conditions
from forensics.replay_ui import _alerts_between, build_replay_index, build_replay_page
from forensics.report import _fmt, _pct, render_html, render_markdown
from forensics.snapshot import DEFAULT_NETUIDS, load_snapshots
from forensics.webui import build_index


def _weights(voters):
    return {"voters": [{"uid": u, "stake": s, "last_update": 10,
                        "entries": [{"uid": m, "share": x} for m, x in vec.items()]}
                       for u, s, vec in voters]}


def _record(voters, netuid=99, block=12345, tempo=360):
    return {"netuid": netuid, "subnet_name": "TestNet", "block": block,
            "captured_at": "2026-12-08T00:00:00+00:00", "tempo": tempo,
            "metagraph": {"subnet": {"tempo": tempo, "mechanism_count": 1},
                          "neurons": [{"uid": 0, "mechid": 0, "incentive": 0.6,
                                       "consensus": 0.6, "vtrust": 0.9},
                                      {"uid": 1, "mechid": 0, "incentive": 0.4,
                                       "consensus": 0.4, "vtrust": 0.9}]},
            "weights": _weights(voters)}


# --------------------------------------------------------------------------- #
# analyze_snapshot wiring
# --------------------------------------------------------------------------- #
def test_analyze_includes_yuma_key():
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    assert isinstance(a.get("yuma"), dict)
    assert "tv_incentive" in a["yuma"]
    assert "diagnosis" in a["yuma"]


def test_analyze_v2_off_by_default_on_by_request():
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    assert analyze_snapshot(rec, [rec])["copy_lag_v2"] is None
    a = analyze_snapshot(rec, [rec], include_copy_lag_v2=True)
    # 1-epoch synthetic history cannot support v2: honest empty result, not a crash
    assert isinstance(a["copy_lag_v2"], dict)
    assert a["copy_lag_v2"]["flagged"] == []


def test_analyze_v2_on_real_sn64_history():
    hist = load_snapshots(64)
    assert len(hist) >= 50, "SN64 needs real snapshot history for this test"
    a = analyze_snapshot(hist[-1], hist, include_copy_lag_v2=True)
    v2 = a["copy_lag_v2"]
    assert isinstance(v2, dict) and "flagged" in v2
    assert v2["epochs_used"] >= 3
    assert v2["pairs_tested"] > 0
    # Real SN64 (Dec 2026): near-identical vectors, consensus ~= every leader.
    # The worker's run found 0 flagged; pin the shape, not the count, so a
    # future true signal does not break the suite — but the run must complete.
    assert isinstance(v2["flagged"], list)


# --------------------------------------------------------------------------- #
# R6 review: error containment + v2 shape consistency
# --------------------------------------------------------------------------- #
def test_analyze_v2_shape_consistent_when_history_empty_or_none():
    # R6 P4: with v2 requested, the result is ALWAYS a dict (with a reason),
    # never None — callers can rely on v2["flagged"] without a None check.
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    for hist in (None, []):
        v2 = analyze_snapshot(rec, hist, include_copy_lag_v2=True)["copy_lag_v2"]
        assert isinstance(v2, dict)
        assert v2["flagged"] == []
        assert v2["reason"] == "empty_history: no snapshots supplied"
    # And off stays None (unchanged contract).
    assert analyze_snapshot(rec, None)["copy_lag_v2"] is None
    assert analyze_snapshot(rec, [])["copy_lag_v2"] is None


def test_analyze_v1_copy_lag_failure_contained():
    # R6 P3: a history record missing "weights" used to raise KeyError out of
    # analyze_snapshot (v1 copy_lag was the only unguarded call). Now the
    # analysis completes, copy_lag degrades to [], and the failure is
    # reported on the sibling key — the list type is preserved for
    # replay.timeline's len().
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    bad = dict(_record([(1, 100.0, {0: 0.6, 1: 0.4})], block=12705))
    del bad["weights"]
    a = analyze_snapshot(rec, [bad, rec])
    assert a["copy_lag"] == []
    assert a["copy_lag_error"] is not None and "KeyError" in a["copy_lag_error"]
    # Happy path: the error key exists and is None.
    assert analyze_snapshot(rec, [rec])["copy_lag_error"] is None


def test_analyze_survives_corrupt_numeric_fields():
    # R6 P2: one corrupt numeric field in a cached record must not kill the
    # analysis — each degrades to the missing-value default the code already
    # uses, and Yuma reports the corruption via its own error key.
    base = [(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})]
    # Non-numeric incentive: validate_yuma AND emission_concentration both
    # used to raise; now the analysis completes with a yuma error key.
    rec = _record(base)
    rec["metagraph"]["neurons"] = [{"uid": 0, "incentive": "abc", "consensus": 0.6,
                                    "vtrust": 0.9},
                                   {"uid": 1, "incentive": 0.4, "consensus": 0.4,
                                    "vtrust": 0.9}]
    a = analyze_snapshot(rec)
    assert "error" in a["yuma"]
    assert a["emission"]["neurons"] == 2
    # Non-numeric stake / share / last_update / tempo / mechanism_count.
    rec = _record([(1, "abc", {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    assert analyze_snapshot(rec)["stake"]["voters"] == 2
    rec = _record([(1, 100.0, {0: "abc", 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    assert analyze_snapshot(rec)["pairs_total"] == 1
    w = _weights([(1, 100.0, {0: 0.6, 1: 0.4})])
    w["voters"][0]["last_update"] = "soon"
    rec = _record(base)
    rec["weights"] = w
    a = analyze_snapshot(rec)
    assert 1 in a["activity"]["unknown_recency_uids"]  # corrupt recency -> unknown
    rec = _record(base, tempo="abc")
    a = analyze_snapshot(rec)
    assert a["tempo"] is None and a["activity"]["cutoff_blocks"] == 5000
    rec = _record(base)
    rec["metagraph"]["subnet"]["mechanism_count"] = "many"
    assert analyze_snapshot(rec)["mechanism_count"] == 1


def test_analyze_does_not_mutate_inputs():
    # R6 P6: yuma + v2 wiring must not mutate the caller's record/history
    # (split_active_voters hands out references to the original voter dicts).
    import copy
    vec_a = {0: 0.7, 1: 0.3}
    vec_b = {0: 0.3, 1: 0.7}
    w = lambda v1, v2: _weights([(1, 100.0, v1), (2, 100.0, v2)])
    base = {"netuid": 99, "subnet_name": "T", "tempo": 360,
            "captured_at": "2026-12-08T00:00:00+00:00",
            "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                          "neurons": [{"uid": 0, "incentive": 0.5, "consensus": 0.5},
                                      {"uid": 1, "incentive": 0.5, "consensus": 0.5}]}}
    hist = [dict(base, block=1000, weights=w(vec_a, vec_b)),
            dict(base, block=1360, weights=w(vec_b, vec_a)),
            dict(base, block=1720, weights=w(vec_a, vec_b)),
            dict(base, block=2080, weights=w(vec_b, vec_a))]
    rec_before, hist_before = copy.deepcopy(hist[-1]), copy.deepcopy(hist)
    analyze_snapshot(hist[-1], hist, include_copy_lag_v2=True)
    assert hist[-1] == rec_before
    assert hist == hist_before


# --------------------------------------------------------------------------- #
# report rendering
# --------------------------------------------------------------------------- #
def test_report_renders_yuma_and_v2_sections():
    hist = load_snapshots(64)
    a = analyze_snapshot(hist[-1], hist, include_copy_lag_v2=True)
    md = render_markdown(hist[-1], a)
    assert "## Yuma validation" in md
    assert "TV(incentive)" in md
    assert "## Copy-lag v2" in md
    assert "real Yuma (median+clip" in md
    assert "## Attack injection" in md
    html_doc = render_html(hist[-1], a)
    assert "Yuma validation" in html_doc
    assert "Copy-lag v2" in html_doc


# --------------------------------------------------------------------------- #
# Yuma vs proxy collusion on real data
# --------------------------------------------------------------------------- #
def test_yuma_collusion_moves_less_than_proxy_on_real_snapshot():
    hist = load_snapshots(64)
    rec = hist[-1]
    top_miner = 0
    proxy = inject_collusion_boost(rec, top_miner, 3)
    yuma = inject_collusion_boost_yuma(rec, top_miner, 3)
    proxy_move = proxy["proxy_target_share_after"] - proxy["proxy_target_share_before"]
    yuma_move = yuma["yuma_target_share_after"] - yuma["yuma_target_share_before"]
    # The 3 smallest validators hold a few % of stake, below kappa: Yuma
    # clips their all-in to ~0 while the mean proxy credits their full share.
    assert proxy_move > 0.0
    assert yuma_move < proxy_move
    assert yuma_move < 0.01


# --------------------------------------------------------------------------- #
# copy-lag alert: transition-only (lane 13 §3/§7.3)
# --------------------------------------------------------------------------- #
def _row(eff=1.0, cluster=0.5, signals=0, block=1000):
    return {"effective_voters": eff, "largest_cluster_stake_share": cluster,
            "copy_lag_signals": signals, "block": block}


def test_copy_lag_alert_fires_once_on_appearance():
    assert len(_alerts_between(_row(signals=0), _row(signals=2, block=1001), 64)) == 1
    # Standing signal: no re-fire on the next snapshot.
    assert _alerts_between(_row(signals=2), _row(signals=2, block=1002), 64) == []
    # Signal clearing: no alert either.
    assert _alerts_between(_row(signals=2), _row(signals=0, block=1003), 64) == []


def test_alert_conditions_matches_replay_ui_on_transition():
    # alert_conditions walks timeline rows itself; equivalence with the
    # row-level mirror is pinned in test_replay_ui.py — here we pin that the
    # transition rule also holds end-to-end on a synthetic 3-record history
    # whose v1 copy_lag fires on the last two snapshots.
    vec_a = {0: 0.7, 1: 0.3}
    vec_b = {0: 0.3, 1: 0.7}
    w = lambda v1, v2: _weights([(1, 100.0, v1), (2, 100.0, v2)])
    base = {"netuid": 99, "subnet_name": "T", "tempo": 360,
            "captured_at": "2026-12-08T00:00:00+00:00",
            "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                          "neurons": [{"uid": 0, "incentive": 0.5},
                                      {"uid": 1, "incentive": 0.5}]}}
    r1 = dict(base, block=1000, weights=w(vec_a, vec_b))
    r2 = dict(base, block=1360, weights=w(vec_b, vec_a))
    r3 = dict(base, block=1720, weights=w(vec_b, vec_a))
    alerts = alert_conditions([r1, r2, r3])
    sig = [x for x in alerts if x["type"] == "copy_lag_signal"]
    # v2 clears this history (no stored consensus, no 3-epoch run): at most
    # one alert, and in fact zero — the bound below is the pin, not the count.
    assert len(sig) <= 1


# --------------------------------------------------------------------------- #
# webui replay links + replay CLI functions
# --------------------------------------------------------------------------- #
def test_webui_index_has_replay_links(tmp_path):
    out = build_index([64], out=tmp_path / "index.html")
    text = out.read_text()
    assert "replay-sn64.html" in text
    assert "replay-index.html" in text


def test_replay_page_and_index_build(tmp_path):
    page = build_replay_page(64, out=tmp_path / "replay-sn64.html")
    assert page.exists()
    text = page.read_text()
    assert "SN64" in text or "sn64" in text.lower()
    assert "epoch" in text.lower()
    idx = build_replay_index([64], out=tmp_path / "replay-index.html")
    assert "replay-sn64.html" in idx.read_text()


# --------------------------------------------------------------------------- #
# R7 report review — render robustness + factual accuracy of the new sections
# --------------------------------------------------------------------------- #
def _v2_dict(**over):
    d = {"lag_epochs": 1, "min_epochs": 3, "margin": 0.001, "margin_calibration": {},
         "epochs_used": 5, "epochs_available": 6, "pairs_tested": 10,
         "flagged": [], "below_threshold": [], "reason": None}
    d.update(over)
    return d


def test_pct_and_fmt_guard_none_nan_inf():
    # R7: _pct(None) crashed (TypeError); NaN/inf printed as 'nan%'/'inf%'.
    assert _pct(None) == "n/a" and _pct(float("nan")) == "n/a"
    assert _pct(float("inf")) == "n/a" and _pct(float("-inf")) == "n/a"
    assert _pct(0.123) == "12.3%"
    assert _fmt(None) == "n/a" and _fmt(float("nan")) == "n/a"
    assert _fmt(float("inf")) == "n/a" and _fmt(0.5) == "0.5000"


def test_report_yuma_none_values_do_not_crash():
    # R7: a yuma dict with None TV values crashed both renderers (the
    # ':.4f' format on None). analyze_snapshot always emits floats, but the
    # renderer must not die on a degraded dict.
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    a["yuma"] = {"kappa": 0.5, "n_active_voters": 2, "tv_consensus": None,
                 "tv_incentive": None, "frac_within_0.01_incentive": None,
                 "passes_bar_tv_incentive_lt_0.01": False, "diagnosis": "x"}
    md = render_markdown(rec, a)
    assert "TV(incentive) **n/a**" in md
    assert "TV(incentive) n/a" in render_html(rec, a)


def test_report_v2_margin_none_renders_reason_not_no_evidence():
    # R7, real case SN3: margin None + 0 pairs tested rendered as
    # 'margin None (calibrated: ...)' + 'no lagged-copying evidence' — a
    # test that never ran, presented as a negative result.
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    a["copy_lag_v2"] = _v2_dict(margin=None, pairs_tested=0, epochs_used=50,
                                epochs_available=55, reason="no_testable_pairs: none")
    md = render_markdown(rec, a)
    assert "margin None" not in md and "margin n/a" in md
    assert "no lagged-copying evidence" not in md
    assert "no_testable_pairs" in md
    assert "not testable on this history" in render_html(rec, a)


def test_report_v2_flagged_table_shows_per_pair_margin_and_true_score():
    # R7: a score of 0.00004 printed as '0.0000' (md) / '0.000' (html) —
    # indistinguishable from zero — and the table hid each pair's own
    # leave-one-out margin, which is the actual decision threshold.
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    a["copy_lag_v2"] = _v2_dict(
        margin=0.000004, flagged=[{"follower_uid": 7, "leader_uid": 3,
                                   "score": 0.00004, "margin": 0.000004,
                                   "epochs_counted": 5, "follower_stake_share": 0.123}],
        below_threshold=[{"follower_uid": 8, "leader_uid": 3, "score": 0.001,
                          "failed_gates": ["persistence"]}])
    md = render_markdown(rec, a)
    assert "| 7 | 3 | 0.000040 | 0.000004 | 5 | 12.3% |" in md
    assert "margin 0.000004" in md
    assert "persistence" in md  # below-threshold gate list used to omit it
    html_doc = render_html(rec, a)
    assert "score 0.000040, margin 0.000004" in html_doc


def test_report_v2_saturated_flag_carries_caution():
    # R7, real case SN22: saturated=True with 4 flags at scores 0.00009–
    # 0.00011 vs margin 0.000088 — the module's own note says such flags are
    # weak evidence, but the report showed them bare.
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    a["copy_lag_v2"] = _v2_dict(
        margin_calibration={"saturated": True, "raw_pairwise_cosine_p95_lagged": 0.9999},
        flagged=[{"follower_uid": 7, "leader_uid": 3, "score": 0.0001,
                  "margin": 0.00008, "epochs_counted": 5,
                  "follower_stake_share": 0.275}])
    md = render_markdown(rec, a)
    assert "saturated" in md and "weak evidence" in md
    assert "weak evidence" in render_html(rec, a)


def test_report_v1_section_labelled_legacy():
    # R7 + Lane C: the v1 section carries the exact superseded label and
    # caveat — never a bare live signal next to the v2 section.
    prev = _record([(1, 100, {10: .9, 11: .1}), (2, 50, {12: .9, 13: .1})], block=1)
    cur = _record([(1, 100, {10: .5, 11: .5}), (2, 50, {10: .9, 11: .1})], block=2)
    md = render_markdown(cur, analyze_snapshot(cur, [prev, cur]))
    assert "## Copy-lag v1 (superseded — see v2)" in md
    assert "Legacy v1 detector (superseded — see v2)" in md
    assert "detects convergence, not copying" in md
    assert "treat flags as weak" in md and "Copy-lag v2 below" in md


def test_report_v2_not_run_line_when_none():
    rec = _record([(1, 100.0, {0: 0.6, 1: 0.4}), (2, 100.0, {0: 0.6, 1: 0.4})])
    a = analyze_snapshot(rec)
    assert a["copy_lag_v2"] is None  # v2 off by default
    md = render_markdown(rec, a)
    assert "Copy-lag v2 not run for this snapshot" in md
    assert "not run for this snapshot" in render_html(rec, a)


def test_report_collusion_line_no_longer_claims_zero_move():
    # R7: 'Below-κ collusion is clipped to ~0 by Yuma' is false for the
    # report's own target — the top miner, already supported. On SN13 the
    # real Yuma move is +0.0100 (42% of the proxy move), SN18 +0.0059, SN51
    # +0.0020; the attack module itself says an already-supported target
    # moves at ANY colluder share, damped to ~20-50% of proxy. The line must
    # say damped-not-zero and disclose the voter-set difference (proxy mean
    # over ALL voters, Yuma over ACTIVE only, R8).
    hist = load_snapshots(13)
    rec = hist[-1]
    from forensics.attack import inject_copy_attack
    top_miner = inject_copy_attack(rec, 3)["top_before"][0][0]
    yuma = inject_collusion_boost_yuma(rec, top_miner, 3)
    proxy = inject_collusion_boost(rec, top_miner, 3)
    yuma_move = yuma["yuma_target_share_after"] - yuma["yuma_target_share_before"]
    proxy_move = proxy["proxy_target_share_after"] - proxy["proxy_target_share_before"]
    assert yuma_move > 0.005 and 0.0 < yuma_move < proxy_move
    md = render_markdown(rec, analyze_snapshot(rec))
    assert "clipped to ~0" not in md
    assert "damped, not zero" in md
    assert "active voters only" in md and "zombie stake" in md


def test_report_markdown_title_strips_newlines():
    # R7 + Lane C (M2): a subnet name containing a newline injected a
    # markdown heading into the title line (HTML was already escaped).
    # The Lane C sanitiser also strips markdown metacharacters (# [] () <>
    # |), so the heading carries the name's text only.
    rec = _record([(1, 100.0, {0: 1.0}), (2, 100.0, {1: 1.0})])
    rec["subnet_name"] = "Evil | Sub\n# injected"
    md = render_markdown(rec, analyze_snapshot(rec))
    assert md.splitlines()[0] == "# Incentive Forensics — SN99 Evil  Sub injected"


def test_report_renders_all_15_subnets_with_v2():
    # R7 render matrix: every latest snapshot, v2 on — no crash, both
    # sections present in md, yuma/v2 present in html and in analysis_json.
    import json as _json
    from forensics.report import analysis_json
    for netuid in DEFAULT_NETUIDS:
        hist = load_snapshots(netuid)
        a = analyze_snapshot(hist[-1], hist, include_copy_lag_v2=True)
        md = render_markdown(hist[-1], a)
        assert "## Yuma validation" in md and "## Copy-lag v2" in md
        assert "Yuma validation" in render_html(hist[-1], a)
        out = _json.loads(analysis_json(hist[-1], a))
        assert "yuma" in out["analysis"] and "copy_lag_v2" in out["analysis"]


# --------------------------------------------------------------------------- #
# CLI UX (R18): help text, friendly errors, replay --out-dir, index safety
# --------------------------------------------------------------------------- #
import re

from forensics.cli import main as cli_main


def test_cli_help_names_all_subcommands(capsys):
    with pytest.raises(SystemExit) as exc:
        cli_main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for word in ("snapshot", "report", "analyze", "replay", "attack"):
        assert word in out
    assert "Read-only" in out


def test_cli_report_help_describes_netuid_and_out(capsys):
    with pytest.raises(SystemExit):
        cli_main(["report", "--help"])
    out = capsys.readouterr().out
    assert "SN0" in out
    assert "reports/" in out


def test_cli_replay_help_mentions_out_dir(capsys):
    with pytest.raises(SystemExit):
        cli_main(["replay", "--help"])
    assert "--out-dir" in capsys.readouterr().out


def test_cli_netuid_zero_refused_cleanly(capsys):
    for cmd in ("report", "analyze", "attack"):
        assert cli_main([cmd, "0"]) == 2
        captured = capsys.readouterr()
        assert "SN0 is the root network" in captured.err
        assert "Traceback" not in captured.err + captured.out


def test_cli_netuid_zero_refused_even_with_cached_snapshot(tmp_path, monkeypatch, capsys):
    # A root record cached before the refusal existed must still refuse
    # at the CLI gate — never surface analyze_snapshot's ValueError.
    import gzip, json
    d = tmp_path / "snapshots" / "sn0"
    d.mkdir(parents=True)
    rec = {"netuid": 0, "subnet_name": "root", "block": 1,
           "captured_at": "2026-12-11T00:00:00+00:00", "tempo": 360,
           "metagraph": {"subnet": {"tempo": 360, "mechanism_count": 1},
                         "neurons": []},
           "weights": {"voters": []}}
    with gzip.open(d / "20261211T000000Z-b1-x.json.gz", "wt") as f:
        json.dump(rec, f)
    monkeypatch.setenv("FORENSICS_DATA", str(tmp_path))
    assert cli_main(["report", "0"]) == 2
    assert "SN0 is the root network" in capsys.readouterr().err


def test_cli_negative_netuid_refused(capsys):
    assert cli_main(["report", "-1"]) == 2
    assert "invalid netuid -1" in capsys.readouterr().err


def test_cli_replay_and_snapshot_refuse_root(capsys):
    assert cli_main(["replay", "0", "64"]) == 2
    assert "SN0 is the root network" in capsys.readouterr().err
    # snapshot must refuse BEFORE any live fetch (no network in this test).
    assert cli_main(["snapshot", "0"]) == 2
    assert "SN0 is the root network" in capsys.readouterr().err


def test_cli_unknown_subcommand_and_no_args(capsys):
    with pytest.raises(SystemExit) as exc:
        cli_main(["bogus"])
    assert exc.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        cli_main([])
    assert exc.value.code == 2


def test_cli_report_missing_snapshot_exits_2(capsys):
    assert cli_main(["report", "999"]) == 2
    assert "no snapshots for SN999" in capsys.readouterr().err


def test_cli_report_prints_all_three_paths(tmp_path, capsys):
    assert cli_main(["report", "64", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 3
    assert out[0].endswith(".md") and out[1].endswith(".html") and out[2].endswith(".json")
    for line in out:
        assert Path(line).exists()


def test_cli_report_out_to_existing_file_fails_cleanly(tmp_path, capsys):
    f = tmp_path / "not-a-dir"
    f.write_text("x")
    assert cli_main(["report", "64", "--out", str(f)]) == 2
    captured = capsys.readouterr()
    assert "cannot write report" in captured.err
    assert "Traceback" not in captured.err + captured.out


def test_cli_replay_single_subnet_leaves_index_alone(tmp_path, capsys):
    sentinel = tmp_path / "replay-index.html"
    sentinel.write_text("SENTINEL")
    assert cli_main(["replay", "64", "--out-dir", str(tmp_path)]) == 0
    assert (tmp_path / "replay-sn64.html").exists()
    assert sentinel.read_text() == "SENTINEL"
    assert "not rebuilt" in capsys.readouterr().err


def test_cli_replay_no_data_subnet(tmp_path, capsys):
    assert cli_main(["replay", "999", "--out-dir", str(tmp_path)]) == 0
    page = tmp_path / "replay-sn999.html"
    assert page.exists()
    assert "No cached snapshots for SN999" in page.read_text()
    assert not (tmp_path / "replay-index.html").exists()
    err = capsys.readouterr().err
    assert "not rebuilt" in err
    # Fresh dir has no subnet board: the dangling '← Subnet board' link is
    # called out instead of failing silently.
    assert "no index.html (subnet board)" in err


def test_webui_index_renders_all_fifteen_subnets(tmp_path):
    out = build_index(list(DEFAULT_NETUIDS), out=tmp_path / "index.html")
    text = out.read_text()
    rows = re.findall(r"<tr><td>SN(\d+)</td>", text)
    assert sorted(int(n) for n in rows) == sorted(DEFAULT_NETUIDS)
    assert "replay-index.html" in text
    # Standalone: no external URLs, no scripts.
    assert "http://" not in text and "https://" not in text
    assert "<script" not in text.lower()
    # Sort: effective/voters ascending (most-collapsed first).
    ratios = [float(e) / int(v) for v, e in re.findall(
        r"<td>(\d+)</td><td><strong>([\d.]+)</strong></td>", text)]
    assert ratios == sorted(ratios)


def test_cli_report_and_webui_agree_on_effective_voters(tmp_path):
    # CLI report analyses with copy-lag v2 on; the board leaves it off.
    # v2 must not move the effective-voter numbers the board shows.
    hist = load_snapshots(64)
    rec = hist[-1]
    v2 = analyze_snapshot(rec, hist, include_copy_lag_v2=True)["effective"]
    plain = analyze_snapshot(rec, hist)["effective"]
    assert v2 == plain
    out = build_index([64], out=tmp_path / "index.html")
    m = re.search(r"<td><strong>([\d.]+)</strong></td>", out.read_text())
    assert m is not None
    assert abs(float(m.group(1)) - v2["effective_voters"]) < 0.005


# --------------------------------------------------------------------------- #
# Lane C (12 Dec) — attack --sweep + hyperparams subcommands, D11 JSON keys
# --------------------------------------------------------------------------- #
def test_cli_help_names_hyperparams_and_sweep(capsys):
    with pytest.raises(SystemExit):
        cli_main(["--help"])
    assert "hyperparams" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli_main(["attack", "--help"])
    assert "--sweep" in capsys.readouterr().out


def test_cli_attack_sweep_flag_on_real_sn64(capsys):
    """attack --sweep on cached SN64 (no network): exit 0, sweep present
    with 6 rows, proxy/yuma moves, and the renamed share keys on boost."""
    import json as _json
    assert cli_main(["attack", "64", "--boost-uid", "0", "--sweep"]) == 0
    out = _json.loads(capsys.readouterr().out)
    assert set(out) == {"copy", "boost", "sweep"}
    sweep = out["sweep"]
    assert sweep["target_uid"] == 0 and len(sweep["rows"]) == 6
    assert [r["target_share"] for r in sweep["rows"]] == [0.01, 0.05, 0.10, 0.25, 0.40, 0.51]
    assert all("proxy_move" in r and "yuma_move" in r for r in sweep["rows"])
    # D11: the boost dicts carry the renamed keys (proxy_ vs yuma_).
    assert "proxy_target_share_before" in out["boost"]
    assert "proxy_target_share_after" in out["boost"]
    assert "yuma_target_share_before" not in out["boost"]


def test_cli_attack_sweep_defaults_to_top_miner(capsys):
    """--sweep without --boost-uid sweeps the top miner from the copy
    attack (no network: cached SN64 only)."""
    import json as _json
    assert cli_main(["attack", "64", "--sweep"]) == 0
    out = _json.loads(capsys.readouterr().out)
    assert set(out) == {"copy", "sweep"}
    assert out["sweep"]["target_uid"] == out["copy"]["top_before"][0][0]


def test_cli_hyperparams_prints_fetched_values(monkeypatch, capsys):
    """hyperparams prints the fetched dict as JSON — no live network in
    this test: fetch_hyperparams is stubbed (the real call is live RPC)."""
    import json as _json
    from forensics import yuma
    monkeypatch.setattr(yuma, "fetch_hyperparams", lambda n: {
        "netuid": n, "fetched": True, "kappa": 0.5,
        "commit_reveal_enabled": False, "commit_reveal_period_epochs": None,
        "activity_cutoff_blocks": 5040, "sources": {}, "fallbacks": []})
    assert cli_main(["hyperparams", "64"]) == 0
    out = _json.loads(capsys.readouterr().out)
    assert out["netuid"] == 64 and out["kappa"] == 0.5
    assert out["activity_cutoff_blocks"] == 5040  # effective cutoff
    assert out["fetched"] is True


def test_cli_hyperparams_refuses_root(capsys):
    assert cli_main(["hyperparams", "0"]) == 2
    assert "SN0 is the root network" in capsys.readouterr().err
    assert cli_main(["hyperparams", "-1"]) == 2


def test_report_proxy_wording_below_kappa_only_on_real_sn64():
    """M3 on real data: the SN64 report states the proxy bound holds only
    below κ, and the sweep section is present with its crossing note."""
    hist = load_snapshots(64)
    md = render_markdown(hist[-1], analyze_snapshot(hist[-1], hist,
                                                     include_copy_lag_v2=True))
    assert "an upper bound ONLY while colluder stake is below κ" in md
    assert "### Collusion stake sweep" in md
    assert "treat as an upper bound, not a Yuma simulation" not in md
    assert "clipped to ~0" not in md
