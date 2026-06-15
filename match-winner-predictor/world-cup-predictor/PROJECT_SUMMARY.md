# World Cup Match Winner Predictor

A full-stack football prediction platform with a live XGBoost ML pipeline.

## What It Does

Users predict scores for World Cup matches before kickoff. Once a match finishes, predictions are revealed and scored using a points system (10 pts exact score, 7 pts correct goal difference, 5 pts correct outcome). A leaderboard ranks all players.

On top of user predictions, an ML model trained on StatBomb open data predicts match probabilities (Home Win / Draw / Away Win) with SHAP-based explanations for every match.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Node.js, Express, TypeScript, Prisma ORM |
| Database | PostgreSQL |
| Auth | JWT (httpOnly cookies + Bearer header), bcrypt |
| Frontend | React 18, Vite, TypeScript, React Router v6 |
| ML Service | Python 3.12, FastAPI, XGBoost, SHAP, statsbombpy |
| Deployment | Docker, docker-compose, Railway-ready |

## ML Pipeline

1. **Data**: StatBomb open data — 3,961 matches across 80 competitions
2. **Features**: 27 rolling-window features (10-match window) — goals, xG, shots, win rates, form score, differential features. No data leakage (shift(1) before rolling).
3. **Model**: XGBoost multi-class classifier (Home Win=0, Draw=1, Away Win=2)
4. **CV Metrics**: 53.3% accuracy (vs 44.5% majority-class baseline), log loss 0.979, Brier 0.192
5. **Explainability**: SHAP TreeExplainer — global + per-prediction factor explanations
6. **Serving**: FastAPI service on port 3002, called by TypeScript backend

## Key Features

- Prediction state machine: DRAFT → LOCKED → REVEALED → SCORED
- Auto-lock via cron job when match kickoff passes
- SHA256 commitment hash: proves prediction was submitted before kickoff
- ML prediction card on each match page (probabilities + top factors)
- Model performance page with feature importance charts
- Admin model dashboard with metrics and retraining commands
- Leaderboard with real-time point totals
