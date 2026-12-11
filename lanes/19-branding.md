# Lane 19 — Naming / Branding: Incentive Forensics

**Surface:** product name, tagline, logo concept, report visual identity  
**Checked:** 8 Dec 2026 (web search; not a trademark, domain, PyPI, npm, GitHub-org, or social-handle clearance)  
**Product in one line:** paste a Bittensor netuid → evidence-linked report on validator weight similarity/copying signals, identical-weight clusters, staleness, stake/incentive concentration, replay, and attack injection on real metagraph snapshots.

---

## 1. Verdict: keep “Incentive Forensics” for the hackathon

### Recommended lockup

> **Incentive Forensics**  
> *for Bittensor subnets*  
> **Signals, not accusations.**

Use **Incentive Forensics** as the HackQuest project title, README H1, report masthead, CLI program name (`incentive-forensics`), and demo-video title. Add “for Bittensor subnets” as a descriptor wherever the audience may not already know the context.

### Why keep it

1. **A judge understands it in two seconds.** It names the exact judging surface — incentive mechanisms — and the job: forensic replay of on-chain evidence. A coined name would spend demo time explaining itself.
2. **It differentiates from dashboards/explorers.** “Forensics” promises evidence, provenance, replay, and attack injection, not another subnet price/stats page.
3. **It matches the safety posture.** Forensics = examine evidence; it does not have to mean “catch cheaters.” Paired with *Signals, not accusations*, it supports the product’s non-defamatory framing.
4. **No exact competing product was found** in the searches below, including in Bittensor. That is enough for a hackathon title, though not legal clearance.
5. **Switching costs are already real:** existing reports, CLI, user-agent, and code docstrings use the name. A rename now buys little and risks inconsistency across demo, repo, and submission.

### The honest weakness

“Incentive Forensics” is **descriptive and generic**. It is weak as a long-term trademark, hard to own in search, and could describe executive-compensation analysis, tokenomics audits, or any incentive investigation. If the tool continues after the hackathon, keep it as the category descriptor under a more ownable product mark (see §3), rather than pretending the phrase itself is a defensible brand.

**Do not** add “Bittensor” into the core name (“Bittensor Incentive Forensics”) as if it were official. Use the subordinate descriptor “for Bittensor subnets” and, in the README/footer, “Independent, unofficial tool. Not affiliated with the Opentensor Foundation.”

---

## 2. Collision check

Searches run 8 Dec 2026:

- `"Incentive Forensics" product company`
- `"Incentive Forensics" Bittensor subnet validator`
- `"incentive-forensics" github OR pypi`
- `Bittensor validator weight copying collusion detection tool Taostats`
- Candidate-name searches for WeightWatch / WeightScope / TaoTrace and YumaLens / WeightPrint / CloneWatch / Copyscope

### Findings

| Name / phrase | Collision result | Implication |
|---|---|---|
| **Incentive Forensics** | No exact-name product/company found. Nearest hits are unrelated: an MCP tool described as “Executive incentive forensics for one US-listed ticker” ([brick.blue](https://brick.blue/agent/0ea729040153f3de)) and a “governance-forensics” skill for executive-compensation/incentive analysis ([LobeHub](https://lobehub.com/skills/dlmastery-hedge-fund-analysis-governance-forensics)). | Safe enough as a hackathon title; poor search ownership long-term. Always qualify with “Bittensor” in titles/metadata. |
| **Bittensor + forensics** | A recent “Bittensor On-Chain Forensics” audit/report exists, covering validator oligarchy and weight-copying claims ([zoan.space](https://zoan.space/llm-verification/bittensor.html)). | Not a name collision, but proof the *forensics* framing is already in the Bittensor conversation. Differentiate on product form: repeatable per-netuid report + replay + attack injection, not a one-off exposé. Avoid copying its accusatory tone. |
| **assay / as2ay** | Direct adjacent competitor in the same hackathon space: “Test your incentive mechanism before miners do,” with weight-copier/collusion/stale-replay adversaries ([PyPI](https://pypi.org/project/assay-bittensor), [HackQuest](https://www.hackquest.io/projects/assay-oyU3RK)). | The sharpest positioning threat, not a name collision. Our contrast: assay tests a scoring rule/repo before launch; Incentive Forensics replays what validators actually did on mainnet snapshots. Say that explicitly; never claim “first” or “only.” |
| **WeightScope / WeightWatcher** | Both taken in ML tooling: WeightScope inspects safetensors/GGUF checkpoints ([VS Code Marketplace](https://marketplace.visualstudio.com/items?itemName=MariaRajabzadeh.weightscope), [PyPI](https://pypi.org/project/weightscope/)); WeightWatcher analyzes DNN weights ([PyPI](https://pypi.org/project/weightwatcher/0.7.4.9/)). | Reject both. In an AI network, “weights” already means model weights; these names invite the wrong mental model and real collisions. |
| **WeightPrint / YumaLens** | No relevant exact hits surfaced in the candidate search. | Plausible future marks only. Absence in one search is **not** clearance; check GitHub, PyPI, npm, domains, X, and trademarks before adopting either. |

### Clearance still owed before any public product launch

GitHub repo/org name, PyPI `incentive-forensics`, npm (if a JS package ever ships), domain, X handle, and a trademark search in relevant classes/jurisdictions. None of that blocks the hackathon submission under the descriptive title.

---

## 3. Name options (ranked)

Scoring is judgement, 1–5: **Clarity** for a cold judge, **Ownability** as a brand, **Safety** (does it avoid implying proven cheating?).

| # | Name | Clarity | Ownability | Safety | Assessment |
|---|---|---:|---:|---:|---|
| 1 | **Incentive Forensics** *(keep)* | 5 | 2 | 4 | Best hackathon name. Instant rubric fit; generic long-term. Descriptor: “for Bittensor subnets.” |
| 2 | **Weightprint** | 3 | 4 | 5 | Best post-hackathon candidate. A validator’s weight vector as a fingerprint; “same print, different validator” is the whole detection story. Needs the descriptor “Incentive Forensics for Bittensor” until known. Check collisions properly first. |
| 3 | **YumaLens** | 3 | 4 | 5 | Bittensor-native (Yuma Consensus) and observational, not accusatory. Risk: implies it analyzes Yuma itself rather than validator weight behaviour; “Lens” is a crowded suffix. |
| 4 | **Cloneprint** | 4 | 3 | 2 | Memorable, but “clone” pre-judges intent — identical weights can be legitimate. Fights the *Signals, not accusations* posture. |
| 5 | **TaoTrace** | 2 | 3 | 4 | Sounds like a generic TAO explorer/tracer; says nothing about incentives or validators. Also leans on the TAO mark. |
| 6 | **Subnet Autopsy** | 4 | 3 | 2 | Vivid but morbid and backward-looking; implies the subnet is dead/guilty. Wrong tone for owners we want as users. |
| 7 | **WeightWatch** | 4 | 1 | 4 | Reject: crowded “watch” namespace, diet-brand echo, and adjacent ML weight tools (above). |

### If a rebrand is ever approved

> **Weightprint**  
> *Incentive forensics for Bittensor subnets*  
> Signals, not accusations.

That preserves search equity and judge clarity while giving the product an ownable mark. Do **not** run both names as equals during the hackathon — one title everywhere.

### Naming conventions to lock now

- Project/repo slug: `incentive-forensics`
- CLI: `incentive-forensics report 64` (already the argparse `prog`); keep `python -m forensics.cli` working as the no-install path.
- Report title: `Incentive Forensics — SN{netuid} {subnet name}` (already shipped).
- Report file: `sn{netuid}-{block}.md/.html/.json` (already shipped; block number = evidence anchor, keep it).
- Detector labels are nouns, not verdicts: *similarity cluster, stale weights, concentration, copy-attack simulation* — never *colluders, cheaters, guilty validators*.

---

## 4. Tagline

### Primary

> **Signals, not accusations.**

It is already the report disclaimer’s opening line, which makes it credible rather than decorative. It pre-empts the biggest judge/user objection — “you’re calling validators cheaters from cosine similarity” — and turns restraint into the brand.

### Supporting lines by surface

| Surface | Line |
|---|---|
| README / HackQuest one-liner | “Replay a subnet’s validator weights. See who moves together, who went stale, and what a copy attack would do — evidence-linked, read-only, no wallet.” |
| Demo-video opening (first 5s) | “Ten validators. One effective voter. Here’s the evidence.” *(only where the snapshot actually shows it — never as a generic claim)* |
| Report masthead subline | “Validator weight similarity, staleness, and concentration — replayed from chain snapshots.” |
| Attack-injection section | “What if three validators copied the leader?” |
| GTM / X post | “Your subnet has N validators. How many independent decisions is that, really?” |

### Rejected taglines

- “Catch weight copiers” / “Expose colluding validators” — alleges intent the data cannot prove.
- “The Bittensor lie detector” — gimmicky, accusatory, and overclaims.
- “Trust, verified” — vague; also implies a verdict/pass-fail the tool deliberately does not issue.
- Anything with “audit” as the headline promise (“Subnet audit in one click”) — an audit implies a standard and an opinion; this tool produces measurements and evidence.

---

## 5. Logo concept

### Concept: “Twin weight-bars”

Two identical bar-chart fingerprints, side by side, slightly offset — the visual form of two validators submitting the same weight vector.

- **Geometry:** five vertical bars of varying heights (a weight vector), duplicated exactly to the right with a small horizontal offset. The left set is solid ink; the right set is the same heights in signal amber, at ~85% opacity where they overlap. One thin baseline rule under both sets, like a chain/block line.
- **Reading:** bars = weights; identical twin = similarity signal; offset = two distinct validators; baseline = same block/snapshot. It explains the product without a magnifying glass, shield, fingerprint swirl, or police imagery.
- **Construction:** pure rectangles on a 24×24 grid; trivially reproducible as inline SVG, favicon, README badge, and report masthead. Works at 16px if bar count drops to four for the favicon variant.
- **Wordmark:** “Incentive Forensics” in a grotesque sans, sentence case, tight tracking; “for Bittensor subnets” in smaller mono or muted sans beneath. No tau (τ) glyph, no Bittensor logo, no subnet-owner/validator iconography borrowed from official assets — independence must be visible.
- **Variants:** ink-on-paper (light), paper-on-ink (dark), single-colour (print/badge). Amber is an accent only; the mark must survive pure black-and-white.
- **Motion (demo video only):** left bars draw in, then the amber twin slides in and aligns bar-for-bar; hold; tagline fades in. Two seconds, no particles, no “hacker” effects.

### Rejected directions

Magnifying glass over a chart (generic analytics cliché), fingerprint swirl (biometric/police connotation, hard at small sizes), scales of justice (verdict implication), eye (surveillance), red “alert” triangle (accusation), and any τ-based mark (official-affiliation risk).

---

## 6. Report visual identity

The report is the product. It should look like a **lab notebook / evidence file**, not a trading dashboard: calm, dense, reproducible, printable.

### Palette

| Token | Hex | Use |
|---|---|---|
| Ink | `#14181D` | Text, masthead, primary bars |
| Paper | `#FAFAF7` | Page background (warm off-white; evidence-file feel) |
| Muted | `#5B6470` | Secondary text, captions, provenance |
| Rule | `#D9DCD6` | Table rules, dividers |
| Signal amber | `#D97706` | The “twin”/flagged-similarity accent; highlights only |
| Evidence teal | `#0E7C7B` | Links, replay/timeline, neutral-positive data |
| Alert rust | `#B42318` | Reserved for genuine extremes (e.g. effective voters ≈ 1); never decoration |

Rules: never encode meaning by colour alone (pair with labels/values); amber ≠ “guilty,” it means “look here”; no red/green pass-fail coding — the tool issues no verdict. Check contrast on paper before shipping; body text stays ink/muted, not amber/teal.

### Typography

- Headings/wordmark: system grotesque stack (`system-ui, "Segoe UI", Roboto, sans-serif`) — zero webfont dependency, renders identically offline and in the demo.
- Data, UIDs, block numbers, hashes, cosine values: monospace (`ui-monospace, "SF Mono", Consolas, monospace`), tabular figures where available.
- One type scale across HTML report, README screenshots, and pitch deck so every surface is recognisably the same artefact.

### Report anatomy (visual order)

1. **Masthead:** twin-bars mark + “Incentive Forensics — SN{netuid} {name}”, tagline, then the evidence line in mono: `block {n} · captured {UTC} · tempo {t} · {neurons} neurons · {validators} weight-setting validators`.
2. **Disclaimer box** directly under the masthead (already shipped): *Signals, not accusations…* — visually a bordered note, not fine print.
3. **Headline findings** as three to five large-number stat blocks (effective independent voters, largest cluster stake share, top-1 validator stake, pairs ≥0.99 cosine, zero-incentive neurons), each with its plain-language caption. Numbers first, interpretation second.
4. **Similarity heatmap** (validator × validator cosine): sequential ink→amber scale with the numeric value in each cell for the top pairs; threshold line labelled (0.99 cluster collapse). A table equivalent must exist for accessibility/print.
5. **Cluster diagram:** validators as nodes sized by stake, edges only above threshold, clusters enclosed and labelled with stake share. If graph rendering is too much for v1, the existing cluster table with stake-share bars carries the same identity.
6. **Replay timeline:** effective voters / largest-cluster share over snapshots, teal line, block numbers on the axis, gaps shown as gaps (never interpolated silently).
7. **Attack injection:** before/after paired bars (consensus share), clearly badged `SIMULATION — consensus proxy, directional not exact`, with the proxy’s simplifications stated next to the chart, not in a footnote.
8. **Evidence & provenance footer:** data source, block cross-check, snapshot hash/ID, generation command, tool version, “read-only, no wallet”, and the independence line. Every shared screenshot should still carry netuid + block so it remains citable out of context.

### Artefact rules

- **HTML report** is the canonical visual; Markdown and JSON are the citable/machine-readable twins. All three carry the same title, block, and disclaimer.
- **Print/PDF:** paper background may drop to white; masthead, disclaimer, stat blocks, and provenance must survive on page 1.
- **Social/OG card (1200×630):** mark + “SN{netuid} {name}”, the single strongest stat, `block {n}`, tagline. No validator UIDs named on the card — evidence lives in the report, not in a callout graphic.
- **Demo video:** same palette/type; screen-record the real report, zoom to stat blocks and heatmap; end card = mark + tagline + repo/report URL. No stock footage, no red-alert styling.
- **Voice in every label:** measured verbs (*surfaces, replays, simulates, flags for investigation*), never *catches, exposes, proves cheating*. Thresholds are always shown with the number they produced (“cosine ≥ 0.99”), so a sceptical reader can disagree with the threshold without distrusting the data.

---

## 7. Decision needed from parent/Bayu

None to proceed: keep **Incentive Forensics** + **Signals, not accusations** through submission. Optional later decision, only if the tool continues post-hackathon: adopt **Weightprint** as the product mark (after real clearance checks) with “Incentive forensics for Bittensor subnets” as descriptor.

**Implementation note for other lanes:** this lane is specification only. Applying the palette/masthead/heatmap identity to `report.py`/`webui.py` belongs to the report/UI lane; the twin-bars mark can be hand-built as inline SVG rectangles — no image generation or external asset needed.
