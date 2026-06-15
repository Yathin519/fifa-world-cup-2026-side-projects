# World Cup Match Winner Predictor

Full-stack football prediction platform with an XGBoost ML pipeline trained on StatBomb open data.

## Quick Start (Docker)

```bash
docker compose up --build
```

Services:
- Frontend: http://localhost:3000
- Backend API: http://localhost:3001
- ML Service: http://localhost:3002

## Quick Start (Local Dev)

**Prerequisites:** Node 18+, Python 3.12+, PostgreSQL 15

```bash
# 1. Database
docker compose up postgres -d

# 2. Backend
cd backend
cp ../.env.example .env          # edit DATABASE_URL etc
npm install
npx prisma migrate deploy
npx prisma db seed
npm run dev                       # http://localhost:3001

# 3. ML service (separate terminal)
cd ml
pip install -r requirements.txt
python service/app.py             # http://localhost:3002

# 4. Frontend (separate terminal)
cd frontend
npm install
npm run dev                       # http://localhost:3000
```

## ML Pipeline

```bash
cd ml
# Step 1: Download StatBomb data (~5 min)
python scripts/download_statsbomb.py 300

# Step 2: Build features
python scripts/feature_engineering.py

# Step 3: Train model
python scripts/train_model.py

# Step 4: SHAP explanations
python scripts/explain_model.py

# Step 5: Start serving
python service/app.py
```

Model artifacts saved to `ml/models/`. SHAP report at `ml/reports/shap_report.html`.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | — | PostgreSQL connection string |
| `JWT_SECRET` | — | JWT signing secret |
| `PREDICTION_HASH_SECRET` | — | SHA256 commitment secret |
| `PORT` | 3001 | Backend port |
| `ML_SERVICE_URL` | http://localhost:3002 | ML service base URL |
| `ML_PORT` | 3002 | ML service port |

## Architecture

```
Browser (React/Vite :3000)
    │ /api/* proxy
    ▼
Express API (:3001)
    │ Prisma
    ├──▶ PostgreSQL (:5432)
    │ HTTP
    └──▶ FastAPI ML Service (:3002)
              │ pickle
              └──▶ XGBoost model (ml/models/)
```

## Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | React 18, Vite, TypeScript, React Router v6 |
| Backend | Express, TypeScript, Prisma ORM |
| Database | PostgreSQL 15 |
| Auth | JWT (httpOnly cookie + Bearer header), bcrypt |
| ML | Python 3.12, XGBoost 3.2, SHAP, FastAPI |
| Data | StatBomb open data (statsbombpy) |
| Deploy | Docker, docker-compose |

## API Reference

### Auth
```
POST /auth/signup    { email, password, username }
POST /auth/login     { email, password }
POST /auth/logout
GET  /auth/me
```

### Matches
```
GET  /matches
GET  /matches/:id
GET  /matches/:id/predictions
POST /matches          (admin)
PATCH /matches/:id     (admin)
```

### Predictions
```
POST /predictions         { matchId, prediction: { homeGoals, awayGoals } }
GET  /predictions
GET  /predictions/:id
PATCH /predictions/:id
DELETE /predictions/:id
POST /predictions/:id/reveal
```

### ML
```
POST /ml/predict    { homeTeam, awayTeam, ...features }
GET  /ml/metrics
GET  /ml/health
```

### Leaderboard
```
GET /leaderboard
```

## Model Performance

| Metric | Value | Baseline |
|--------|-------|----------|
| Accuracy | 53.28% | 44.45% |
| Log Loss | 0.979 | ~1.099 (random) |
| Brier Score | 0.192 | ~0.444 (random) |
| F1 (weighted) | 0.482 | — |
| Training samples | 3,694 | — |
| CV strategy | 5-fold stratified | — |
