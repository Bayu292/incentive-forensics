# Lane 13 — Alerting Surface: Webhook / Telegram / Discord

**Project:** Bittensor Global Hackathon, Track 2 — *Incentive Forensics*
**Status:** Design spec (not implemented by this lane)
**Scope:** Notifications when (1) effective independent voters drop,
(2) a new ≥0.99-cosine similarity cluster forms, or (3) voter weight
staleness exceeds a threshold in epochs.
**Out of scope:** Creating accounts, bots, channels, or webhooks; handling
real tokens/keys; on-chain actions; accusing any validator of collusion.

> **Framing rule (applies to every message this system sends):** alerts report
> *similarity / diversity / freshness signals with evidence*, never verdicts.
> Near-identical weight vectors can be legitimate (shared scoring model,
> owner defaults, public benchmarks, common infrastructure). Every rendered
> message carries the disclaimer in §9.4, and templates must never use the
> words "collusion", "cheating", or "copying" as a conclusion — "similarity
> cluster" and "effective-voter drop" are the strongest permitted phrasings.

---

## 1. Design principles

1. **One canonical event, many renderers.** Rules evaluate once and emit a
   canonical JSON event (§4). Generic webhook, Telegram, and Discord are
   adapters that only *render* that event. No channel re-evaluates rules, so
   channels can never disagree about whether something fired.
2. **Epochs, not wall-clock, are the unit of truth.** All persistence,
   cooldown, and staleness logic is expressed in subnet epochs
   (`tempo` blocks), because tempos differ per subnet. Wall-clock is used
   only for delivery concerns (retry backoff, digest windows, rate limits).
3. **Alert on state transitions, not on states.** A condition that stays true
   for 50 epochs produces one `firing` event, optional escalations when it
   materially worsens, and one `resolved` event — never 50 repeats.
4. **Every alert is reproducible from stored snapshots.** Each event cites
   the snapshot block(s), the baseline window, and the exact numbers that
   crossed the threshold, so a judge or subnet owner can replay it offline.
5. **Dry-run first.** The evaluator must be runnable in shadow mode
   (evaluate + log, deliver nothing) for threshold tuning before any
   channel is enabled (§11).
6. **No secrets in payloads, logs, or this repo.** Channel credentials live
   only in environment variables / a secret store, referenced by name (§8.5).

---

## 2. Metric definitions (aligned with `src/forensics/detectors.py`)

These definitions are inherited, not re-invented, so alerts match reports:

| Metric | Definition |
|---|---|
| Voter vector | `uid → {miner_uid: share}` from normalized shares; falls back to normalized raw u16 weights when shares are absent. |
| Pair similarity | Cosine similarity of two voter vectors. |
| Similarity cluster | Connected component (union–find) of voters linked by pairwise cosine ≥ 0.99. Singletons are clusters of size 1. |
| Effective independent voters | `1 / Σ (cluster_stake_share²)` over **all** clusters (singletons included) — i.e. inverse cluster-HHI after collapsing near-identical vectors. |
| Largest cluster share | Max `stake_share` over all clusters. |
| Staleness (per voter) | `blocks_since_update / tempo`, in epochs. `null` when `last_update` or `tempo` is missing. |
| Epoch index | `floor(block / tempo)` — used to bucket samples so multiple snapshots inside one epoch cannot fake "persistence". |

**Sampling assumption:** the snapshot cron produces ≥1 snapshot per epoch per
watched subnet. The evaluator runs after each new snapshot is stored. If
snapshots arrive more often than once per epoch, only the **last valid
sample per epoch bucket** counts toward persistence/baseline logic (§7.2).

---

## 3. Architecture

```
snapshot store (data/snapshots/sn<netuid>/*.json.gz + manifest.jsonl)
        │  new snapshot stored
        ▼
┌──────────────────┐   valid?   ┌────────────────────────────┐
│  Data-quality    │ ──no─────► │ log + skip (never alert   │
│  gate (§7.1)     │            │ on suspect data)          │
└────────┬─────────┘            └────────────────────────────┘
         │ yes
         ▼
┌──────────────────┐     ┌───────────────────────────────┐
│  Rule evaluator  │────►│  Alert state store            │
│  R1 eff. voters  │     │  (per netuid+rule+fingerprint:│
│  R2 new cluster  │◄────│   state, first/last seen,     │
│  R3 staleness    │     │   peak severity, cooldown)    │
└────────┬─────────┘     └───────────────────────────────┘
         │ canonical events (firing / escalated / resolved)
         ▼
┌──────────────────┐
│  Outbox (durable │  at-least-once, idempotency key per event+channel
│  queue on disk)  │
└────────┬─────────┘
         ▼
┌─────────────┬──────────────┬───────────────┐
│  Generic    │  Telegram    │  Discord      │   adapters: render + deliver
│  webhook    │  adapter     │  adapter      │   + retry (§8)
└─────────────┴──────────────┴───────────────┘
```

Implementation notes for whoever builds this:

- **State store:** a single JSON/SQLite file under the data dir
  (e.g. `data/alerts/state.json`) is sufficient at hackathon scale; the
  evaluator is single-writer (one cron). Writes must be atomic
  (write-temp-then-rename) so a crash mid-write cannot corrupt state.
- **Outbox before delivery:** an event is persisted to the outbox *before*
  any network call. Delivery marks per-channel receipts. A crash therefore
  re-delivers (at-least-once) rather than losing an alert; receivers dedupe
  on `event_id` / `Idempotency-Key` (§8.1).
- **Evaluator is pure:** `evaluate(history, config) -> events` with no I/O,
  so it is unit-testable against fixture snapshot sequences (§10) and
  replayable over stored history for backtesting thresholds.
- **No new chain access:** the evaluator consumes stored snapshots only. It
  must never be the component that talks to the chain or holds any key.

---

## 4. Canonical event model

All three rules emit this envelope. Rule-specific numbers live in `evidence`.

```json
{
  "schema_version": "1.0",
  "event_id": "evt_9f2c1a7b4e5d48a0b1c2d3e4f5a6b7c8",
  "event_type": "effective_voters_drop",
  "status": "firing",
  "severity": "warning",
  "netuid": 64,
  "subnet_name": "example-subnet",
  "block": 6900000,
  "epoch_index": 19166,
  "tempo_blocks": 360,
  "observed_at": "2026-12-08T09:00:00Z",
  "fingerprint": "sn64:effective_voters_drop",
  "dedup_key": "sn64:effective_voters_drop:19166",
  "summary": "SN64 effective independent voters fell 29.8% vs baseline (8.42 → 5.91).",
  "evidence": { "...": "rule-specific, see §5 examples" },
  "thresholds_applied": { "...": "the config values that were in force" },
  "report_ref": "reports/sn64-b6900000.md",
  "disclaimer": "Similarity/diversity signal only — shared weight vectors can be legitimate (common scoring models, defaults, benchmarks). Not evidence of collusion."
}
```

Field rules:

- `event_type` ∈ `effective_voters_drop` | `new_similarity_cluster` |
  `cluster_growth` | `voter_staleness` | `stale_stake_share` |
  `alert_resolved` (resolution reuses the original `event_type` with
  `status: "resolved"`; `alert_resolved` is not a separate type).
- `status` ∈ `firing` | `escalated` | `resolved`. Escalation = same
  fingerprint, severity increased or a higher staleness bucket crossed.
- `severity` ∈ `info` | `warning` | `critical`.
- `event_id` = `evt_` + first 32 hex chars of
  `sha256(dedup_key + ":" + status + ":" + severity)`. Deterministic, so
  re-evaluating the same snapshot cannot mint a second identity.
- `fingerprint` identifies the *condition* (stable across epochs);
  `dedup_key` identifies one *occurrence* (fingerprint + epoch bucket).
- `summary` is one human sentence, ≤ 200 chars, numbers rounded for humans
  (2 dp for effective voters, 1 dp for percentages, 4 dp for cosines).
  Full precision stays in `evidence`.
- Hotkeys are **not** included by default — UIDs identify voters within a
  subnet and keep payloads small. (Hotkeys are public, but omitting them
  avoids implying a persistent identity accusation across UID churn.)
- `thresholds_applied` is mandatory: an alert that cannot state the bar it
  crossed is not auditable.

---

## 5. Rules

Defaults below are starting points for shadow-mode tuning (§11), all
overridable per netuid (§6). "Valid sample" = snapshot that passed §7.1,
reduced to one per epoch bucket (§7.2).

### 5.1 R1 — Effective independent voters drop

**Question it answers:** "Did this subnet's real decision diversity just
shrink materially compared to its own recent norm?"

**Baseline:** median effective-voters over the previous **14 valid epoch
samples** (minimum 7 required, lookback capped at 30 epochs, current sample
excluded). Median, not mean, so one anomalous epoch cannot poison the bar.

**Fire (warning)** when *all* hold for **2 consecutive valid samples**:

- relative drop ≥ **20%** vs baseline, **and**
- absolute drop ≥ **0.75** effective voters (kills %-noise on tiny subnets
  where 1.01 → 0.95 is "−6%" of nothing), **and**
- current effective voters < baseline − 0.75 (same thing, stated for audit).

**Fire/escalate (critical)** when any holds (persistence still required,
except the floor-crossing which fires on 1 sample because it is unambiguous):

- relative drop ≥ **35%** and absolute drop ≥ **1.5**, or
- effective voters ≤ **2.0** while baseline ≥ **3.0** (diversity floor), or
- largest cluster stake share crosses **≥ 50%** from below (single-cluster
  majority of voter stake).

**Resolve** when effective voters return to within **10%** of the baseline
that fired (hysteresis band: fire at −20%, resolve at −10%, so a value
hovering at −19%/−21% cannot flap) for 2 consecutive valid samples.

**Regime-change guard:** if nominal voter count changed by > 20% vs the
baseline window median (mass registration/deregistration, subnet reset),
suppress R1, reset the baseline, and emit at most an `info` note. A drop
caused by voters *leaving* is a different story from voters *converging*,
and the evidence must say which: include `voters_before/after`,
`clusters_before/after`, and `largest_cluster_share_before/after` so the
reader can see the mechanism.

**Example payload (canonical, abridged evidence):**

```json
{
  "schema_version": "1.0",
  "event_id": "evt_9f2c1a7b4e5d48a0b1c2d3e4f5a6b7c8",
  "event_type": "effective_voters_drop",
  "status": "firing",
  "severity": "warning",
  "netuid": 64,
  "subnet_name": "example-subnet",
  "block": 6900000,
  "epoch_index": 19166,
  "tempo_blocks": 360,
  "observed_at": "2026-12-08T09:00:00Z",
  "fingerprint": "sn64:effective_voters_drop",
  "dedup_key": "sn64:effective_voters_drop:19166",
  "summary": "SN64 effective independent voters fell 29.8% vs baseline (8.42 → 5.91).",
  "evidence": {
    "effective_voters": 5.91,
    "baseline_median": 8.42,
    "baseline_samples": 14,
    "baseline_epoch_range": [19150, 19163],
    "drop_pct": 29.8,
    "drop_absolute": 2.51,
    "nominal_voters": 41,
    "nominal_voters_baseline_median": 42,
    "clusters": 29,
    "cluster_hhi": 0.1692,
    "largest_cluster_stake_share": 0.31,
    "largest_cluster_stake_share_baseline_median": 0.18,
    "persistence_samples": 2,
    "first_breach_epoch": 19165
  },
  "thresholds_applied": {
    "warn_drop_pct": 20, "warn_drop_absolute": 0.75,
    "crit_drop_pct": 35, "crit_drop_absolute": 1.5,
    "diversity_floor": 2.0, "persistence_samples": 2
  },
  "report_ref": "reports/sn64-b6900000.md",
  "disclaimer": "Similarity/diversity signal only — shared weight vectors can be legitimate (common scoring models, defaults, benchmarks). Not evidence of collusion."
}
```

*(All example numbers in this document are illustrative, not live chain data.)*

### 5.2 R2 — New ≥0.99 similarity cluster forms

**Question it answers:** "Did voters who were previously distinguishable
just become near-identical to each other?"

**Cluster identity across epochs:** a current multi-member cluster is
matched to previous-sample clusters by member-set Jaccard similarity.
It is **new** when its best Jaccard match against any previous
*multi-member* cluster is **< 0.5** — i.e. it is not recognizably the same
group as last epoch. Subtypes:

- `new_similarity_cluster` — a genuinely new grouping (includes two
  singletons linking up, and a singleton joining an existing cluster only
  if that changes the group's identity past the Jaccard bar).
- `cluster_growth` — same identity (Jaccard ≥ 0.5) but grew: ≥1 new member
  **and** stake share increased by ≥ 5 percentage points. Reported
  separately so routine one-member churn in a long-lived cluster does not
  masquerade as a new formation every epoch.
- **Merger** (two previous clusters now one) is reported as
  `new_similarity_cluster` with `evidence.merged_from` listing both prior
  member sets — mergers are exactly the diversity-relevant event.

**Fire (warning)** when a new cluster has size ≥ 2 **and** combined stake
share ≥ **1%** of voter stake, present in **2 consecutive valid samples**
(same identity by Jaccard ≥ 0.5 between those samples).

**Fire/escalate (critical)** when any holds:

- new cluster stake share ≥ **10%**, or
- new cluster size ≥ **5**, or
- the formation pushes the largest cluster share to ≥ **50%**.

Critical clusters with stake share ≥ **25%** may fire on **1 sample**
(waiting an epoch to confirm a quarter of voter stake converging is the
wrong trade); all other criticals keep 2-sample persistence.

**Chaining guard (important):** union–find clusters can chain — A≈B and
B≈C at ≥0.99 while A≈C is 0.97. That is a *chain*, not a clique, and is a
weaker signal. Evidence must therefore include `min_pairwise_cosine`,
`median_pairwise_cosine`, and the explicit `new_edges` (pairs that crossed
0.99 since the previous sample). If `min_pairwise_cosine < 0.99`, the
summary must say "chained cluster" so readers do not over-read it.

**Trivial-vector guard:** suppress (log only) clusters where every member's
vector has support size ≤ 1 (e.g. everyone pointing at a single miner —
cosine 1.0 by construction, zero forensic content), or where the cluster's
combined stake share < **0.5%** (dust; eligible for the daily digest, never
an immediate alert).

**Resolve:** clusters do not "resolve" by dissolving silently into the
noise; emit `resolved` only if a previously-alerted cluster's identity
disappears (best Jaccard < 0.5 vs current clusters) for 2 consecutive
samples. This closes the loop for subscribers tracking a specific group.

**Fingerprint:** `sn<netuid>:cluster:<sorted member uids joined by '-'>` at
first firing; growth/escalation events keep the original fingerprint even
as membership changes, so one formation = one thread of events.

**Example payload:**

```json
{
  "schema_version": "1.0",
  "event_id": "evt_1b3d5f7a9c2e4a6b8d0f1a3c5e7a9b2d",
  "event_type": "new_similarity_cluster",
  "status": "firing",
  "severity": "critical",
  "netuid": 64,
  "subnet_name": "example-subnet",
  "block": 6900000,
  "epoch_index": 19166,
  "tempo_blocks": 360,
  "observed_at": "2026-12-08T09:00:00Z",
  "fingerprint": "sn64:cluster:12-47-103",
  "dedup_key": "sn64:cluster:12-47-103:19166",
  "summary": "SN64: new ≥0.99 similarity cluster formed — uids 12, 47, 103 (14.2% of voter stake).",
  "evidence": {
    "members": [12, 47, 103],
    "size": 3,
    "stake_share": 0.142,
    "threshold_cosine": 0.99,
    "min_pairwise_cosine": 0.9904,
    "median_pairwise_cosine": 0.9931,
    "max_pairwise_cosine": 0.9972,
    "chained": false,
    "new_edges": [
      {"a": 12, "b": 47, "cosine": 0.9931, "cosine_prev": 0.9412},
      {"a": 47, "b": 103, "cosine": 0.9904, "cosine_prev": 0.9187}
    ],
    "best_prev_jaccard": 0.0,
    "merged_from": [],
    "persistence_samples": 2,
    "first_seen_epoch": 19165
  },
  "thresholds_applied": {
    "cosine": 0.99, "min_stake_share_warn": 0.01,
    "crit_stake_share": 0.10, "crit_size": 5, "persistence_samples": 2
  },
  "report_ref": "reports/sn64-b6900000.md",
  "disclaimer": "Similarity/diversity signal only — shared weight vectors can be legitimate (common scoring models, defaults, benchmarks). Not evidence of collusion."
}
```

### 5.3 R3 — Staleness exceeds N epochs

**Question it answers:** "Are voters still steering, or are emissions being
set by weight vectors nobody has refreshed?" Two sub-rules, because one
sleepy whale and a broadly asleep validator set are different risks:

**R3a — individual voter** (`voter_staleness`), fingerprint
`sn<netuid>:stale:uid<uid>`:

- **Warning:** `epochs_since_update ≥ 3` **and** voter stake share ≥ **1%**.
- **Critical:** `epochs_since_update ≥ 6`, **or** ≥ 3 epochs with stake
  share ≥ **10%**.
- **Escalation buckets:** re-alert only when crossing the next bucket
  (3 → 6 → 12 → 24 epochs), never per-epoch. A voter stale for 30 epochs
  generates at most 4 messages total.
- **Resolve (hysteresis):** `epochs_since_update < 1` (they actually
  updated), not merely dipping under 3.

**R3b — aggregate stale stake** (`stale_stake_share`), fingerprint
`sn<netuid>:stale_share`:

- **Warning:** ≥ **20%** of voter stake has `epochs_since_update ≥ 2`.
- **Critical:** ≥ **40%**.
- Persistence 2 samples; resolve when stale share < **10%** for 2 samples.

**Guards specific to R3:**

- `last_update`/`tempo` missing ⇒ that voter is excluded from both
  numerator and denominator and counted in `evidence.excluded_unknown`;
  if excluded stake share > 25%, suppress R3b entirely (denominator is
  untrustworthy) and log a data-quality note.
- A voter who *just registered* (first seen within the staleness window)
  is exempt until they have had `warn_epochs` to set weights once —
  otherwise every new validator alerts on arrival.
- UID churn: if a UID's hotkey changed since the previous sample, treat as
  a new voter (previous staleness state discarded, no resolve spam).
- Tempo changes: if `tempo` differs from the baseline window, recompute
  epochs with the *current* tempo only and annotate
  `evidence.tempo_changed: true`; never compare epoch counts computed
  under different tempos without that annotation.

**Example payload (R3a):**

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d",
  "event_type": "voter_staleness",
  "status": "firing",
  "severity": "warning",
  "netuid": 64,
  "subnet_name": "example-subnet",
  "block": 6900000,
  "epoch_index": 19166,
  "tempo_blocks": 360,
  "observed_at": "2026-12-08T09:00:00Z",
  "fingerprint": "sn64:stale:uid88",
  "dedup_key": "sn64:stale:uid88:bucket3",
  "summary": "SN64 uid 88 has not updated weights for 3.4 epochs (4.8% of voter stake).",
  "evidence": {
    "uid": 88,
    "epochs_since_update": 3.42,
    "blocks_since_update": 1231,
    "last_update_block": 6898769,
    "stake_share": 0.048,
    "bucket_epochs": 3,
    "next_escalation_bucket_epochs": 6,
    "excluded_unknown_voters": 0
  },
  "thresholds_applied": {
    "warn_epochs": 3, "crit_epochs": 6,
    "min_stake_share_warn": 0.01, "crit_stake_share": 0.10,
    "escalation_buckets_epochs": [3, 6, 12, 24]
  },
  "report_ref": "reports/sn64-b6900000.md",
  "disclaimer": "Staleness signal only — infrequent updates can be legitimate (stable scoring, low churn). Not evidence of neglect or collusion."
}
```

Note the `dedup_key` for R3a uses the escalation bucket, not the epoch —
that is what makes "alert once per bucket" fall out of dedup naturally.

---

## 6. Configuration

One config file, per-netuid overrides merged over defaults. Channel
credentials are referenced by **environment-variable name only** — the
config file itself must be safe to commit.

```yaml
# alerts.yaml  (illustrative; no real endpoints or credentials)
defaults:
  rules:
    effective_voters_drop:
      baseline_samples: 14
      baseline_min_samples: 7
      warn_drop_pct: 20
      warn_drop_absolute: 0.75
      crit_drop_pct: 35
      crit_drop_absolute: 1.5
      diversity_floor: 2.0
      persistence_samples: 2
      resolve_within_pct: 10
      regime_change_voter_pct: 20
    new_similarity_cluster:
      cosine: 0.99
      min_stake_share_warn: 0.01
      dust_stake_share: 0.005
      crit_stake_share: 0.10
      crit_size: 5
      immediate_crit_stake_share: 0.25
      growth_stake_pp: 0.05
      persistence_samples: 2
    staleness:
      warn_epochs: 3
      crit_epochs: 6
      min_stake_share_warn: 0.01
      crit_stake_share: 0.10
      escalation_buckets_epochs: [3, 6, 12, 24]
      aggregate_min_epochs: 2
      aggregate_warn_share: 0.20
      aggregate_crit_share: 0.40
      aggregate_resolve_share: 0.10
  delivery:
    digest_window_minutes: 15        # warnings may batch; criticals never wait
    max_alerts_per_channel_per_hour: 20
    cooldown_epochs: 6               # per fingerprint, after resolve
channels:
  - name: ops-webhook
    type: webhook
    url_env: ALERT_WEBHOOK_URL        # value lives in env/secret store
    secret_env: ALERT_WEBHOOK_SECRET  # optional HMAC signing (§8.1)
    min_severity: warning
  - name: team-telegram
    type: telegram
    bot_token_env: ALERT_TELEGRAM_BOT_TOKEN
    chat_id_env: ALERT_TELEGRAM_CHAT_ID
    min_severity: warning
  - name: community-discord
    type: discord
    webhook_url_env: ALERT_DISCORD_WEBHOOK_URL
    min_severity: critical            # public channel hears only criticals
subnets:
  64: {}                              # defaults
  1:
    rules:
      effective_voters_drop:
        warn_drop_absolute: 0.5       # example per-subnet tuning
silences: []                          # §7.5
```

Routing rules:

- A channel receives an event iff `severity ≥ channel.min_severity` and
  the netuid is in the channel's optional `netuids` allowlist.
- `resolved` events go to every channel that received the corresponding
  `firing` event, regardless of current severity routing — nobody should
  be left thinking an alert is still active.
- Config is validated at startup; unknown keys, out-of-range thresholds
  (e.g. `cosine` outside (0, 1]), or a channel whose env vars are unset
  fail startup loudly in shadow mode and disable only that channel in
  live mode (never crash the evaluator).

---

## 7. False-alarm guards

The guards are the product. An alerting tool that cries wolf on a public
Discord gets muted within a week, after which it detects nothing.

### 7.1 Data-quality gate (before any rule runs)

Skip evaluation (log reason, alert nothing) when the new snapshot has:

- missing/zero `tempo`, missing block, or block ≤ previous evaluated block
  (replay/regression);
- voter count = 0, or total voter stake = 0;
- > 25% of voters with empty/zero vectors (upstream fetch truncation);
- `captured_at` older than 2 epochs vs the previous snapshot's block
  progression (stale source data masquerading as fresh);
- share-normalization failure: any voter's shares sum outside
  [0.99, 1.01] after fallback normalization.

A skipped sample does **not** reset persistence counters — it is treated as
"no observation", so one bad fetch cannot erase a forming signal, and two
bad fetches cannot manufacture one.

### 7.2 Epoch bucketing

Multiple snapshots within one epoch bucket count as one sample (the last
valid one). Without this, a cron running every 10 minutes on a 72-minute
tempo would satisfy "2 consecutive samples" in 20 minutes — persistence
would measure cron frequency, not signal stability.

### 7.3 Persistence + hysteresis (all rules)

- Fire requires the condition in **2 consecutive valid epoch samples**
  (exceptions: R1 diversity-floor and R2 ≥25%-stake formations, §5).
- Resolve thresholds are strictly inside fire thresholds (R1: −20% fire /
  −10% resolve; R3b: 20% fire / 10% resolve; R3a: ≥3 fire / <1 resolve),
  creating a dead band that prevents flap.
- After a resolve, a **cooldown of 6 epochs** per fingerprint suppresses
  re-firing unless severity would be critical. A condition oscillating
  around the bar produces one alert per cooldown window at most.

### 7.4 Noise floors (absolute + relative, always both)

Every relative threshold is paired with an absolute floor (R1: % **and**
effective-voter count; R2/R3: stake-share floors; dust suppression at
0.5%). Percentages alone explode on small subnets; absolutes alone miss
slow erosion on large ones.

### 7.5 Silences / maintenance

Config-level silences with mandatory expiry — an open-ended silence is a
forgotten mute:

```yaml
silences:
  - netuid: 64
    event_types: [voter_staleness]   # optional; default all
    until_epoch: 19200               # required; no permanent silences
    reason: "subnet upgrade window"  # required; shown in digest footer
```

Silenced events are still evaluated, state-tracked, and logged; only
delivery is suppressed, and the next digest notes "N alerts silenced
(reason)". Expired silences auto-lift and are reported once.

### 7.6 Rate limiting and digesting

- Per-channel token bucket: default **20 messages/hour**. Overflow
  warnings collapse into a digest ("7 further warnings on SN64, SN8 —
  see report refs"); criticals preempt the bucket but are themselves
  capped at 5/hour/channel with the same digest fallback, so a pathological
  subnet cannot flood a community channel.
- Warnings for the same netuid inside the **15-minute digest window**
  batch into one message with one section per event. Criticals send
  immediately and flush any pending digest for that netuid with them.
- Same-block bundling: if R1 and R2 fire from the same snapshot (common —
  a new cluster *causes* the effective-voter drop), deliver as one message
  with both sections and cross-reference ("likely related: cluster
  formation at same block"). Two pings for one underlying event is how
  alert fatigue starts.

### 7.7 Known benign patterns (documented, annotated — not suppressed)

These are annotated in evidence when detected, because silently
suppressing them would hide real signal that happens to share the shape:

| Pattern | Annotation |
|---|---|
| Cluster members all updated in the same block range | `evidence.simultaneous_update: true` — consistent with shared tooling/defaults |
| Cluster vector ≈ subnet-owner/default-like (very broad, near-uniform support) | `evidence.broad_support: true` |
| Effective-voter drop driven by voter exits, not convergence | `evidence.driver: "voter_exit"` vs `"convergence"` (from §5.1 mechanism fields) |
| Stale voter with tiny absolute stake but ≥1% share on a small subnet | stake figures shown; severity capped at warning |
| First epochs after subnet launch / tempo change | baseline not yet established ⇒ R1/R2-newness disabled until `baseline_min_samples` reached; R3 still active |

### 7.8 What never alerts

- Anything from a single snapshot that fails persistence (except the two
  named critical exceptions).
- Dust clusters (< 0.5% stake) and single-miner-support clusters (§5.2).
- Conditions already firing at unchanged severity (state machine, §3).
- Data-quality failures themselves — those go to the operator log, not to
  subscriber channels. (A separate operator-only "pipeline unhealthy"
  notice after 3 consecutive skipped samples is allowed, on the ops
  webhook only, severity `info`.)

---

## 8. Delivery channels

### 8.1 Generic webhook

- `POST` the canonical event JSON (§4) verbatim — no transformation, so
  receivers can build their own rendering/filtering.
- Headers:
  - `Content-Type: application/json`
  - `Idempotency-Key: <event_id>` (receivers dedupe retries on this)
  - `X-Forensics-Event-Type`, `X-Forensics-Severity`, `X-Forensics-Netuid`
    (cheap routing without body parsing)
  - `X-Forensics-Timestamp: <unix seconds>` and, when a secret is
    configured, `X-Forensics-Signature: sha256=<HMAC_SHA256(secret,
    timestamp + "." + raw_body)>`. Receivers should reject timestamps
    older than 5 minutes (replay guard).
- Success = any 2xx. Timeout 10 s. Retries: up to 5 attempts, exponential
  backoff 30 s → 1 m → 2 m → 4 m → 8 m with jitter; honor `Retry-After`
  on 429/503. Other 4xx = permanent failure (do not retry a malformed
  request forever); log + dead-letter.
- **SSRF guard:** webhook URLs come from operator config only, must be
  `https://`, and must not resolve to private/loopback/link-local ranges
  unless the operator explicitly allowlists the host. Event payloads never
  contain URLs supplied by chain data.

### 8.2 Telegram

- Bot API `sendMessage` to a configured chat (optionally a forum topic via
  `message_thread_id`). Endpoint shape:
  `https://api.telegram.org/bot<token>/sendMessage` — the token comes from
  env at runtime and must never appear in logs, payloads, or error strings
  (redact the URL path in any logged exception).
- `parse_mode: HTML` with **all** interpolated values HTML-escaped
  (subnet names are chain-controlled strings — treat as hostile input).
  `disable_web_page_preview: true`.
- Hard limit 4096 chars/message: templates are sized to fit; evidence is
  summarized, never dumped. If a digest would overflow, split at event
  boundaries, never mid-event.
- 429 handling: honor Telegram's `retry_after`; queue, don't drop.

**Example rendered message (R1 event from §5.1):**

```text
⚠️ SN64 example-subnet — effective voters drop
Effective independent voters: 8.42 → 5.91 (−29.8% vs 14-epoch median)
Nominal voters 41 · clusters 29 · largest cluster 31.0% of voter stake
Block 6,900,000 · epoch 19166 · persisted 2 samples
Report: reports/sn64-b6900000.md
Signal only — shared vectors can be legitimate. Not evidence of collusion.
```

Severity icons: `info` ℹ️ · `warning` ⚠️ · `critical` 🚨 · `resolved` ✅.
Resolved messages lead with "Resolved:" and restate the original summary
plus current value, so the thread reads standalone.

### 8.3 Discord

- Incoming-webhook `POST` with one embed per event (max 10 embeds and
  6000 total chars per message — digest bundling respects both).
- `allowed_mentions: {"parse": []}` on **every** payload, unconditionally.
  Subnet names/member labels are chain-controlled; an unescaped `@everyone`
  in a subnet name must never ping a server. Role pings, if ever wanted,
  are an explicit per-channel config opt-in naming the role ID — never
  derived from event content.
- Embed color by severity: info `0x3498DB`, warning `0xF1C40F`,
  critical `0xE74C3C`, resolved `0x2ECC71`.
- Footer carries `event_id` (short form) + disclaimer; timestamp field =
  `observed_at`.

**Example payload (R2 event from §5.2):**

```json
{
  "username": "Incentive Forensics",
  "allowed_mentions": {"parse": []},
  "embeds": [
    {
      "title": "🚨 SN64 — new ≥0.99 similarity cluster",
      "description": "Uids 12, 47, 103 formed a ≥0.99-cosine cluster holding 14.2% of voter stake.",
      "color": 15158332,
      "fields": [
        {"name": "Members", "value": "12, 47, 103", "inline": true},
        {"name": "Stake share", "value": "14.2%", "inline": true},
        {"name": "Cosine (min/med/max)", "value": "0.9904 / 0.9931 / 0.9972", "inline": true},
        {"name": "New edges", "value": "12–47 (0.9412 → 0.9931)\n47–103 (0.9187 → 0.9904)", "inline": false},
        {"name": "Block / epoch", "value": "6,900,000 / 19166", "inline": true},
        {"name": "Report", "value": "reports/sn64-b6900000.md", "inline": true}
      ],
      "footer": {"text": "evt_1b3d5f7a… · Signal only — shared vectors can be legitimate. Not evidence of collusion."},
      "timestamp": "2026-12-08T09:00:00Z"
    }
  ]
}
```

### 8.4 Delivery semantics (all channels)

- **At-least-once** with deterministic `event_id` ⇒ effectively-once for
  any receiver that dedupes. Ordering is preserved per fingerprint
  (firing before escalated before resolved); across fingerprints, no
  ordering guarantee is promised.
- **Dead-letter:** after retries exhaust, the event+channel pair lands in
  `data/alerts/deadletter.jsonl` with the last error (secrets redacted).
  A CLI replay (`alerts replay-deadletter`) re-queues them; nothing is
  silently dropped.
- **Health:** last successful delivery per channel is recorded; the ops
  digest flags channels failing > 1 hour. Subscriber channels never
  receive meta-alerts about the alerting system itself.

### 8.5 Secrets handling

- Credentials exist only as env vars / secret-store entries named in
  config (§6). They are read at delivery time, held in memory, and never
  written to state, outbox, logs, or payloads.
- Log redaction: strip URL paths for Telegram (token in path), strip query
  strings for Discord/webhook URLs, and never log request headers.
- This lane creates **no** bot, channel, webhook, or account, and the spec
  contains no real endpoints or credentials — placeholders only. Wiring a
  real channel is an operator action with their own credentials.

---

## 9. Message content standards

1. **Lead with netuid + what changed + magnitude.** A reader skimming a
   phone notification should get the whole story from line 1.
2. **Always show the comparison**: baseline value and window (R1),
   previous cosine (R2 edges), threshold bucket (R3). A number without
   its bar is trivia.
3. **Always cite block + epoch + report ref** for reproducibility.
4. **Disclaimer on every message** (short form in chat channels, full form
   in webhook payloads). No exceptions for criticals — those are exactly
   the messages most likely to be screenshotted out of context.
5. **No identity language.** UIDs, not hotkeys/names; "cluster formed",
   not "validators colluded"; "has not updated", not "abandoned".
6. **Rounding:** effective voters 2 dp, percentages 1 dp, cosines 4 dp,
   epochs stale 1 dp in prose (full precision in webhook evidence).

---

## 10. Testing plan

- **Unit (pure evaluator):** fixture snapshot sequences per rule —
  clean fire, clean resolve, flap around threshold (expect 1 fire, 0
  extra), persistence interrupted by a data-quality skip (expect fire
  delayed, not reset), regime change (expect suppression + baseline
  reset), cluster chaining (expect `chained: true` wording), cluster
  merger/growth identity, dust/trivial-vector suppression, staleness
  buckets 3→6→12 with no per-epoch repeats, new-validator exemption,
  UID hotkey churn.
- **Golden payloads:** canonical JSON + Telegram text + Discord embed for
  each event type/severity/status, snapshot-tested so template changes are
  reviewed diffs. Include a hostile subnet name fixture
  (`@everyone <b>x</b> & "quotes"`) proving escaping + `allowed_mentions`.
- **Delivery:** mock servers for 2xx / 429+`Retry-After` / 500 / timeout /
  permanent 4xx; assert backoff schedule, idempotency header stability
  across retries, dead-letter on exhaustion, secret redaction in logs.
- **Backtest:** replay stored snapshot history for the 12 demo subnets in
  shadow mode; report alerts/subnet/week per rule. Any default that would
  have produced > ~2 warnings/subnet/week on history gets retuned before
  live enablement — that rate is the fatigue budget.

---

## 11. Rollout

1. **Shadow mode (≥ 7 days or ≥ 50 epochs/subnet, whichever longer):**
   evaluate + log + outbox, deliver nothing. Review would-have-fired
   events against reports; tune per-subnet thresholds.
2. **Ops-only live:** enable the generic webhook / private Telegram at
   `warning`+. Confirm delivery, dedup, and resolve behavior end-to-end.
3. **Public live:** enable Discord (or public Telegram) at `critical`
   first; lower to `warning` only after two quiet weeks at critical.
4. **Ongoing:** weekly review of alert volume vs the fatigue budget;
   threshold changes go through config with the backtest re-run, never
   ad-hoc edits during an incident.

Proposed CLI surface (for the implementing lane):

```
alerts evaluate --netuid 64 [--dry-run]     # run evaluator on latest snapshot
alerts backtest --netuid 64                 # replay history, print would-fire list
alerts test --channel <name>                # send one synthetic info event
alerts list [--state firing]                # current alert states
alerts replay-deadletter                    # re-queue failed deliveries
```

`alerts test` sends a clearly-labeled synthetic event
(`event_type` unchanged, `evidence.synthetic: true`, summary prefixed
`[TEST]`) so channel wiring can be verified without faking a real signal.

---

## 12. Acceptance criteria

- [ ] Evaluator is pure and deterministic: same history + config ⇒ same
      events, same `event_id`s, byte-identical canonical payloads.
- [ ] R1/R2/R3 fire/resolve/escalate exactly per §5 on fixture sequences,
      including every guard in §7 (each guard has a failing-without-it test).
- [ ] No message is deliverable without block, epoch, thresholds applied,
      and disclaimer.
- [ ] Telegram/Discord renderings pass escaping fixtures; Discord payloads
      always carry `allowed_mentions: {"parse": []}`.
- [ ] Retries honor `Retry-After`, reuse `Idempotency-Key`, and dead-letter
      instead of dropping; no secret appears in any log line (grep test).
- [ ] Shadow-mode backtest report exists for the demo subnet set with
      alerts/subnet/week per rule, and defaults fit the fatigue budget.
- [ ] Same-block R1+R2 co-firing delivers as one bundled message per
      channel.

## 13. Open decisions (for parent/operator, not blocking the spec)

1. Public channel choice (Discord vs Telegram) and whether public routing
   ever drops below `critical`.
2. Whether `report_ref` becomes a public URL once reports are hosted —
   payload already carries it as an opaque string, so this is config-only.
3. Digest cadence for `info`/dust items (daily summary vs none).
4. Per-subnet threshold tuning ownership once subnet owners subscribe —
   operator-tuned vs owner-requested with operator approval.
