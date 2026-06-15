# WC26 ScoringZone — System Architecture

## Data Flow

```
┌──────────────────────────────────────────────────────────────────┐
│                      DATA SOURCES                                 │
├──────────────────────────────────────────────────────────────────┤
│                                                                   │
│  Historical Shots (130k+)      ESPN Live Matches                 │
│  • 5 European Leagues          • WC 2026 Fixtures                │
│  • 2022–2025 Seasons           • Live Scores                     │
│  • Understat API               • Real-time Updates               │
│                                                                   │
└────────────────────┬─────────────────────────────────┬───────────┘
                     │                                 │
                     ▼                                 ▼
        ┌──────────────────────┐         ┌──────────────────────┐
        │  ML Pipeline (Python) │         │  Live Data Fetcher   │
        ├──────────────────────┤         ├──────────────────────┤
        │ • Feature Engineering │         │ • ESPN API Polling   │
        │ • XGBoost Classifier  │         │ • 5-min Cadence      │
        │ • Zone Aggregation    │         │ • Upsert to DB       │
        └──────────┬───────────┘         └──────────┬───────────┘
                   │                               │
                   └───────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────┐
                    │   Supabase PostgreSQL    │
                    ├──────────────────────────┤
                    │ • nations (32 teams)     │
                    │ • zones (18 per team)    │
                    │ • shots (130k+ events)   │
                    │ • matches (5k+ games)    │
                    │ • live_matches (cached)  │
                    └──────────┬───────────────┘
                               │
        ┌──────────────────────┴──────────────────────┐
        │                                             │
        ▼                                             ▼
┌──────────────────────────────┐    ┌──────────────────────────────┐
│   Backend (Node.js/Express)  │    │  Frontend (React/TypeScript)  │
├──────────────────────────────┤    ├──────────────────────────────┤
│                              │    │                              │
│ REST API Endpoints:          │    │ Pages:                       │
│ • GET /api/nations           │    │ • Dashboard (per nation)     │
│ • GET /api/nations/:code     │    │ • Compare (side-by-side)     │
│ • GET /api/nations/:code/... │    │ • Matches (historical)       │
│ • GET /api/matches           │    │                              │
│ • GET /api/matches/live      │    │ Components:                  │
│ • GET /api/search            │    │ • Heatmap Visualization      │
│                              │    │ • Trend Charts               │
│ Real-time:                   │    │ • Insight Panels             │
│ • Socket.io (live updates)   │    │ • Scout Report Export        │
│ • node-cron (5-min polling)  │    │                              │
│                              │    │ Features:                    │
│ Insight Generation:          │    │ • Key Findings               │
│ • Spatial analysis           │    │ • Analyst Summary            │
│ • Recommendation engine      │    │ • Auto Insights              │
│                              │    │ • Form Tracking              │
│                              │    │ • Team Comparison            │
│                              │    │                              │
└──────────────────────────────┘    └──────────────────────────────┘
```

## Component Responsibilities

### Data Layer
- **Supabase PostgreSQL**: Single source of truth
- **Live Updater Cron**: Polls ESPN every 5 minutes, updates database
- **Seeder Script**: One-time load of 130k+ historical shots

### Business Logic Layer
- **Insights Engine**: Analyzes zones + residuals → generates tactical recommendations
- **Trends Calculator**: Extracts last 5 matches → computes form trajectory
- **Comparison Logic**: Identifies differences between teams

### API Layer
- **REST Endpoints**: Query nations, zones, shots, matches
- **Rate Limiting**: 120 req/min global, 20 req/min for heavy operations
- **CORS**: Restricted to frontend domain only

### Frontend Layer
- **Dashboard**: Displays nation stats, heatmap, auto-generated insights
- **Compare**: Side-by-side heatmaps + meaningful comparison analysis
- **Matches**: Filter/sort historical match database
- **Scout Report**: Export formatted analysis as text file

## Data Models

### Nation
```json
{
  "name": "England",
  "code": "ENG",
  "shots": 120,
  "goals": 45,
  "xg": 42.2,
  "goals_minus_xg": 2.8
}
```

### Zone (18 per nation, 6×3 grid)
```json
{
  "col": 3,
  "row": 2,
  "shots": 8,
  "goals": 4,
  "xg": 3.1,
  "residual": 0.9
}
```

### Insight (Auto-generated)
```json
{
  "strengths": ["Elite finishing...", "Central excellence...", "..."],
  "weaknesses": ["Wide inefficiency...", "..."],
  "recommendations": ["Prioritize central...", "..."],
  "summary": "England is an elite finishing team..."
}
```

## Deployment Architecture

```
GitHub Repo (main branch)
    │
    ├─→ Vercel (Frontend)
    │   • Auto-deploy on push
    │   • CDN + static hosting
    │   • URL: https://wc26-scoring-zone.vercel.app
    │
    ├─→ Railway (Backend)
    │   • Node.js container
    │   • Environment variables
    │   • Health check: /health
    │   • URL: https://wc26-api.railway.app
    │
    └─→ Supabase (Database)
        • PostgreSQL managed
        • Automatic backups
        • Connection pooling
```

## Scaling Considerations

**Current (MVP)**
- 32 nations × 18 zones × 5k matches = ~3M database records
- Supports 100s of concurrent users on free tier

**Future (if needed)**
- Add caching layer (Redis) for hot reads
- Implement GraphQL for flexible queries
- Partition matches by season
- Add player-level analytics (would 50x data volume)

## Technology Rationale

| Layer | Choice | Why |
|-------|--------|-----|
| Frontend | React 19 + TS | Modern, type-safe, great ecosystem |
| Backend | Node.js/Express | Fast, non-blocking, single language |
| Database | PostgreSQL | Relational, ACID, free tier available |
| Hosting | Vercel + Railway | Developer-friendly, auto-deploy, free tier |
| Charts | Recharts | React-native, clean, responsive |
| ML Model | XGBoost | Industry-standard for tabular data |
| Real-time | Socket.io | WebSocket with fallbacks, proven |
| Cron | node-cron | Simple, no external dependencies |

