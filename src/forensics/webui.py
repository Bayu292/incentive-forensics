"""Static demo UI generator: one self-contained HTML file from cached analyses.
Judges hit cached data only — zero live API calls, cannot be rate-limited."""
from __future__ import annotations
import html, json
from pathlib import Path
from .snapshot import load_snapshots, DEFAULT_NETUIDS
from .detectors import analyze_snapshot
from .report import DISCLAIMER, verdict_line

def build_index(netuids=DEFAULT_NETUIDS, out: Path | None = None) -> Path:
    cards = []
    for n in netuids:
        hist = load_snapshots(n)
        if not hist: continue
        rec, a = hist[-1], analyze_snapshot(hist[-1], hist)
        eff = a["effective"]
        cards.append({
            "netuid": n, "name": a.get("subnet_name"), "block": a["block"],
            "voters": eff["voters"], "effective": round(eff["effective_voters"], 2),
            "clusters": eff["clusters"], "pairs99": f"{a['pairs_ge_099']}/{a['pairs_total']}",
            "top1stake": round(100 * a["stake"]["top1_share"], 1),
            "verdict": verdict_line(a),
            "snapshots": len(hist),
        })
    cards.sort(key=lambda c: c["effective"] / max(c["voters"], 1))
    rows = "\n".join(
        f"<tr><td>SN{c['netuid']}</td><td>{html.escape(str(c['name']))}</td>"
        f"<td>{c['voters']}</td><td><strong>{c['effective']}</strong></td>"
        f"<td>{c['clusters']}</td><td>{c['pairs99']}</td><td>{c['top1stake']}%</td>"
        f"<td>{c['snapshots']}</td><td>{html.escape(c['verdict'])}</td>"
        f"<td><a href=\"replay-sn{c['netuid']}.html\">replay →</a></td></tr>" for c in cards)
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Incentive Forensics — Bittensor validator weight-copying, collusion &amp; staleness</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1rem;line-height:1.55;color:#111}}
table{{border-collapse:collapse;width:100%;font-size:.92rem}}th,td{{border:1px solid #ddd;padding:.45rem .6rem;text-align:left}}
th{{background:#f4f4f5}}.note{{background:#fffbeb;border:1px solid #f59e0b;padding:.8rem 1rem;border-radius:8px}}
code{{background:#f4f4f5;padding:.1rem .3rem;border-radius:4px}}</style></head><body>
<h1>Incentive Forensics</h1>
<p>Paste a netuid, get a forensic report on validator <strong>weight-copying, collusion and
staleness</strong> replayed over historical metagraph snapshots — with attack injection on real
mainnet data and every weight vector verifiable against raw on-chain storage.</p>
<p class="note">{html.escape(DISCLAIMER)}</p>
<h2>Subnet decision-diversity board (cached snapshots)</h2>
<table><tr><th>Subnet</th><th>Name</th><th>Voters</th><th>Effective voters</th><th>Clusters ≥0.99</th>
<th>Pairs ≥0.99</th><th>Top-1 stake</th><th>Snapshots</th><th>Signal</th><th>Replay</th></tr>
{rows}</table>
<p><a href="replay-index.html">Replay timelines for all subnets (epoch charts + full-history alerts) →</a></p>
<p>Effective voters = stake-weighted 1/Σ(cluster stake share²) after collapsing validators whose
weight vectors are ≥0.99 cosine-similar. A subnet with 14 voters and 1.00 effective voters has
one independent decision, however it is labelled.</p>
<p>CLI: <code>python -m forensics.cli report 64</code> · Read-only, no wallet, $0.
Data: Taoswap public API, cross-checked on subtensor storage <code>SubtensorModule.Weights</code>.</p>
</body></html>"""
    out = out or Path(__file__).resolve().parents[2] / "reports" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    return out

if __name__ == "__main__":
    print(build_index())
