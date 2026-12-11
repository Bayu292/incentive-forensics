# Lane 09 — Web UI Design: Incentive Forensics (Track 2)

Status: design spec only (no code). Grounded in the 12 core reports currently in
`build/reports/*.json` (blocks ~9,676,254–9,676,314, captured 2026-12-08 ~08:53 UTC).
All example numbers below are copied from those files.

## 0. Design thesis

One screen, one question, answered in 5 seconds:

> **"How many independent voters does this subnet really have?"**

Everything else on the page is evidence for that headline: the similarity heatmap
shows *why* voters collapse into clusters, the cluster table shows *who* holds the
stake, the staleness strip shows *how fresh* each vote is, and the attack sliders
show *what would break* if copying/collusion increased. The page must never read as
an accusation — carry the reports' own framing verbatim near the top:

> Signals, not accusations: identical or near-identical weight vectors can be
> legitimate (shared scoring models, owner defaults, public benchmarks).

Why this matters for judging: the current data is already dramatic without
embellishment. Across the 12 cached subnets, stake-weighted effective voters are
1.00–1.28 regardless of nominal count (SN64 Chutes: 14 voters, 91/91 pairs ≥0.99
cosine, effective = 1.00; SN8 Vanta: 17 voters → 1.04; best case SN18 Zeus:
11 → 1.28). The UI's job is to make that collapse *visible and explorable*, not to
add more metrics.

### Hard constraints honoured

- **$0 static hosting** (GitHub Pages / Cloudflare Pages / Surge): one HTML file,
  one JS bundle, pre-generated JSON data files. No server, no database, no API keys
  in the browser, no build-time secrets.
- **Judges never hit a rate limit**: the browser makes **zero** calls to Taoswap,
  subtensor RPC, or any live API. All data is baked in at publish time by the
  existing Python pipeline. A judge can reload 1,000 times; the only cost is CDN
  cache hits. This also means the demo works offline / on conference wifi after
  first load, and every judge sees identical, citable numbers pinned to a block.
- **Read-only, no wallet**: no connect button anywhere. State that explicitly in
  the footer ("read-only · no wallet · no sign-up") — it is a trust feature.

## 1. Information architecture

Single-page app, hash routing (static hosts need no rewrite rules):

```
#/                      → landing: paste-netuid + cached subnet grid
#/sn/8                  → latest cached report for SN8 (redirects to pinned block)
#/sn/8/b/9676264        → pinned, shareable report (canonical)
#/sn/8/b/9676264?atk=copy:3,collude:3:117&thr=0.99   → same + slider state
#/method                → methodology / limitations (also linked from footer)
```

Hash routing is deliberate: it works identically on GitHub Pages, Surge, and a
local `file://` open during judging if the network dies. (Trade-off: no per-report
OG cards from hash URLs — see §9 for the pre-rendered stub workaround.)

## 2. Wireframe — landing / paste-netuid flow

```
┌──────────────────────────────────────────────────────────────────────┐
│  INCENTIVE FORENSICS            read-only · no wallet    [Method]    │
│  How many independent voters does a Bittensor subnet really have?    │
│                                                                      │
│   ┌──────────────────────────────────────────────┐  ┌─────────────┐  │
│   │  Paste a netuid…  e.g. 8, SN8, or a URL     │  │  Inspect →  │  │
│   └──────────────────────────────────────────────┘  └─────────────┘  │
│   Cached snapshots (block 9,676,254–9,676,314 · 2026-12-08 08:53Z)  │
│                                                                      │
│   ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐        │
│   │ SN64 Chutes│ │ SN8 Vanta  │ │ SN18 Zeus  │ │ SN3 Teutonic│       │
│   │ 14 → 1.00  │ │ 17 → 1.04  │ │ 11 → 1.28  │ │ 1 voter ⚠  │        │
│   │ eff. voters│ │ eff. voters│ │ eff. voters│ │ single-voter│       │
│   │ 91/91 pairs│ │ 56/136 ≥.99│ │ 7/55 ≥.99  │ │ subnet     │       │
│   │ ≥0.99      │ │            │ │            │ │            │       │
│   └────────────┘ └────────────┘ └────────────┘ └────────────┘        │
│   … 12 cards, sorted by effective/nominal ratio ascending …          │
│                                                                      │
│  Signals, not accusations…  ·  Data: Taoswap metagraph/weights,      │
│  block cross-checked on subtensor RPC · Methodology & limits →       │
└──────────────────────────────────────────────────────────────────────┘
```

### Paste-netuid flow (detailed)

1. **One forgiving input.** Accept `8`, `SN8`, `sn 8`, and pasted URLs containing
   a netuid (extract the integer). Autocomplete dropdown from the cached index
   (`index.json`: netuid, name, block, voters, effective_voters) — typing `van`
   suggests "SN8 · Vanta". Full keyboard support: ↑/↓ + Enter, Esc closes.
2. **Cached → instant.** Enter navigates to `#/sn/<id>/b/<block>`. Data file is
   already on the CDN; typical load is one small JSON fetch (current reports are
   1.2–9.4 KB; v2 contract with matrix+vectors estimated 30–80 KB, gzipped less).
3. **Not cached → honest dead-end, never a fake spinner.** Because judges must not
   hit live APIs, an uncached netuid shows:
   > SN42 isn't in the cached snapshot set yet (12 subnets, block ~9,676,3xx).
   > Snapshots refresh on a schedule — or run it yourself:
   > `python -m forensics.cli --netuid 42`  [Copy]
   > Closest cached: SN41 Almanac · SN51 lium.io
   This turns a limitation into a reproducibility feature and advertises the CLI.
   **Never** silently fetch live data from the browser as a fallback — that
   reintroduces rate limits, CORS failures, and non-reproducible numbers mid-demo.
4. **Cards are the real entry point.** Most judges won't type; they click the most
   dramatic card. Sort ascending by effective/nominal so SN64/SN9/SN22 (all pairs
   ≥0.99) sit top-left. Each card: `nominal → effective`, pairs ≥0.99 fraction,
   largest-cluster stake share. Degenerate SN3 (1 voter) gets a distinct
   "single-voter subnet" card style, not a misleading perfect score.
5. **Freshness stamp everywhere.** "Cached snapshot · block 9,676,264 · captured
   2026-12-08 08:53 UTC" on landing and every report. Stale-by-design must look
   intentional and citable, not broken.

## 3. Wireframe — report page (desktop)

```
┌──────────────────────────────────────────────────────────────────────┐
│ ← All subnets        INCENTIVE FORENSICS            [Copy link] [↓JSON]│
│ SN8 · Vanta                    block 9,676,264 · 2026-12-08 08:53 UTC│
│ tempo 360 · 256 neurons · 17 weight-setting validators               │
│ ⚠ Signals, not accusations… (one line, expandable)                   │
├───────────────────────────────┬──────────────────────────────────────┤
│  EFFECTIVE VOTERS             │  WHY: PAIRWISE SIMILARITY            │
│                               │  threshold [0.90 ───●─ 1.00] 0.99    │
│        ╭───────────╮          │   uid→ 1  12 27 31 96 … 175 222      │
│      ╱   1.04      ╲          │   1    ██ ██ ██ ██ ██    ░░ ░░       │
│     │  of 17 nominal │        │   12   ██ ██ ██ ██ ██    ░░ ░░       │
│      ╲  6 clusters  ╱         │   27   ██ ██ ██ ██ ██    ░░ ░░       │
│        ╰───────────╯          │   …  (canvas heatmap, stake-ordered) │
│  largest cluster = 98.2%      │   175  ░░ ░░ ░░ ░░ ░░    ██ ██       │
│  of voter stake               │   222  ░░ ░░ ░░ ░░ ░░    ██ ██       │
│  top-1 47.1% · top-3 87.6%    │  56/136 pairs ≥0.99 · 78/136 ≥0.95   │
│  stake HHI 0.325              │  hover a cell → pair detail          │
├───────────────────────────────┴──────────────────────────────────────┤
│  CLUSTERS @ cosine ≥ 0.99                                            │
│  #  Members (uid)                        Size  Stake share           │
│  1  [1][12][27][31][96][111][114]…       11   ████████████ 98.2%   │
│  2  [175][222]                             2   ▏ 1.3%               │
│  3–6  singletons [19] [2] [170] [229]     1 ea  <0.5% each          │
├──────────────────────────────────────────────────────────────────────┤
│  STALENESS — epochs since last weight update (log scale)             │
│  uid 19  ●················································ 21,628 ep │
│  uid 2   ●···············································  21,060 ep │
│  uid 229 ●··············································· 19,973 ep │
│  uid 175        ●                                          9.6 ep    │
│  uid 1     ●  (fresh)                                      0.44 ep   │
│        └────┬────────┬────────┬────────┬────────┬──→ epochs (log)    │
│           0.1        1 ⚠      10      100     10,000                 │
│  6/17 voters stale ≥1 epoch · bubble size = stake                    │
├──────────────────────────────────────────────────────────────────────┤
│  ATTACK INJECTION — what breaks if copying increases?                │
│  Consensus proxy = stake-weighted mean vector (simplification of     │
│  Yuma: no clipping/bonds — directional, not exact).                  │
│                                                                      │
│  Copy attack     copiers (smallest first)  [0 ──●────── 16]  3       │
│                  leader uid [1 ▾]                                    │
│  Collusion boost colluders                 [0 ──●────── 17]  3       │
│                  target miner uid [117 ▾]                            │
│                                                                      │
│  consensus cosine before/after   1.0000   copier stake 0.0%          │
│  target share  71.17% → 71.17%                                       │
│  biggest movers  uid 117 +0.0006pp ▏  uid 19 −0.0004pp ▏ …           │
│  [Reset to report defaults]        state encoded in URL — share it   │
├──────────────────────────────────────────────────────────────────────┤
│  Miner incentive: top-1 71.7% · top-10 100.0% · 235/256 zero        │
│  Provenance: Taoswap public API · block cross-checked subtensor RPC  │
│  snapshot sha256:0a3f8a26d2f4 · [Download .md] [Download .json]      │
└──────────────────────────────────────────────────────────────────────┘
```

Mobile (<720px): single column in the same order — gauge, heatmap (full-width,
tap = tooltip), clusters, staleness, attack. Sliders get ≥44px touch targets.
The headline gauge must be above the fold on a phone; that is the screenshot
judges will share.

## 4. Component list

| # | Component | Data fields (current JSON) | Notes |
|---|---|---|---|
| 1 | `NetuidInput` | `index.json` (new, derived) | Forgiving parse, autocomplete, not-cached state (§2) |
| 2 | `SubnetCardGrid` | per-report `effective`, `pairs_ge_099/pairs_total` | Sorted by eff/nominal; SN3 special-cased |
| 3 | `ReportHeader` | `netuid, subnet_name, block, captured_at, tempo, emission.neurons, stake.voters` | Freshness stamp + copy-link + downloads |
| 4 | `DisclaimerBanner` | static copy | "Signals, not accusations…" collapsible |
| 5 | `EffectiveVotersGauge` | `effective.{voters,clusters,effective_voters,largest_cluster_stake_share}`, `stake.{top1_share,top3_share,hhi}` | §5 |
| 6 | `SimilarityHeatmap` | **needs v2**: full cosine matrix (§10) | Canvas; threshold slider re-clusters client-side |
| 7 | `PairTooltip` | matrix cell + `top_pairs[]` shape `{a,b,cosine,jaccard,stake_a,stake_b}` | Jaccard matters: SN8 uid1↔143 cosine 1.000 but Jaccard 0.208 |
| 8 | `ClusterTable` | `clusters_099[]` + **v2**: singleton clusters | §7 |
| 9 | `StalenessStrip` | `staleness[] {uid,hotkey,stake,epochs_since_update,last_update_block}` | Log scale (§8) |
| 10 | `AttackPanel` | `copy_attack{}` defaults + **v2**: sparse voter vectors | Client-side recompute (§9) |
| 11 | `MoversChart` | `copy_attack.biggest_movers`, `top_before/after` | Diverging bars, pp units |
| 12 | `ShareBar` | route + slider state | Copy URL, download JSON/MD |
| 13 | `ProvenanceFooter` | `captured_at`, manifest `sha256_12` | Source + proxy limitation + method link |
| 14 | `MethodPage` | static | Formulas, thresholds, what similarity can/can't prove |

Rendering approach: **vanilla JS + canvas, zero runtime dependencies** (or Preact
if the team prefers components — but no React-sized bundle, no chart library).
Heatmap and staleness are canvas/SVG hand-rolled; everything else is DOM. Budget:
<150 KB gzipped total excluding data. Dark forensic theme (near-black background,
one accent for "collapsed/similar", one for "independent/fresh"), monospace
numerals, no stock imagery. Colour is never the only encoding: every coloured
element also carries its number as text (accessibility + screenshot legibility).

## 5. Headline gauge — effective voters

- **Form**: semicircular gauge or, better, a "collapse bar": 17 tick marks
  (nominal voters) visually merging into 1.04 filled segments. The collapse
  metaphor teaches the metric; a speedometer doesn't. Big number centre:
  `1.04` with `of 17 nominal voters · 6 clusters` beneath.
- **Scale honesty**: gauge arc maps `effective / nominal` (SN8: 6.1%), but the
  printed number is the absolute effective count — both, always, so a subnet with
  2 voters → 1.0 doesn't look identical to 17 → 1.04.
- **Bands** (labelled, not just coloured): ratio <10% "decision diversity: very
  low", 10–33% "low", 33–66% "moderate", >66% "high". All 12 current subnets land
  in "very low"/"low" (best: SN18 1.28/11 = 11.6%) — the band labels must still
  be defined so the tool doesn't look rigged to always alarm.
- **Degenerate case**: nominal = 1 (SN3 Teutonic) → no gauge. Show
  "Single weight-setting validator — effective-voter metric not applicable"
  with stake/emission facts instead. A 1.00/1 gauge reading "100% diverse"
  would be the single most misleading pixel on the site.
- **Supporting stats** under gauge: largest-cluster stake share (98.2%),
  top-1/top-3 stake share, stake HHI — from `stake`/`effective` as-is.
- **Threshold sensitivity**: when the heatmap threshold slider moves (§6), the
  gauge recomputes live from the matrix and shows "at ≥0.95: 1.01 of 17".
  Default stays 0.99 to match the published report; a "report default" reset
  chip appears whenever state diverges from the pinned report.

## 6. Similarity heatmap

- **Ordering is the insight**: order rows/columns by cluster, then stake
  descending — identical voters form a solid block in the top-left (SN8: the
  11-member cluster), singletons trail off. Alphabetical/uid order would hide it.
  Cluster boundary brackets on both axes, labelled with cluster # matching the
  cluster table.
- **Colour scale truncated and labelled**: map 0.80→1.00 (below 0.80 = background).
  A 0→1 scale would render everything ≥0.95 the same colour and waste the chart;
  the axis legend must state the truncation explicitly. Diagonal rendered neutral
  (self-similarity is not evidence).
- **Threshold slider (0.90–1.00, default 0.99)**: cells below threshold dim;
  clusters, gauge, and cluster table recompute client-side from the matrix.
  This is the "try to make the finding go away" interaction — lowering to 0.90
  on SN64 changes nothing (91/91 ≥0.99), which is itself the demonstration.
- **Hover/tap tooltip**: `uid 1 ↔ uid 27 · cosine 1.0000 · support Jaccard 1.000 ·
  stake 1,756,457 α vs 416,782 α`. Jaccard is essential context (cosine 1.0 with
  Jaccard 0.208, as in SN8 1↔143, is a different story than identical support).
- **Scale limits**: canvas rendering; 64 voters = 4,096 cells is fine. Axis labels
  show uid + stake-share %; beyond ~32 voters, label every other tick and rely on
  tooltip. Provide a "table view" toggle (top-pairs table from `top_pairs[]`)
  for screen readers and copy-paste.
- **Data gap (blocking)**: current JSON has only `top_pairs` (≤10) + pair counts.
  A heatmap needs the **full matrix**. See v2 contract, §10.

## 7. Cluster table

- Columns: cluster #, member uid chips, size, stake (α), stake-share bar + %.
  Sorted by stake share descending. Member chip hover → that validator's stake,
  epochs stale, truncated hotkey (`5FeNwZ…UZmo`); click chip → highlights its
  heatmap row/column (cross-highlighting is cheap and makes the page feel like
  one instrument, not five charts).
- **Singletons must be listed.** Current `clusters_099` contains only multi-member
  clusters (SN8: 2 rows) while `effective.clusters` = 6 — the other 4 are
  singletons (uids 19, 2, 170, 229) and are exactly the "independent" voters the
  headline counts. Omitting them makes 6 unverifiable. v2 export includes all
  clusters, or the UI derives singletons as voters ∉ any listed cluster (needs
  the full voter uid list — also v2).
- Re-sorts/recomputes with the threshold slider, in lockstep with gauge+heatmap.

## 8. Staleness timeline

Two layers, honest about what one snapshot can show:

1. **Now (single snapshot) — staleness strip plot.** One row per voter, dot at
   `epochs_since_update` on a **log axis** (mandatory: SN8 spans 0.21 → 21,628
   epochs; SN1 max is 72,078). Vertical marker at 1 epoch ("hasn't updated this
   tempo"); right of it = stale zone shading. Bubble size ∝ stake, because
   uid 229 stale 19,973 epochs with 17,420 α matters more than uid 19 stale
   21,628 epochs with 12 α. Tooltip: uid, hotkey (truncated), stake,
   `last_update_block`, blocks since update. Headline stat: "6/17 voters stale
   ≥1 epoch" (SN8) — computed from `staleness[]`, which already lists all voters.
   Fresh voters (<1 epoch) collapse into a compact "fresh" group if rows overflow.
2. **Later (multi-snapshot) — true timeline.** As the snapshot cron accumulates
   history (`data/manifest.jsonl` already records netuid/block/file/sha per
   capture), add per-subnet sparklines: effective voters, pairs ≥0.99, stale
   count over block height; and populate `copy_lag` (currently `[]` in all 12
   reports — needs ≥2 snapshots per subnet). Until then, show an explicit
   "history collecting since block 9,676,254 — timeline unlocks with the next
   snapshots" placeholder rather than a fabricated flat line. Judges reward
   honest empty states; a fake timeline is a credibility risk.

## 9. Attack-injection sliders

Faithful to `src/forensics/attack.py` — same two scenarios, same consensus proxy,
now explorable instead of fixed at "3 smallest":

- **Copy attack**: slider `copiers` 0 → (voters−1), default 3; leader dropdown
  (default largest-stake, SN8 uid 1); copier selection fixed "smallest-stake
  first" (matches `inject_copy_attack`), labelled as such.
- **Collusion boost**: slider `colluders` 0 → voters, default 3; target miner
  dropdown (default current top miner, SN8 uid 117 at 71.17% consensus share).
- **Outputs, updating live**: consensus cosine before/after, copier/colluder
  stake share %, target share before → after, biggest-movers diverging bars
  (percentage points, signed), top-10 miner shares before/after (two mini
  columns, movers highlighted).
- **The SN8 story the sliders tell**: at default 3 copiers, nothing moves
  (copier stake 0.0%, cosine 1.0000) — because the subnet is *already* collapsed.
  Dragging copiers to 16 still barely moves consensus. That non-result **is**
  the finding, and the panel copy should say so: "When effective voters ≈ 1,
  a copy attack has nothing left to capture." On SN18 (eff. 1.28, largest
  cluster 88.1%) the sliders move numbers visibly — recommend SN18 as the
  second demo click.
- **Implementation**: port `consensus_proxy` + both injectors to ~60 lines of JS;
  sparse vectors make each recompute trivial (<1 ms at these sizes; debounce
  slider input anyway). Parity test: JS at defaults must reproduce the Python
  `copy_attack` block exactly (SN8: cosine 1.0, movers uid 117 +6e-06 …) —
  golden-file test in CI before publish.
- **Labelling**: proxy limitation in-panel, not buried: "stake-weighted mean
  vector; simplification of Yuma consensus (no clipping/bonds) — directional,
  not exact." Scenario text auto-generated like Python's
  (`"3 smallest validators copy leader uid 1"`).
- **Degenerate**: voters < 2 (SN3, `copy_attack.error = "need >=2 voters"`) →
  panel replaced with that explanation. Never render dead sliders.
- **Data gap (blocking)**: report JSON contains only the precomputed default
  scenario, not the weight vectors needed to recompute. v2 export must bundle
  sparse voter vectors + stakes (§10). Snapshot `.json.gz` files are 24–56 KB,
  so a trimmed vectors-only payload is comfortably static-hosting-sized.

## 10. Shareable report URL + data contract v2

### URL design

- Canonical: `#/sn/8/b/9676264` — pinned to block, forever reproducible.
  `#/sn/8` resolves to latest cached and rewrites to the pinned form.
- Slider/threshold state in query: `?thr=0.99&atk=copy:3:1,collude:3:117`
  (threshold, copiers:leader, colluders:target). Defaults omitted to keep the
  common link short. "Copy link" copies the full state URL; a toast confirms.
  Opening a shared link restores the exact view — this is how a judge sends
  "look at SN64" to another judge.
- Downloads beside Copy link: report `.json` and `.md` (already generated by
  `report.py`) — citable artefacts, zero extra pipeline work.
- OG/social cards: hash URLs can't carry per-report meta. Workaround within $0
  static: pre-render one tiny stub HTML per report (`/sn/8/b/9676264.html`) with
  OG tags ("SN8 Vanta — 1.04 effective voters of 17") that redirects into the
  hash route. Generate at publish time from the same JSON. Optional, cheap, and
  makes shared links unfurl with the headline number.

### Data contract v2 (additions the UI needs; pipeline-side, small)

Current JSON is sufficient for header, gauge, cluster table (multi-member),
staleness strip, and default attack results. Missing for full interactivity:

| Addition | Why | Size note |
|---|---|---|
| `similarity_matrix`: voter uid order + cosine (3dp) + Jaccard (3dp) | heatmap, threshold re-clustering, gauge recompute | 17² ×2 numbers ≈ 6 KB |
| `voters[]`: uid, stake, hotkey for **all** voters | singleton derivation, chip tooltips | trivial |
| `vectors`: sparse `{uid: {miner_uid: weight}}` (6dp) | attack slider recompute | bulk of snapshot; ≤ ~50 KB gz |
| `collusion_boost` default result | currently only in `.md`, not JSON | trivial |
| `index.json`: all cached subnets + headline stats | landing grid, autocomplete | trivial |
| `history[]` per subnet (block, eff. voters, pairs≥.99, stale count) | timeline sparklines once cron accumulates | grows slowly |

Publish layout (all static, immutable where possible):

```
/index.html            (no-cache or short cache)
/app.js, /app.css      (content-hashed filenames, immutable cache)
/data/index.json       (short cache — the only file that changes on refresh)
/data/sn8-b9676264.json  (immutable; new block = new file, old links never break)
/data/sn8-b9676264.md
/sn/8/b/9676264.html   (OG stub → redirect)
```

Refresh flow: cron/pipeline snapshots → regenerates report JSON (v2) → commits /
deploys static bundle. Judges only ever touch CDN cache. If refresh stops, the
site degrades to a dated, block-pinned archive — still fully functional.

## 11. States, accessibility, demo script

**States**: loading skeleton (gauge outline, not spinner); not-cached netuid
(§2.3); single-voter degenerate (SN3 pattern); attack-unavailable; history
placeholder (§8.2); JS-disabled → static fallback text with headline numbers and
link to the `.md` report (pre-render headline into HTML at publish time).

**Accessibility**: every chart has a table/text equivalent (top-pairs table,
cluster table is already tabular, staleness list sortable); sliders are native
`<input type=range>` with value readouts; focus-visible outlines; colour +
number dual encoding; `prefers-reduced-motion` disables gauge animation.

**60-second judge demo** (design must support exactly this path):
1. Land → grid sorted by collapse; click **SN64 Chutes** (14 → 1.00, 91/91 pairs).
2. Heatmap is one solid block; drag threshold 0.99 → 0.90: nothing changes.
3. Back → **SN8 Vanta**: gauge 1.04/17, cluster table 98.2%, staleness outliers
   at 21,628 epochs. Hover uid 1↔143: cosine 1.000, Jaccard 0.208 — nuance beat.
4. Attack sliders: crank copiers to max — consensus cosine stays ~1.0000.
   "There's nothing left to capture; it already behaves as one voter."
5. Copy link → paste in new tab: identical pinned view. Download JSON.
   Close on provenance: block-pinned, reproducible, no wallet, signals not
   accusations.

## 12. Acceptance checklist for the builder

- [ ] Zero network calls to Taoswap/RPC from browser (verify in devtools);
      only same-origin static files.
- [ ] SN8 renders: gauge 1.04/17, 6 clusters, largest 98.2%, 56/136 pairs ≥0.99,
      6/17 stale ≥1 epoch, attack defaults cosine 1.0000 / copier stake 0.0%.
- [ ] SN3 renders degenerate states (no gauge, no sliders, no heatmap) with
      explanations, not blanks or NaNs.
- [ ] SN64 heatmap solid at thr 0.90–0.99; threshold drag recomputes gauge +
      clusters consistently across all three components.
- [ ] JS attack recompute at defaults == Python `copy_attack` golden values
      for all 11 multi-voter reports.
- [ ] Shared URL with non-default sliders restores exact state; `#/sn/8`
      rewrites to pinned block URL.
- [ ] Uncached netuid (e.g. 42) shows honest not-cached state + CLI command.
- [ ] Works from `file://` / offline after first load; <150 KB gz app payload.
- [ ] Mobile: gauge above fold, sliders ≥44px targets, heatmap tap tooltip.
- [ ] Disclaimer + proxy limitation + freshness stamp visible without scrolling
      on report page (desktop) / within first screen (mobile).
