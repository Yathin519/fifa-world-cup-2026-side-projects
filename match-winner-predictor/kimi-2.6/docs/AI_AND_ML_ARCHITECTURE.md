# AI_AND_ML_ARCHITECTURE.md — Kimi 2.6

> Explainability and reproducibility are first-class, not bolt-ons. Every prediction traces to a
> model version + feature-view version + data snapshot, and ships with a SHAP attribution and a
> calibrated confidence interval.

---

## 1. xG model

**Feature engineering** (per shot):
- Geometry: distance to goal, shot angle, x/y on normalized pitch.
- Context: body part, situation (open play / set piece / penalty), assist type, fast-break flag.
- Pressure: defenders in cone, goalkeeper position (when available).
- Derived: log-distance, angle², interaction terms.

**Model selection:** start with **calibrated gradient-boosted trees (XGBoost/LightGBM)** — the field-standard for tabular xG: strong accuracy, fast, and SHAP-native. Logistic regression kept as an interpretable baseline. Neural nets only if a freeze-frame (positional) feature set justifies them.

**Calibration:** isotonic / Platt calibration on a held-out set; report **Brier score** and **ECE (Expected Calibration Error)**. xG is meaningless if uncalibrated — a "0.3 xG" must mean a 30% empirical conversion rate. Reliability diagrams tracked over time.

---

## 2. Match prediction
- **Team strength:** Bayesian/Poisson-style attack & defense ratings (Dixon-Coles family) updated with recency weighting (form).
- **Opponent models:** style/matchup adjustments (e.g., high-press vs build-from-back) layered on base strength.
- **Output:** calibrated probabilities for W/D/L + scoreline distribution. Scored by **log-loss / Brier** on a public calibration leaderboard so the model is held honest.
- **Uncertainty:** predictive intervals, not point estimates.

---

## 3. Tournament simulation
- **Monte Carlo** over the bracket: simulate each match from the match-prediction distribution; aggregate thousands of runs into "P(team reaches final)", "P(champion)".
- **Knockouts** route through the **penalty model** when a sim match is drawn.
- Sims are **cached per (tournament-state, model-version)** and recomputed async when results land — never on the request path at peak.

---

## 4. Penalty intelligence
- **Shooter styles:** placement tendencies, foot, success under pressure.
- **Keeper styles:** dive tendencies, save rate by zone.
- **Pressure effects:** sudden-death, score-state, tournament stage as features.
- Output: per-kick conversion probability + shootout win probability, with explanations of which factors drove it.

---

## 5. Explainable AI (core feature)
- **SHAP values per shot/prediction** stored alongside the output (DB: `xg_model_version` links to the explainer version).
- **Counterfactuals** in plain language: "this shot is ~5% more likely because it's 18m out instead of 24m." Generated from the model's partial dependence around the actual feature values.
- **Feature importance** + reliability diagrams surfaced in the dashboard.
- **Baseline comparison:** every number shown against a historical/league baseline so users see *relative* signal.
- **Confidence intervals** on all displayed predictions (no naked point estimates).

---

## 6. Model monitoring
- **Performance tracking:** rolling Brier/log-loss/ECE per model, per competition.
- **Drift detection:** feature drift (PSI/KS) and prediction-distribution drift via Evidently; alerts wired to Grafana.
- **Retraining triggers:** scheduled (nightly/weekly) **plus** event-driven — drift threshold breach or calibration degradation auto-opens a retrain job (human-approved promotion).
- **Shadow + canary:** new model versions run in shadow against live traffic; promoted via canary with automatic rollback on metric regression.

---

## 7. Feature store (Feast)
- **Train/serve parity:** the same feature definitions serve offline training and online inference — eliminating the single most common silent ML bug (offline/online skew).
- **Versioning:** feature views are versioned; a prediction records which feature-view version produced it → full reproducibility.
- **Point-in-time correctness:** offline training joins respect event timestamps so we never leak the future into the past (no target leakage).

---

## 8. Experiment tracking & A/B framework (MLflow + optional W&B)
- Every training run logs params, metrics, data snapshot hash, and artifact → **reproducible**.
- **Model registry** with stages (Staging → Production → Archived); promotions are auditable.
- **A/B testing:** competing models served to traffic slices; compared on calibrated accuracy and (for product surfaces) engagement. Statistical significance gating before full rollout.
- **Reproducibility contract:** `prediction → model_version → feature_view_version → data_snapshot → training_run` is a fully traversable chain. This is the line that separates a portfolio project from a student project.

---

## 9. Serving architecture
- Models served via **Triton/BentoML/KServe**, decoupled from app code; dynamic batching; CPU default, GPU autoscale for sim/NN paths.
- Inference results cached per `(entity, model_version)` (immutable per version).
- Inference service is **stateless and horizontally scalable**; queue-depth drives HPA so kickoff bursts don't degrade latency.

---

## 10. Data quality & honesty
- Synthetic/tournament data is clearly labeled; models report uncertainty rather than false precision.
- Proper cross-validation (time-series aware, no leakage), out-of-sample calibration, and documented assumptions.
- "Garbage in, garbage out" guardrails: schema validation + anomaly checks on ingested shot/match data before it reaches training or serving.
