# SYSTEM_ARCHITECTURE.md — Kimi 2.6 Football Intelligence Platform

> Status: Target architecture (greenfield). No production Kimi 2.6 codebase exists in the
> current workspace; this document defines the system we are building toward, not a description
> of code already shipped. Every decision below is justified for a senior-engineer / investor reader.

---

## 0. One-paragraph thesis

Kimi 2.6 is a **social prediction platform** whose **primary differentiator is the hidden-prediction +
reveal mechanic**, not the ML. The load-bearing subsystem is the **Prediction Lock Service**:
predictions are sealed with cryptographic commitments so a prediction is provably made *before*
kickoff, provably unmodified at reveal, and invisible to everyone but the owner until the owner
reveals. Intelligence (an explainable match model, then xG) and analytics are *layers added on top
of* this core, not the core itself — thousands of students ship xG dashboards; very few ship a
reveal-gated social prediction platform. The architecture is event-driven at its core, CQRS on the
read-heavy surfaces, and cloud-native so a 10x traffic spike is an autoscaling event, not a rewrite —
but **none of that scale machinery is needed for the Phase 1 product**, and we deliberately omit it
until a metric forces it (see §2 Phase-1 vs Phase-2+ stacks, and §9).

> **What ships first:** the Prediction Lock Service + reveal contract + leaderboard, specified in
> `PRODUCT_CORE_REQUIREMENTS.md`. That document is implemented before any model exists.

---

## 1. High-level architecture

```
                        ┌──────────────────────────────────────────────┐
   Clients              │  Web (Next.js)   Mobile (Expo/RN)   Public API │
   (browser/native)     └───────┬───────────────┬──────────────┬────────┘
                                 │  HTTPS/WSS    │              │ REST/gRPC
                         ┌───────▼───────────────▼──────────────▼────────┐
   Edge                  │  CDN (static) + API Gateway (Kong/Envoy)       │
                         │  TLS term • WAF • rate-limit • authn (JWT)     │
                         └───────┬───────────────┬──────────────┬────────┘
                                 │               │              │
         ┌───────────────────────┼───────────────┼──────────────┼─────────────────┐
         │                       │               │              │                 │
   ┌─────▼─────┐         ┌───────▼──────┐ ┌───────▼──────┐ ┌─────▼──────┐  ┌───────▼──────┐
   │ Prediction│         │  xG / Match  │ │  Live-Score  │ │ Leaderboard│  │  Realtime    │
   │  Service  │         │  Inference   │ │  Ingestion   │ │  Service   │  │  Gateway     │
   │ (commit/  │         │  (model      │ │  (ESPN/      │ │ (scoring,  │  │ (WS fan-out, │
   │  reveal)  │         │   serving)   │ │  StatsBomb)  │ │  ranking)  │  │  RBAC filter)│
   └─────┬─────┘         └──────┬───────┘ └──────┬───────┘ └─────┬──────┘  └──────┬───────┘
         │                      │                │               │                │
         └──────────────┬───────┴────────┬───────┴───────┬───────┴────────┬───────┘
                        │  Event bus (Kafka / Redpanda): domain events, exactly-once  │
                        └──────────────┬─────────────────────────────────┬───────────┘
                ┌───────────────┐ ┌────▼──────┐ ┌───────────┐ ┌──────────▼─────────┐
   Stateful     │ Postgres (OLTP│ │  Redis    │ │ ClickHouse│ │ Object store (S3)  │
                │ + partitions) │ │ (cache/   │ │ (OLAP/    │ │ models, shot data, │
                │ append-only   │ │  pub-sub) │ │ analytics)│ │ audit cold storage │
                │ audit log     │ └───────────┘ └───────────┘ └────────────────────┘
                └───────────────┘
                ┌────────────────────────────────────────────────────────────────────┐
   ML platform  │ Feature Store (Feast) • Model Registry (MLflow) • Training (Airflow/ │
                │ Prefect) • Monitoring (Evidently) • Experiment tracking (MLflow/W&B) │
                └────────────────────────────────────────────────────────────────────┘
   Observability: OpenTelemetry traces → Tempo; metrics → Prometheus; logs → Loki; dashboards → Grafana; errors → Sentry.
```

### Why a service split (not a monolith, not nanoservices)
The boundaries above are drawn on **failure-domain and scaling-axis** lines, not on "one service per noun":
- **Prediction (Lock) Service** is the **load-bearing core of the entire product**, not an optional module. It owns the commit→lock→hidden→reveal→score state machine (`PRODUCT_CORE_REQUIREMENTS.md` §1), must be correctness-critical and low-write-latency, and must never read live scores — isolating it is a *security* property, not just modularity. In Phase 1 this is the **only** non-trivial service; everything else (auth, static matches, leaderboard read) lives beside it in the core-api monolith.
- **Live-Score Ingestion** is bursty and depends on flaky third parties; it must be able to crash-loop without taking down predictions.
- **Inference** scales on GPU/CPU cost; it must autoscale independently of the OLTP path.
- **Realtime Gateway** holds tens of thousands of sticky WebSocket connections; that is a fundamentally different runtime profile from request/response services.

Everything else (e.g. profiles, follows) starts inside a **modular monolith** ("core-api") and is extracted only when a metric demands it. We do **not** pre-split into a dozen microservices — that is premature distribution and a classic over-engineering trap.

---

## 2. Tech stack

> The full target stack is rich, but **Phase 1 deliberately uses a tiny subset.** Building the full
> stack to ship the reveal mechanic would be textbook over-engineering. We ship the product core on a
> boring, fast stack and grow into the rest only when a metric demands it.

### 2.1 Phase 1 tech stack (ship the product core)

| Layer | Phase-1 choice | Why (and what we deliberately omit) |
|---|---|---|
| Frontend | **Next.js + TypeScript** | One framework, SSR for the shareable reveal cards. |
| Backend | **One service** ("core-api"): Go *or* Python/FastAPI | A single modular service holds auth, matches, the **Prediction Lock Service**, reveal, and leaderboard. No microservice split yet. |
| Auth | **JWT** (email/password signup) | Simplest thing that works; OIDC/passkeys deferred. |
| OLTP DB | **PostgreSQL** | Constraints + triggers + row-level security enforce the lock/hidden invariants (`PRODUCT_CORE_REQUIREMENTS.md` §2, §7). This is the one piece of "serious" infra Phase 1 needs. |
| Cache / leaderboard | **Redis** (optional in P1) | Sorted-set leaderboard + idempotency keys. A Postgres `SUM` behind a cache is an acceptable P1 substitute. |
| Matches | **Static seeded fixtures** | No live-score feed, no ingestion service. |
| Deploy | **Railway** (one-click) | Postgres + Redis add-ons; env-config for JWT + seal key. No Kubernetes, no Terraform in P1. |
| **Omitted in Phase 1** | **ClickHouse, Triton/BentoML/KServe, Feast, MLflow, Kafka*, Kong/Envoy, Kubernetes, Terraform** | None are needed to ship the reveal mechanic. *Reveal events can be an in-process append-only log + Postgres `prediction_events` table in P1; Kafka is the Phase-4 scale path. |

### 2.2 Phase 2+ tech stack — and why each choice matters

> Adopt these incrementally as the corresponding phase lands (see `PRODUCT_ROADMAP.md`): match model
> (P2) → xG + ClickHouse (P3) → realtime/social/scale (P4+). The architecture leaves seams for all of
> them so adoption is additive, not a rewrite.

| Layer | Choice | Why this and not the obvious alternative |
|---|---|---|
| Web frontend | **Next.js (App Router) + TypeScript** | SSR/streaming for fast first paint on viz-heavy pages; RSC keeps the heatmap/SHAP payloads off the client bundle. Alt (plain SPA) loses SEO + initial-load story for a public, shareable product. |
| Mobile | **React Native (Expo)** | Reuses the TS domain types and component logic; one team ships web+mobile. Native push for "your match is about to reveal." |
| API gateway | **Envoy or Kong** | Centralizes TLS, JWT validation, rate limiting, and WAF so individual services don't re-implement auth. gRPC-transcoding for internal service calls. |
| Core API / services | **Go** (latency-critical: prediction, gateway, ingestion) + **Python/FastAPI** (ML-adjacent: inference, feature jobs) | Go for the concurrency-heavy, GC-sensitive WS and commit paths; Python where it sits next to the ML ecosystem. Polyglot is justified because the two halves have genuinely different needs. |
| Eventing | **Kafka (or Redpanda)** | Durable, replayable log is the backbone of event sourcing + the audit trail. Redpanda if we want Kafka API without the JVM/ZooKeeper operational weight. |
| OLTP DB | **PostgreSQL** | Strong constraints, partial indexes, declarative partitioning, `pgcrypto`, row-level security — all directly used by reveal-gating. |
| OLAP | **ClickHouse** | Shot-level analytics (millions of shots, zone aggregations, leaderboard percentiles) at sub-second scan speed. Postgres alone would buckle on heatmap/zone queries at scale. |
| Cache / pub-sub | **Redis** | Hot leaderboard reads, idempotency keys, WS pub-sub fan-out, rate-limit counters. |
| Object store | **S3-compatible** | Model artifacts, raw shot exports, immutable audit cold-storage with Object Lock (WORM). |
| ML serving | **NVIDIA Triton / BentoML / KServe** | Versioned, batched, GPU-or-CPU model serving decoupled from app code; canary + shadow deploys. |
| Feature store | **Feast** | Train/serve parity — the single biggest source of silent ML bugs is offline/online feature skew. |
| Model registry/exp | **MLflow** (+ optional W&B) | Reproducibility: every prediction traces to a model version, a feature view version, and a data snapshot. |
| Orchestration | **Kubernetes** + Helm/Argo CD | Independent autoscaling per service; HPA on WS connections and inference queue depth. |
| IaC | **Terraform** | Reproducible multi-env (dev/stage/prod) infra; no click-ops. |
| Observability | **OpenTelemetry + Grafana stack + Sentry** | One tracing standard across Go/Python; correlate a slow reveal across gateway → service → DB. |

---

## 3. Core system-design patterns

### 3.1 Event-driven core + event sourcing on the prediction domain
Predictions are **financial-grade user assets**, so the prediction domain is **event-sourced**: the source of truth is an append-only stream of immutable events (`PredictionCommitted`, `MatchKickedOff`, `PredictionRevealed`, `PredictionScored`). Current state (open/sealed/revealed/scored) is a projection. This gives us:
- A tamper-evident, replayable history (the audit log is the event log).
- Trivial reconstruction of "what did this user know and when."
- Natural fit for the cryptographic commit→reveal lifecycle.

### 3.2 CQRS on read-heavy surfaces
Writes (commit/reveal) go through the event-sourced command side. Reads (leaderboards, public profiles, analytics dashboards) are served from **denormalized projections** in Redis/ClickHouse. A World Cup match generates a few writes per user but millions of leaderboard/dashboard reads — separating them lets each side scale on its own axis.

### 3.3 Batch + streaming (Lambda-ish) for analytics
- **Streaming:** live score events and reveal events update leaderboards/projections in near-real-time.
- **Batch:** nightly Airflow/Prefect jobs recompute xG calibration, drift metrics, historical baselines, and rebuild ClickHouse aggregates. Batch is the source of truth for accuracy; streaming is the source of truth for *freshness*.

### 3.4 Outbox + idempotency
Every state change writes its domain event in the **same DB transaction** via the transactional outbox pattern, then a relay publishes to Kafka — no dual-write inconsistency. All mutating API calls require an `Idempotency-Key`; Redis dedupes retries so a flaky-network double-submit can't create two predictions. (In Phase 1, "publishes to Kafka" is just the append-only `prediction_events` table; Kafka is the Phase-4 scale path.)

### 3.5 Why Challenge Mode scales without code changes

A 1v1 challenge (`PRODUCT_CORE_REQUIREMENTS.md` §6) is **not a new primitive** — it is *two ordinary
predictions on the same match plus a join row and a mutual-reveal gate*. Each challenge prediction
flows through the **identical** Prediction Lock Service: same commit→lock→hidden→reveal→score state
machine, same hash/seal, same audit log, same `score(payload, result)` function. The only addition is
(a) a `challenges` join row tracking the two prediction ids and challenge state, and (b) a gate that
withholds *both* payloads until *both* are revealed. No new service, no new scaling axis, no new
storage engine. This is why Challenge Mode is "trivial to add after Phase 1" — the hard part (the
lock/reveal core) is already load-bearing, and Challenge Mode rides it for free.

---

## 4. API contracts & communication patterns

### Transport choices
- **External:** REST/JSON over HTTPS (broad client support, cacheable) for CRUD; **WebSocket (WSS)** for live updates; **SSE** as a polling-friendly fallback.
- **Internal:** **gRPC** between services (typed contracts, low overhead), **Kafka** for async domain events.

### Representative contracts (the reveal-gating happy path)

```http
POST /v1/predictions            # commit a sealed prediction
Authorization: Bearer <jwt>
Idempotency-Key: <uuid>
{
  "match_id": "m_2026_grp_a_01",
  "commitment": "sha256:<hex>",        # client/server hash of {payload, salt}
  "scheme": "SHA-256",
  "client_ts": "2026-06-14T17:59:30Z"
}
→ 201 {
  "prediction_id": "p_...",
  "server_ts": "2026-06-14T17:59:31.221Z",  # authoritative, signed
  "seal_receipt": "<server-signed token>",   # proves commit time
  "status": "SEALED"
}
```

```http
POST /v1/predictions/{id}/reveal     # reveal after kickoff only
{ "payload": { "winner": "ARG", "scoreline": "2-1", "first_scorer": "..." },
  "salt": "<hex>" }
→ 200 { "status": "REVEALED", "verified": true, "revealed_at": "...", "score": 7.5 }
→ 409 { "error": "MATCH_NOT_STARTED" | "ALREADY_REVEALED" | "COMMITMENT_MISMATCH" }
```

```text
WS  /v1/stream  (subscribe topics: match:{id}, user:{id}, leaderboard:{tid})
  → server pushes RBAC-filtered events; live scores only to authorized owners,
    reveal-gated events to the public.
```

**Contract governance:** OpenAPI for REST, Protobuf for gRPC, JSON Schema for Kafka event payloads — all versioned in a shared schema registry, with backward-compat checks in CI. Versioning via URL prefix (`/v1`) externally and schema evolution rules internally.

---

## 5. Security architecture (predictions = user assets)

- **Authn:** OIDC/JWT (short-lived access + rotating refresh), optional WebAuthn/passkeys for high-value accounts.
- **Authz:** RBAC + row-level security in Postgres; the Realtime Gateway re-checks roles on every subscription so a public subscriber can *never* be routed an owner-only live-score event.
- **Isolation of secrets:** live scores live in a different service, different DB schema, and different topics from predictions. Reveal-gating is enforced at the data-flow level, not just the UI.
- **Cryptographic sealing:** commit-reveal with server-signed timestamps (see AI/DB docs); audit log in S3 Object-Lock WORM storage.
- **Abuse prevention:** gateway rate limits (token bucket per user+IP), behavioral anomaly scoring on submission patterns, bot defense (Turnstile/hCaptcha) on signup and bulk submission.
- **Data privacy:** PII encrypted at rest (`pgcrypto`/KMS), field-level encryption for emails; GDPR delete = tombstone event + crypto-shred of the salt (audit integrity preserved, payload unrecoverable).
- **Supply chain:** signed images (cosign), SBOM, dependency scanning, least-privilege IAM, secrets in Vault/cloud KMS.

---

## 6. Deployment & infrastructure

- **Containers on Kubernetes**, multi-AZ; Terraform-provisioned; Argo CD GitOps.
- **Environments:** dev → staging → prod with identical IaC; ephemeral PR preview envs.
- **CI/CD:** build → unit/contract tests → security scan → image sign → deploy staging → smoke/e2e → progressive rollout (canary + automated rollback on SLO breach).
- **Scaling knobs:** HPA on inference queue depth and WS connection count; Kafka consumer-group autoscaling; read replicas + PgBouncer for Postgres; ClickHouse sharding for analytics.
- **DR:** Postgres PITR, cross-region async replication, Kafka tiered storage, documented RPO/RTO.

---

## 7. Observability

- **Traces:** OpenTelemetry end-to-end (`commit → kafka → projection → WS push`), one trace id correlating the whole reveal.
- **Metrics (SLIs):** commit/reveal p99 latency, WS fan-out lag, inference latency + queue depth, ingestion freshness lag, model calibration (Brier/ECE), event-bus consumer lag.
- **Logs:** structured JSON, correlated by trace id, in Loki.
- **Alerting:** SLO-based (error budgets) not threshold-spam; pager only on user-visible burn.
- **ML observability:** drift, calibration, and prediction-distribution dashboards (Evidently) wired into the same Grafana.

---

## 8. Scalability posture (tournament peaks)

| Pressure | Mitigation |
|---|---|
| Millions of commits in the minutes before kickoff | Commit path is O(1) write + outbox; horizontally scaled stateless service; Redis idempotency; Kafka absorbs the spike, projections catch up async. |
| Live-score fan-out to huge audiences | Realtime Gateway scales horizontally; Redis pub-sub + topic sharding; public payloads cached at the edge; gated payloads filtered per-connection. |
| Heatmap/zone analytics under load | Served from ClickHouse pre-aggregates + Redis cache, never live OLTP. |
| Inference burst at kickoff | Triton dynamic batching + GPU autoscale; results cached per (match, model-version). |
| Hot leaderboards | Redis sorted sets; periodic snapshot to ClickHouse for history. |

---

## 9. Build-vs-defer (avoiding over-engineering)

**Phase 1 — build now (product core only):** the **Prediction Lock Service** (commit→lock→hidden→
reveal→score), reveal-gating crypto, owner-only RLS, simple leaderboard, JWT auth, static matches, a
single modular core-api, Railway deploy. That is the whole MVP. Challenge Mode rides the same core
(§3.5) and can follow immediately at near-zero marginal cost.

**Defer until the phase / a metric forces it:**
- **Phase 2:** match model + explainability + MLflow.
- **Phase 3:** xG model, ClickHouse, shot analytics, feature store (Feast).
- **Phase 4+:** Kafka event bus at scale, Triton/KServe GPU serving, Realtime Gateway WS fan-out,
  Kong/Envoy gateway, Kubernetes + Terraform, service mesh, multi-region, marketplace/multi-tenancy.

The architecture leaves *seams* for all of these (event log, CQRS projections, stateless services,
reserved `tenant_id`) so adoption is incremental, not a rewrite — which is exactly the "design for
10x without rewrite" requirement. **Crucially, none of the deferred machinery blocks the Phase 1
"wow" demo**, and building it early would be the over-engineering trap this product is trying to avoid.
