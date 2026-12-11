# gap_alert.py — snapshot freshness checks (R10, 11 Dec 2026).
# Synthetic manifest fixtures via tmp_path, plus one real-manifest run that
# asserts structure only (never hardcodes live numbers as pass thresholds).
import json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics import gap_alert

NOW = datetime(2026, 12, 11, 17, 0, tzinfo=timezone.utc)


def _row(netuid, minutes_ago, block=1000):
    ts = (NOW - timedelta(minutes=minutes_ago)).isoformat()
    return {"netuid": netuid, "block": block, "captured_at": ts,
            "weights_hash": "aa" * 8, "file": f"snapshots/sn{netuid}/x.json.gz",
            "bytes": 10, "neurons": 256, "voters": 10, "sha256_12": "aa" * 6}


def _err(netuid, minutes_ago, msg="RuntimeError: boom"):
    return {"netuid": netuid, "error": msg,
            "captured_at": (NOW - timedelta(minutes=minutes_ago)).isoformat()}


def _write(tmp_path, lines):
    (tmp_path / "manifest.jsonl").write_text(
        "".join(json.dumps(r) + "\n" if not isinstance(r, str) else r + "\n"
                for r in lines))


def test_all_ok_when_fresh(tmp_path):
    _write(tmp_path, [_row(64, 10), _row(4, 12), _row(64, 40)])
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64, 4])
    assert res["exit_code"] == 0
    assert res["ok"] == [64, 4] and res["stale"] == [] and res["missing"] == []
    assert res["subnets"]["64"]["status"] == "ok"
    assert res["subnets"]["64"]["gap_minutes"] == 10.0
    assert res["subnets"]["64"]["ok_rows"] == 2
    assert res["subnets"]["4"]["gap_minutes"] == 12.0
    assert "OK: all 2 subnets fresh" in gap_alert.format_alert(res)


def test_stale_when_gap_over_threshold(tmp_path):
    _write(tmp_path, [_row(64, 10), _row(4, 95)])
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64, 4])
    assert res["exit_code"] == 1
    assert res["stale"] == [4] and res["ok"] == [64]
    assert res["subnets"]["4"]["status"] == "stale"
    assert res["subnets"]["4"]["gap_minutes"] == 95.0
    assert "STALE" in gap_alert.format_alert(res)
    assert "sn4" in gap_alert.format_alert(res)


def test_threshold_is_respected(tmp_path):
    _write(tmp_path, [_row(64, 90)])
    assert gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64],
                                max_gap_minutes=120)["exit_code"] == 0
    assert gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64],
                                max_gap_minutes=60)["exit_code"] == 1


def test_missing_when_never_captured(tmp_path):
    _write(tmp_path, [_row(64, 10)])
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64, 4])
    assert res["exit_code"] == 2  # missing outranks stale
    assert res["missing"] == [4]
    s = res["subnets"]["4"]
    assert s["status"] == "missing" and s["gap_minutes"] is None
    assert s["last_captured_at"] is None and s["ok_rows"] == 0
    assert "MISSING" in gap_alert.format_alert(res)


def test_error_rows_counted_but_not_captures(tmp_path):
    # An error row 5 min ago must NOT mask a last success 200 min ago.
    _write(tmp_path, [_row(64, 200), _err(64, 5), _err(64, 150)])
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64])
    s = res["subnets"]["64"]
    assert s["status"] == "stale" and s["gap_minutes"] == 200.0
    assert s["error_rows"] == 2 and s["ok_rows"] == 1
    assert s["last_error"] == "RuntimeError: boom"
    assert "ERROR ROWS" in gap_alert.format_alert(res)


def test_malformed_lines_skipped_and_counted(tmp_path):
    _write(tmp_path, [_row(64, 10), "{not json", '{"netuid": "x"}',
                      '{"captured_at": "2026-12-11T00:00:00+00:00"}', ""])
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64])
    assert res["exit_code"] == 0
    assert res["malformed_lines"] == 3  # bad json + bad netuid + missing netuid
    assert res["manifest_lines"] == 4  # blank line ignored, not counted
    assert "WARNING: 3 malformed" in gap_alert.format_alert(res)


def test_missing_manifest_means_all_missing(tmp_path):
    res = gap_alert.check_gaps(root=tmp_path, now=NOW, netuids=[64, 4])
    assert res["exit_code"] == 2
    assert res["missing"] == [64, 4] and res["manifest_lines"] == 0


def test_cli_exit_codes_and_json(capsys, tmp_path):
    # main() takes an explicit `now` so the fixed-NOW fixture rows do not
    # go stale once the live clock passes the fixture time (time-bomb fix,
    # coordinator close-out 12 Dec 2026).
    _write(tmp_path, [_row(64, 10), _row(4, 95)])
    assert gap_alert.main(["--root", str(tmp_path), "--netuids", "64,4",
                           "--max-gap-minutes", "60"], now=NOW) == 1
    out = capsys.readouterr().out
    assert "STALE" in out and "sn4" in out
    assert gap_alert.main(["--root", str(tmp_path), "--netuids", "64",
                           "--json"], now=NOW) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["ok"] == [64] and res["subnets"]["64"]["status"] == "ok"


def test_real_manifest_reports_true_current_state():
    # Live-data smoke test: executes against build/data/manifest.jsonl and
    # asserts STRUCTURE only — live numbers are recorded here as comments,
    # never as pass thresholds (the cron keeps appending while this runs).
    #
    # Real numbers at authoring time (11 Dec 2026 ~23:50 WIB / 16:50 UTC):
    #   1932 manifest lines: 1930 ok + 2 error rows (sn64 + sn4, both
    #   9 Dec 16:34/16:36 UTC, Taoswap timeouts in the 23:32 WIB total
    #   failure). 0 malformed lines. All 15 subnets "ok" at the 60-min
    #   threshold (last captures 16:32-16:34 UTC, ~12 min old). Historical
    #   gaps >60 min: 45 (3 per subnet — 86-120 min 8 Dec midday,
    #   14.5 h 8 Dec 14:03 -> 9 Dec 04:33 UTC, 90 min 9 Dec 15:33-17:03 UTC).
    from forensics.snapshot import data_dir
    manifest = data_dir() / "manifest.jsonl"
    if not manifest.exists():
        pytest.skip("no live manifest in this checkout")
    res = gap_alert.check_gaps()
    assert len(res["subnets"]) == 15
    assert set(res["ok"]) | set(res["stale"]) | set(res["missing"]) == \
        set(res["subnets"][str(n)]["netuid"] for n in res["subnets"])
    for s in res["subnets"].values():
        assert s["status"] in ("ok", "stale", "missing")
        assert isinstance(s["ok_rows"], int) and isinstance(s["error_rows"], int)
        if s["status"] == "ok":
            assert s["gap_minutes"] is not None and s["gap_minutes"] <= 60
        if s["last_captured_at"] is not None:
            datetime.fromisoformat(s["last_captured_at"])  # parses
    assert res["exit_code"] in (0, 1, 2)
    assert isinstance(gap_alert.format_alert(res), str)
