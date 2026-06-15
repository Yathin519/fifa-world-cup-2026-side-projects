# PRODUCT_ROADMAP.md — Kimi 2.6

> **Revised priority: product core first, ML second.** The hidden-prediction + reveal mechanic is the
> primary differentiator — not the xG model. Thousands of students ship xG dashboards; very few ship
> a social prediction platform with cryptographic commitments and reveal-gating. For internship /
> recruiter impact, the **product core matters more than the ML**. So we ship the reveal mechanic as
> a standalone, demoable product first, then layer intelligence and analytics on top.
>
> Effort is in **engineer-weeks (ew)**. The detailed spec for Phase 1 lives in
> `PRODUCT_CORE_REQUIREMENTS.md` — **implement that first.**

---

## Sequencing principle

Ship the **reveal mechanic as a complete product** before any model exists. A user predicting,
staying hidden, revealing post-match, and moving the leaderboard is the "wow" moment and the
portfolio story. ML (match model, then xG) is an *intelligence layer* added once the core loop works.

**Implementation order within every phase: backend first → frontend → deploy.**

```
Phase 1  PRODUCT CORE (reveal mechanic, no ML)        ◄── ship this first, 2 weeks
Phase 2  INTELLIGENCE (match model + explainability)
Phase 3  ANALYTICS (xG, shot maps, dashboards)
Phase 4  PREMIUM (simulator, AI analyst, social feed, mobile)
```

---

## Phase 1 — Product Core (MVP). **Ship in 2 weeks.**

**Goal / success metric:** *A user can predict, their prediction stays hidden, the match ends, they
reveal, everyone sees it, and scores update.* That is the entire bar. No model. No xG.

**Build ONLY:**
- **Authentication** — JWT + simple email/password signup.
- **Match database** — static World Cup 2026 fixtures (seeded; no live feed required).
- **Prediction creation** — user submits `Brazil 2-1 Spain, 87' first goal` (winner, scoreline,
  first scorer, first-goal minute).
- **Prediction locking at kickoff** — immutable commitment (SHA-256 hash) + server-authoritative
  timestamp; no edits after `kickoff_at`.
- **Hidden prediction system** — nobody (not even friends) sees the payload until reveal; non-owners
  see only `{hash, HIDDEN}`.
- **Reveal button** — owner clicks post-match; payload becomes public and verifiable.
- **Leaderboard** — simple scoring (result +3, scoreline +2, first scorer +5).
- **Railway deployment** — one-click deploy.

### Phase 1 deliverables in detail

**Backend (build first) — see `PRODUCT_CORE_REQUIREMENTS.md` §8 for the authoritative checklist:**

| Endpoint | Purpose |
|---|---|
| `POST /v1/auth/signup`, `POST /v1/auth/login` | JWT issue |
| `GET /v1/matches`, `GET /v1/matches/{id}` | static WC2026 fixtures |
| `POST /v1/predictions` | commit + seal (hash, server `sealed_at`, signature) |
| `GET /v1/predictions/{id}` | owner→payload; non-owner→`{hash, state}` only (RLS) |
| `POST /v1/predictions/{id}/reveal` | idempotent, post-kickoff only, emits event |
| `POST /v1/verify` | open-ledger commitment check |
| `GET /v1/leaderboard?scope=global` | scored standings |

**Schemas (Phase 1 minimum):** `users`, `matches` (with authoritative `kickoff_at`),
`predictions` (with `visibility_state`, `prediction_hash`, server-side `hash_salt`), append-only
`prediction_events` + `audit_logs`. (Full DDL in `DATABASE_DESIGN.md`.)

**Frontend (after backend):** signup/login → match list → predict form → "Sealed & Hidden" badge
(shows only the hash) → post-match Reveal button → leaderboard table.

**Deploy (last):** Railway one-click; Postgres + Redis add-ons; env-config for JWT secret + seal key.

**Effort:** ~3–5 ew. **Dependencies:** none external — fixtures and results are seeded.
**Risks:** (a) over-building infra too early — *mitigate* by using the simplified Phase-1 stack in
`SYSTEM_ARCHITECTURE.md` (no ClickHouse/Triton/Feast); (b) crypto UX confusing users — *mitigate*
with server-assisted commitment (server holds the salt); (c) scope creep into ML — *mitigate* by
freezing Phase 1 at the §8 demo script.

**Demo script:** sign up → predict `Brazil 2-1, Neymar 87'` → second user sees only `{hash, HIDDEN}`
→ advance match to FT → reveal → leaderboard updates → `POST /v1/verify` returns `verified: true`.

---

## Phase 2 — Intelligence Layer. **2 weeks after Phase 1.**

**Goal / success metric:** *The platform is smarter than random guessing and can explain why.*

**Build:**
- **Match prediction model** — home / draw / away probabilities.
- **Explainability** — "why is Brazil favored?" → recent form + head-to-head.
- **Confidence scores** — e.g. "68% Brazil win, 85% confidence".
- **Historical validation** — Brier-score backtest vs last season; honest calibration.

### Weekly milestones
- **Week 1 — Model v1 + data.** Assemble team-strength / form features from historical results;
  train a calibrated home/draw/away classifier; report Brier + log-loss on a held-out season.
- **Week 2 — Explainability + surface.** Recent-form and H2H explanation panel; confidence display;
  wire predictions into the match page; ship the historical-validation page (calibration curve).

**Effort:** ~6–9 ew. **Dependencies:** Phase 1 match/prediction schema; historical results dataset.
**Risks:** (a) overfitting on small tournament data — *mitigate* with proper CV + calibration +
honest uncertainty; (b) misleading explanations — *mitigate* with plain-language, tested copy.

> This phase also unlocks the Challenge Mode **Brier-score tiebreaker** (see
> `PRODUCT_CORE_REQUIREMENTS.md` §6.3).

---

## Phase 3 — Analytics Layer. **Concurrent with Phase 2 or later.**

**Goal / success metric:** *Users can explore WHY predictions are being made.*

**Build:**
- **xG model** — shot location → goal probability (logistic / gradient-boosted, calibrated).
- **Shot maps** — visualize where teams shoot.
- **Team / player dashboards** — historical performance.

**Effort:** ~8–12 ew. **Dependencies:** shot dataset (start with open StatsBomb data); introduce
ClickHouse here (not before) for shot-level analytics at scale.
**Risks:** (a) shot-data quality/licensing — *mitigate* with open StatsBomb; (b) OLAP cost —
*mitigate* with pre-aggregates + caching once volume justifies ClickHouse.

> Note: xG is now **Phase 3**, deliberately *after* the product core and the match model. It is the
> "explore why" depth layer, not the headline feature.

---

## Phase 4 — Premium Features. **After Phases 1–3 are solid.**

**Build (deferred — do not start until the core is proven):**
- **Tournament simulator** — Monte Carlo bracket progression.
- **AI analyst** — Claude API ("What's Brazil's weakness?").
- **Social feed** — friends' (revealed) predictions, comment threads.
- **Notifications** — "match about to kick off", "friend revealed their prediction".
- **Mobile app** — push notifications for reveals.

**Effort:** ~16–24 ew. **Dependencies:** all prior phases; realtime gateway; notification infra.
**Risks:** social toxicity/moderation, WS fan-out scale, simulation compute — all addressed in
`SYSTEM_ARCHITECTURE.md` §8; none are Phase-1 concerns.

---

## "Ship now" vs "defer" — at a glance

| Ship now (Phase 1) | Defer (Phase 2+) |
|---|---|
| Auth (JWT) | Match model + explainability (P2) |
| Static WC2026 match DB | xG model + shot maps (P3) |
| Prediction commit + kickoff lock | Tournament simulator (P4) |
| Hidden prediction + reveal | AI analyst / Claude API (P4) |
| Leaderboard (simple scoring) | Social feed + notifications (P4) |
| Challenge Mode (reuses core) | Mobile app (P4) |
| Railway deploy | Multi-tenancy / marketplace (later) |

---

## Cross-phase dependency graph

```
Auth + Reveal-gating + Leaderboard (P1)  ◄── load-bearing core, ships standalone
        │
        ├─► Intelligence: match model + explainability (P2) ─► Challenge Brier tiebreaker
        ├─► Analytics: xG + shot maps + dashboards (P3)
        └─► Premium: simulator, AI analyst, social, mobile (P4)
```

## Portfolio milestones (what to demo at each phase)
- **P1:** Sealed → hidden → reveal → leaderboard, end-to-end, provably unmodified. **The differentiator.**
- **P2:** Calibrated match model that explains *why* a team is favored.
- **P3:** xG shot map + finishing analysis → ML-credibility depth.
- **P4:** Live reveal broadcast + 1v1 Challenge Mode + AI analyst → "social game", not "dashboard".
