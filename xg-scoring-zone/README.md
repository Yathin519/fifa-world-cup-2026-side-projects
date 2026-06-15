# WC26 ScoringZone

> **Expected goals (xG) analytics for the FIFA World Cup 2026** — live scores, per-nation shooting heatmaps, and player shot maps powered by a trained XGBoost model.

## What This Is

A full-stack football analytics platform built on real shot data from 5 European leagues across 3 seasons (22/23–24/25). The xG model predicts goal probability from shot position, body part, and situation — then compares those predictions against World Cup 2026 squads to find who over- and under-performs expectation.

## Architecture

```
┌─────────────┐    REST + WebSocket    ┌────────────────────┐
│  React/TS   │ ◄───────────────────► │  Node.js / Express │
│  (Vercel)   │                        │  (Railway)         │
└─────────────┘                        └─────────┬──────────┘
                                                 │
                         ┌───────────────────────┤
                         │                       │
                ┌────────▼──────┐    ┌──────────▼───────┐
                │  Supabase     │    │  ESPN API         │
                │  PostgreSQL   │    │  (polled 5 min)   │
                └───────────────┘    └──────────────────┘
```

**Backend** (`/backend`) — Express.js + Socket.io + node-cron
- `GET /api/nations` — all 32 nations ranked by xG residual
- `GET /api/nations/:code/zones` — zone heatmap data
- `GET /api/nations/:code/shots` — raw shot events with model_xg
- `GET /api/matches/live` — live WC2026 scores from ESPN
- `GET /api/matches` — historical match database
- `GET /api/search?q=` — player + nation search
- WebSocket `live_update` event — pushed every 5 mins

**Frontend** (`/app`) — React 19 + TypeScript + Vite + Tailwind + shadcn/ui + Recharts

**ML Pipeline** (`/project`) — Python: soccerdata → pandas → XGBoost → joblib

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Recharts |
| Backend | Node.js, Express.js, Socket.io, node-cron |
| Database | Supabase (PostgreSQL) |
| ML Model | XGBoost, scikit-learn, pandas, soccerdata |
| Deploy | Vercel (frontend) + Railway (backend) |
| Live Data | ESPN hidden API |

## Local Setup

### 1. Backend

```bash
cd backend
cp .env.example .env        # fill in Supabase credentials
npm install
npm run seed                 # loads JSON data into Supabase (run once)
npm run dev
```

### 2. Frontend

```bash
cd app
cp .env.example .env.local  # VITE_API_URL=http://localhost:3001
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000)

## Deploy to Production

### Backend → Railway
1. Push to GitHub
2. New Railway project → "Deploy from GitHub repo" → select `/backend`
3. Add env vars: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `FRONTEND_URL`

### Frontend → Vercel
1. New Vercel project → select `/app`
2. Add env var: `VITE_API_URL=https://your-railway-url.railway.app`

## Model Details

- **Features**: distance to goal, shot angle, body part, assist type, situation
- **Model**: XGBoost classifier (gradient boosting)
- **Data**: ~3 seasons × 5 leagues × ~130k shots from Understat
- **Metric**: Brier score calibrated against holdout set

## Project Structure

```
├── app/              React frontend
├── backend/          Node.js API server
├── project/          ML pipeline (Python)
├── dashboards/       Pre-generated nation PNG dashboards
├── shots_scored.csv  All shots with model_xg predictions
└── xg_model.joblib   Serialised XGBoost model
```
