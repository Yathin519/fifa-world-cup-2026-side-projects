# Model Card — Penalty Shootout Predictor v4.0

## Model Overview

| Field | Value |
|-------|-------|
| Version | 4.0.20260610 |
| Task | Penalty shot placement prediction + goalkeeper dive prediction |
| Algorithm | LightGBM (`LGBMClassifier`) |
| Ensemble | 5 placement models + 5 dive models (averaged predictions) |
| Calibration | Isotonic regression (post-hoc probability calibration) |
| Input features | 14 |
| Placement classes | 8 zones (High/Mid/Low × Left/Center/Right) |
| Dive classes | 3 directions (Left, Center, Right) |

---

## Training Data

| Field | Value |
|-------|-------|
| Total kicks | 17,582 |
| **Real kicks** | **0** |
| Synthetic kicks | 17,582 |
| Unique players | 185 |
| Unique keepers | 75 |
| Years simulated | 2014–2024 |
| Tournaments | AFC Asian Cup, AFCON, Copa América, Euro, World Cup |
| Rounds | Round of 16, Quarter-final, Semi-final, Final |

**All training data is synthetically generated.** The dataset was created using `data/generate_dataset.py` and simulates plausible penalty shootout statistics calibrated to known real-world distributions (e.g., ~75–80% penalty conversion rate, preference patterns by preferred foot). No StatsBomb, Opta, or other real event data is included.

### Outcome Distribution

| Outcome | Count | Percentage |
|---------|-------|------------|
| Scored | 9,944 | 56.5% |
| Missed | 5,065 | 28.8% |
| Saved | 2,573 | 14.6% |

---

## Features

| Feature | Type | Description |
|---------|------|-------------|
| `player` | Categorical | Kicker identity (label-encoded) |
| `preferred_foot` | Categorical | Left / Right |
| `keeper` | Categorical | Goalkeeper identity (label-encoded) |
| `tournament` | Categorical | Competition (World Cup, Euro, etc.) |
| `round` | Categorical | Knockout stage |
| `is_sudden_death` | Boolean | Whether this is a sudden-death kick |
| `pressure_index` | Float [0–1] | Composite pressure score |
| `score_diff_before` | Integer | Score difference before this kick |
| `kick_number` | Integer | Sequential kick number in the shootout |
| `prev_kick_outcome` | Categorical | Previous kick result (Scored/Missed/Saved) |
| `prev_kick_team` | Categorical | Which team took the previous kick |
| `team_momentum` | Float | Running momentum indicator |
| `must_score` | Boolean | Team must score to survive |
| `opposition_just_missed` | Boolean | Opposing team's last kick was missed/saved |

---

## Performance

### Train / Test Split

| Set | Rows |
|-----|------|
| Train | 14,065 (80%) |
| Test | 3,517 (20%) |

### Test Set Metrics

| Metric | Value | Random Baseline |
|--------|-------|-----------------|
| Placement accuracy | 12.82% | 12.50% (1/8 zones) |
| Dive accuracy | 34.80% | 33.33% (1/3 directions) |
| Placement Brier score (before calibration) | 0.8963 | — |
| Placement Brier score (after calibration) | 0.8739 | — |
| Dive Brier score (before calibration) | 0.6770 | — |
| Dive Brier score (after calibration) | 0.6646 | — |

**Honest interpretation:** Both tasks are marginally above a uniform random baseline (+0.32 pp placement, +1.5 pp dive). The model has learned weak statistical patterns from synthetic data — player/keeper identity and tournament context are the strongest SHAP features. Absolute predictive accuracy is low, which is consistent with the inherently high uncertainty of penalty placement.

---

## Calibration

Isotonic regression calibrators are applied to each model's probability outputs. Brier score improvement:

- Placement: 0.8963 → 0.8739 (−2.5%)
- Dive: 0.6770 → 0.6646 (−1.8%)

---

## Scoring Probability Calculation

The API returns a combined `scoring_probability` value. This is **not** a direct model output. It is computed as:

```
P(scored) = Σ_zones Σ_dives P(player shoots zone z) × P(keeper dives d) × P(scored | height(z), dive matches z)
```

Where `P(scored | height, dive_match)` is derived from historical matchup statistics in the training data. The baseline rate defaults to **0.77** (hardcoded fallback when the bundle does not contain a computed value). Variation across predictions is currently minimal.

---

## Limitations

1. **No real data.** All training kicks are synthetic. The model may have learned artefacts of the generation process rather than real penalty patterns.

2. **Near-baseline accuracy.** Placement accuracy (12.82%) is only 0.32 percentage points above a random guess for 8 zones. Predictions should not be treated as reliable for any real tactical purpose.

3. **Scoring probability is near-constant.** The `scoring_probability` field varies little across inputs because the baseline rate is hardcoded and the individual placement/dive predictions are weakly predictive.

4. **No player/keeper career data.** Player and keeper identities are encoded, but the model has no actual career statistics — it learned patterns from the synthetic generation logic.

5. **Domain shift risk.** Even if the synthetic calibration matches real-world distributions in aggregate, individual-level predictions may be uncalibrated for real players.

6. **No video or positional data.** Body language, run-up angle, goalkeeper movement before the kick — all known to influence real penalties — are absent from the feature set.

---

## Intended Use

- **Educational** — demonstrates end-to-end ML pipeline: data generation, ensemble modelling, calibration, explainability (SHAP), and API deployment.
- **Portfolio** — shows software engineering skills: FastAPI, Docker, CI/CD, clean API design.
- **Exploratory** — the interactive interface lets users explore how input context (pressure, kick number, tournament) shifts model confidence.

**Not intended for:** real sports analysis, betting, or any decision-making context. The model is trained on synthetic data and its accuracy is marginally above chance.

---

## Ethical Considerations

- No personal data is stored or logged.
- Player/keeper names in the synthetic dataset are fictional.
- The project does not make claims about real athlete performance.

---

## Technical Stack

| Component | Technology |
|-----------|-----------|
| Model training | Python 3.12, LightGBM 4.0, scikit-learn |
| Calibration | scikit-learn IsotonicRegression |
| Explainability | SHAP 0.52 (TreeExplainer) |
| API | FastAPI, Uvicorn |
| Serialization | joblib |
| Frontend | React (pre-built Vite bundle) |

---

*Generated: 2026-06-14. Model trained: 2026-06-09.*
