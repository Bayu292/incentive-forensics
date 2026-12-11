# Lane 18 — Risk Register: Track 2 "Incentive Forensics"

**Source:** `~/workspace/bittensor-global/PHASE-1-REPORT.md` (Phase 1 verification, 8 Dec 2026)
**Scope:** The seven named risk surfaces only — payout-proof absence, unread Judging page,
Taoswap dependency/ToS, OTF rate limits, defamation/framing, SDK v11 churn, deadline timezone.
**Context anchors:** Track 2 pool $3,000 (1st $1,500 / 2nd $1,000 + 5×$100 community-vote,
per-place split secondary-source only, C3–C5); deadline Tue 12 Jan 2027 22:59 WIB
(= 23:59 UTC+8, B1/B2); submit target 10 Jan; $0 build path, no wallet/sign/KYC to enter.
**Rule for this register:** every risk gets a mitigation (what we do now), a trigger
(the observable event that escalates it), and a contingency (what we do when the trigger fires).
No risk below is a FAIL gate today; two (R1, R2) are the report's named caveats.

## Summary

| # | Risk | Likelihood | Impact | Rating | Owner | First review |
|---|---|---|---|---|---|---|
| R1 | Payout-proof absence (predecessor event) | Medium | High (prize = $0 despite win) | 🔴 High | Bayu + Astro | 11 Dec, then at winner announcement |
| R2 | Judging page unread (per-track criteria unknown) | High (currently unread) | High (build aimed at wrong rubric) | 🔴 High until read | Astro (live browser) | **Before concept lock, ≤11 Dec** |
| R3 | Taoswap dependency / ToS unknown | Medium | Medium–High (data source cut mid-build/demo) | 🟠 Medium-High | Astro | Week 1 (9–11 Dec) |
| R4 | OTF public-endpoint rate limits (~1 req/s/IP) | High if naive polling | Medium (snapshot gaps, broken live demo) | 🟠 Medium-High | Astro | First snapshot run |
| R5 | Defamation / accusation framing vs named validators | Medium | High (reputation, takedown, judge backlash) | 🔴 High | Astro, Bayu approves public wording | Every public artifact |
| R6 | SDK v11 churn (breaking rewrite, fast cadence) | High over 35 days | Medium (broken queries near deadline) | 🟠 Medium | Astro | 28 Dec dependency freeze |
| R7 | Deadline timezone error / silent page edit | Low if dual-labelled | Critical (miss = zero) | 🟠 Medium (catastrophic tail) | Astro + Bayu | 4 Jan + 48h before deadline |

Review cadence: re-score this register at each schedule gate in the report §8 —
11 Dec (concept lock), 19 Dec (core v1), 4 Jan (hardening), 9 Jan (submit dry-run).
A risk whose trigger fires between gates is escalated to Bayu the same day, not held for the gate.

---

## R1 — Payout-proof absence

**Evidence (report §4, D5–D8, D10):** The predecessor Bittensor Subnet Ideathon
(Jan–Apr 2026, same organizers, $18k+, winners named 22 Apr 2026) has **no payout proof
anywhere** — no tx, receipt, or "prizes distributed" announcement. Equally, **no non-payment
complaints** were found. HackQuest's disclaimer puts reward distribution on the host
(Federation, an Opentensor Foundation initiative), not HackQuest (D7). Who funds the $17k
is UNVERIFIED (D10); no named sponsors. Payout terms that exist: on-chain USDC within
30 days of winner announcement, KYC/sanctions + valid wallet (C6, C7); USDC network,
KYC document type, and tax/withholding are all unstated (C6, A3, C8). Judging window and
winner-announcement date are unpublished (B3, B4), so the 30-day clock's start is itself unknown.

**Why it matters:** realistic judged-prize odds are ~5–10% (G12); if payout reliability is
also <100%, expected value shrinks further. The exposure is bounded only if spend stays $0 —
the real cost at risk is 60–120h of build time (G4), not cash.

**Mitigations (now):**
1. **Hard $0 cap for the whole build.** No API top-ups, no paid tiers, no card attach for
   this garapan. Any spend request converts R1 from time-risk to cash-risk and needs Bayu's
   explicit go with this register attached.
2. **Effort cap tied to the schedule, not open-ended.** Build to the §8 plan (submit 10 Jan);
   no scope creep past hardening week justified by "the prize will cover it."
3. **Evidence pack from day one:** dated screenshots/exports of the hackathon page (prize,
   deadline, payout terms), registration confirmation, submission receipt. If payout is ever
   disputed, the claim rests on the terms as published at entry, not memory.
4. **One polite public-channel question** (Federation hub / HackQuest workshop / Bittensor
   Discord, D12) asking who funds the pool and on which network USDC pays out — asked as a
   builder planning payout logistics, never as an accusation. Answer (or silence) is logged.
5. **KYC/wallet only if he wins**, per report §9.5 — confirm USDC network in writing from
   the organizer before sending any address; never send ID documents to an unverified
   requester claiming to be the organizer.

**Triggers → contingency:**
- **Any fee, deposit, wallet-connect/sign, or paid tier appears** at registration or submission
  → STOP, do not pay/sign, escalate to Bayu same day (standing wallet-confirmation rule).
  This would contradict A2/A6 and re-open the gate verdict.
- **A credible non-payment complaint** about the Ideathon or this event surfaces → downgrade
  effort to minimum viable submission, reallocate remaining hours, tell Bayu before further build.
- **Winner announcement + 30 days pass with no payout and no organizer update** → escalate in
  writing to Federation and HackQuest with the evidence pack; log dates; do not accuse publicly
  until the written route has had a reasonable window.
- **Payout request asks for anything beyond KYC + USDC address** (e.g. seed phrase, "gas fee"
  to release prize, signing a transaction) → treat as scam pattern, refuse, verify via official channel.

**Residual risk:** cannot be mitigated to zero — organizer is foundation-adjacent and the pool
is modest, which cuts both ways (report §4). Accepted consciously at $0 spend; not accepted
for any cash outlay.

---

## R2 — Judging page unread

**Evidence (report §5, E13–E15, C3–C5, E16):** Per-track judging criteria sit on a separate
"Judging page" that text fetch could not read — UNVERIFIED. The published overall rubric
(Incentive mechanism design 30% / Technical execution 25% / Market 15% / Suitability 10% /
Scalability 10% / GTM 10%) is worded Track-1-centrically (testnet/miners), so its fit to
Track 2 is assumed, not confirmed. No named judges found (E15). The per-place prize split
and community-vote mechanics (voting window, anti-sybil, who votes) are secondary-source
only (TAO Daily), reconciling exactly to track totals but PARTIALLY UNVERIFIED. HackQuest
also rate-limited fetches (HTTP 429) during the sweep, so several reads rest on
search-indexed copies hours–3 days old.

**Why it matters:** Incentive Forensics is deliberately aimed at the 30% incentive-mechanism
criterion "from the tooling side." If Track 2's actual criteria weight e.g. live adoption,
deployed users, or SDK ergonomics instead, a mechanism-heavy build is aimed at the wrong
target — and with one project in one track per person (A10), there is no second bet.

**Mitigations (now):**
1. **Live-browser read of Judging + prizes tabs is a hard gate before concept lock (≤11 Dec)**
   — the report's own recommended closer (§0, §6). Archive dated screenshots of both tabs
   plus the registration form in the build folder.
2. **Design to satisfy both rubrics until read:** the build already hits two named T2
   categories (monitoring/analytics + consensus anomalies, E5) and the overall 30% criterion;
   keep GTM/user story (subnet owners, validators, delegators) explicit so a Market/GTM-heavy
   T2 rubric is still served.
3. **Community-vote realism:** 5×$100 of the T2 pool is vote-based and Bayu's X following is
   weak (G12) — plan to win on judged criteria; treat any vote prize as bonus, never as the
   strategy. No vote-buying/bot activity under any mechanics the page reveals.
4. **Fallback decision date:** if the page still cannot be read by 11 Dec, proceed on the
   overall rubric + T2 category list (documented assumption), and re-attempt the read at
   every weekly gate — do not stall the snapshot cron waiting for it (data accumulation is
   rubric-independent).

**Triggers → contingency:**
- **T2 criteria contradict the concept** (e.g. require a published package, live users, or a
  category Incentive Forensics doesn't fit) → re-scope features within 48h of the read;
  if the contradiction is fundamental, escalate to Bayu with the Subnet Preflight alternate
  (report §7.2) before 19 Dec, while a pivot is still cheap.
- **Per-place split differs from TAO Daily** (e.g. a 3rd place exists, or vote share is larger)
  → update EV/odds note and effort allocation; no build change unless vote share dominates.
- **Named judges revealed with known affiliations** (e.g. a validator/subnet team we might
  flag in demo data) → feeds R5: demo examples must not single out a judge-affiliated
  validator; anonymize or use synthetic injection for that case.
- **Judging/winner dates published** → start the R1 payout clock planning and the
  thread/repo freeze discipline (no deleting/protecting submission artifacts until winners).

**Residual risk:** Low once read; High every day it stays unread past concept lock. This is
the cheapest risk on the register to close — one browser pass.

---

## R3 — Taoswap dependency / ToS

**Evidence (report §1 A9, §6 F4/F5/F8/F19):** Taoswap's no-key data API (300–600 req/min)
is the most generous free data route found, and its faucet (τ1/day, no wallet) exists —
but the report does **not** verify Taoswap's Terms of Service, redistribution rights, or
historical weight-data depth. Concept 1's core dependency — historical metagraph/weight
data at usable depth — is explicitly UNVERIFIED (§10). A no-key free API carries no SLA:
limits, schema, or access can change or be withdrawn without notice, and our egress IP
can be blocked without recourse.

**Why it matters:** if ingestion, the demo, or the "replay over history" story rests solely
on Taoswap, a ToS prohibition (e.g. on redistribution, commercial use, or automated access),
an IP block, or shallow history breaks the build's central claim — possibly during judging,
when the live demo is being clicked.

**Mitigations (now):**
1. **Read Taoswap's ToS (and robots/usage policy) in week 1, before building on it.**
   Log: permitted use, attribution requirement, redistribution of derived reports,
   rate-limit terms. If ToS is silent or ambiguous, prefer the official OTF route as primary
   and Taoswap as enrichment only.
2. **Source-abstraction layer from the first commit:** ingestion talks to an internal
   interface; Taoswap, OTF RPC/SDK, Taostats free (5/min, 10k credits/mo), and Backprop
   free key (10/min, 20k/mo) are interchangeable adapters (F8). No Taoswap schema leaks
   into detectors or UI.
3. **Own the dataset:** snapshot cron from 9–11 Dec (report §8) builds our own time series
   in vendor-neutral format, so January replay does not depend on any vendor's history depth
   or continued goodwill. Snapshots we collected are ours to demo from.
4. **Respect published limits with headroom** (self-throttle well under 300/min), identify
   honestly (no UA spoofing, no IP rotation to evade limits), cache aggressively.
5. **Demo must run from cached/snapshotted data** with live fetch as enhancement, never as
   the only path (F19 demo risk).

**Triggers → contingency:**
- **ToS prohibits the intended use** (redistribution of reports, automated collection,
  hackathon/commercial context) → drop Taoswap as a source immediately; primary becomes
  OTF RPC + own snapshots, Taostats/Backprop for enrichment. Do not "use it anyway quietly."
- **403/429 from Taoswap, schema change, or history depth proves too shallow** in week-1
  proof → switch adapter priority, increase snapshot frequency within OTF limits (R4),
  and adjust the replay story to the depth we actually own. Report the depth honestly in
  the submission — never claim history we don't have.
- **Taoswap requires a key/account mid-build** → free key via email is acceptable solo work;
  anything requiring wallet-connect, payment, or card → stop and escalate (R1 $0 cap).

**Residual risk:** Medium after abstraction + own snapshots; the concept survives losing
Taoswap entirely, at the cost of thinner history. Unacceptable only if we skip the ToS read
and discover the problem after building on it.

---

## R4 — OTF rate limits

**Evidence (report §6, F2/F6/F19):** Public OTF endpoints (finney/test/lite/archive.opentensor.ai)
allow ~1 req/s/IP. Metagraph data is wide (many netuids × validators × weight vectors), so
naive per-validator or per-netuid polling will throttle fast. The report flags this directly:
"naive live demo breaks on Taostats-free/OTF limits — cache/snapshot by design" (F19).
Our VM egress is a shared datacenter IP, so the effective budget may be shared with other
tenants' traffic — assume less than the nominal limit.

**Why it matters:** two failure modes — (a) snapshot cron silently gaps, destroying the
time series the replay feature needs; (b) the live demo/judge click hits 429s and looks broken.
Both are self-inflicted and preventable; neither requires spending money.

**Mitigations (now):**
1. **Request budget by design:** stagger snapshot jobs across netuids, batch queries where
   the API allows, prefer archive/lite endpoints for historical reads, and keep sustained
   rate well under 1 req/s (target ≤0.5 req/s average) to leave headroom.
2. **Cache-first architecture:** detectors and UI read from the local snapshot store;
   live chain reads happen only in the ingestion job and an explicit "refresh" action
   with its own throttle.
3. **Backoff with jitter + circuit breaker** on 429/5xx; a throttled run degrades to
   fewer netuids that cycle rather than hammering. Never rotate IPs or otherwise evade limits.
4. **Snapshot health logging:** every run records success/gap per netuid; gaps are visible
   in the data model (replay shows "no snapshot" honestly) instead of interpolated silently.
5. **Precomputed demo dataset** shipped with the repo so judges can evaluate detectors
   offline even if every live endpoint is down (also covers R3).

**Triggers → contingency:**
- **>10% of snapshot requests 429 in a run, or two consecutive gapped cycles** → halve
  polling frequency / netuid coverage, shift reads to archive endpoint and Taoswap/Taostats
  adapters (R3), and note the reduced cadence in methodology docs.
- **Persistent throttling at minimal cadence** → snapshot only a curated set of high-value
  netuids (flagships + demo set) and say so in the submission; depth on few subnets beats
  gaps on all.
- **Demo-day endpoint outage** → demo runs on precomputed dataset + recorded walkthrough
  video (already a deliverable, E17); live mode labelled as such with graceful error state.

**Residual risk:** Low–Medium. Limits constrain cadence/coverage, not feasibility — as long
as the design assumes throttling from day one instead of discovering it in January.

---

## R5 — Defamation / framing risk

**Evidence (report §7.1):** The concept flags validator weight-copying, collusion clusters,
and staleness on real mainnet data, naming real validators/subnets. The report's own guardrail:
"Frame flags as 'similarity signals', evidence-linked, never accusations." Weight similarity
has innocent explanations (validators legitimately converging on the same high-performing
miners, shared signals, bond mechanics), so similarity ≠ intent, and a public "collusion
detected" label against an identifiable operator is exactly the kind of claim that draws
complaints, takedown demands, and judge backlash — regardless of its technical merit.
HackQuest's ToS is Singapore-law/SIAC (D11) and Bayu is Indonesia-based; the practical risk
is reputational and contest-related first, legal second, but neither is worth courting for
a $1,500 first prize.

**Why it matters:** one accusatory demo screenshot can (a) alienate the subnet-owner/validator
users the GTM story depends on, (b) read to judges as a drama tool rather than infrastructure,
and (c) create a correction/takedown fight during the judging window. Framing is a product
decision, not copy polish.

**Mitigations (now):**
1. **Neutral vocabulary everywhere** — UI, report export, README, demo video, pitch:
   "similarity cluster," "stale weights," "emission shift," "signal," "worth a look."
   Banned in product copy: "collusion detected," "cheater," "fraud," "copycat," "guilty,"
   and any ranking of "worst offenders." Attack-injection is labelled simulation on a snapshot.
2. **Evidence-linked, method-first presentation:** every flag shows the underlying data,
   block/timestamp, detector definition, threshold, and known innocent explanations.
   A visible methodology + limitations page ships with the tool, including
   "similarity is not proof of coordination or intent."
3. **No intent claims, no identity doxxing:** validators referenced by hotkey/UID as already
   public on-chain; no attempt to link hotkeys to real-world persons beyond what operators
   themselves publish.
4. **Demo-example hygiene:** prefer anonymized UIDs or the synthetic attack-injection case
   for headline demo moments; if a real cluster is shown, it is presented as a worked
   example of the signal with caveats on screen. Extra care if R2 reveals judge affiliations.
5. **Correction channel:** README/report footer carries a contact for operators who believe
   a flag is wrong, with a commitment to review and annotate. Bayu approves any public
   wording that names a specific operator before it ships.

**Triggers → contingency:**
- **An operator complains or disputes a flag** → respond promptly and non-defensively,
  review the underlying data, annotate or retract the specific report if the signal is
  explained; log the exchange. Do not argue intent in public.
- **Detector false-positive found** (flagged cluster has a documented innocent cause) →
  add it to limitations/methodology as a known pattern, tune thresholds, and note the fix
  in the repo — this is credibility-positive if handled openly.
- **Press/social pickup frames the tool as an accusation engine** → publish the methodology
  clarification, correct the framing once, do not amplify callouts of named operators.
- **Organizer/judge raises framing concern** → point to methodology page and neutral-copy
  audit; offer anonymized demo mode (already built per mitigation 4).

**Residual risk:** Medium-Low with disciplined copy; the underlying data is public and
truthful presentation of it is defensible, but perception risk never reaches zero when
real operators are identifiable. The mitigation is language + evidence, applied to every
artifact, not just the landing page.

---

## R6 — SDK v11 churn

**Evidence (report §6, F1/F3/F10/F17):** `bittensor` v11.3.8 stable (4 Dec 2026) is a
breaking rewrite vs v10 and "moves fast — pin the version." Chain runtime is spec 498
(3 Dec) with ~3-day upgrade cadence (F2). The official subnet template still targets SDK v10
with v11 compatibility unverified (F17) — a warning about how quickly examples rot.
VM Python 3.12.3 is inside the supported 3.10–3.14 range. We have 35 days of build during
which both SDK and runtime will move.

**Why it matters:** an unpinned `pip install bittensor` in January (by us, or by a judge
following the README) can pull a version whose API differs from what the code was written
against — breaking ingestion or the judge's first run, the worst possible first impression.
Runtime upgrades can likewise change query behaviour under a working SDK.

**Mitigations (now):**
1. **Pin exact versions everywhere:** `bittensor==11.3.8` (or whichever version week-1 proof
   validates) in requirements + lockfile; README setup uses the pinned file, never bare installs.
2. **Adapter isolation:** all SDK calls live behind the R3 source-abstraction layer, so an
   SDK break is a one-module fix, not a codebase-wide hunt. Prefer stable read paths
   (metagraph/weights queries); avoid exotic SDK surface.
3. **Recorded-fixture contract tests:** detectors test against saved snapshot fixtures, so
   SDK/runtime changes are detected as ingestion diffs, not silent detector corruption.
4. **Fresh-install proof in week 1** (report §6: SDK installs + read-only metagraph query
   from VM) and again at hardening (28 Dec–4 Jan) from a clean venv following only the README.
5. **Dependency freeze from 28 Dec:** no upgrades after freeze except a fix for a proven
   breakage; curiosity upgrades wait until after submission.

**Triggers → contingency:**
- **New SDK minor/major or runtime spec bump breaks a query** → timebox diagnosis to half a
  day; first fallback is the direct-RPC/other-adapter path (R3), second is a pinned-version
  workaround, last is upgrading the pin with full contract-test re-run. Escalate to Bayu only
  if the break threatens the 10 Jan submit target.
- **Judge-environment risk** (their Python outside 3.10–3.14, install failure) → README
  states Python range up front and the precomputed demo dataset (R4) lets evaluation proceed
  without a live SDK install.
- **Security advisory in a pinned dependency** → evaluate exposure (read-only tool, no keys,
  no funds — blast radius is small); upgrade only the affected package, re-run contract tests.

**Residual risk:** Low with pinning + isolation. Churn is certain; breakage is optional.

---

## R7 — Deadline timezone

**Evidence (report §2, B1/B2/B5/B6/B10):** Submission deadline is **Tue 12 Jan 2027,
23:59 UTC+8 = 22:59 WIB** (weekday `date -d`-verified). Two named traps: reading it as UTC
(8-hour error) and submitting at 23:59 WIB (1 hour late). No changelog exists on the page,
so silent edits cannot be ruled out; re-check in January. No separate registration deadline —
rosters lock at the submission deadline. Submit target is 10 Jan, a 2-day buffer.
HackQuest rate-limited fetches (429) during verification, so last-minute page access is
not guaranteed either.

**Why it matters:** this is the only risk whose impact is total and irreversible — a
one-hour timezone slip converts 35 days of work into a non-entry, with no appeal route
documented.

**Mitigations (now):**
1. **Dual-label every date, everywhere:** "12 Jan 2027 22:59 WIB (23:59 UTC+8)" in the
   registry, calendar, README, and every status report to Bayu. Never a bare "23:59."
2. **Submit target 10 Jan** (report §8) with dry-run 5–9 Jan: repo public, video uploaded,
   deck/GTM summary done, form fields rehearsed — so 10 Jan is a submission, not a build day.
3. **Re-verify the live page** at 4 Jan gate and again 48h before deadline; screenshot the
   deadline line each time and diff against the archived copy (silent-edit detection).
4. **Calendar holds in WIB** for: 9 Jan dry-run complete, 10 Jan submit, 11 Jan 22:59 WIB
   last-resort escalation point. Bayu sees the same holds.
5. **Submission receipt archived** (screenshot + confirmation state) the moment it lands;
   verify the entry appears under the correct track before closing the laptop.

**Triggers → contingency:**
- **Page deadline/countdown differs from archived copy by any amount** → treat the *earlier*
  of the two as binding until clarified, recalculate all holds, inform Bayu same day.
- **Not submitted by 11 Jan 22:59 WIB** (24h before lock) → escalate to Bayu immediately,
  submit whatever is complete rather than polishing; a submitted imperfect entry beats a
  perfect unsubmitted one.
- **HackQuest down/429 on submit day** → retry on a spaced cadence (no hammering), try the
  alternate browser route, and document attempts with timestamps for any organizer appeal.
  The 2-day buffer exists precisely so this is an inconvenience, not a catastrophe.
- **Extension announced** → keep the 10 Jan target anyway; use found time for polish only
  after a valid submission is already in (edit/resubmit only if the platform clearly allows it).

**Residual risk:** Low with buffer + dual-labelling; catastrophic only if the buffer is
spent on features. Protect the buffer.

---

## Consolidated kill / pivot criteria

Stop or pivot — with Bayu's decision, not unilaterally — if any of these fire:

1. Any payment, deposit, wallet-sign, or KYC demand appears **before** winning (R1) → gate verdict re-opens.
2. Judging page (R2) shows Track 2 criteria the concept cannot satisfy and a pivot is still cheap (before 19 Dec).
3. Taoswap ToS **and** OTF limits together leave no lawful, workable data path at usable depth (R3+R4).
4. A credible non-payment complaint against the organizer surfaces (R1) → downgrade to minimum viable entry.
5. Framing complaint escalates beyond a correctable dispute (R5) → anonymized-only mode or pause public reports.

Absent those, residual risk is accepted at $0 spend: the build's downside is bounded time,
the upside is a judged-prize shot at $1,000–$1,500 plus a reusable open-source tool.
