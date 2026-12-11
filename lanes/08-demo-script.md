# Lane 08 — Demo Video Script Outline (≤3 min)

**Project:** Incentive Forensics — Bittensor Global Hackathon, Track 2 (Developer Tools)
**Sources read:** `build/reports/sn64-b9676284.md` (+ cross-check of the other 11 subnet reports for the attack/replay beats), `PHASE-1-REPORT.md`, R13 evidence: `data/hyperparams-2026-12-11.json` (live chain storage), `src/forensics/yuma.py` (validated Yuma), `src/forensics/copylag.py` (copy-lag v2, run 11 Dec), `src/forensics/attack.py` R8 (active-voter-only selection, Yuma collusion, `collusion_stake_sweep`, copy-attack vtrust)
**Target runtime:** 2:45 (hard cap 3:00). Narration ≈ 270 words ≈ 140 wpm + visual pauses.
**Deliverable context:** Phase 1 §5 — demo video/walkthrough + pitch deck or GTM summary; rubric weights incentive mechanism design 30% / technical execution 25% / market 15% / suitability 10% / scalability 10% / GTM 10%. Every beat below maps to one of those.

> **Number-freeze rule:** all figures below are from block 9676284 (SN64), 9676254 (SN18/SN13), 9676314 (SN41), captured 2026-12-08, recomputed 11 Dec under the CURRENT detector (dual edge cos ≥0.99 ∧ TV ≤0.02, active voters only) and the CURRENT attack module (R8, real Yuma kappa 0.5). Re-run the report on recording day; if the numbers moved, update the narration lines and on-screen text to match the screen. Never narrate a number that isn't visible in the shot.

> **Framing rule (non-negotiable, from the report itself):** "Signals, not accusations." Identical weights can be legitimate (shared scoring models, owner defaults, public benchmarks). The video must say this out loud — it is also the credibility move with judges who know Chutes.

> **R13 corrections to the 8-Dec script (what changed and why):**
> - **SN64 commit-reveal is DISABLED** (fetched live from chain storage 11 Dec). Never imply CR protects SN64 or explains its similarity. The hero story is convergence + the Yuma clip, not a commit-reveal story. SN18/SN8 CR on (period 1 epoch), SN13 on (period unset, defaults 1).
> - **The collusion beat was proxy numbers and is now Yuma numbers.** Old script: SN41 3 smallest → 16.51% → 18.47% (+1.96 pp), "small stake, visible swing". Real Yuma (kappa 0.5, active voters): **16.47% → 16.80% (+0.33 pp)** — the proxy overstated the attack ~6× and the jump is invisible on camera. The visible beat is now the **stake sweep**: 6 smallest validators (17.8% of active stake) → **16.47% → 19.33% (+2.86 pp)**. The story flips from "attack works" to "the clip is the defense — here is what it takes to move it".
> - **The SN64 copy-null is now a measured result, not a one-snapshot anecdote:** pre-copy cosine 1.0000 / TV 0.0000, vtrust 1.0 → 1.0, **and copy-lag v2 over 54 usable epochs found 0 flagged pairs** (182 pairs, 9,828 pair-epoch evaluations). Caveat on screen: the test has no power where everything agrees (saturated — consensus ≈ every leader), so say "no pair beat the baseline", never "proven clean".
> - **SN18 numbers corrected:** 11 nominal → **9 active** voters, **5 clusters** (was 7), **7/36 pairs** ≥0.99 (was 7/55). Effective voters still 1.28, top-1 stake still 74.2%. Copy-lag margin **0.155** (vs SN64's 0.0002) is the genuine-divergence proof — but it rests on only 10 usable epochs (tempo 1800 ≈ 6 h/epoch), so don't oversell the clean bill.
> - **Replay is no longer a fallback — it exists.** `reports/replay-sn*.html` over 128–130 snapshots/subnet (8–11 Dec). Shot 8 uses the real replay; the best visual is **SN13's effective-voter swing 1.07 → 2.78 → 1.07 on 8 Dec**, not SN64's flat 1.00 line.
> - **New beat available: copying pays in trust, not consensus.** On SN18 a divergent small validator copying the leader gains up to **+0.91 vtrust in one epoch** (uid 236: 0.087 → 1.0). Vtrust is directional, not a dividend number (bond EMA not simulated) — never quote it as profit. Folded into shot 10 as the kicker.

---

## The hook (why SN64 works)

SN64 Chutes at block 9676284: **14 weight-setting validators, stake-weighted effective independent voters = 1.00** (0.99 cluster collapse; 1 cluster = 100.0% of voter stake; **91/91 validator pairs ≥0.99 cosine**). Supporting numbers for later beats: top-3 validators = 79.2% of 3,709,259 α voter stake; miner incentive top-10 = 91.5%, 241/256 neurons at zero. Block cross-checked on subtensor RPC (report footer; weight data via Taoswap public API — say exactly that, do not claim more).

Three honest complications the script is built around:

1. **The copy attack on SN64 is a null result — and the null is now the point.** 3 smallest active validators (0.28% of stake) copying leader uid 252 move nothing: they already run his vector exactly (cosine 1.0000, TV 0.0000), vtrust stays 1.0, and 54 epochs of lagged copy tests found no pair beating the consensus baseline. Played straight, this is the best line in the video ("copying changes nothing — there is nothing left to copy"), with the saturation caveat spoken, not buried.
2. **The collusion beat is a sweep, not a single jump.** The old 3-smallest proxy jump (+1.96 pp) is dead under real Yuma (+0.33 pp). The visible, honest beat is the stake sweep on SN41: proxy vs Yuma side by side at 2.3% / 9.5% / 17.8% colluder stake — Yuma moves +0.33 / +1.42 / +2.86 pp while the proxy claims +1.95 / +7.93 / +14.79 pp. The clip is the defense; the demo measures it.
3. **Replay exists now** — 128–130 snapshots per subnet over 8–11 Dec, replay pages generated (`reports/replay-sn*.html`). Shot 8 shows the real timeline; SN13's swing (1.07 → 2.78 → 1.07 in one day) is the money shot, SN64's flat 1.00 is the control. Do not fake a timeline from one point — and do not narrate SN64's replay as "the moment voices merge" (they were already merged: 91/91 pairs at −7 d, 78/91 at −30 d per the backfill lane).

---

## Shot list + narration (verbatim, English)

Recording note: each numbered narration line is one short take (3–7 s), recorded separately and edited together — no long English takes. Screen capture 1920×1080, cursor enlarged, terminal font ≥18pt, burned-in captions from these exact lines.

| # | Time | Visual (shot) | On-screen text | Narration (verbatim) |
|---|---|---|---|---|
| 1 | 0:00–0:08 | Black screen → SN64 report headline fades in, "14 weight-setting validators" highlighted | `SN64 · Chutes · block 9,676,284` | "Subnet 64 has fourteen validators setting weights." |
| 2 | 0:08–0:16 | Zoom to headline block; "1.00" scales up large | `Effective independent voters: 1.00 / 14` | "But how many independent decisions is that, really? Our answer: one point zero zero." |
| 3 | 0:16–0:26 | Similarity cluster table (14 uids, 100.0% stake) + pair table, cosine 1.0000 rows scrolling | `91 / 91 pairs ≥ 0.99 cosine` | "Every pair of validators — all ninety-one pairs — set near-identical weights." |
| 4 | 0:26–0:36 | Report disclaimer callout, highlighted | `Signals, not accusations` | "That can be legitimate. Shared scoring looks exactly like this. But nobody could see it in one place." |
| 5 | 0:36–0:44 | Title card: Incentive Forensics, one-line descriptor | `Incentive Forensics — weight-copying, collusion & staleness signals for any netuid` | "This is Incentive Forensics. Paste a netuid. Get the evidence." |
| 6 | 0:44–1:04 | Live run: terminal `report 64` (or web UI netuid entry) → report renders; cursor traces headline → clusters → stake concentration (top-3 79.2%) | `Read-only · no wallet · no API key` | "It reads the metagraph and validator weights, clusters near-identical weight vectors, and collapses them stake-weighted into effective voters. Read-only. No wallet. No key." |
| 7 | 1:04–1:16 | Verification shot: block number + capture timestamp + source footer; snapshot file/manifest entry | `Block cross-checked on subtensor RPC · snapshot hashed & archived` | "Every report is pinned to a block, cross-checked on-chain, and archived as a hashed snapshot — so anyone can re-run it." |
| 8 | 1:16–1:38 | **Replay:** timeline scrubber over accumulated snapshots; SN13 effective-voters line swings 1.07 → 2.78 → 1.07 on 8 Dec; SN64 flat 1.00 shown as the control | `Replay: effective voters over time — SN13, 8 Dec` | "Snapshots accumulate, so you can replay decision diversity over time. On Data Universe, effective voters swung from one to two point eight and back in a single day." |
| 9 | 1:38–1:52 | **Attack injection, copy:** run copy attack on SN64; delta readout shows 0.0000; copy-lag summary line (54 epochs, 0 flagged) | `Copy attack: consensus change 0.0000 · 54 epochs, 0 pairs beat baseline` | "Now stress-test it. Three validators copy the leader — and consensus does not move. They already run his vector exactly, and fifty-four epochs of lagged tests found no pair beating the consensus baseline." |
| 10 | 1:52–2:20 | **Attack injection, collusion sweep + trust kicker:** proxy-vs-Yuma bars animate at 2.3% / 9.5% / 17.8% colluder stake on SN41 (target miner 46); then SN18 vtrust readout uid 236: 0.087 → 1.0 | `Collusion sweep (SN41): Yuma +0.33 / +1.42 / +2.86 pp vs proxy +1.95 / +7.93 / +14.79 pp` + `Copying pays in trust, not consensus — SN18 uid 236: vtrust 0.09 → 1.0` | "Then inject collusion on Almanac. Three small validators all-in: the old proxy says plus two points, real Yuma says plus a third of a point. The clip is the defense — it takes six validators, eighteen percent of stake, to move the target three points. And copying can still pay — in trust, not consensus: on Zeus one divergent validator gains point-nine-one trust in a single epoch." |
| 11 | 2:20–2:32 | **Export:** one click/command → Markdown + JSON + HTML files appear; open HTML report in browser; JSON snippet for alerting/webhook use | `Export: Markdown · JSON · HTML` | "Export the evidence as Markdown, JSON, or HTML — for a subnet owner, a validator, or a delegator deciding where to stake." |
| 12 | 2:32–2:45 | Closing card: repo URL, "open source", three user icons (owner / validator / delegator); SN64 14 → 1.00 motif returns | `Incentive Forensics — open source · [repo URL]` | "Fourteen validators. One effective voice. Incentive Forensics makes that visible — for every subnet. Link below." |

**Runtime check:** 12 shots, last ends 2:45, leaving 15 s of slack for pauses/transitions under the 3:00 cap. If a cut is needed, drop shot 7's second sentence first, never shots 2, 4, 9, or 10 (hook, legitimacy, and the two attack beats carry the rubric's 30% incentive-mechanism weight). Shot 10 is the longest take (28 s, 67 words) — record it as two takes split at "And copying can still pay" if needed.

**Rubric mapping:** shots 1–5 incentive mechanism (30%) + suitability (10%); 6–8 technical execution (25%) + scalability (10%, any netuid, snapshot archive); 9–10 incentive mechanism again (attack surface — now under validated Yuma, not the proxy); 11–12 market (15%) + GTM (10%, named users, shareable export).

---

## What must be built before recording

Current state (verified in repo): CLI exists (`snapshot` / `report` / `analyze` in `src/forensics/cli.py`); detectors + `attack.py` (copy + collusion + `collusion_stake_sweep`, R8) exist; Markdown/JSON/HTML export exists (`report.py`); 15 subnets snapshotted ~every 30 min since 8 Dec (1,932 manifest rows at 11 Dec 16:33 UTC); replay pages generated (`reports/replay-sn*.html`); Yuma validated against stored consensus (TV < 0.01 on 10/12 subnets); copy-lag v2 run on full histories. Gaps, in priority order:

### P0 — video cannot be shot without these
1. **~~Snapshot cron running + replay view.~~ LANDED 11 Dec.** Cron accumulating (15 subnets, 30-min cadence); replay pages exist. Remaining: verify the replay render on camera (SN13 swing legible at 1080p) and freeze the exact snapshot range shown; do not fake a timeline from one point.
2. **~~Parametrized attack injection.~~ LANDED 11 Dec (R8).** `collusion_stake_sweep` + active-voter-only selection + Yuma collusion exist. Remaining: pick the SN41 sweep preset (2.3% / 9.5% / 17.8%) as the shot-10 visual and confirm the before/after readout renders; keep the SN64 copy-null result as shot 9. Keep the "real Yuma, kappa 0.5" disclaimer on screen.
3. **Presentable report surface.** Styled HTML report landed 8 Dec — verify it renders as the hero shot for shots 1–3 and 11 (headline stat cards, cluster table, similarity visual for 14 → 1.00). A web UI with netuid entry is preferred for shot 6; a clean terminal run is acceptable if the HTML report carries the visuals.
4. **Frozen demo dataset + offline mode.** Pin the exact snapshot(s) used on camera (SN64 block 9676284, SN18/SN13 block 9676254, SN41 block 9676314, or their recording-day replacements) so the demo runs identically offline — no live API dependency during recording (Phase 1 §6 demo-risk note: free-API rate limits). One command from clean checkout to the shot-6 screen.

### P1 — needed for a competitive cut
5. **12-subnet comparison strip** (nominal vs effective voters) as pitch-deck figure; refresh it from the latest snapshots before recording. Corrected values: five multi-voter subnets at exactly 1.00, median 1.01, range 1.00–1.28, 431/497 pairs ≥0.99 (frozen set).
6. **Verification affordance on screen:** block, capture time, source, and snapshot hash visible in the report header (partly there — footer + manifest `sha256_12`); surface them where shot 7 can point at them. Add the "commit-reveal: OFF" badge on the SN64 header (chain storage, 11 Dec).
7. **Export polish:** confirm Markdown/JSON/HTML all generate from the same run in one action; JSON schema stable enough to mention alerting/webhook use honestly (only claim webhook if it exists by recording).
8. **Repo/README ready to link:** closing card URL must resolve to a public repo with setup docs (Phase 1 deliverable) before the video is uploaded; captions file generated from the narration lines above.

### Explicitly not needed before recording
- No wallet, signing, TAO, or paid API anything (Track 2 gate profile, Phase 1 §1) — and the video should say "read-only, no wallet" because judges will check.
- No exact Yuma consensus reimplementation beyond what exists: the validated Yuma epoch (median + clip, kappa 0.5) is now the attack engine — the old labelled proxy survives only as the explicit upper-bound comparison in shot 10, never as the attack result itself.

---

## Risks / do-not-say list

- Do **not** say SN64 validators "copy" or "collude" — similarity signal only; shared scoring is the stated benign explanation (shot 4 exists for this).
- Do **not** claim weights were "verified on-chain" beyond what the pipeline does: block cross-checked on subtensor RPC, weights via Taoswap public API (report footer wording).
- Do **not** present the consensus proxy as Yuma consensus; the proxy appears only as the labelled upper bound in shot 10, and the spoken numbers are always the Yuma ones (SN41 +0.33 pp at 2.3% stake, +2.86 pp at 17.8%).
- Do **not** imply commit-reveal protects SN64 — **CR is OFF there** (chain storage, 11 Dec). If CR comes up, say it plainly: "Chutes runs without commit-reveal, so this similarity is convergence, not a reveal-delay artifact."
- Do **not** call the SN64 copy-lag result "proven clean" — say "no pair beat the consensus baseline in 54 epochs" and let the saturation caveat stay visible (consensus ≈ every leader on SN64).
- Do **not** quote the SN18 vtrust gain (+0.91) as profit or dividends — it is a one-epoch directional trust delta; bond/dividend accrual over many epochs is not simulated.
- Do **not** present a zombie voter as a live staleness risk (SN8 uid 229's 19,973 epochs, SN19 uid 65, SN13 uid 162) — zombies are masked out of consensus by the chain.
- Do **not** narrate stale numbers after a re-run (number-freeze rule above); re-check effective voters on recording day — if SN64 diversifies above ~1.5, re-hook on the then-current lowest-diversity subnet and keep SN64 as the worked example only if it still holds. SN13's eff is unstable by nature (1.07 → 2.78 in one day) — never narrate it as a fixed property.
