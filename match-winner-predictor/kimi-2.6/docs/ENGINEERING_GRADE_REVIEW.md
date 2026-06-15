# ENGINEERING_GRADE_REVIEW.md — Kimi 2.6

> Brutal-but-fair review. Because no production Kimi 2.6 codebase exists in this workspace yet,
> "current state" is assessed against the typical prior-iteration baseline this redesign replaces
> (a single-process app: notebook/script ML + a dashboard, synthetic data, predictions stored in
> plaintext, no real auth or monitoring). The target architecture in the sibling docs is what
> closes each gap.

---

## 1. Current weaknesses (baseline being replaced)
- **Predictions stored in plaintext / mutable** → no real reveal-gating guarantee; "hidden" is UI-only and leaks via devtools/API.
- **No separation of live scores from predictions** → gated data leakage risk.
- **Monolithic notebook-grade ML** → no reproducibility, no calibration, no monitoring.
- **No real auth/authz**, no audit trail, no rate limiting.
- **Single OLTP store doing analytics** → heatmap/zone queries don't scale.
- **No observability** → failures are invisible until users complain.

## 2. Technical debt assessment
- Train/serve skew risk (no feature store) — *addressed by Feast*.
- Dual-write inconsistency between DB and any event consumer — *addressed by transactional outbox*.
- Implicit, undocumented API contracts — *addressed by OpenAPI/Protobuf + schema registry*.
- UI-layer gating logic that must be re-implemented per component — *addressed by a single `<Gated>` primitive + server-side RBAC*.

## 3. Missing enterprise features (now specified)
- **Auth/SSO:** OIDC/JWT now; SAML/SSO in Phase 5. ✔ planned
- **Multi-tenancy:** `tenant_id` seam reserved from day 1 (DB doc). ✔ planned
- **Audit logging:** append-only, hash-chained, WORM-archived. ✔ specified
- **SLA monitoring:** SLO/error-budget alerting (observability section). ✔ specified

## 4. Missing portfolio features (now specified)
- **Explainability:** SHAP + counterfactuals + reliability diagrams baked in. ✔
- **Reproducibility:** prediction → model → feature-view → data-snapshot → run chain. ✔
- **Performance metrics:** Brier/log-loss/ECE on a public calibration leaderboard. ✔
- **Documentation:** this six-doc set + OpenAPI; clear "why" behind each choice. ✔

## 5. Security gaps (now closed by design)
- **Cryptographic sealing:** SHA-256 commit + server-signed timestamp + single-reveal invariant + DB trigger preventing pre-kickoff reveal + hash-chained audit log. ✔
- **Data privacy:** field-level PII encryption, crypto-shred GDPR delete preserving audit integrity. ✔
- **API rate limiting / abuse:** gateway token-bucket, idempotency keys, bot defense. ✔
- **Anti-cheat:** unique(user,match), timestamp authority, behavioral anomaly detection, collusion detection on leaderboards. ✔
- **Remaining risk to watch:** salt-custody UX (server-assisted vaulting) and insider access to the live-score store — mitigate with strict IAM separation and access auditing.

## 6. Scalability bottlenecks (and resolutions)
| Bottleneck | Resolution |
|---|---|
| Pre-kickoff commit spike | stateless commit path + Kafka absorb + async projections |
| Live-score fan-out | horizontally scaled Realtime Gateway + Redis pub-sub + edge cache (public only) |
| Analytics under load | ClickHouse pre-aggregates + Redis, off the OLTP path |
| Inference bursts | Triton dynamic batching + GPU autoscale + per-version result cache |
| Hot leaderboards | Redis sorted sets + periodic ClickHouse snapshots |
| DB throughput | partitioning, read replicas, PgBouncer, time-tiered storage |

## 7. Product opportunities
- **Personalization:** follow players/teams, tailored insight feed.
- **Mobile app:** native push around kickoff/reveal drives retention.
- **Social:** leaderboards, private leagues, shareable sealed→revealed cards (built-in virality with a *trust* hook competitors lack).
- **API partnerships / marketplace:** monetize calibrated models + xG as a service (Phase 5).
- **Differentiator to lean on:** "provably-sealed predictions" is genuinely novel in fan-prediction products and is the headline for both users and investors.

---

## 8. Ratings (1–10) — current baseline vs target architecture

| Dimension | Current baseline | Target architecture | Notes |
|---|---|---|---|
| **Current Architecture** | 3 | 8 | From single-process/plaintext to event-driven + CQRS + isolated failure domains. |
| **Scalability** | 2 | 8 | Designed for tournament peaks; 10x is an autoscaling event, not a rewrite. |
| **Security** | 2 | 8 | Multi-layer cryptographic reveal-gating + WORM audit + privacy controls. |
| **Product Differentiation** | 4 | 9 | Provable sealing + explainable xG is a real moat in the fan-prediction space. |
| **Portfolio Impression** | 4 | 9 | Reproducible ML, real distributed-systems patterns, full docs — reads as senior/staff-level. |

**Honest caveats:** target ratings are *contingent on execution* — the design earns an 8–9, but only if calibration is actually measured, the audit chain is actually verified, and the over-engineering discipline (defer ClickHouse sharding / service mesh / multi-region until metrics demand) is actually followed. Build the deferred pieces too early and Scalability-in-practice drops because complexity outruns the team.

## 9. Top 5 things to get right first
1. Reveal-gating crypto + DB invariants (the moat; get it provably correct).
2. xG calibration + SHAP (the credibility; uncalibrated xG is worthless).
3. Live-score isolation (one leak destroys trust in the whole product).
4. Reproducibility chain (the portfolio differentiator).
5. Observability from day 1 (you cannot operate tournament peaks blind).
