# Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│  User Browser                                               │
│  React 18 + Vite (port 3000)                               │
│  • React Router v6 (SPA)                                   │
│  • Axios with /api proxy to backend                        │
└────────────────┬────────────────────────────────────────────┘
                 │ HTTP /api/*  (Vite proxy strips /api prefix)
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  Express API Server (port 3001)                            │
│  TypeScript + Prisma ORM                                   │
│  Routes: /auth  /matches  /predictions  /leaderboard  /ml  │
│  Auth: JWT (httpOnly cookie OR Bearer header)              │
└────────────────┬────────────────────────────────────────────┘
         │       │ HTTP
    Prisma│       ▼
         │  ┌─────────────────────────────────────────────────┐
         │  │  FastAPI ML Service (port 3002)                 │
         │  │  Python 3.12 + XGBoost + SHAP                  │
         │  │  Loads world_cup_predictor.pkl at startup       │
         │  │  POST /predict  GET /metrics  GET /health       │
         │  └─────────────────────────────────────────────────┘
         ▼
┌─────────────────────────────────────────────────────────────┐
│  PostgreSQL 15 (port 5432)                                 │
│  Managed via Prisma schema + migrations                    │
└─────────────────────────────────────────────────────────────┘
```

## Database Schema

```
User
  id            String   (uuid)
  email         String   (unique)
  username      String   (unique)
  passwordHash  String
  role          Enum     USER | ADMIN
  ├── predictions[]
  └── leaderboardEntry

Match
  id             String   (uuid)
  homeTeam       String
  awayTeam       String
  kickoffTime    DateTime
  status         Enum     SCHEDULED | LIVE | FINISHED
  homeScore      Int?
  awayScore      Int?
  └── predictions[]

Prediction
  id          String   (uuid)
  userId      String   → User
  matchId     String   → Match
  homeGoals   Int
  awayGoals   Int
  state       Enum     DRAFT | LOCKED | REVEALED | SCORED
  commitHash  String   (SHA256: userId+matchId+goals+secret)
  points      Int?
  createdAt   DateTime
  updatedAt   DateTime

LeaderboardEntry
  id      String  (uuid)
  userId  String  → User (unique)
  points  Int
```

## Prediction State Machine

```
DRAFT ──────────────────────► LOCKED
  │    kickoff passes (cron)    │
  │    user can edit score      │
  │                             │ match finishes
  │                             │ user clicks Reveal
  │                             ▼
  │                           REVEALED
  │                             │
  │                             │ scoring job runs
  │                             ▼
  │                           SCORED
  │
  └── commitHash computed at creation:
      SHA256(userId + matchId + homeGoals + awayGoals + secret)
      Verified again at Reveal to prove no post-lock tampering.
```

## ML Pipeline

```
StatBomb Open Data (GitHub)
        │ statsbombpy
        ▼
download_statsbomb.py
  ├── ml/data/raw/competitions.csv        (80 competitions)
  ├── ml/data/raw/all_matches.csv         (3,961 matches)
  └── ml/data/processed/
      ├── matches_processed.csv
      └── xg_by_team_match.csv            (600 team-match xG records)
        │
        ▼
feature_engineering.py
  • Per-team match records (home + away perspective)
  • Sort by date (chronological)
  • shift(1).rolling(10).mean() — NO LEAKAGE
  • 27 features: goals, xG, shots, win/draw/loss rates, form, differentials
  └── ml/data/training_dataset.csv        (3,694 rows after NaN drop)
        │
        ▼
train_model.py
  • XGBoost multi-class: 0=Home Win, 1=Draw, 2=Away Win
  • Params: max_depth=4, lr=0.05, n_estimators=300, subsample=0.8
  • 5-fold stratified CV → metrics
  • Final fit on full dataset
  ├── ml/models/world_cup_predictor.pkl
  └── ml/models/model_metrics.json
        │
        ▼
explain_model.py
  • SHAP TreeExplainer on 200-sample subset
  • Global mean |SHAP| per feature
  • Per-prediction top factors
  ├── ml/reports/shap_report.html
  └── ml/reports/feature_importance.json
        │
        ▼
ml/service/app.py  (FastAPI, port 3002)
  • Loads pkl at startup
  • POST /predict → probabilities + top factors
  • GET /metrics  → CV metrics + feature importance
  • GET /health   → liveness + model version
```

## Key Design Decisions

**Why SHA256 commitment hash?**
Proves the prediction was made before kickoff. The hash is computed from `userId + matchId + homeGoals + awayGoals + PREDICTION_HASH_SECRET` and stored at prediction creation. Re-verified at reveal. Makes it cryptographically impossible to backdate a prediction.

**Why JWT in both cookie and header?**
Browser clients get httpOnly cookies (XSS-safe). API clients (scripts, mobile) use `Authorization: Bearer`. The auth middleware checks both. No session server state — stateless JWT.

**Why separate Python ML service?**
Python has a far richer ML ecosystem (XGBoost, SHAP, statsbombpy). The HTTP interface is a clean boundary — either side is independently replaceable. The TypeScript backend has a 5s timeout; if the ML service is down, the backend returns 503 and the frontend silently hides the ML card.

**Why rolling 10-match window with shift(1)?**
`shift(1)` pushes each team's results one row forward before rolling, ensuring match N's features only use matches 1..N-1. No look-ahead bias.

**Why XGBoost not deep learning?**
3,694 training rows is too small for neural networks — overfitting would be severe. XGBoost handles tabular data, missing values, and small datasets well. SHAP support is first-class.
