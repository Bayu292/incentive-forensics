"""H1 privacy stripping + M1 netuid validation for the snapshot store.

H1 (security audit R14, 11 Dec 2026): the snapshot store held validator
axon IPs (84,206 neuron rows) and self-published on-chain identities
(34,672 rows) verbatim from Taoswap. `take_snapshot` must strip `ip`,
`port` and `identity` from EVERY neuron/voter row before anything is
written to disk. Nothing in src/ or tests/ reads those fields, so they are
dropped entirely — no `identity_name` kept (no UI/report needs a display
name; the subnet name comes from the `subnet` object). coldkey/hotkey stay:
public identifiers the analysis needs (same-coldkey grouping, staleness).

M1: `take_snapshot` / `load_snapshots` must reject traversal / out-of-range
/ non-int netuids via the shared `validate_netuid` (src/forensics/netuid.py)
BEFORE any directory is created.

All fetchers are monkeypatched: no test here touches the network.
"""
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forensics import snapshot
from forensics.netuid import validate_netuid as netuid_validate
from forensics.snapshot import strip_neuron_privacy, validate_netuid

FAKE_META = {
    "subnet": {"name": "FakeNet", "tempo": 360, "mechanism_count": 1},
    "count": 2,
    "neurons": [
        {"uid": 0, "mechid": 0, "stake": 10.0, "incentive": 0.5,
         "coldkey": "5Cold0", "hotkey": "5Hot0",
         "ip": "192.0.2.10", "port": 8091,
         "identity": {"name": "ExampleValidator", "url": "https://example.invalid",
                      "github": "examplevalidator", "discord": "~", "x_id": "examplevalidator"},
         "is_validator": True, "is_owner": False, "updated_at_block": 111},
        {"uid": 1, "mechid": 0, "stake": 5.0, "incentive": 0.5,
         "coldkey": "5Cold1", "hotkey": "5Hot1",
         "ip": "198.51.100.20", "port": 8001,
         "identity": {"name": "Anon"},
         "is_validator": True, "is_owner": False, "updated_at_block": 111},
    ],
}

FAKE_WEIGHTS = {
    "count": 1,
    "voters": [
        {"uid": 0, "stake": 10.0, "last_update": 5, "updated_at_block": 222,
         "ip": "192.0.2.10", "port": 8091,
         "identity": {"name": "ExampleValidator"},
         "entries": [{"uid": 1, "weight": 65535, "share": 1.0}]},
    ],
}

STRIPPED = ("ip", "port", "identity")


def _all_keys(obj):
    """Yield every dict key anywhere in a nested structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _all_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _all_keys(item)


@pytest.fixture
def fake_fetch(monkeypatch):
    monkeypatch.setattr(snapshot, "fetch_metagraph",
                        lambda n: json.loads(json.dumps(FAKE_META)))
    monkeypatch.setattr(snapshot, "fetch_weights",
                        lambda n: json.loads(json.dumps(FAKE_WEIGHTS)))


# --------------------------------------------------------------------------- #
# H1 — strip helper, direct
# --------------------------------------------------------------------------- #

def test_strip_neuron_privacy_removes_ip_port_identity():
    rows = strip_neuron_privacy(FAKE_META["neurons"])
    assert len(rows) == 2
    for row in rows:
        assert not any(k in row for k in STRIPPED)
    # Analysis fields survive untouched, including public identifiers.
    assert rows[0]["uid"] == 0 and rows[0]["stake"] == 10.0
    assert rows[0]["coldkey"] == "5Cold0" and rows[0]["hotkey"] == "5Hot0"
    assert rows[0]["is_validator"] is True and rows[0]["updated_at_block"] == 111
    assert rows[1]["coldkey"] == "5Cold1" and rows[1]["hotkey"] == "5Hot1"


def test_strip_neuron_privacy_does_not_mutate_input():
    before = json.loads(json.dumps(FAKE_META["neurons"]))
    strip_neuron_privacy(FAKE_META["neurons"])
    assert FAKE_META["neurons"] == before  # original still carries ip/port/identity
    assert "ip" in FAKE_META["neurons"][0] and "identity" in FAKE_META["neurons"][0]


def test_strip_neuron_privacy_edge_cases():
    assert strip_neuron_privacy([]) == []
    assert strip_neuron_privacy(None) == []
    # Rows without any privacy field pass through unchanged.
    clean = [{"uid": 3, "stake": 1.0}]
    assert strip_neuron_privacy(clean) == clean
    # Non-dict rows pass through (never crash the capture path).
    assert strip_neuron_privacy([None, "x", 7]) == [None, "x", 7]


# --------------------------------------------------------------------------- #
# H1 — take_snapshot round-trip: nothing private reaches disk
# --------------------------------------------------------------------------- #

def test_take_snapshot_strips_privacy_from_stored_record(fake_fetch, tmp_path):
    entry = snapshot.take_snapshot(64, root=tmp_path)
    path = tmp_path / entry["file"]
    assert path.exists()
    rec = json.loads(gzip.decompress(path.read_bytes()))
    keys = set(_all_keys(rec))
    assert not keys & set(STRIPPED), f"privacy keys leaked into stored record: {keys & set(STRIPPED)}"
    # Both row lists are stripped, counts + analysis fields intact.
    assert len(rec["metagraph"]["neurons"]) == 2
    assert len(rec["weights"]["voters"]) == 1
    assert rec["metagraph"]["neurons"][0]["hotkey"] == "5Hot0"
    assert rec["metagraph"]["neurons"][0]["coldkey"] == "5Cold0"
    assert rec["weights"]["voters"][0]["entries"] == [{"uid": 1, "weight": 65535, "share": 1.0}]
    # Block still resolves from updated_at_block (voter row wins).
    assert rec["block"] == 222 and "-b222-" in path.name
    # Manifest entry carries no neuron data at all.
    assert "ip" not in (tmp_path / "manifest.jsonl").read_text()
    assert "identity" not in (tmp_path / "manifest.jsonl").read_text()


def test_take_snapshot_does_not_mutate_fetcher_payload(fake_fetch, tmp_path):
    snapshot.take_snapshot(64, root=tmp_path)
    # Module-level fakes are reused across tests; a mutating strip would
    # silently change them for every later test.
    assert "ip" in FAKE_META["neurons"][0] and "identity" in FAKE_META["neurons"][0]
    assert "port" in FAKE_WEIGHTS["voters"][0]


# --------------------------------------------------------------------------- #
# M1 — netuid validation at the snapshot boundary
# --------------------------------------------------------------------------- #

def test_validator_import_works():
    # snapshot.py re-exports the shared validator; it must be the same
    # function as src/forensics/netuid.py, not a local copy.
    assert validate_netuid is netuid_validate
    assert validate_netuid(64) == 64
    assert validate_netuid("64") == 64
    with pytest.raises(ValueError):
        validate_netuid("../..")


@pytest.mark.parametrize("bad", ["../..", "..", "../", "64/../../etc", "64x",
                                 "0x40", "-1", "", " ", 65536, 70000, -1, 0,
                                 1.5, True, None, ["64"]])
def test_take_snapshot_rejects_bad_netuid_before_creating_anything(bad, tmp_path):
    with pytest.raises(ValueError):
        snapshot.take_snapshot(bad, root=tmp_path)
    # Nothing created: no sn.. dir, no manifest, no escaped sibling dir.
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("bad", ["../..", "64/../../etc", 65536, -1, 0, "64x"])
def test_load_snapshots_rejects_bad_netuid(bad, tmp_path):
    with pytest.raises(ValueError):
        snapshot.load_snapshots(bad, root=tmp_path)


def test_take_snapshot_accepts_digit_string_netuid(fake_fetch, tmp_path):
    entry = snapshot.take_snapshot("64", root=tmp_path)
    assert entry["netuid"] == 64
    assert entry["file"].startswith("snapshots/sn64/")
    assert (tmp_path / entry["file"]).exists()
    # Round-trip through load_snapshots still works on the stripped file.
    recs = snapshot.load_snapshots(64, root=tmp_path)
    assert len(recs) == 1
    assert not set(_all_keys(recs[0])) & set(STRIPPED)
