# WC26 ScoringZone

**A football analytics platform that localizes finishing efficiency to the pitch and generates tactical insights from spatial xG analysis.**

---

## Why This Project Matters

**The Problem with Traditional xG Analysis**

Most expected-goals tools answer one question:

> Did this team score more or fewer goals than expected overall?

That's useful for basic understanding, but it's incomplete. It doesn't tell you:
- **Where** on the pitch the overperformance happens
- **Why** it's happening (tactical patterns, strengths, weaknesses)
- **What to do about it** (tactical recommendations)
- **Whether it's improving** (form trajectory)
- **How it compares** to other teams (competitive context)

**What WC26 ScoringZone Adds**

This platform extends xG analysis from a single metric into a complete spatial intelligence system:

1. **Localize the insight** — Map overperformance to specific pitch zones (18-zone heatmap)
2. **Identify patterns** — Automatically detect strengths (central finishing) vs. weaknesses (wide finishing)
3. **Generate recommendations** — Convert data into tactical insights ("prioritize central progression")
4. **Track trends** — Monitor whether finishing efficiency is improving or declining
5. **Enable comparison** — Compare teams side-by-side to understand relative strengths

**For Different Users**

- **Coaches**: Understand which pitch areas your team dominates and where to improve
- **Scouts**: Generate professional reports comparing teams' finishing profiles
- **Analysts**: Identify spatial patterns in finishing behavior
- **Students**: A real example of turning raw data into actionable product

## The Solution

WC26 ScoringZone adds three layers on top of xG:

1. **Spatial Analysis** — Where on the pitch do teams outperform expectations? (18-zone heatmaps)
2. **Temporal Insight** — Is it improving or declining? (Last 5 match trends)
3. **Tactical Intelligence** — What should they do differently? (Auto-generated recommendations)

### Example

**Raw xG data:**
> England: 45 goals from 42.2 xG (+2.8 residual)

**WC26 ScoringZone:**
> England excels in central zones (+0.9 residual) but struggles on the wings (-1.1 residual). They're improving over the last 5 matches. Recommendation: prioritize central progression and cutback creation.

---

## Features

✅ **Spatial Finishing Heatmaps** — 18-zone pitch visualization showing over/under-performance  
✅ **Expected Goals Model** — XGBoost classifier trained on 130k+ historical shots  
✅ **Automated Insights** — Generates strengths, weaknesses, and tactical recommendations  
✅ **Team Comparison** — Side-by-side heatmaps + comparative analysis  
✅ **Trend Analysis** — Last 5 match form trajectory  
✅ **Scout Reports** — Exportable tactical summary documents  
✅ **Live Matches** — Real-time WC2026 fixtures and scores (ESPN integration)  
✅ **Global Rankings** — Nations ranked by finishing efficiency  

---

## How It Works

```
Historical Shots (130k+)
        ↓
  xG Prediction Model
        ↓
  Zone Aggregation
        ↓
  Goals vs xG Comparison
        ↓
  Residual Analysis → Heatmaps, Trends, Insights
        ↓
  Interactive Dashboard
```

**In plain English:**

1. Shot data from 5 European leagues (2022–2025) is mapped to pitch zones
2. An ML model predicts goal probability for every shot
3. Predictions are aggregated by nation and zone
4. Actual goals are compared against expected goals to find residuals (differences)
5. Residuals reveal where teams outperform or underperform
6. This spatial intelligence is visualized and converted into tactical recommendations

---

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for full system design.

**Quick Overview:**

```
Data Sources (Historical + Live)
        ↓
PostgreSQL Database
        ↓
┌───────────────────────────────────┐
│  Node.js/Express Backend API      │
│  • REST endpoints                 │
│  • Real-time WebSocket updates    │
│  • Insight generation engine      │
└───────────────────────────────────┘
        ↓
React Dashboard
├─ Nation Selection & Heatmaps
├─ Team Comparison
├─ Trend Charts
├─ Auto-Generated Insights
└─ Scout Report Export
```

---

## Tech Stack

**Frontend**
- React 19, TypeScript, Vite
- Recharts (visualization)
- Tailwind CSS + shadcn/ui

**Backend**
- Node.js, Express.js
- Socket.io (real-time updates)
- node-cron (scheduled tasks)

**Database**
- PostgreSQL (Supabase)
- 250k+ records

**ML**
- XGBoost (xG model)
- scikit-learn (feature engineering)
- pandas (data processing)

**Deployment**
- Vercel (frontend)
- Railway (backend)
- Supabase (database)

---

## Key Metrics

| Metric | Value |
|--------|-------|
| Historical Shots Analyzed | 130,000+ |
| Nations | 32 (WC2026 teams) |
| Zones per Nation | 18 (6×3 grid) |
| Seasons | 3 (2022–2025) |
| Leagues | 5 (PL, La Liga, Bundesliga, Serie A, Ligue 1) |
| xG Model Accuracy | Calibrated on holdout set |
| Update Cadence | 5 minutes (live matches) |

---

## Use Cases

**For Coaches**
- Identify which areas of the pitch your team dominates
- Spot weaknesses vs. expected performance
- Data-driven tactical adjustments

**For Scouts**
- Compare finishing profiles of different nations
- Identify trends (improving vs. declining)
- Generate professional scout reports

**For Analysts**
- Understand spatial finishing efficiency patterns
- Compare nations on multiple dimensions
- Export data for further analysis

---

## Getting Started

### Live Demo

[https://wc26-scoring-zone.vercel.app](https://wc26-scoring-zone.vercel.app)

### Local Development

```bash
# Frontend
cd app
npm install
npm run dev
# Opens http://localhost:5173

# Backend (optional, requires Supabase setup)
cd backend
npm install
cp .env.example .env
# Fill in SUPABASE credentials
npm run seed
npm run dev
# Runs on http://localhost:3001
```

See [SETUP.md](SETUP.md) for detailed deployment instructions.

---

## Dataset

- **Source**: Understat API (official historical shot data)
- **Coverage**: 5 European leagues, 3 seasons (2022–2025)
- **Records**: 130,000+ shot events
- **Features**: Position (x, y), body part, assist type, situation, goal/no-goal

---

## Model Details

**xG Model**: XGBoost classifier  
**Training Data**: ~100k shots (80/20 train/test split)  
**Features**: 
- Distance to goal (metres)
- Angle to goal (radians)
- Body part (head, foot, other)
- Assist type (cross, through ball, cutback, other)
- Game situation (open play, set piece, penalty)

**Performance**: Calibrated Brier score on holdout set

---

## What's Next

- [ ] Current-season data integration
- [ ] PDF scout reports with logos/headers
- [ ] Player-level finishing analysis
- [ ] Real-time match event ingestion
- [ ] Advanced filters (competition, time period, player type)

---

## FAQ

**Q: Why xG and not just looking at goals?**  
A: Goals are subject to luck, variance, and opposition quality. xG normalizes for shot quality. The residual (goals − xG) reveals true finishing skill.

**Q: Why zones and not full-pitch heatmaps?**  
A: Zones provide interpretable spatial patterns. A recruiter can instantly understand "central finish" vs. "wide inefficiency." Full heatmaps are harder to reason about tactically.

**Q: Is this data current?**  
A: The historical analysis is based on 2022–2025 league data. Live match data is updated every 5 minutes during WC2026 fixtures.

**Q: Can I export this data?**  
A: Yes — scout reports are exportable as text. Future versions will support PDF.

---

## For Recruiters

This project demonstrates:

✅ **Full-stack development** — React, Node.js, PostgreSQL  
✅ **ML integration** — Training and serving predictions at scale  
✅ **Data engineering** — 130k+ records, zone aggregation, feature engineering  
✅ **Real-time systems** — WebSocket updates, cron scheduling  
✅ **System design** — Modular architecture, API design, deployment  
✅ **Product thinking** — Solving a real problem, not just coding features  

---

## License

MIT

---

## Questions?

[Open an issue](https://github.com/yourusername/wc26-scoring-zone/issues) or reach out to me.

---

**Built with React, Node.js, and a passion for football analytics.**
