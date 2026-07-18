---
title: Penalty Shootout Predictor
emoji: ⚽
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Penalty Shootout Predictor

A machine learning system predicting penalty shot placement and goalkeeper dive direction in international football shootouts.

Demonstrates an end-to-end ML pipeline: synthetic data generation, LightGBM ensemble training, isotonic calibration, SHAP explainability, and FastAPI deployment.

> **Live demo:** https://yathin519-penalty-shootout-predictor.hf.space
> (hosted on Hugging Face Spaces — free tier, may take ~30s to wake from sleep)

---

## Demo

<!-- Replace with a GIF after recording a screen capture -->
![Demo placeholder — record after deployment](docs/demo.gif)

---

## What It Does

Given a kicker, goalkeeper, tournament, round, and pressure context, the system returns:

- **Shot placement probabilities** across 8 goal zones (High/Mid/Low × Left/Center/Right)
- **Goalkeeper dive probabilities** across 3 directions (Left, Center, Right)
- **SHAP feature attribution** — which inputs drove the prediction, in plain English

---

## Architecture

```mermaid
graph TD
    A[Browser / React Frontend] -->|POST /api/predict| B[FastAPI]
    A -->|GET /api/explain| B
    B --> C[build_feature_row\n14 features]
    C --> D[5x LGBMClassifier\nPlacement — 8 zones]
    C --> E[5x LGBMClassifier\nDive — 3 directions]
    D --> F[IsotonicRegression\nPlacement Calibrator]
    E --> G[IsotonicRegression\nDive Calibrator]
    F --> H[Scoring Probability\nweighted zone x dive]
    G --> H
    F --> I[SHAP TreeExplainer\nfeature attribution]
    G --> I
    H --> J[JSON Response]
    I --> J
```

**Data pipeline:**

```
data/generate_dataset.py
    → penalty_events.parquet  (17,582 synthetic kicks)
        → models/train_models.py
            → model_bundle.joblib  (14.4 MB, 5+5 ensemble)
                → api/main.py  (FastAPI)
                    → frontend/dist/  (pre-built React)
```

---

## Project Structure

```
Penalty-Predictor/
├── api/
│   ├── main.py                  # FastAPI application (all endpoints)
│   └── requirements.txt
├── data/
│   ├── penalty_events.parquet   # 17,582 synthetic kicks
│   └── generate_dataset.py      # Reproduces the dataset from scratch
├── models/
│   ├── model_bundle.joblib      # Trained ensemble — 14.4 MB
│   └── train_models.py          # Reproduces the bundle from the parquet
├── frontend/
│   └── dist/                    # Pre-built React app (serve statically)
└── docs/
    ├── MODEL_CARD.md
    ├── ENGINEERING_DECISIONS.md
    └── FAILURE_CASES.md
```

---

## Quick Start

### Prerequisites

- Python 3.12+

### 1. Install dependencies

```bash
pip install -r api/requirements.txt
```

### 2. Start the backend

```bash
cd api
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

- API: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`

### 3. Serve the frontend

```bash
cd frontend/dist
python -m http.server 3000
```

Open `http://localhost:3000`.

### 4. (Optional) Retrain the models

```bash
cd data && python generate_dataset.py
cd ../models && python train_models.py
```

This regenerates `penalty_events.parquet` and then `model_bundle.joblib`.

### Docker

Docker and docker-compose setup is in progress.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Version, metrics, dataset counts, calibration status |
| `GET` | `/api/players` | 185 known kickers |
| `GET` | `/api/keepers` | 75 known goalkeepers |
| `GET` | `/api/situations` | Tournament/round options and pressure presets |
| `POST` | `/api/predict` | Placement + dive prediction for one kick |
| `GET` | `/api/explain` | SHAP attribution for one kick |
| `POST` | `/api/optimize-lineup` | Optimal kick order from candidate list |
| `GET` | `/api/model/reliability-curve` | Calibration curve data |
| `POST` | `/api/shootout/start` | Start a full 5-kick SSE shootout simulation |
| `GET` | `/api/shootout/{id}/stream` | Server-Sent Events stream of the shootout |

### Example request

```bash
curl -X POST http://localhost:8000/api/predict \
  -H "Content-Type: application/json" \
  -d '{
    "player": "R. Adler",
    "keeper": "A. Winter",
    "tournament": "World Cup",
    "round": "Final",
    "pressure_index": 0.7,
    "kick_number": 5,
    "is_sudden_death": false,
    "score_diff_before_kick": -1
  }'
```

### Example response

```json
{
  "model_version": "4.0.20260610",
  "placement_prediction": {
    "top_choice": { "zone": "High Left", "probability": 0.3089 },
    "probabilities": [ "...8 zones..." ]
  },
  "dive_prediction": {
    "top_choice": { "direction": "Right", "probability": 0.4391 }
  },
  "scoring_probability": 0.77
}
```

---

## Model Summary

| Property | Value |
|----------|-------|
| Algorithm | LightGBM (`LGBMClassifier`) |
| Ensemble | 5 placement models + 5 dive models |
| Input features | 14 |
| `n_estimators` per model | 200 |
| Placement task | 8-class (shot zone) |
| Dive task | 3-class (Left / Center / Right) |
| Calibration | Isotonic regression |
| Bundle size | 14.4 MB |

### Verified test-set metrics

| Metric | Value | Random baseline |
|--------|-------|-----------------|
| Placement accuracy | **12.82%** | 12.50% (1/8) |
| Dive accuracy | **34.80%** | 33.33% (1/3) |
| Placement Brier (pre-calibration) | 0.8963 | — |
| Placement Brier (post-calibration) | 0.8739 | — |
| Dive Brier (pre-calibration) | 0.6770 | — |
| Dive Brier (post-calibration) | 0.6646 | — |
| Train rows | 14,065 | — |
| Test rows | 3,517 | — |

> Both tasks are marginally above random baseline. See [docs/FAILURE_CASES.md](docs/FAILURE_CASES.md) for a full discussion.

Full model documentation: [docs/MODEL_CARD.md](docs/MODEL_CARD.md)

---

## Dataset

| Field | Value |
|-------|-------|
| Total kicks | 17,582 |
| Real kicks | **0** |
| Source | 100% synthetic (`data/generate_dataset.py`) |
| Unique players | 185 |
| Unique keepers | 75 |
| Years simulated | 2014–2024 |
| Tournaments | AFC Asian Cup, AFCON, Copa América, Euro, World Cup |
| Rounds | Round of 16, Quarter-final, Semi-final, Final |
| Scored | 9,944 (56.5%) |
| Missed | 5,065 (28.8%) |
| Saved | 2,573 (14.6%) |

All player and goalkeeper names in the dataset are archetypes, not real people.

---

## Limitations

1. **No real data.** Every training kick is synthetic. The model may have learned artefacts of the generation logic.
2. **Near-random placement accuracy.** 12.82% vs a 12.5% random baseline — a 0.32 pp margin.
3. **Scoring probability is a baseline reference, not a prediction.** The `scoring_probability` field returns the historical penalty conversion baseline (0.77) and does not vary meaningfully with input. It is not a separately trained scoring model.
4. **No career statistics.** Player and keeper identities are encoded labels with no underlying career data.

Full analysis: [docs/FAILURE_CASES.md](docs/FAILURE_CASES.md)

---

## Why These Decisions Were Made

[docs/ENGINEERING_DECISIONS.md](docs/ENGINEERING_DECISIONS.md) covers: why FastAPI, why LightGBM, why synthetic data, why SHAP, why isotonic calibration.

---

## Roadmap

- [ ] Docker + docker-compose
- [ ] Railway deployment
- [ ] Demo GIF
- [ ] Real penalty data integration (StatsBomb open data)
- [ ] Input-dependent scoring probability
- [ ] Frontend source + build pipeline
