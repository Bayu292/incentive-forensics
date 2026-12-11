# Lane 17 — Community Seeding Plan (DRAFTS ONLY)

**Project:** Incentive Forensics — Bittensor Global Hackathon, Track 2 (Developer Tools)
**Status:** Planning document only. **Nothing in this file has been posted, and nothing here authorises posting.** Every post below needs Bayu's explicit, per-post approval (account, community, exact final text, exact link) before it goes anywhere.
**Window:** Seed for feedback *before* judging — i.e. after the tool/report format is stable, ideally in the 28 Dec 2026 – 4 Jan 2027 hardening window, with submission targeted ~10 Jan 2027 ahead of the 12 Jan 2027 22:59 WIB deadline. Do not seed with placeholder numbers or an unfinished demo.

---

## 1. Purpose — what seeding is for (and what it is not)

Seeding exists to earn three things judges can verify:

1. **Real-user feedback** from subnet owners, validators, and delegators — the named users of the tool — while there is still time to fix what they flag.
2. **Usage evidence** for the GTM/market part of the pitch: report views, GitHub issues/stars, substantive replies, correction requests handled well.
3. **Methodology scrutiny.** If a similarity metric is misleading, we want a subnet team to tell us *before* judges see it, not after.

Seeding is **not** for:

- Accusing any validator or subnet of copying, collusion, or wrongdoing. Ever. (See §2.)
- Vote-begging. Community-vote prize mechanics are unverified; default is **no vote ask at all** in any post. Only add one if the official rules explicitly allow solicitation, and only in the exact form they allow.
- Volume. Three thoughtful posts in the right places beat thirty drive-bys, and drive-bys get the account muted or banned — which would also kill the feedback loop.

## 2. Language discipline — signals, not accusations

This is the single biggest reputational risk of the whole project. A forensic report shared carelessly reads as an accusation, and validator communities will (rightly) push back hard. Every draft below follows these rules; any edit must keep them.

**Always say:**

- "similarity signal", "weight vectors are near-identical at block N", "effective independent voters", "decision diversity".
- The legitimate explanations, up front, in the same post as the finding: shared scoring models, owner-provided defaults, public benchmarks, common reference implementations, genuinely convergent quality judgements.
- "This does not allege wrongdoing" / "signals to investigate, not verdicts."
- The exact block height, capture time, data source, and threshold (e.g. cosine ≥ 0.99) so anyone can reproduce the number.
- An explicit invitation to correct us: "If we've misread how your subnet scores, tell us and we'll update the report."

**Never say:**

- "copying", "copiers", "collusion", "cheating", "gaming", "manipulation", "lazy validators", "fake decentralisation", or any synonym — about any real subnet or validator. (These words may appear only when describing the *simulated* attack-injection feature on synthetic/hypothetical actors, clearly labelled as simulation.)
- Rankings framed as a shame list ("worst subnets", "most centralised"). If multiple subnets are shown together, frame as a diversity spectrum and include healthy, high-diversity examples — never publish only the low-diversity cases.
- Validator names/handles attached to a finding. Reports use UIDs; posts do not tag or name individual validators. Tagging a validator under a similarity finding *is* an accusation in effect, whatever the caption says.
- Absolute claims from a single snapshot. One block is a snapshot, not a pattern; say so, and prefer time-series language ("across N snapshots over D days") once the snapshot history supports it.

**Pre-share courtesy (subnet-specific posts):** before posting a report about a specific subnet in that subnet's own community, send the draft + report link to a mod/admin or the subnet owner first (one message, template D in §6), give them a reasonable window (48–72h) to flag factual errors, and incorporate corrections before posting. This is not asking permission to publish public data — it is a factual-accuracy check and basic respect, and it converts potential critics into reviewers. If they identify a real methodology error, fix it and credit the correction publicly.

**Correction policy:** if any shared number turns out wrong, post a visible correction in the same place, update the report, and note the change. Never quietly edit a shared report.

## 3. Anti-spam rules (hard limits)

1. **One post per community, total,** for the initial share. A follow-up is allowed only for a substantive update (new feature they asked for, correction, final submission link) — not a bump.
2. **Read each server's rules and pinned posts first.** Post only in a channel that explicitly allows project/tool sharing (showcase, tools, announcements-by-permission, etc.). If no such channel exists, ask a mod where it belongs — or don't post there.
3. **No DM blasts.** DMs only to mods/owners for the §2 courtesy check, or to people who have already engaged with a public post.
4. **No cross-posting the identical text** into many subnet servers on the same day. Stagger: max 1–2 community posts per day, each tailored to that subnet's own report and findings. Identical text in five servers reads as spam even if each individual post is polite.
5. **No tagging** validators, subnet accounts, or influencers to farm reach. Tagging the hackathon/organiser account in the X thread is fine if they run a public showcase hashtag/account — verify first, tag at most one official account.
6. **Reply to every substantive comment** (in English), including critical ones, without defensiveness. Do not argue about intent; discuss method and data. If a thread turns hostile, thank people for the feedback, offer the correction channel, and stop — do not escalate, do not delete criticism.
7. **Disclose the hackathon context** in every post ("built for the Bittensor Global Hackathon, Track 2"). Undisclosed hackathon seeding reads as astroturfing when discovered.
8. **No incentivised engagement** — no giveaways, follow-for-follow, or rewards for likes/reposts/votes.
9. **Pacing for account safety:** posts go out from Bayu's account(s) at human pace, mixed with normal activity, never burst-posted. X posting itself is Bayu-side from his phone (see TOOLS.md — cloud browser is 403-blocked on x.com).

## 4. Which communities, in what order

**Tier 1 — general Bittensor spaces (start here, lowest risk):**

- Bittensor Discord: the appropriate tools/showcase channel (verify current channel name + rules live before posting; channel structures change).
- HackQuest / Federation hackathon channels, if a project-showcase space exists (verify; do not assume).
- X: one thread (§5) from Bayu's account.

**Tier 2 — subnet-specific communities (only after Tier 1 feedback is incorporated):**

- Pick **3–5 subnets maximum**, chosen for a *spread* of findings — at least one high-diversity/healthy example, at least one mid-range, at most two low-diversity — from the subnets already snapshotted (SN1, SN3, SN4, SN8, SN9, SN13, SN18, SN19, SN22, SN41, SN51, SN64). Cherry-picking only low-diversity subnets would make the whole exercise look like an exposé.
- Prefer subnets with an active, welcoming Discord and a reachable mod/owner for the §2 courtesy check.
- Each post leads with that subnet's own report and one genuinely interesting, neutral observation about *their* subnet — not a generic pitch pasted under their name.

**Tier 3 — only if Tier 1–2 go well:**

- A short write-up (DEV.to / blog) summarising methodology + what communities taught us, linked from the repo README and the submission. This doubles as judge-facing evidence of real users.

**Stop conditions:** if any community's mods decline, thank them and do not post there or re-ask. If feedback reveals a methodology flaw that changes headline numbers, pause all seeding until reports are regenerated and re-checked.

## 5. X thread draft (English, outline + draft copy)

Placeholders in `[brackets]` must be replaced with verified, live numbers at posting time — never post a placeholder, and re-verify every figure against the current report on the day. Keep each post within X's 280-character counted limit (links/domains count as 23). Post 1 opens with a big title line. Screenshots: attach the report headline chart to Post 1, the similarity-cluster view to Post 3, the attack-injection view to Post 5 (state this mapping to Bayu explicitly at handoff).

> **Post 1 (title + hook)**
> 🔍 INCENTIVE FORENSICS — how independent are validator decisions on Bittensor?
>
> I built a read-only tool that turns any netuid into a forensic report on weight similarity, staleness, and stake concentration. Signals, not accusations. 🧵

> **Post 2 (the question)**
> Yuma consensus assumes validators judge miners independently. But how independent are those judgements in practice?
>
> Incentive Forensics measures it from public metagraph data — no wallet, no keys, fully reproducible from block height + thresholds.

> **Post 3 (what it measures)**
> For any subnet it reports:
> • pairwise weight-vector similarity (cosine + support overlap)
> • similarity clusters at cosine ≥ 0.99
> • effective independent voters vs nominal voters
> • stale weights, stake & incentive concentration

> **Post 4 (example finding — neutral framing, verified numbers only)**
> Example — SN[xx] at block [N]: [X] weight-setting validators, [Y] effective independent voters after collapsing near-identical vectors.
>
> That can be legitimate: shared scoring models and owner defaults produce exactly this pattern. The point is making it visible.

> **Post 5 (attack injection)**
> It also stress-tests the snapshot: what happens to consensus if a few validators *did* copy the leader, or boost one miner? (Simulation on real data — directional, clearly labelled, no real validator is accused of anything.)

> **Post 6 (healthy example — required, do not skip)**
> Not every subnet looks the same. SN[yy] shows [high decision diversity / Z effective voters of W nominal] — the spectrum across subnets is the interesting part, and it's what subnet owners can actually act on.

> **Post 7 (ask for feedback, disclose context)**
> Built for the Bittensor Global Hackathon (Track 2, Developer Tools). Subnet owners & validators: I'd genuinely like your scrutiny — especially where the method misreads how your subnet scores.
>
> Reports + code: [link]

> **Post 8 (optional closer — corrections promise)**
> Every report states its block, source, and thresholds, and carries the same line: identical weights can be legitimate; this surfaces evidence to investigate, it does not allege wrongdoing. Corrections welcome — I'll update reports publicly.

**Thread rules:** no validator/subnet account tags attached to findings; at most one official hackathon/organiser tag if a showcase convention exists (verify live); do not quote-post other people's subnet drama to attach the thread to it; reply to critics with method details, not defensiveness; pin nothing, delete nothing (except a factual error, replaced by a visible correction post).

## 6. Discord post drafts (English)

### Template A — general Bittensor Discord (tools/showcase channel)

> **Incentive Forensics — how independent are validator weight decisions?**
>
> Hi all — I'm building a read-only developer tool for the Bittensor Global Hackathon (Track 2) and would value scrutiny from people who actually run subnets/validators.
>
> Give it a netuid and it produces a forensic report from public metagraph data: pairwise weight-vector similarity, similarity clusters (cosine ≥ 0.99), effective independent voters vs nominal voters, stale weights, and stake/incentive concentration — plus a clearly-labelled simulation of how consensus would shift under hypothetical copy/boost behaviour.
>
> Important framing: **signals, not accusations.** Near-identical weights are often legitimate (shared scoring models, owner defaults, public benchmarks). The tool makes decision diversity visible so subnet owners and delegators can investigate with evidence; it does not allege wrongdoing by anyone.
>
> Example reports: [link] · Code: [link]
>
> Especially interested in: (1) where the method misreads how your subnet scores, (2) thresholds you'd consider meaningful, (3) what you'd want in a recurring report/alert. Corrections to any number are very welcome — reports state block height, source, and thresholds so everything is reproducible.

### Template B — subnet-specific community (after §2 courtesy check, tailored per subnet)

> **A decision-diversity report for SN[xx] — feedback welcome**
>
> Hi SN[xx] team and community — I built Incentive Forensics for the Bittensor Global Hackathon (Track 2), a read-only tool that reports on validator weight similarity, staleness, and stake concentration from public metagraph data. I generated the report for SN[xx] and wanted to share it here first rather than just posting it elsewhere.
>
> Headline at block [N]: [one neutral, verified observation — e.g. "X weight-setting validators; Y effective independent voters after collapsing vectors at cosine ≥ 0.99; top-3 voter stake share Z%"].
>
> To be clear about framing: this is a similarity signal, not an accusation. Shared scoring models and owner defaults legitimately produce near-identical weights, and a single snapshot is not a pattern. Full report with block, source, and thresholds: [link]
>
> If the method misreads how SN[xx] scoring works, please tell me — I'd rather fix the tool than publish a misleading number, and I'll update the report publicly with credit for the correction. Also happy to hear what a useful recurring version of this would look like for your subnet.

### Template C — substantive follow-up (only if a real update exists)

> Quick update on Incentive Forensics, following feedback here: [specific change — e.g. "reports now show similarity across N snapshots over D days instead of a single block, and the cluster threshold is configurable"]. Updated SN[xx] report: [link]. Thanks to [people who gave feedback, only if they're happy to be named] — more corrections welcome.

### Template D — courtesy DM to a mod / subnet owner (one message, no chase)

> Hi [name] — I'm building Incentive Forensics for the Bittensor Global Hackathon (Track 2): a read-only tool that reports validator weight-similarity / decision-diversity signals from public metagraph data, explicitly framed as signals rather than accusations (shared scoring models etc. are legitimate explanations, stated in every report).
>
> I've generated the report for SN[xx] ([link]) and would like to share it in [channel] for feedback. Before I do, would you mind a quick factual sanity check? If the method misreads how SN[xx] scores, I want to fix it first. Happy to post wherever you prefer, or not at all if you'd rather I didn't. Thanks for your time either way.

If no reply after a reasonable window: one polite nudge maximum, then treat silence as "don't post in their server" and rely on Tier 1 only for that subnet. A "no" is final — thank them, do not post, do not re-ask through another person.

### Template E — correction post (if a shared number is wrong)

> Correction: the SN[xx] figure I shared on [date] was wrong — [what was wrong and why, plainly]. The corrected report is here: [link], and the original post has been edited to point to it. Thanks to [person] for catching it. Sorry for the noise.

## 7. Sequence & timeline

| Step | When | Gate |
|---|---|---|
| Report format + demo link stable; numbers re-verified | Before any seeding | No placeholders anywhere |
| Tier 1: X thread + general Discord post | ~28–30 Dec 2026 | Bayu approves exact text/account/link per post |
| Collect + incorporate feedback; fix method issues | 48–72h after Tier 1 | Pause Tier 2 if a headline number changes |
| Courtesy DMs (Template D) to 3–5 chosen subnets | ~31 Dec 2026 – 2 Jan 2027 | One DM each, no chase beyond one nudge |
| Tier 2 subnet posts (Template B), staggered 1–2/day | ~2–4 Jan 2027 | Only where mods/owners are fine with it |
| Follow-ups (Template C) only for real updates | As earned | Never a bare bump |
| Write-up (Tier 3) + evidence summary into submission | ~5–9 Jan 2027 | Quotes only with permission |
| Submit | ~10 Jan 2027 | Deadline 12 Jan 2027 22:59 WIB |

Dates are a planning scaffold, not commitments — shift them to whenever the tool is genuinely ready; seeding an unfinished tool to hit a date is worse than seeding late.

## 8. Evidence log (for the submission)

Keep a simple log as seeding happens (separate file, created only when posting actually starts — not part of this lane):

- Date, community, link to post, which report/version was shared.
- Substantive feedback received + what changed in the tool because of it.
- Corrections issued (link both versions).
- Permissioned quotes for the pitch deck/GTM summary (ask before quoting anyone by name/handle).
- Repo stars/issues and report views as supporting numbers — reported honestly, never inflated, never bought.

This log is what turns "we shared it around" into judge-verifiable traction: named user types, real criticism, visible iteration.

## 9. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Report read as accusing validators → community backlash | §2 language discipline in every draft; legitimate explanations in the same post; no names/tags; courtesy check before subnet posts; correction policy |
| Cherry-picking low-diversity subnets looks like an exposé | Mandatory spread incl. healthy example (Post 6, Tier 2 selection rule) |
| Spam perception / mod removal / account mute | §3 hard limits; channel-rules check; staggered, tailored posts; hackathon disclosure |
| Single-snapshot numbers over-claimed | Block/source/threshold on every figure; "snapshot, not pattern" language; move to time-series as history accumulates |
| Methodology error found publicly | Welcome it, fix visibly (Template E), credit the finder — handled well, this *helps* with judges |
| Vote-solicitation rule breach | Default: no vote ask anywhere; add only if official rules explicitly allow it |
| Account-safety (burst posting) | Human pacing, Bayu posts from his phone, mixed with normal activity |

## 10. Approval checklist (before ANY post goes out)

- [ ] Bayu has approved this specific post: account, community/channel, exact final text, exact link.
- [ ] Every number re-verified against the current report on posting day; block height + thresholds stated.
- [ ] No banned words (§2), no validator names/tags, legitimate explanations present, hackathon disclosed.
- [ ] Channel rules checked live; mod permission obtained where required; courtesy DM done for subnet-specific posts.
- [ ] Link opens signed-out (test in a private window) and shows the intended report version.
- [ ] Bayu is available for the next few hours to reply to comments — do not post and disappear.
