"""Metagraph snapshot store: gzipped JSON per (netuid, block) + append-only manifest."""
from __future__ import annotations
import gzip, hashlib, json, logging, os, time
from datetime import datetime, timezone
from pathlib import Path
from .client import fetch_metagraph, fetch_weights, subtensor_block
from .netuid import validate_netuid

logger = logging.getLogger(__name__)

# Demo subnet set: flagships + diverse mechanisms. SN64 Chutes, SN4 Targon, SN51, SN1,
# SN8, SN13 Data Universe, SN22 Desearch, SN18 Zeus, SN3, SN9, SN19, SN41.
DEFAULT_NETUIDS = [64, 4, 51, 1, 8, 13, 22, 18, 3, 9, 19, 41, 53, 28, 75]
# Lane 16: +SN53/28/75 now (55.7% emission path); SN120/44/107 HELD until mechid-keyed
# snapshots land (client reads mech0; SN44 mech0 carries 0% emission).

def data_dir() -> Path:
    env = os.environ.get("FORENSICS_DATA")
    if env: return Path(env)
    return Path(__file__).resolve().parents[2] / "data"

def _block_of(meta: dict, weights: dict) -> int | None:
    for src in (weights.get("voters") or [], meta.get("neurons") or []):
        for row in src:
            b = row.get("updated_at_block")
            if b: return int(b)
    return None


# Fields stripped from every neuron/voter row before anything is written to
# disk (H1, security audit R14, 11 Dec 2026): `ip`/`port` are the validator's
# public axon endpoint and `identity` is the operator's self-published
# on-chain identity (name, url, github, discord, x_id, ...). The snapshot
# store held 84,206 rows with ip+port and 34,672 with identity verbatim.
_PRIVACY_STRIPPED_FIELDS = ("ip", "port", "identity")


def strip_neuron_privacy(rows) -> list:
    """Return a copy of neuron/voter rows with `ip`, `port` and `identity`
    removed from every row.

    Nothing in src/ or tests/ reads any of the three fields — detectors
    need only uid/stake/incentive/consensus/coldkey/hotkey/is_owner/
    is_validator/last_update/updated_at_block — so they are dropped
    entirely rather than kept under a renamed key (no UI/report needs a
    display name; the subnet name comes from the `subnet` object, not from
    a neuron identity). coldkey/hotkey stay: they are public identifiers
    the analysis needs (same-coldkey grouping, staleness rows). Rows are
    copied, never mutated in place, so the caller's payload is untouched;
    non-dict rows pass through unchanged.
    """
    out = []
    for row in rows or []:
        if isinstance(row, dict):
            out.append({k: v for k, v in row.items()
                        if k not in _PRIVACY_STRIPPED_FIELDS})
        else:
            out.append(row)
    return out


def _strip_payload_privacy(payload: dict) -> dict:
    """Copy of a Taoswap payload with privacy fields stripped from its
    neuron/voter rows. Non-row keys (`subnet`, `count`, ...) pass through
    untouched. Applied to both the metagraph and the weights payloads, so
    no stored record ever contains `ip`, `port` or `identity`."""
    if not isinstance(payload, dict):
        return payload
    out = dict(payload)
    for key in ("neurons", "voters"):
        rows = payload.get(key)
        if isinstance(rows, list):
            out[key] = strip_neuron_privacy(rows)
    return out

def _cleanup_stale_tmp(snap_dir: Path, max_age_s: float = 600) -> int:
    """Remove crashed-run leftovers: *.tmp files older than max_age_s.

    A snapshot write takes seconds, so anything older than 10 min cannot be
    a live concurrent writer. Best-effort: never let cleanup break a snapshot.
    Returns the number of files removed.
    """
    removed = 0
    now = time.time()
    try:
        candidates = list(snap_dir.glob("*.tmp"))
    except OSError:
        return 0
    for tmp in candidates:
        try:
            if now - tmp.stat().st_mtime > max_age_s:
                tmp.unlink()
                removed += 1
        except OSError:
            continue
    if removed:
        logger.warning("removed %d stale .tmp file(s) in %s", removed, snap_dir)
    return removed

def take_snapshot(netuid: int, root: Path | None = None) -> dict:
    # M1: validate BEFORE any path is built or directory created — a
    # traversal string ("../..") raises here, never reaching mkdir.
    netuid = validate_netuid(netuid)
    root = root or data_dir()
    snap_dir = root / "snapshots" / f"sn{netuid}"
    snap_dir.mkdir(parents=True, exist_ok=True)
    _cleanup_stale_tmp(snap_dir)
    meta = _strip_payload_privacy(fetch_metagraph(netuid))
    weights = _strip_payload_privacy(fetch_weights(netuid))
    block = _block_of(meta, weights)
    now = datetime.now(timezone.utc)
    record = {
        "netuid": netuid,
        "subnet_name": (meta.get("subnet") or {}).get("name"),
        "tempo": (meta.get("subnet") or {}).get("tempo"),
        "block": block,
        "captured_at": now.isoformat(),
        "neurons": meta.get("count"),
        "voters": weights.get("count"),
        "metagraph": meta,
        "weights": weights,
    }
    payload = json.dumps(record, separators=(",", ":")).encode()
    digest = hashlib.sha256(payload).hexdigest()[:12]
    fname = f"{now:%Y%m%dT%H%M%SZ}-b{block}-{digest}.json.gz"
    path = snap_dir / fname
    if not path.exists():
        # PID-unique tmp: two concurrent runs for the same target file can no
        # longer truncate each other's temp file (old code used one shared
        # .tmp name per target). tmp.replace is the atomic publish step.
        tmp = snap_dir / (fname + f".{os.getpid()}.tmp")
        with gzip.open(tmp, "wb") as f: f.write(payload)
        tmp.replace(path)  # atomic: a crash never leaves a corrupt .gz
    canon = json.dumps({str(v["uid"]): sorted((int(e["uid"]), int(e["weight"]))
                        for e in v.get("entries") or [])
                        for v in weights.get("voters") or []}, sort_keys=True).encode()
    entry = {"netuid": netuid, "block": block, "captured_at": record["captured_at"],
             "weights_hash": hashlib.sha256(canon).hexdigest()[:16],
             "file": str(path.relative_to(root)), "bytes": path.stat().st_size,
             "neurons": record["neurons"], "voters": record["voters"], "sha256_12": digest}
    with open(root / "manifest.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry

def take_all(netuids=DEFAULT_NETUIDS, pause_s: float = 1.2,
             root: Path | None = None) -> list[dict]:
    out = []
    for i, n in enumerate(netuids):
        if i: time.sleep(pause_s)  # polite: well under 600/min
        try:
            # Pass root only when set: keeps the single-arg take_snapshot(n)
            # call contract (faked in tests) intact for the default path.
            out.append(take_snapshot(n, root=root) if root is not None
                       else take_snapshot(n))
        except Exception as e:
            err = {"netuid": n, "error": f"{type(e).__name__}: {e}",
                   "captured_at": datetime.now(timezone.utc).isoformat()}
            try:
                # Error rows go to the same data dir as the snapshots, so a
                # --root run never pollutes the live manifest (old code always
                # wrote to data_dir() even for a custom root).
                with open((root or data_dir()) / "manifest.jsonl", "a") as f:
                    f.write(json.dumps(err) + "\n")
            except Exception:
                pass
            out.append(err)
    return out

def load_snapshots(netuid: int, root: Path | None = None) -> list[dict]:
    # M1: same guard as the write side, so a future caller cannot smuggle
    # a traversal string into the read path either.
    netuid = validate_netuid(netuid)
    root = root or data_dir()
    snap_dir = root / "snapshots" / f"sn{netuid}"
    if not snap_dir.exists(): return []
    recs = []
    for p in sorted(snap_dir.glob("*.json.gz")):
        try:
            with gzip.open(p, "rt") as f: recs.append(json.load(f))
        except Exception as e:
            # Loud skip: the old bare `continue` hid corrupt files entirely,
            # so a silently rotting file was invisible until someone audited
            # the disk by hand. Callers that configure logging now see it.
            logger.warning("skipping corrupt snapshot %s: %s: %s",
                           netuid, p.name, e)
            continue  # one corrupt file must not break the subnet series
    recs.sort(key=lambda r: (r.get("block") or 0, r.get("captured_at") or ""))
    return recs
