"""Replay UI: per-subnet timeline pages + index, from cached snapshots only.

Renders what ``replay.timeline`` computes but ``webui.py`` never shows: how a
subnet's decision-diversity evolved over accumulating snapshots, and when it
changed. Static HTML, no JavaScript, no CDN, no live calls — judges open a
file and see the whole history.

Design notes (read before changing the row pipeline):

* Timeline rows come from ``replay.timeline`` verbatim — one
  ``analyze_snapshot`` per snapshot, never re-analysed. The rows already
  carry the soft / stake-only effective-voter decomposition (the analysis
  computes both), so the per-epoch collapse reads them off the row — there
  is no second pass over the history. (An earlier version re-derived them
  with a light ``_effective_decomposition`` pass, 12–18% of timeline cost
  for numbers the analysis had already computed; R5 removed it.)
* The timeline table is per-EPOCH (latest snapshot per epoch wins), because
  the epoch — ``block // tempo`` — is the honest unit for temporal claims
  (lane 13 §2). Multiple snapshots inside one epoch cannot fake persistence.
* Alerts walk the full per-snapshot timeline pairwise
  (``replay_alerts_full``). The transition rules mirror
  ``replay.alert_conditions`` exactly; the equivalence is pinned by test so
  the two can never drift silently. The equivalence is over PREFIX calls —
  ``alert_conditions(history[:i + 2])`` — not 2-record sliding windows:
  the previous row's copy-lag signal needs its own predecessor, so a
  windowed call would zero it and re-fire a standing signal on every
  snapshot (R5: that is exactly how SN28 produced 47 alerts pre-fix
  instead of the 40 true transitions). Walking precomputed rows instead of
  calling ``alert_conditions`` per prefix avoids re-analysing each snapshot
  twice (once per prefix it appears in).
* Batch generation (``build_all_replay``) analyses each history once and
  shares the rows/alerts between a subnet's page and the index. Building
  pages then the index separately re-analyses every history a second time
  (~137s of a ~360s full regeneration, R5).
* Copy-lag is v2-driven (R20 D15): the timeline column and the alerts count
  epoch-indexed consensus-baseline flags; the legacy v1 count is shown only
  as a labelled column and never drives an alert.
"""
from __future__ import annotations
import html
from pathlib import Path

from .netuid import validate_netuid
from .replay import timeline
from .report import DISCLAIMER
from .snapshot import DEFAULT_NETUIDS, load_snapshots

KAPPA = 0.5          # largest-cluster stake share above this = single-cluster majority
EFF_DROP = 0.25      # relative effective-voter drop that fires an alert (mirrors replay.py)
CLUSTER_JUMP = 0.10  # absolute largest-cluster-share jump that fires an alert

ALERT_LABELS = {
    "effective_voters_drop": "Effective voters dropped",
    "cluster_stake_jump": "Largest-cluster stake jumped",
    # v2-driven since the R20 D15 switch: the alert fires on v2 flagged
    # pairs appearing, never on the legacy v1 signal.
    "copy_lag_signal": "Copy-lag v2 signal",
}

_CSS = ("body{font-family:system-ui,sans-serif;max-width:1080px;margin:2rem auto;"
        "padding:0 1rem;line-height:1.55;color:#111}"
        "table{border-collapse:collapse;width:100%;font-size:.92rem}"
        "th,td{border:1px solid #ddd;padding:.45rem .6rem;text-align:left}"
        "th{background:#f4f4f5}.note{background:#fffbeb;border:1px solid #f59e0b;"
        "padding:.8rem 1rem;border-radius:8px}"
        ".flag{color:#b91c1c;font-weight:700}code{background:#f4f4f5;padding:.1rem .3rem;"
        "border-radius:4px}.meta{color:#444}")


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def _tempo_of(record: dict):
    return record.get("tempo") or ((record.get("metagraph") or {}).get("subnet") or {}).get("tempo")


def _epoch_of(record: dict):
    """Epoch index = floor(block / tempo); None when block/tempo is unknown."""
    block, tempo = record.get("block"), _tempo_of(record)
    if block is None or not tempo:
        return None
    return int(block) // int(tempo)


def _fmt_ts(ts) -> str:
    s = str(ts or "")
    return (s[:19].replace("T", " ") + " UTC") if len(s) >= 19 else s


def _alerts_between(prev: dict, cur: dict, netuid, eff_drop: float = EFF_DROP) -> list[dict]:
    """Alert-worthy transitions between two consecutive timeline rows.

    Same rules, thresholds and field names as ``replay.alert_conditions`` —
    only the input differs (precomputed rows instead of raw records), so the
    full-history walk does not re-analyse anything. Equivalence is pinned in
    ``tests/test_replay_ui.py::test_replay_alerts_full_matches_alert_conditions``.
    The copy-lag rule is v2: it fires on the v2 flagged-pair count
    (``row["copy_lag_signals"]``) going from 0 to >0; the legacy v1 count
    (``row["copy_lag_v1_signals"]``) never fires an alert.
    """
    alerts = []
    if prev["effective_voters"] and cur["effective_voters"] < prev["effective_voters"] * (1 - eff_drop):
        alerts.append({"type": "effective_voters_drop", "netuid": netuid,
                       "from": prev["effective_voters"], "to": cur["effective_voters"],
                       "block": cur["block"]})
    if cur["largest_cluster_stake_share"] > prev["largest_cluster_stake_share"] + CLUSTER_JUMP:
        alerts.append({"type": "cluster_stake_jump", "netuid": netuid,
                       "from": prev["largest_cluster_stake_share"],
                       "to": cur["largest_cluster_stake_share"], "block": cur["block"]})
    # Transition-only (lane 13 §3/§7.3): a standing copy-lag signal alerts
    # once when it APPEARS, not on every snapshot while it persists.
    if prev["copy_lag_signals"] == 0 and cur["copy_lag_signals"] > 0:
        alerts.append({"type": "copy_lag_signal", "netuid": netuid,
                       "count": cur["copy_lag_signals"], "block": cur["block"]})
    return alerts


def replay_alerts_full(history: list[dict], eff_drop: float = EFF_DROP,
                       rows: list[dict] | None = None) -> list[dict]:
    """ALL alert transitions across the full history (not just the last two).

    Walks the per-snapshot timeline pairwise. Each alert carries epoch/block/
    type plus from/to (drop + cluster-jump) or count (copy-lag). ``rows`` lets
    a caller that already computed the timeline pass it in so no snapshot is
    analysed twice; otherwise the timeline is computed once here.
    """
    if len(history) < 2:
        return []
    rows = rows if rows is not None else timeline(history)
    out = []
    for i in range(1, len(history)):
        for a in _alerts_between(rows[i - 1], rows[i], history[i].get("netuid"), eff_drop):
            a = dict(a)
            a["epoch"] = _epoch_of(history[i])
            a["prev_block"] = rows[i - 1].get("block")
            a["captured_at"] = rows[i].get("captured_at")
            out.append(a)
    return out


def _per_epoch_rows(history: list[dict], rows: list[dict]) -> list[dict]:
    """Collapse per-snapshot timeline rows to one row per epoch.

    Latest snapshot in the epoch wins (lane 13 §7.2). The soft / stake-only
    decomposition comes straight off the timeline row — the analysis already
    computed both, so no snapshot is re-derived here.
    """
    out, seen = [], {}
    for rec, row in zip(history, rows):
        epoch = _epoch_of(rec)
        key = epoch if epoch is not None else ("block", row.get("block"))
        merged = {**row, "epoch": epoch}
        if key in seen:
            out[seen[key]] = merged
        else:
            seen[key] = len(out)
            out.append(merged)
    return out


# --------------------------------------------------------------------------- #
# Inline SVG chart (no JS, no CDN)
# --------------------------------------------------------------------------- #
def _svg_chart(epoch_rows: list[dict], width: int = 760, height: int = 240) -> str:
    """Line chart of effective voters (hard) over epochs. Pure inline SVG."""
    if not epoch_rows:
        return "<p>No timeline data yet — chart unlocks with the first snapshot.</p>"
    vals = [r["effective_voters"] for r in epoch_rows]
    xs = [r["epoch"] if r["epoch"] is not None else i for i, r in enumerate(epoch_rows)]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        lo, hi = lo - 0.5, hi + 0.5
    pad = (hi - lo) * 0.1
    lo, hi = lo - pad, hi + pad
    ml, mr, mt, mb = 56, 16, 28, 34
    pw, ph = width - ml - mr, height - mt - mb
    n = len(epoch_rows)
    # X is epoch-scaled when every epoch is known: snapshot epochs are
    # rarely contiguous (SN1 spans 97740–97981 with gaps up to 44 epochs),
    # and ordinal spacing would draw a 44-epoch gap as one step. Ordinal
    # fallback when an epoch is unknown or the span is zero (1 row).
    span = (xs[-1] - xs[0]) if all(r["epoch"] is not None for r in epoch_rows) else 0

    def px(i):
        if span > 0:
            return ml + pw * (xs[i] - xs[0]) / span
        return ml + (pw / 2 if n == 1 else pw * i / (n - 1))

    def py(v):
        return mt + ph * (1 - (v - lo) / (hi - lo))

    pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(vals))
    dots = "".join(
        f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="3.5" fill="#b91c1c">'
        f"<title>epoch {xs[i]}: {v} effective voters</title></circle>"
        for i, v in enumerate(vals))
    x_first, x_last = xs[0], xs[-1]
    # Axis labels need enough decimals to differ: with a tiny value range
    # (SN19 spans 1.0203–1.0236) 2dp prints the same number twice ("1.02"
    # / "1.02"). Scale decimals to the padded range.
    span = hi - lo
    dec = 4 if span < 0.01 else 3 if span < 0.1 else 2
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="Effective voters over epochs">'
        f'<text x="{ml}" y="16" font-size="13" font-weight="700">Effective voters (hard) by epoch</text>'
        f'<line x1="{ml}" y1="{mt + ph}" x2="{ml + pw}" y2="{mt + ph}" stroke="#999"/>'
        f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt + ph}" stroke="#999"/>'
        f'<text x="{ml - 6}" y="{py(hi) + 4:.1f}" font-size="11" text-anchor="end">{hi:.{dec}f}</text>'
        f'<text x="{ml - 6}" y="{py(lo) + 4:.1f}" font-size="11" text-anchor="end">{lo:.{dec}f}</text>'
        f'<text x="{ml}" y="{height - 8}" font-size="11">epoch {x_first}</text>'
        f'<text x="{ml + pw}" y="{height - 8}" font-size="11" text-anchor="end">epoch {x_last}</text>'
        f'<polyline points="{pts}" fill="none" stroke="#b91c1c" stroke-width="2"/>{dots}</svg>')


# --------------------------------------------------------------------------- #
# Page builders
# --------------------------------------------------------------------------- #
def _reports_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "reports"


def _alert_change_text(a: dict) -> str:
    if a["type"] == "copy_lag_signal":
        return f"{a['count']} voter(s) with a copy-lag v2 signal"
    if a["type"] == "effective_voters_drop":
        return f"{a['from']:.2f} → {a['to']:.2f} effective voters"
    return f"{100 * a['from']:.1f}% → {100 * a['to']:.1f}% of voter stake"


def _replay_history_data(netuid: int):
    """(history, timeline rows, full-history alerts) — one analysis pass.

    Shared by the page builder, the index summary, and the batch builder so
    a full regeneration analyses each history once instead of twice.
    """
    hist = load_snapshots(netuid)
    if not hist:
        return hist, [], []
    rows = timeline(hist)  # one analyze_snapshot per snapshot, here only
    return hist, rows, replay_alerts_full(hist, rows=rows)


def _summary_from_data(netuid: int, hist: list, rows: list, alerts: list) -> dict:
    """Snapshot count, latest effective voters, alert count, page name."""
    if not hist:
        return {"netuid": netuid, "name": "", "snapshots": 0,
                "latest_effective": None, "alerts": 0, "page": None}
    return {"netuid": netuid, "name": hist[-1].get("subnet_name") or "",
            "snapshots": len(hist), "latest_effective": rows[-1]["effective_voters"],
            "alerts": len(alerts), "page": f"replay-sn{netuid}.html"}


def build_replay_page(netuid: int, out: Path | None = None) -> Path:
    """One self-contained static HTML page for a subnet's replay timeline.

    Written to ``reports/replay-sn<netuid>.html``. Renders with whatever
    history exists: 0 snapshots → honest no-data page; 1 snapshot → timeline
    of one row and an 'insufficient history' alerts note.

    The timeline and alerts are copy-lag v2-driven (epoch-indexed,
    consensus-baseline); the v1 count appears only as a labelled legacy
    column. ``netuid`` is validated up front (M1 path-traversal guard).
    """
    netuid = validate_netuid(netuid)
    out = Path(out) if out is not None else _reports_dir() / f"replay-sn{netuid}.html"
    hist, rows, alerts = _replay_history_data(netuid)
    return _render_replay_page(netuid, hist, rows, alerts, out)


def _render_replay_page(netuid: int, hist: list, rows: list, alerts: list,
                        out: Path) -> Path:
    """Render one replay page from precomputed history data (see
    ``_replay_history_data``); the batch builder shares the analysis."""
    name = (hist[-1].get("subnet_name") if hist else None) or ""
    title = f"SN{netuid} {name} — replay".strip()
    nav = ('<p><a href="index.html">← Subnet board</a> · '
           '<a href="replay-index.html">All replay pages</a></p>')

    if not hist:
        doc = (f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
               f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
               f"<title>{html.escape(title)}</title><style>{_CSS}</style></head><body>{nav}"
               f"<h1>{html.escape(title)}</h1>"
               f"<p>No cached snapshots for SN{netuid} yet — the snapshot cron has not "
               f"captured this subnet. Re-run the snapshot pipeline, then regenerate "
               f"this page.</p></body></html>")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc)
        return out

    epoch_rows = _per_epoch_rows(hist, rows)
    tempos = sorted({_tempo_of(r) for r in hist if _tempo_of(r)})
    tempo_txt = str(tempos[0]) if len(tempos) == 1 else (
        f"{tempos[0]}–{tempos[-1]} (changed mid-history)" if tempos else "unknown")
    epochs = [r["epoch"] for r in epoch_rows if r["epoch"] is not None]
    epoch_txt = (f"{epochs[0]}–{epochs[-1]}" if epochs else "unknown")

    def _largest_cell(r: dict) -> str:
        share = r["largest_cluster_stake_share"]
        flag = ' <span class="flag">⚠ &gt; κ 0.5</span>' if share > KAPPA else ""
        return f"{100 * share:.1f}%{flag}"

    trows = "\n".join(
        f"<tr><td>{r['epoch'] if r['epoch'] is not None else '—'}</td>"
        f"<td>{r['block']}</td><td>{html.escape(_fmt_ts(r['captured_at']))}</td>"
        f"<td>{r['voters']}</td><td><strong>{r['effective_voters']:.2f}</strong></td>"
        f"<td>{r['effective_soft']:.2f}</td><td>{r['effective_stake_only']:.2f}</td>"
        f"<td>{r['clusters']}</td><td>{_largest_cell(r)}</td>"
        f"<td>{r['pairs_ge_099']}/{r['pairs_total']}</td>"
        f"<td>{100 * r['top1_stake_share']:.1f}%</td>"
        f"<td>{r['copy_lag_signals']}</td><td>{r['copy_lag_v1_signals']}</td>"
        f"<td>{r['stale_voters_ge_1epoch']}</td></tr>"
        for r in epoch_rows)

    if len(hist) < 2:
        alerts_html = ("<p>Insufficient history — alerts need at least 2 snapshots; "
                       "this subnet has 1 cached snapshot so far.</p>")
    elif not alerts:
        alerts_html = ("<p>No alert transitions in this history — no ≥25% effective-voter "
                       "drop, no &gt;10pp largest-cluster jump, and no copy-lag v2 signal "
                       "fired between any two consecutive snapshots.</p>")
    else:
        arows = "\n".join(
            f"<tr><td>{a['epoch'] if a['epoch'] is not None else '—'}</td>"
            f"<td>{a['block']}</td><td>{html.escape(ALERT_LABELS.get(a['type'], a['type']))}</td>"
            f"<td>{html.escape(_alert_change_text(a))}</td>"
            f"<td>prev block {a['prev_block']}</td></tr>" for a in alerts)
        alerts_html = (f"<p>{len(alerts)} alert transition(s) across the full history "
                       f"(every consecutive-snapshot pair, not just the latest):</p>"
                       f"<table><tr><th>Epoch</th><th>Block</th><th>Alert</th>"
                       f"<th>Change</th><th>Baseline</th></tr>{arows}</table>")

    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{_CSS}</style></head><body>
{nav}
<h1>{html.escape(title)}</h1>
<p class="meta">{len(hist)} cached snapshots · blocks {hist[0].get('block')}–{hist[-1].get('block')} ·
first captured {html.escape(_fmt_ts(hist[0].get('captured_at')))} · last captured {html.escape(_fmt_ts(hist[-1].get('captured_at')))} ·
tempo {html.escape(tempo_txt)} blocks · epochs {html.escape(epoch_txt)}</p>
<p class="note">{html.escape(DISCLAIMER)}</p>
<h2>Decision-diversity timeline (one row per epoch)</h2>
<p>Latest snapshot per epoch. Effective voters: <strong>hard</strong> = stake-weighted
1/Σ(cluster stake share²) after collapsing validators whose weight vectors are
≥0.99 cosine-similar; <strong>soft</strong> = similarity-weighted variant;
<strong>stake-only</strong> = 1/Σ(voter stake share²) with no similarity collapse.
A largest-cluster share above κ&nbsp;=&nbsp;0.5 means one ≥0.99-similar group holds
a majority of voter stake.</p>
{_svg_chart(epoch_rows)}
<table><tr><th>Epoch</th><th>Block</th><th>Captured (UTC)</th><th>Voters</th>
<th>Eff. hard</th><th>Eff. soft</th><th>Eff. stake-only</th><th>Clusters</th>
<th>Largest cluster</th><th>Pairs ≥0.99</th><th>Top-1 stake</th><th>Copy-lag v2</th>
<th>Copy-lag v1 (legacy)</th><th>Stale ≥1 ep.</th></tr>
{trows}</table>
<h2 id="alerts">Alerts across the full history</h2>
{alerts_html}
<h2>How to read this</h2>
<p>Each row is one epoch of the subnet's life: how many validators set weights,
how many <em>independent</em> decisions those weights collapse to, and how
fresh the votes are. A falling effective-voter line means the subnet's
decision-making is concentrating — but read it as a <strong>similarity
signal, not an accusation</strong>: identical or near-identical weight vectors
can be legitimate (shared scoring models, owner defaults, public benchmarks),
and a stale voter may simply run a stable scoring model. Copy-lag v2 counts
flagged pairs from the epoch-indexed consensus-baseline detector: a follower
whose vector beats BOTH its own lagged vector and the lagged consensus by
more than its leave-one-out margin, over ≥3 consecutive epochs. The v1
column is the Legacy v1 detector (superseded — see v2): it compares only the
previous snapshot with no consensus baseline, so it detects convergence, not
copying — treat its flags as weak and v2 as authoritative. Stale counts voters that have not
updated weights for at least one full epoch (tempo blocks). Epochs, not
wall-clock, are the unit of time here because tempos differ per subnet.</p>
<p class="meta">Generated by Incentive Forensics from cached snapshots only
(<code>data/snapshots/sn{netuid}/</code>). Read-only, no wallet, $0.</p>
</body></html>"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    return out


def _subnet_summary(netuid: int) -> dict:
    """Snapshot count, latest effective voters, alert count, page name."""
    hist, rows, alerts = _replay_history_data(netuid)
    return _summary_from_data(netuid, hist, rows, alerts)


def build_replay_index(netuids=DEFAULT_NETUIDS, out: Path | None = None,
                       summaries: list[dict] | None = None) -> Path:
    """Index of every subnet's replay page: snapshots, latest effective voters,
    alert count over its full history, link to its page.

    Subnets with no cached snapshots are listed as no-data (no link); subnets
    with 1 snapshot link to a page that renders with an 'insufficient history'
    alerts note. ``summaries`` lets a batch driver pass precomputed
    ``_subnet_summary`` dicts so the full history is not re-analysed just to
    build the index. Every netuid is validated up front (M1 path-traversal
    guard); the alert counts are the v2-driven full-history totals.
    """
    netuids = [validate_netuid(n) for n in netuids]
    out = Path(out) if out is not None else _reports_dir() / "replay-index.html"
    if summaries is None:
        summaries = [_subnet_summary(n) for n in netuids]
    with_data = [s for s in summaries if s["snapshots"]]
    no_data = [s for s in summaries if not s["snapshots"]]
    # Most-collapsed first (same ordering idea as the main board), no-data last.
    with_data.sort(key=lambda s: (s["latest_effective"] if s["latest_effective"] is not None
                                  else 0, s["netuid"]))
    ordered = with_data + sorted(no_data, key=lambda s: s["netuid"])
    rows_html = []
    for s in ordered:
        if not s["snapshots"]:
            rows_html.append(
                f"<tr><td>SN{s['netuid']}</td><td>{html.escape(str(s['name']))}</td>"
                f"<td>0</td><td>—</td><td>—</td><td>No cached snapshots</td></tr>")
            continue
        alert_cell = (f"{s['alerts']}" if s["snapshots"] >= 2
                      else "0 (insufficient history)")
        rows_html.append(
            f"<tr><td>SN{s['netuid']}</td><td>{html.escape(str(s['name']))}</td>"
            f"<td>{s['snapshots']}</td><td><strong>{s['latest_effective']:.2f}</strong></td>"
            f"<td>{alert_cell}</td>"
            f"<td><a href=\"{html.escape(s['page'])}\">replay →</a></td></tr>")
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Incentive Forensics — Replay index</title><style>{_CSS}</style></head><body>
<p><a href="index.html">← Subnet board</a></p>
<h1>Replay index — decision-diversity over time</h1>
<p>One page per subnet: an epoch-indexed timeline of effective voters, clusters,
pairs ≥0.99, copy-lag and staleness, an inline chart, and every alert transition
across the full cached history. Alert counts below are the full-history totals
from <code>replay_alerts_full</code> (≥25% effective-voter drop, &gt;10pp
largest-cluster jump, copy-lag v2 signal), not just the latest snapshot pair.</p>
<p class="note">{html.escape(DISCLAIMER)}</p>
<table><tr><th>Subnet</th><th>Name</th><th>Snapshots</th><th>Latest eff. voters</th>
<th>Alerts in history</th><th>Replay page</th></tr>
{chr(10).join(rows_html)}</table>
<p class="meta">Generated by Incentive Forensics from cached snapshots only.
Read-only, no wallet, $0.</p>
</body></html>"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    return out


def build_all_replay(netuids=DEFAULT_NETUIDS, out_dir: Path | None = None) -> list[Path]:
    """Build every replay page + the index in ONE analysis pass per subnet.

    Each history is analysed once; the page and the index summary share the
    rows/alerts. Building pages then the index separately re-analyses every
    history a second time (~137s of a ~360s full regeneration, R5).
    Returns the written paths (pages in netuid order, index last).
    """
    out_dir = Path(out_dir) if out_dir is not None else _reports_dir()
    summaries, paths = [], []
    for n in netuids:
        hist, rows, alerts = _replay_history_data(n)
        paths.append(_render_replay_page(
            n, hist, rows, alerts, out_dir / f"replay-sn{n}.html"))
        summaries.append(_summary_from_data(n, hist, rows, alerts))
    paths.append(build_replay_index(netuids, out=out_dir / "replay-index.html",
                                    summaries=summaries))
    return paths


if __name__ == "__main__":
    import sys
    import time
    targets = [int(a) for a in sys.argv[1:]] or list(DEFAULT_NETUIDS)
    t0 = time.time()
    for p in build_all_replay(targets):
        print(p)
    print(f"{time.time() - t0:.1f}s for {len(targets)} subnets")
