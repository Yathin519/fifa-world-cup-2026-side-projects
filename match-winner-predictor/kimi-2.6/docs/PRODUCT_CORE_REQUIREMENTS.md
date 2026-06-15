# PRODUCT_CORE_REQUIREMENTS.md — Kimi 2.6

> **This is the first thing to implement.** The hidden-prediction + reveal mechanic — not the xG
> model — is the product's primary differentiator. Thousands of students ship xG dashboards; very
> few ship a social prediction platform with cryptographic commitments and reveal-gating. This
> document specifies that core subsystem end-to-end: prediction lock, reveal contract, leaderboard,
> and challenge mode, plus the anti-cheat and audit guarantees that make it trustworthy.
>
> Phase 1 (MVP) builds **only** what is described here, plus auth, a static match DB, and a
> Railway deploy. Everything in `PRODUCT_ROADMAP.md` Phase 2+ comes after this is solid.

---

## 0. The "wow" moment we are building toward

> A user predicts `Brazil 2-1 Spain, Neymar 87'`. Their prediction is **sealed and hidden** — nobody,
> not even their friends, can see it. The match kicks off; the prediction is now **locked and
> immutable**. The match ends. The user clicks **Reveal**. Everyone sees what they called, the score
> updates, and the leaderboard moves. The prediction is provably unmodified since before kickoff.

If a demo can do exactly that, Phase 1 is a success. Build for that sentence.

---

## 1. Prediction state machine (the load-bearing subsystem)

The hidden-prediction system is a **first-class architectural subsystem**, not a UI feature. Every
prediction moves through a strict, append-only state machine:

```
DRAFT ──(submit)──► LOCKED ──(kickoff time reached)──► HIDDEN
                       ▲                                  │
                       │ (edits allowed only here)        │ (owner clicks Reveal,
                       └──────────────────────────────────┘  match must be FT or LIVE per policy)
                                                          ▼
                                  HIDDEN ──(reveal)──► REVEALED ──(match FT + scoring)──► SCORED ──► ARCHIVED
```

| State | Meaning | Who can read payload | Mutable? |
|---|---|---|---|
| `DRAFT` | Being composed; not yet submitted | Owner only | Yes (owner) |
| `LOCKED` | Submitted + committed (hash sealed). Pre-kickoff | Owner only | **No payload edits** — sealed |
| `HIDDEN` | Kickoff passed; payload concealed from everyone but owner | Owner only | No |
| `REVEALED` | Owner revealed post-match; payload public | Everyone | No |
| `SCORED` | Match final + points awarded | Everyone | No |
| `ARCHIVED` | Tournament/season closed; moved to cold storage | Everyone (read-only) | No |

**Note on `LOCKED` vs `HIDDEN`.** Both conceal the payload from non-owners. The distinction is
**editability**: in `LOCKED` (pre-kickoff) the user may overwrite their prediction (which re-seals a
new commitment); once kickoff time is reached the state transitions to `HIDDEN` and **no further
edits are accepted, ever**. This is the single most important invariant in the product.

> Implementation note: `DRAFT` and the `LOCKED → HIDDEN` transition can be modeled as a `visibility_state`
> column over the existing `predictions` row in `DATABASE_DESIGN.md` (which today uses
> `status ∈ {SEALED, REVEALED, VOID}`). Map `SEALED` → {`LOCKED`,`HIDDEN`} by comparing
> `now()` to `matches.kickoff_at`; persist the explicit enum so the API never has to recompute it.

---

## 2. Prediction lock mechanism (how kickoff prevents edits)

**Goal:** a user **cannot** modify a prediction after its match's kickoff time. This is enforced at
**four independent layers** so no single bug can break it.

### 2.1 The authoritative clock
- `matches.kickoff_at` (timestamptz) is the **single source of truth** for the lock boundary.
- Locking is driven by the **server clock vs `kickoff_at`**, never the client clock. A submitted
  `client_ts` is recorded for audit but is never trusted for gating.

### 2.2 Commit on submit (seal the payload)
On `POST /v1/predictions` (or PUT while still in `LOCKED`):
1. Server canonicalizes the payload (stable JSON key ordering).
2. Server generates a per-prediction `hash_salt` (kept server-side only).
3. Server computes `prediction_hash = SHA-256(canonical_payload || hash_salt)`.
4. Server stamps a **server-authoritative `sealed_at`** timestamp and signs `(commitment, sealed_at)`
   with an HMAC/asymmetric key → `seal_signature` (the "seal receipt").
5. The row is stored; the **payload is concealed** from all non-owner reads from this moment on.

### 2.3 Write-protection at the lock boundary
Reject any mutation when `now() >= matches.kickoff_at`:
- **App layer:** the prediction service refuses PATCH/PUT/DELETE on the payload past kickoff →
  `409 PREDICTION_LOCKED`.
- **DB trigger:** a `BEFORE UPDATE` trigger on `predictions` compares the joined
  `matches.kickoff_at`; any payload/commitment change after kickoff is rejected at the database,
  independent of app code.
- **Event log:** the commit is recorded as an immutable `PredictionCommitted` domain event; the
  payload field is not re-writable in the event stream.
- **State enum:** once `visibility_state = HIDDEN`, the only legal next transition is `REVEALED`.

### 2.4 What "edit before kickoff" actually does
Editing in `LOCKED` does **not** mutate history — it appends a new `PredictionCommitted` event with a
new commitment/salt and supersedes the prior one. The audit log therefore shows every version the
user committed and exactly when. (Simplest acceptable Phase-1 behavior: one prediction per
user/match, last-write-wins before kickoff, fully audited.)

---

## 3. Reveal contract (API, events, audit log)

### 3.1 Reveal API

```http
POST /v1/predictions/{id}/reveal
Authorization: Bearer <jwt>            # must be the owner
Idempotency-Key: <uuid>
{ }                                     # server already holds payload+salt (server-assisted commit)
→ 200 {
    "prediction_id": "p_...",
    "visibility_state": "REVEALED",
    "verified": true,                   # hash(payload||salt) == prediction_hash re-checked
    "revealed_at": "2026-06-14T22:05:11Z",
    "payload": { "winner": "BRA", "scoreline": "2-1", "first_scorer": "Neymar", "first_goal_min": 87 }
  }
→ 409 { "error": "MATCH_NOT_STARTED" }   # reveal policy: not before kickoff (configurable: FT-only)
→ 409 { "error": "ALREADY_REVEALED" }    # idempotent: returns the existing reveal, never re-reveals
→ 403 { "error": "NOT_OWNER" }
→ 409 { "error": "COMMITMENT_MISMATCH" } # integrity failure → prediction flagged, not scored
```

**Reveal policy (Phase 1 default):** reveal is allowed once the match is **FT** (full time). A config
flag `reveal.allow_during_live` can relax this to "after kickoff" for live-reveal product
experiments. Reveal is **never** allowed before kickoff.

### 3.2 Reveal events (immutable + audited)
Each reveal emits exactly one immutable domain event:

```
PredictionRevealed {
  prediction_id, user_id, match_id,
  revealed_at,                  # server-authoritative
  payload_digest,              # so the event log records WHAT was revealed without storing salt
  signature                    # server signature over the event
}
```

- Published to the event bus (Kafka topic `prediction.revealed`).
- Appended to the `prediction_events` hash-chain (`prev_hash → this_hash`) → tamper-evident.
- **Double-reveal prevention:** reveal is idempotent. A second call returns the original reveal
  result (same `revealed_at`); it never produces a second event and never changes the timestamp.

### 3.3 Audit log (admin-visible, append-only)
Every state transition writes to the append-only `prediction_events` + `audit_logs` tables:
`who predicted what, when it locked, when it revealed, every state transition`. No UPDATE/DELETE
grants on these tables. Cold-exported to S3 Object-Lock (WORM) for compliance (Phase 2+).

---

## 4. Integrity & verification (open-ledger property)

The commitment makes predictions **third-party verifiable**:

```http
POST /v1/verify
{ "payload": {...}, "salt": "<hex>", "commitment": "sha256:<hex>" }
→ 200 { "verified": true | false }
```

- Re-computes `SHA-256(canonical(payload) || salt)` and compares to the stored/given commitment.
- For a revealed prediction, anyone can confirm the public payload matches the pre-kickoff seal.
- This is what lets the product claim "provably predicted before kickoff, provably unmodified."

**Hidden-read guarantee.** For any prediction in `LOCKED`/`HIDDEN`, the API returns to non-owners:
```json
{ "prediction_id": "...", "prediction_hash": "sha256:...", "visibility_state": "HIDDEN" }
```
— **never** the payload. Leaderboards show scores but never hidden payloads. This is enforced by
row-level security in Postgres, not just by the API layer.

---

## 5. Leaderboard logic (scoring, H2H, streaks)

### 5.1 Scoring rules (Phase 1)
Points are awarded only **after reveal AND match FT**:

| Outcome | Points |
|---|---|
| Correct result (W/D/L of the match) | **+3** |
| Correct exact scoreline | **+2 bonus** (on top of result) |
| Correct first goalscorer | **+5 bonus** |

> A perfectly correct `Brazil 2-1, Neymar first` = 3 + 2 + 5 = **10**.
> A correct result but wrong scoreline/scorer = **3**. Wrong result = **0**.

Phase 1 scoring lives in a single pure function `score(payload, result) -> {points, correct}` so it
is trivially unit-testable and identical across leaderboard, challenge mode, and historical backfill.

### 5.2 Leaderboard projection
- Subscribes to `PredictionScored` events (which fire after `PredictionRevealed` + match FT).
- Fanout to a **Redis sorted set** per scope (global, per-competition, per private group):
  `ZADD leaderboard:{scope} <total_points> <user_id>`; reads via `ZREVRANGE`.
- Eventually consistent, sub-second. The leaderboard never reads hidden payloads — only scores.
- Phase-1 simplest acceptable implementation: a Postgres `SUM(score) GROUP BY user_id` query
  behind a short cache is fine; the Redis sorted set is the scale path, not a Phase-1 blocker.

### 5.3 H2H records & streaks
- **H2H** (used by Challenge Mode, §6): per (userA, userB) win/loss/draw tally of resolved challenges.
- **Streaks:** consecutive matches with a correct result, computed from the ordered scored history.
- Both are projections off the same scored events; neither requires reading payloads of hidden
  predictions.

---

## 6. Challenge Mode state machine (1v1 social)

Challenge Mode is **just two predictions on the same match with a mutual-reveal gate** — it requires
**no new prediction primitive**. That is the key architectural insight: it reuses everything above.

### 6.1 Setup
```
User A: "Brazil 2-1 Spain, Neymar first goal"
User B: "Spain 1-0 Brazil, Pedri first goal"
Neither sees the other's prediction until both are revealed.
```

### 6.2 Challenge state machine
```
OPEN ──(A predicts)──► AWAITING_OPPONENT ──(B predicts)──► BOTH_LOCKED
                                                              │ (kickoff → both HIDDEN)
                                                              ▼
   BOTH_LOCKED ──(match FT, both reveal)──► RESOLVED ──(score both, update H2H)──► CLOSED
```

| State | Meaning |
|---|---|
| `OPEN` | A pressed "Challenge Friend"; invite sent |
| `AWAITING_OPPONENT` | A has predicted (and is LOCKED/HIDDEN); waiting on B |
| `BOTH_LOCKED` | Both predictions sealed; neither side can see the other |
| `RESOLVED` | Match FT; both revealed; per-prediction scores computed |
| `CLOSED` | Winner decided, H2H updated, challenge archived |

### 6.3 Mutual-reveal & tiebreaker
- A challenge prediction follows the **identical** lock/hidden/reveal rules as a solo prediction.
- Neither player's payload is visible to the other until **both** are `REVEALED` (mutual gate, on top
  of the standard owner-only hidden rule).
- **Winner** = higher score under §5.1 scoring.
- **Tiebreaker** = better calibration / Brier score once confidence scores exist (Phase 2). Until
  then, an equal score is a draw in the H2H tally.

### 6.4 UX hooks
- "Challenge Friend" button on the match page.
- Notifications: each user is notified when the opponent has predicted (not *what* they predicted).
- Post-match reveal screen: "Your prediction vs Opponent's", side-by-side.
- Profile shows H2H records ("3–1 vs @friend").

> Because a challenge is two normal predictions + a join row, it **scales without new code**: the
> same lock service, reveal contract, audit log, and scoring function all apply unchanged.

---

## 7. Security: anti-cheat, no early peeks, admin audit

| Threat | Defense |
|---|---|
| **Editing after kickoff** | Four-layer write-protection (§2.3): app guard, DB trigger on `kickoff_at`, immutable event log, state-enum transition rules. |
| **Early peek at a hidden prediction** | Owner-only reads enforced by Postgres **row-level security**; non-owners get `{hash, state}` only. Leaderboards/feeds never join payloads. The Realtime Gateway re-checks ownership on every subscription. |
| **Backdating a prediction** | `sealed_at` is server-authoritative and signed (`seal_signature`); client timestamps are recorded but never trusted for gating. |
| **Tampering with a revealed payload** | `POST /v1/verify` re-derives the commitment; a `COMMITMENT_MISMATCH` flags the prediction and excludes it from scoring. Hash-chain makes silent edits to history detectable. |
| **Double-reveal / replay** | Reveal is idempotent (Idempotency-Key + single-reveal check); a second call returns the original event, never a new timestamp. |
| **Collusion in Challenge Mode** | Mutual-reveal gate means neither side learns the other's payload pre-reveal, so there is nothing to collude on. Rate limits + anomaly scoring on submission patterns. |
| **Spam / bulk fake accounts** | Gateway rate limits (token bucket per user+IP); bot defense (Turnstile/hCaptcha) on signup and bulk submission. |
| **Admin / compliance** | Append-only `audit_logs` + `prediction_events`; admins can replay every state transition (who predicted what, when locked, when revealed). No UPDATE/DELETE grants. |

**Privacy / GDPR:** the per-prediction `hash_salt` is crypto-shreddable — a right-to-erasure delete
tombstones PII and shreds the salt, making the committed payload cryptographically unrecoverable
while the hash-chain audit integrity is preserved.

---

## 8. Phase 1 deliverable checklist (what "done" means)

**Backend (build first):**
- [ ] `predictions` table with `visibility_state` enum + `prediction_hash` + server-side `hash_salt`.
- [ ] `POST /v1/predictions` — commit + seal (canonical hash, server `sealed_at`, signature).
- [ ] PUT/PATCH guard + DB trigger: reject any payload edit when `now() >= kickoff_at`.
- [ ] `GET /v1/predictions/{id}` — owner sees payload; non-owner sees `{hash, state}` only (RLS).
- [ ] `POST /v1/predictions/{id}/reveal` — idempotent, post-kickoff-only, emits `PredictionRevealed`.
- [ ] `POST /v1/verify` — open-ledger commitment check.
- [ ] `score(payload, result)` pure function + `PredictionScored` on match FT.
- [ ] Leaderboard read (Postgres `SUM` behind cache is acceptable; Redis sorted set is the scale path).
- [ ] Append-only `prediction_events` + `audit_logs` writes on every transition.
- [ ] Challenge join row + mutual-reveal gate (reuses all of the above).

**Then frontend:** predict form → "sealed/hidden" badge → post-match Reveal button → leaderboard.
**Then deploy:** Railway one-click.

**Demo script (the success metric):**
1. Sign up, open a World Cup 2026 match.
2. Submit `Brazil 2-1 Spain, Neymar 87'` → UI shows **Sealed & Hidden** (only a hash is visible).
3. As a second user, open the same prediction → you see only `{hash, HIDDEN}`, never the payload.
4. Advance the match to FT (seeded result).
5. First user clicks **Reveal** → payload becomes public, `verified: true`, leaderboard updates.
6. Run `POST /v1/verify` with the payload+salt → `verified: true` (provably unmodified).

---

## 9. Handoff

> **Hand to Sonnet with this instruction:** "Implement `PRODUCT_CORE_REQUIREMENTS.md` first.
> Everything else comes after." Build the backend prediction/lock/reveal/leaderboard core, then the
> minimal frontend, then the Railway deploy. Do **not** start the xG model, analytics, or any
> Phase 2+ work until the §8 demo script passes end-to-end.
