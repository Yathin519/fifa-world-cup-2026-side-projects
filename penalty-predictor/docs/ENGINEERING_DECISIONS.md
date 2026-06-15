# Engineering Decisions

This document records the reasoning behind each major technical choice in this project. The goal is to demonstrate that decisions were deliberate, not defaults.

---

## Why FastAPI, not Flask

Flask was considered first — it is simpler and has more tutorials. Two things pushed toward FastAPI:

**Automatic request validation.** FastAPI uses Pydantic models to validate incoming JSON. A request with a missing `player` field, or a `pressure_index` outside [0, 1], returns a structured 422 error with a clear message. With Flask you write that validation manually. Every endpoint in this project has at least 6–8 required or constrained fields; writing and maintaining that validation by hand adds noise without adding value.

**Auto-generated interactive docs.** FastAPI produces Swagger UI at `/docs` from the type annotations alone. During development and during any demo, a recruiter or interviewer can call every endpoint from the browser without needing curl or Postman. This is a real usability advantage for a portfolio project.

**Async support.** The `/api/shootout/{id}/stream` endpoint uses Server-Sent Events (SSE) to stream kick results with a delay between each kick. That requires an async handler. Flask can do this but it is awkward; FastAPI supports it natively with `StreamingResponse` and `async def`.

Flask would have worked. FastAPI reduced boilerplate and made the project easier to explore.

---

## Why LightGBM, not scikit-learn Random Forest or XGBoost

Three gradient-boosting libraries were considered: scikit-learn's `GradientBoostingClassifier`, XGBoost, and LightGBM.

**Training speed on this dataset.** The dataset has 17,582 rows and 14 features. LightGBM's histogram-based splitting is noticeably faster than scikit-learn's exact splitter at this size. On a local machine, training the full 5-model ensemble (placement + dive) takes under two minutes. That matters when iterating on feature engineering or hyperparameters.

**Native categorical support.** Several features — `player`, `keeper`, `tournament`, `round` — are categorical. LightGBM handles label-encoded categoricals well. scikit-learn's tree models treat every integer as ordinal, which is incorrect for player IDs. LightGBM can be instructed to treat specific columns as unordered categories.

**SHAP compatibility.** `shap.TreeExplainer` has native support for LightGBM models and can compute exact Shapley values without sampling. The SHAP library itself lists LightGBM as a first-class supported model.

**Not XGBoost:** LightGBM and XGBoost produce comparable accuracy on this scale. LightGBM was chosen because its Python API is marginally cleaner for ensemble wrappers and the training time difference favoured it on this hardware.

The ensemble of 5 models per task (placement + dive) was chosen to reduce variance from any single random seed. Each model is trained on the same data with different `random_state` values; their predicted probabilities are averaged before calibration.

---

## Why SHAP, not LIME or manual feature importance

Three approaches to explainability were considered: permutation feature importance (from scikit-learn), LIME, and SHAP.

**Permutation importance is global.** It tells you which features matter most *on average across the test set*. It cannot explain a single prediction. For this project the interesting question is "why did the model predict High Left *for this kick*", not "which features matter in general".

**LIME approximates locally.** LIME fits a linear model in the neighbourhood of a single prediction. For tree models it can be unstable — small changes to the input can shift the linear approximation meaningfully. It also requires choosing a neighbourhood radius.

**SHAP gives exact per-prediction attributions.** For tree models, `shap.TreeExplainer` computes exact Shapley values — each feature's contribution to the difference between the model's prediction and the average prediction. The values are mathematically grounded (they satisfy efficiency, symmetry, and dummy axioms). They are stable: the same input always produces the same SHAP values.

The practical result is that `/api/explain` returns a ranked list of features with their exact contribution magnitude and a plain-English description for each one. That is a concrete, defensible output that can be shown in a demo.

**Known limitation:** SHAP 0.52.0 with NumPy 2.x has a compatibility bug in the additivity check. This was fixed by passing `check_additivity=False` to `shap_values()`. The bug is in SHAP's internal verification pass, not in the Shapley computation itself.

---

## Why synthetic data, not real data

The honest answer: obtaining labelled real penalty data at scale is hard.

StatsBomb publishes open data for selected competitions. The available open dataset covers a limited number of matches. Scraping or buying commercial data was outside scope for this project.

The synthetic generator (`data/generate_dataset.py`) was written to produce statistically plausible kicks:

- Calibrated to a realistic pressure distribution across kick numbers and score differences
- Player and keeper tendencies are seeded from a distribution, not random
- The `pressure_cascade` features (`must_score`, `opposition_just_missed`, `team_momentum`) reflect documented psychological patterns in penalty research

**The critical consequence:** because all 17,582 training kicks are synthetic, the model may have learned patterns from the generator's logic rather than from real football. This is the largest single limitation of the project. See [FAILURE_CASES.md](FAILURE_CASES.md) for the full analysis.

**Why synthetic data is still a valid choice for this portfolio context:** the goal of the project is to demonstrate a complete ML pipeline — data generation, feature engineering, ensemble training, calibration, explainability, and API deployment. Synthetic data supports all of those goals. The project is transparent about it: the `/api/health` response returns `"data_source": "synthetic_only"` and `"real_kick_count": 0` on every call.

---

## Why isotonic calibration, not Platt scaling or no calibration

Probability calibration adjusts a model's raw probability outputs so that when the model says "40% probability", it is correct 40% of the time across similar predictions.

**Why calibration at all.** LightGBM tends to produce overconfident probability estimates — it pushes probabilities toward 0 and 1 more than the data warrants. For a product that displays probabilities to users ("High Left: 31%"), uncalibrated outputs are misleading.

**Platt scaling** fits a logistic regression on the model's outputs. It is parametric and assumes the miscalibration is sigmoid-shaped. It works well when the model's raw outputs have a roughly sigmoidal relationship to true probabilities.

**Isotonic regression** fits a non-parametric monotone step function. It makes no assumption about the shape of miscalibration. It requires more calibration data than Platt scaling but produces better results when the miscalibration is irregular.

Given that we have 17,582 training rows and an 80/20 split, there is enough data for isotonic regression to fit reliably. The measured improvement:

| Task | Brier before calibration | Brier after calibration |
|------|--------------------------|-------------------------|
| Placement | 0.8963 | 0.8739 |
| Dive direction | 0.6770 | 0.6646 |

Both tasks show improvement. The gains are modest but consistent, which is expected — the underlying model accuracy is near-baseline, so calibration cannot recover signal that was never there.
