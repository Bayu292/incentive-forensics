"""Shareable forensic report renderer (Markdown + standalone HTML)."""
from __future__ import annotations
import html, json, math, re
from .attack import collusion_stake_sweep, inject_copy_attack, inject_collusion_boost

DISCLAIMER = ("Signals, not accusations: identical or near-identical weight vectors can be "
              "legitimate (shared scoring models, owner defaults, public benchmarks). "
              "This report surfaces similarity evidence for subnet owners, validators and "
              "delegators to investigate — it does not allege wrongdoing.")

def _pct(x):
    """Share as '12.3%'; None / NaN / inf render as 'n/a', never crash."""
    if x is None: return "n/a"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if not math.isfinite(f): return "n/a"
    return f"{100*f:.1f}%"

def _fmt(x, ndigits=4):
    """Fixed-point float that never crashes on None/NaN/inf ('n/a') and never
    prints a nonzero value as 0.0000 (falls back to 6 decimals, e.g. a v2
    score of 0.00004 renders '0.000040', not '0.0000')."""
    if x is None: return "n/a"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if not math.isfinite(f): return "n/a"
    s = f"{f:.{ndigits}f}"
    if f != 0.0 and float(s) == 0.0:
        s = f"{f:.6f}"
    return s

def _one_line(s):
    """Strip newlines so a hostile/odd subnet name cannot inject markdown
    headings or break the HTML title (a '|' or newline in the name)."""
    return str(s or "").replace("\r", " ").replace("\n", " ")

def _sanitize_md_name(name):
    """Markdown-safe subnet name (M2): strip newlines AND Markdown
    metacharacters, so an operator-controlled subnet name cannot inject
    headings, links or table breaks into the published .md report (which,
    unlike .html/.json, is not gitignored). The Yuma ``diagnosis`` and
    ``mechanism_warning`` interpolations need no such treatment: both are
    code-generated from ints/floats only (yuma.py diagnosis branches,
    detectors.py mechanism warning), so the subnet name is the only
    attacker-influenced string in the Markdown output."""
    return re.sub(r"[\r\n#\[\]()<>|]", "", str(name or ""))

def verdict_line(a: dict) -> str:
    eff = a["effective"]
    if eff["voters"] <= 1: return "Single voter — no independent validation signal exists yet."
    ratio = eff["effective_voters"] / max(eff["voters"], 1)
    if ratio < 0.35: return "Decision diversity is LOW: stake-weighted effective voters are a fraction of nominal voters."
    if ratio < 0.65: return "Decision diversity is MODERATE: similarity clusters materially reduce independent voters."
    return "Decision diversity looks HEALTHY at the 0.99 similarity threshold."

def render_markdown(record: dict, a: dict) -> str:
    eff, stake, em = a["effective"], a["stake"], a["emission"]
    copy_atk = inject_copy_attack(record, 3)
    lines = [
        f"# Incentive Forensics — SN{a['netuid']} {_sanitize_md_name(a.get('subnet_name'))}".rstrip(),
        "",
        f"Block **{a['block']}** · captured {a['captured_at']} · tempo {a['tempo']} blocks · "
        f"{em['neurons']} neurons · {eff['voters']} weight-setting validators",
        "",
        f"> {DISCLAIMER}",
        "",
        "## Headline",
        "",
        f"- **{verdict_line(a)}**",
        f"- Effective independent voters (stake-weighted, 0.99 cluster collapse): "
        f"**{eff['effective_voters']:.2f}** of {eff['voters']} nominal "
        f"({eff['clusters']} clusters; largest cluster = {_pct(eff['largest_cluster_stake_share'])} of voter stake; "
        f"stake-only effective {eff.get('effective_stake_only', 0):.2f}, soft-similarity effective {eff.get('effective_soft', 0):.2f})",
        f"- Validator stake concentration: top-1 {_pct(stake['top1_share'])}, top-3 {_pct(stake['top3_share'])} "
        f"of {stake['total_stake']:,.0f} α staked by voters",
        f"- Pairwise weight-vector similarity: {a['pairs_ge_099']}/{a['pairs_total']} pairs ≥0.99 cosine, "
        f"{a.get('pairs_ge_09999', 0)}/{a['pairs_total']} ≥0.9999, {a.get('pairs_exact', 0)} exact-match; "
        f"{a.get('distinct_vectors', '?')} distinct vectors among {eff['voters']} voters",
        f"- Miner incentive concentration: top-1 {_pct(em['top1_share'])}, top-10 {_pct(em['top10_share'])}, "
        f"{em['zero_incentive']}/{em['neurons']} neurons at zero incentive",
    ]
    act = a.get("activity") or {}
    if act:
        inact = act.get("inactive_voters") or []
        lines.append(
            f"- Active voters: {act.get('active_voters', eff['voters'])} "
            f"(cutoff {act.get('cutoff_blocks', '?')} blocks at factor {act.get('activity_cutoff_factor_milli', '?')}‰ of tempo; all denominators "
            f"above are over active stake); {len(inact)} inactive voter(s) excluded"
            + (f" — uid {', '.join(str(i['uid']) for i in inact[:8])}, "
               f"{_pct(sum(i['stake_share_all_voters'] for i in inact))} of all voter stake, "
               "masked by chain" if inact else ""))
    ops = a.get("operators") or {}
    if ops.get("owner_voter_uids"):
        lines.append(
            f"- Owner is an active voter (uid {', '.join(map(str, ops['owner_voter_uids']))}, "
            f"{_pct(ops.get('owner_stake_share_active', 0))} of active stake): "
            "similarity to the owner may be owner defaults, not copying.")
    if ops.get("same_coldkey_groups"):
        lines.append(
            "- Same-operator hotkeys among active voters (one coldkey): "
            + "; ".join("uid " + ", ".join(map(str, g)) for g in ops["same_coldkey_groups"])
            + " — identical vectors within a group are one operator, not copying.")
    if a.get("mechanism_warning"):
        lines.append(f"- ⚠ {a['mechanism_warning']}")
    lines += [
        "",
        "## Similarity clusters (cosine ≥ 0.99)",
        "",
    ]
    if a["clusters_099"]:
        lines += ["| Members (uid) | Size | Stake share |", "|---|---|---|"]
        for c in a["clusters_099"]:
            tag = (" (incl. owner)" if c.get("includes_owner") else "") + \
                  (" (same coldkey)" if c.get("same_coldkey") else "")
            lines.append(f"| {', '.join(map(str, c['members']))}{tag} | {c['size']} | {_pct(c['stake_share'])} |")
    else:
        lines.append("No multi-validator cluster at ≥0.99 cosine in this snapshot.")
    lines += ["", "## Most similar validator pairs", "",
              "| A | B | Cosine | Support Jaccard |", "|---|---|---|---|"]
    for p in a["top_pairs"][:8]:
        lines.append(f"| {p['a']} | {p['b']} | {p['cosine']:.4f} | {p['jaccard']:.3f} |")
    stale = [s for s in a["staleness"] if (s["epochs_since_update"] or 0) >= 1]
    lines += ["", "## Staleness (weights not updated for ≥1 epoch)", ""]
    if stale:
        lines += ["| uid | Epochs stale | Stake |", "|---|---|---|"]
        for s in stale[:10]:
            ep = s['epochs_since_update']
            ep_s = f"{ep:.2f}" if ep < 1000 else f">{1000} (since block {s['last_update_block']})"
            lines.append(f"| {s['uid']} | {ep_s} | {s['stake']:,.0f} |")
    else:
        lines.append("All voters updated within the current epoch window.")
    if a["copy_lag"]:
        lines += ["", "## Copy-lag v1 (superseded — see v2)", "",
                  "Legacy v1 detector (superseded — see v2): compares only the previous snapshot, "
                  "with no consensus baseline — it detects convergence, not copying, so treat "
                  "flags as weak and v2 as authoritative. The consensus-baseline version is "
                  "Copy-lag v2 below (when run for this snapshot).", "",
                  "| uid | Matches previous vector of | Cosine | Own-prev cosine |", "|---|---|---|---|"]
        for c in a["copy_lag"]:
            lines.append(f"| {c['uid']} | {c['matches_prev_of']} | {c['cosine_to_leader_prev']:.4f} | {c['cosine_to_own_prev']:.4f} |")
    v2 = a.get("copy_lag_v2") or {}
    if v2 and not v2.get("error"):
        flagged = v2.get("flagged") or []
        margin = v2.get("margin")
        if margin is None:
            margin_txt = "margin n/a (no testable pairs in this history)"
        else:
            # Headline margin is the POOLED reference (max(0, p95), floored at 0);
            # each pair is judged against its own leave-one-out margin, shown
            # per row in the flagged table below.
            margin_txt = (f"margin {_fmt(margin, 6)} (pooled reference: max(0, 95th percentile) "
                          "of the subnet's own excess-similarity null, floored at 0; each pair "
                          "is judged against its own leave-one-out margin)")
        lines += ["", "## Copy-lag v2 (epoch-indexed, consensus-baseline)", "",
                  f"Lag {v2.get('lag_epochs', 1)} epoch(s), ≥{v2.get('min_epochs', 3)} consecutive epochs, "
                  f"{margin_txt}, "
                  f"TV ≤ {_fmt(v2.get('tv_max', 0.02), 2)}, tail cosine ≥ {_fmt(v2.get('tail_cos_min', 0.99), 2)}, "
                  "update-ordering enforced. "
                  f"Epochs used {v2.get('epochs_used', '?')}/{v2.get('epochs_available', '?')}, "
                  f"{v2.get('pairs_tested', '?')} pairs tested. "
                  "A shared-model validator matches the leader AND the consensus equally, so the "
                  "baseline subtraction clears it — only a follower beating BOTH by more than "
                  "its leave-one-out margin, and passing the TV / tail-cosine / ordering / "
                  "persistence gates, is flagged.", ""]
        if (v2.get("margin_calibration") or {}).get("saturated"):
            lines.append("Caution: this subnet is saturated (lagged-epoch pairwise cosines "
                         "≥ 0.99), so excess scores are noise-level and any flag is weak "
                         "evidence — read the score magnitude, not just the flag.")
            lines.append("")
        if flagged:
            lines += ["| Follower | Leader | Score | Margin | Epochs | Stake share |", "|---|---|---|---|---|---|"]
            for f in flagged:
                lines.append(f"| {f['follower_uid']} | {f['leader_uid']} | {_fmt(f.get('score'), 6)} | {_fmt(f.get('margin'), 6)} | {f.get('epochs_counted', '?')} | {_pct(f.get('follower_stake_share', 0))} |")
        elif (v2.get("pairs_tested") or 0) == 0:
            lines.append("No testable pairs — v2 could not run a test on this history"
                         + (f": {v2['reason']}" if v2.get("reason") else "."))
        else:
            lines.append("No pair passes all gates — no lagged-copying evidence in this history.")
        bt = v2.get("below_threshold") or []
        if bt:
            lines.append(f"{len(bt)} pair(s) pass the score but fail another gate "
                         "(TV / tail-cosine / ordering / persistence) — listed in the JSON, not flagged.")
    elif v2 and v2.get("error"):
        lines.append(f"\nCopy-lag v2 unavailable: {v2['error']}")
    else:
        lines.append("\nCopy-lag v2 not run for this snapshot (enable in CLI for the latest snapshot).")
    yuma = a.get("yuma") or {}
    if yuma and not yuma.get("error"):
        kappa = yuma.get("kappa")
        kappa = 0.5 if kappa is None else kappa
        lines += ["", "## Yuma validation (real consensus, median+clip)", "",
                  f"Recomputed Yuma (stake-weighted median at κ={kappa}, clip, "
                  f"rank, incentive) over {yuma.get('n_active_voters', '?')} active voters and compared "
                  f"against the snapshot's stored on-chain consensus/incentive fields: "
                  f"TV(consensus) **{_fmt(yuma.get('tv_consensus'), 4)}**, TV(incentive) **{_fmt(yuma.get('tv_incentive'), 4)}**, "
                  f"{_pct(yuma.get('frac_within_0.01_incentive', 0))} of miners within 0.01. "
                  "TV(incentive) < 0.01 means the recomputed epoch reproduces chain consensus. "
                  f"Bar (TV incentive < 0.01): **{'PASS' if yuma.get('passes_bar_tv_incentive_lt_0.01') else 'FAIL'}**.", ""]
        if yuma.get("diagnosis"):
            lines.append(f"Note: {yuma['diagnosis']}")
    elif yuma and yuma.get("error"):
        lines.append(f"\nYuma validation unavailable: {yuma['error']}")
    lines += ["", "## Attack injection on this snapshot (consensus proxy)", "",
              "Proxy = stake-weighted mean weight vector. Real Yuma uses stake-weighted-median "
              "clipping (kappa) + bonds, so this proxy OVERSTATES small-bloc collusion impact — "
              "but it is an upper bound ONLY while colluder stake is below κ: above κ the "
              "median flips to the colluders' target and real Yuma can move MORE than the "
              "proxy. Treat the proxy as a below-κ upper bound, not a Yuma simulation.", ""]
    if "error" not in copy_atk:
        lines.append(f"- **Copy attack:** {copy_atk['scenario']} "
                     f"(copiers = {_pct(copy_atk['copier_stake_share'])} of voter stake) → "
                     f"proxy-mean cosine before/after **{copy_atk['consensus_cosine_before_after']:.4f}**; "
                     f"biggest miner-share movers: " +
                     ", ".join(f"uid {m} {d:+.4f}" for m, d in copy_atk["biggest_movers"][:5]))
        top_miner = copy_atk["top_before"][0][0] if copy_atk["top_before"] else 0
        boost = inject_collusion_boost(record, int(top_miner), 3)
        lines.append(f"- **Collusion boost:** {boost['scenario']} "
                     f"(colluders = {_pct(boost['colluder_stake_share'])} of voter stake) → "
                     f"target proxy-mean share {boost['proxy_target_share_before']:.4f} → {boost['proxy_target_share_after']:.4f}")
        from .attack import inject_collusion_boost_yuma
        boost_y = inject_collusion_boost_yuma(record, int(top_miner), 3)
        if "error" not in boost_y:
            lines.append(f"- **Collusion boost, real Yuma (median+clip, κ={boost_y.get('kappa', 0.5)}):** {boost_y['scenario']} "
                         f"(colluders = {_pct(boost_y['colluder_stake_share'])} of voter stake) → "
                         f"target incentive share {_fmt(boost_y['yuma_target_share_before'], 4)} → {_fmt(boost_y['yuma_target_share_after'], 4)}. "
                         "Yuma here runs over active voters only while the proxy mean above runs over "
                         f"all voters (zombie stake {_pct(boost_y.get('zombie_stake_share', 0))}), so the two "
                         "lines differ in rule AND voter set. For this already-supported top miner the "
                         "Yuma move is damped, not zero — median+clip zeroes the move only for a target "
                         "nobody supports, until colluders reach κ of active stake; the proxy line "
                         "above is an upper bound only while colluder stake is below κ.")
        else:
            lines.append(f"- **Collusion boost, real Yuma:** unavailable ({boost_y['error']})")
        sweep = collusion_stake_sweep(record, int(top_miner))
        lines += ["", "### Collusion stake sweep (smallest-first, top-miner target)", "",
                  "Greedy smallest-active-first colluders accumulated to each target share of "
                  "ACTIVE stake; target-miner share under the proxy mean vs real Yuma. "
                  "Below κ the proxy overstates (Yuma damped or zero); above κ Yuma can exceed "
                  "the proxy — the crossing row is where the proxy stops being an upper bound.", "",
                  "| Target share | Achieved (active) | Colluders | Proxy move | Yuma move |",
                  "|---|---|---|---|---|"]
        for r in sweep["rows"]:
            lines.append(f"| {_pct(r['target_share'])} | {_pct(r['achieved_share_active'])} | "
                         f"{r['n_colluders']} | {_fmt(r['proxy_move'], 4)} | {_fmt(r['yuma_move'], 4)} |")
        if any(r["yuma_move"] > r["proxy_move"] for r in sweep["rows"]):
            lines.append("")
            lines.append("Yuma exceeds the proxy on at least one row above κ — on those rows "
                         "the proxy is NOT an upper bound.")
    lines += ["", "---",
              "Generated by Incentive Forensics (read-only, no wallet). "
              "Data: Taoswap public API metagraph/weights. Verify any voter against raw chain "
              "storage with `forensics.chain.verify_voter` (SubtensorModule.Weights)."]
    return "\n".join(lines) + "\n"

def render_html(record: dict, a: dict) -> str:
    eff, stake, em = a["effective"], a["stake"], a["emission"]
    title = html.escape(f"Incentive Forensics — SN{a['netuid']} {_one_line(a.get('subnet_name') or '')}")
    cluster_rows = "".join(
        f"<tr><td>{', '.join(map(str,c['members']))}</td><td>{c['size']}</td><td>{_pct(c['stake_share'])}</td></tr>"
        for c in a["clusters_099"]) or "<tr><td colspan=3>No multi-validator cluster at ≥0.99</td></tr>"
    pair_rows = "".join(
        f"<tr><td>{p['a']}</td><td>{p['b']}</td><td>{p['cosine']:.4f}</td><td>{p['jaccard']:.3f}</td></tr>"
        for p in a["top_pairs"][:8])
    atk = inject_copy_attack(record, 3)
    atk_html = ""
    if "error" not in atk:
        atk_html = (f"<p><strong>Copy attack:</strong> {html.escape(atk['scenario'])} "
                    f"({_pct(atk['copier_stake_share'])} of voter stake) → proxy-mean cosine "
                    f"<strong>{atk['consensus_cosine_before_after']:.4f}</strong></p>")
        top_miner = atk["top_before"][0][0] if atk["top_before"] else 0
        sweep = collusion_stake_sweep(record, int(top_miner))
        sweep_txt = "; ".join(
            f"{_pct(r['target_share'])} target (achieved {_pct(r['achieved_share_active'])}, "
            f"{r['n_colluders']} colluders): proxy {_fmt(r['proxy_move'], 4)}, "
            f"Yuma {_fmt(r['yuma_move'], 4)}" for r in sweep["rows"])
        atk_html += (f"<p><strong>Collusion stake sweep</strong> (smallest-first, top-miner "
                     f"target): {html.escape(sweep_txt)}. The proxy is an upper bound only "
                     f"while colluder stake is below κ — above κ Yuma can exceed it.</p>")
    y = a.get("yuma") or {}
    if y and not y.get("error"):
        yuma_html = (f"TV(consensus) {_fmt(y.get('tv_consensus'), 4)}, TV(incentive) "
                     f"{_fmt(y.get('tv_incentive'), 4)} — "
                     f"{'PASS' if y.get('passes_bar_tv_incentive_lt_0.01') else 'FAIL'} "
                     "(bar: TV incentive &lt; 0.01)")
    else:
        yuma_html = "unavailable"
    v2 = a.get("copy_lag_v2") or {}
    if v2 and not v2.get("error"):
        flagged = v2.get("flagged") or []
        if (v2.get("pairs_tested") or 0) == 0:
            v2_html = ("not testable on this history"
                       + (f" ({html.escape(str(v2['reason']))})" if v2.get("reason") else ""))
        else:
            v2_html = (f"{len(flagged)} pair(s) flagged over "
                       f"{v2.get('epochs_used', '?')}/{v2.get('epochs_available', '?')} epochs"
                       + (f": " + ", ".join(f"uid {f['follower_uid']}←{f['leader_uid']} "
                                            f"(score {_fmt(f.get('score'), 6)}, margin {_fmt(f.get('margin'), 6)})" for f in flagged[:5]) if flagged else
                          " — no lagged-copying evidence"))
            if (v2.get("margin_calibration") or {}).get("saturated"):
                v2_html += " — saturated subnet, flags are weak evidence"
    elif v2 and v2.get("error"):
        v2_html = f"unavailable ({html.escape(str(v2['error']))})"
    else:
        v2_html = "not run for this snapshot (enable in CLI for the latest snapshot)"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;line-height:1.55;color:#111}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ddd;padding:.4rem .6rem;text-align:left}}
th{{background:#f4f4f5}}.note{{background:#fffbeb;border:1px solid #f59e0b;padding:.8rem 1rem;border-radius:8px}}
.big{{font-size:2.2rem;font-weight:700}}</style></head><body>
<h1>{title}</h1>
<p>Block <strong>{a['block']}</strong> · {html.escape(str(a['captured_at']))} · tempo {a['tempo']} ·
{em['neurons']} neurons · {eff['voters']} weight-setting validators</p>
<p class="note">{html.escape(DISCLAIMER)}</p>
<p class="big">{eff['effective_voters']:.2f} effective voters <span style="font-size:1rem">of {eff['voters']} nominal</span></p>
<p>{html.escape(verdict_line(a))}</p>
<ul><li>Similarity pairs ≥0.99 cosine: {a['pairs_ge_099']}/{a['pairs_total']}</li>
<li>Validator stake: top-1 {_pct(stake['top1_share'])}, top-3 {_pct(stake['top3_share'])}</li>
<li>Miner incentive: top-1 {_pct(em['top1_share'])}, top-10 {_pct(em['top10_share'])},
{em['zero_incentive']}/{em['neurons']} at zero</li>
<li>Yuma validation (median+clip vs stored on-chain fields): {yuma_html}</li>
<li>Copy-lag v2 (epoch-indexed, consensus-baseline): {v2_html}</li></ul>
<h2>Similarity clusters (≥0.99)</h2>
<table><tr><th>Members (uid)</th><th>Size</th><th>Stake share</th></tr>{cluster_rows}</table>
<h2>Most similar pairs</h2>
<table><tr><th>A</th><th>B</th><th>Cosine</th><th>Jaccard</th></tr>{pair_rows}</table>
<h2>Attack injection (consensus proxy)</h2>{atk_html}
<p>Generated by Incentive Forensics (read-only, no wallet). Data: Taoswap public API;
weights verifiable against subtensor storage <code>SubtensorModule.Weights</code>.</p>
</body></html>"""

def analysis_json(record: dict, a: dict) -> str:
    atk = inject_copy_attack(record, 3)
    sweep = None
    if "error" not in atk and atk.get("top_before"):
        sweep = collusion_stake_sweep(record, int(atk["top_before"][0][0]))
    return json.dumps({"analysis": a, "copy_attack": atk,
                       "collusion_stake_sweep": sweep}, indent=2, default=str)
