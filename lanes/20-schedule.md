# Lane 20 — Schedule: Track 2 "Incentive Forensics"

**Window:** Wed 9 Dec 2026 – Sun 10 Jan 2027 (submit target) · **Hard deadline:** Tue 12 Jan 2027, 22:59 WIB (= 23:59 UTC+8) · **Buffer:** 2 full days (11–12 Jan)
**Source:** `~/workspace/bittensor-global/PHASE-1-REPORT.md` §8, expanded day-by-day. Effort envelope 60–120h competitive (G4) → plan assumes ~3–4 focused build-hours/day average, front-loaded so late December can absorb holidays and other garapan.
**Concept (locked unless a gate fires):** paste a netuid → forensic report on validator weight-copying / collusion / staleness over historical metagraph snapshots + attack-injection replay + shareable export. $0, read-only, no wallet/TAO/KYC.

---

## Milestones (the only dates that matter)

| # | Date | Milestone | Proof it happened |
|---|---|---|---|
| M0 | 9 Dec | Readiness proven: SDK install + read-only metagraph query from VM; snapshot cron running; Judging/prizes tabs read live | Query output saved; first snapshot file on disk; rubric notes in build log |
| M1 | 11 Dec | Concept + data lock: historical-depth verdict (free API vs own snapshots), detector list frozen, repo created | Written lock note; repo URL exists |
| M2 | 19 Dec | **Core v1 end-to-end**: ingest → detectors → report UI on real data for ≥3 netuids | Live/local demo runs start-to-finish, screenshot |
| M3 | 27 Dec | Feature-complete: attack-injection, export, alert webhook; mid-build judge-sim scored vs rubric | Judge-sim score + gap list; no new features after this date except fixes |
| M4 | 4 Jan | Hardened + documented: README, setup docs, demo script, seeded usage (reports shared) | Fresh-clone setup test passes; script final |
| M5 | 9 Jan | Submission package complete: demo video, pitch/GTM summary, form fields drafted, dry-run done | All artifacts linked and checked signed-out |
| M6 | **10 Jan** | **SUBMIT** (Bayu approval same day, before submit) | Submission confirmation screenshot/ID |
| — | 11–12 Jan | Buffer only: fix a rejected/broken submission, re-upload, answer organizer queries. **No new build.** | — |

**Slip rule:** a milestone slipping >2 days triggers the cut list (below) immediately — the 10 Jan submit date never moves. Buffer days are for submission failure, not for building.

**Cut order if behind (cut from top, protect the bottom):**
1. Alert webhook → 2. Shareable export formats beyond one (keep single HTML/PDF) → 3. Attack-injection scenarios beyond the headline one ("3 validators copy the top validator") → 4. Extra detectors beyond similarity + identical-cluster + staleness → 5. UI polish.
**Never cut:** real-data report on real netuids, README/setup docs, demo video, pitch/GTM summary — those are the deliverables (E17) and the 30% incentive-mechanism story.

---

## Day-by-day

### Phase 0 — Readiness & lock (9–11 Dec)

- **Wed 9 Dec** — Readiness day (M0). Astro: install `bittensor` SDK 11.3.8 (pinned), prove read-only metagraph query from VM; start metagraph snapshot cron immediately (every day of delay = one less day of January time series — this is the Concept-1 dependency hedge, F19); live-browser read of HackQuest Judging + prizes tabs (closes E13–E15, C3–C5). Bayu-side: HackQuest registration (in progress by parent — email/GitHub only, NOT MetaMask; stop and confirm if the form asks wallet-link/socials beyond that).
- **Thu 10 Dec** — Data-depth probe: test free APIs (Taoswap no-key, Taostats free, Backprop free) for historical weight data depth/rate limits; decide primary source + snapshot fallback. Sketch detector math on one real subnet's data (pairwise weight-vector similarity first). Confirm snapshot cron survived its first full day.
- **Fri 11 Dec** — **M1 concept lock.** Freeze: detector list, report sections, attack-injection headline scenario, tech stack. Bayu decision: **repo creation** — which GitHub account owns the public open-source repo (Kopikirinalone vs Bayu292, the 6-year-old account) and repo name; Astro creates/scaffolds once Bayu picks (public repo is a submission requirement, E17). Write the one-paragraph pitch now — it anchors every later decision.

### Phase 1 — Core build v1 (12–19 Dec)

- **Sat 12 Dec** — Ingestion layer: snapshot loader + API client with caching/rate-limit respect (demo must never die on free-tier limits, F19). Data model for snapshots → weight matrices.
- **Sun 13 Dec** — Detector 1: pairwise weight-vector similarity + identical-weight clustering. Validate against a subnet with known/visible patterns; tune thresholds, frame output as "similarity signals", never accusations.
- **Mon 14 Dec** — Detector 2: stale weights (validators not updating across snapshots) + emission-shift tracking.
- **Tue 15 Dec** — Report engine v1: netuid in → structured forensic report out (JSON + rendered view). Evidence links per flag.
- **Wed 16 Dec** — Report UI v1: netuid input, headline findings, similarity matrix/cluster view, timeline. Ugly-but-honest beats pretty-but-empty.
- **Thu 17 Dec** — Replay timeline over accumulated snapshots (9 Dec → now ≈ 8 days of real series) + any historical depth the APIs gave. Second/third netuid end-to-end.
- **Fri 18 Dec** — Internal QA pass: edge cases (tiny subnet, missing snapshots, API down → cached fallback), error states. Fix list triaged.
- **Sat 19 Dec** — **M2: core v1 demo-able end-to-end on ≥3 real netuids.** Screenshot + short screen capture saved as proof and as demo-video insurance footage. Checkpoint report to Bayu: on track / cut list triggered?

### Phase 2 — Differentiators + judge-sim (20–27 Dec)

- **Sun 20 Dec** — Attack-injection mode build: take a real snapshot, simulate "3 validators copy the top validator", show emission/consensus impact. This is the 30%-rubric centrepiece — give it the best days, not the leftovers.
- **Mon 21 Dec** — Attack-injection scenarios #2–3 (collusion ring, stale-weight drag) + before/after comparison view. *(Cut-list item 3 if behind.)*
- **Tue 22 Dec** — Shareable report export (single format first: standalone HTML or PDF) + public report link. *(Extra formats = cut-list item 2.)*
- **Wed 23 Dec** — Alert webhook (similarity threshold crossed → POST). *(Cut-list item 1 — first to go.)* Light day otherwise; holiday-week pace starts.
- **Thu 24 Dec** — **Mid-build judge-sim #1:** score the build against the published rubric (incentive mechanism 30 / technical 25 / market 15 / suitability 10 / scalability 10 / GTM 10) + per-track criteria once read. Written gap list, ranked. Christmas Eve — half day max.
- **Fri 25 Dec** — **Off / buffer-absorb day.** Snapshot cron keeps running (that's the point of it). No build planned; anything done is bonus.
- **Sat 26 Dec** — Gap-fix sprint from judge-sim list, top items only.
- **Sun 27 Dec** — **M3: feature freeze.** Everything after today is hardening, docs, demo, submission. Second judge-sim quick score to confirm the gap list actually shrank.

### Phase 3 — Hardening, docs, seeding (28 Dec–4 Jan)

- **Mon 28 Dec** — Hardening: rate-limit/backoff audit, cache warm-up for demo netuids, graceful degradation when APIs are down (judges may open this cold).
- **Tue 29 Dec** — README + setup docs: fresh-clone → running report in stated steps; architecture diagram; detector methodology section (the "similarity signals, evidence-linked" framing in writing).
- **Wed 30 Dec** — Demo script draft (≤3 min): problem → real netuid report → attack-injection → who uses this. Bayu reviews script async; English on-camera rule applies — script split into short one-sentence clips if Bayu records voice/face, or Astro screen-records + voiceover if he prefers not to.
- **Thu 31 Dec** — Usage seeding #1: generate reports for a few visible subnets, share with subnet/validator communities (English, as Bayu, no spam). Real-user reactions = GTM evidence for the pitch. New Year's Eve — light.
- **Fri 1 Jan** — **Off / buffer-absorb day.** Cron runs. Optional: collect seeding replies.
- **Sat 2 Jan** — Seeding follow-ups + fold any real feedback into report wording (not new features — freeze holds). Pitch/GTM summary draft (deliverable: deck OR written GTM summary, E17 — written summary is the lower-risk solo choice).
- **Sun 3 Jan** — Docs polish + repo hygiene: license, contributing note, screenshots/GIF in README, remove secrets/dead code, tag a release.
- **Mon 4 Jan** — **M4: hardened + documented.** Fresh-clone setup test by the book (time it); demo script final; Bayu confirms demo-recording route (his clips vs Astro screen-record) and recording slot this week.

### Phase 4 — Demo, package, submit (5–10 Jan)

- **Tue 5 Jan** — Demo recording day (Bayu-side slot if he's on voice/camera — short clips, one sitting, retakes same day; Astro assembles). Fallback if recording slips: screen-record + voiceover cut from 19 Dec insurance footage + fresh captures — decide by end of day, do not drift.
- **Wed 6 Jan** — Demo edit + captions; upload (YouTube @Kopikirinalone unlisted/public per form needs — video length/host not stated in rules, E19, so keep ≤3 min and link-check signed-out).
- **Thu 7 Jan** — Submission package assembly: project overview, track selection (Track 2), repo link, demo link, pitch/GTM summary — all fields drafted in a local file first, character counts checked. Re-verify deadline/rules page live (silent-edit check, §2) and registration status.
- **Fri 8 Jan** — **Submit dry-run:** walk the HackQuest form field-by-field with drafted content (without final submit if the form allows draft/preview; if submit is one-shot/no-edit, stop at the last screen and screenshot it for Bayu). Fix any field/link/format surprises today, while there's slack.
- **Sat 9 Jan** — **M5: package complete.** Final QA: every link opened signed-out, repo public, video plays, report demo runs on cached data. Bayu reviews the full package (links + overview text) — approval ask goes out today, not on submit day.
- **Sun 10 Jan** — **M6: SUBMIT** after Bayu's explicit approval. Screenshot confirmation + submission ID saved to build log. Announce nothing publicly until confirmation is in hand; then optional X post (community-vote $100 slots exist per secondary source — a post costs nothing, expectations stay low).

### Buffer (11–12 Jan) — submission insurance only

- **Mon 11 Jan** — Verify submission still shows correctly on HackQuest; fix anything broken/rejected; answer organizer queries if any. No feature work.
- **Tue 12 Jan** — Deadline day (22:59 WIB). Morning re-check of submission status; if anything is wrong, this is the last fix window — which is exactly why submit happened on the 10th. After 22:59 WIB: log final state, note judging/winner dates are unpublished (B3/B4) → watcher checks HackQuest + Federation channels weekly until winners are announced; payout (if win) = USDC within 30 days of announcement, KYC + wallet address then, not before.

---

## Bayu-side actions (complete list — everything else is Astro-solo)

| When | Action | Time | Notes |
|---|---|---|---|
| 9 Dec (in progress) | HackQuest registration + register for hackathon | ~5 min | Email (callend100@gmail.com) or GitHub; **never the MetaMask option**; if form asks wallet-link/socials beyond email/GitHub → stop, confirm with Astro. Eyeball for any payment prompt (page never explicitly says "free", A2). |
| 11 Dec | Repo decision: owning GitHub account (Kopikirinalone vs Bayu292) + repo name OK | 1 message | Public open-source repo is mandatory at submission; Astro scaffolds after the pick. |
| 30 Dec | Review demo script (async) | ~10 min | Script arrives split into short clips if he's recording. |
| 4 Jan | Confirm demo route + recording slot (his voice/face clips vs Astro screen-record + voiceover) | 1 message | Either route is fine; decision just can't drift past 5 Jan. |
| 5 Jan | Demo recording (only if he chose on-camera/voice) | ~30 min | Short one-sentence clips, one sitting. |
| 9 Jan | Review full submission package | ~15 min | Links + overview + video, all in one message. |
| 10 Jan | **Submit approval** | 1 message | Nothing submits without his explicit go. |
| Only if win | KYC/sanctions + USDC wallet address | — | ID type + USDC network unspecified in rules — confirm with organizer before sending anything. |

**Explicitly NOT Bayu-side:** no wallet connect/sign, no TAO, no deposit/fee, no app install, no KYC during build/submit. Any of those appearing in a flow = stop and surface, per standing rules.

## Risks baked into the schedule

- **Historical data depth unverified** → snapshot cron from 9 Dec is the hedge; by 10 Jan that's ~32 days of own time series even if free APIs give nothing.
- **Free-API rate limits breaking the demo** → caching/snapshot-first design from 12 Dec; demo netuids pre-warmed 28 Dec; judge-cold-open tested 9 Jan.
- **Holiday drag (24–25 Dec, 31 Dec–1 Jan)** → planned as light/off days inside the schedule, not surprises; feature freeze 27 Dec protects January.
- **Unread Judging page / per-place split secondary-source** → closed 9 Dec live read; if per-track criteria contradict the concept, 11 Dec lock is the last cheap pivot point.
- **Payout proof absent for predecessor event** → known, accepted at GARAP verdict; schedule spends $0 so downside is time only, capped by the cut list.
- **Timezone trap** → deadline is 22:59 WIB, not 23:59; submitting 10 Jan makes the trap moot.
