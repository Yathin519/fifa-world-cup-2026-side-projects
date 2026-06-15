# SPEC-v2.md — xG Model + World Cup Scoring Zones (Honest Rebuild)

## Overview
Reproducible expected-goals pipeline using real StatsBomb Open Data, with calibrated XGBoost model, post-shot xG, and a React web app featuring spoiler-free match score reveals.

## Architecture
```
project/                     — Python data pipeline
├── src/
│   ├── data_pull.py         — StatsBomb Open Data adapter
│   ├── features.py          — Feature engineering (freeze frames)
│   ├── model.py             — Calibrated XGBoost + ONNX export
│   ├── psxg.py              — Post-shot xG model
│   ├── evaluate.py          — Evaluation: reliability, ECE, Brier, AUC
│   ├── wc_aggregate.py      — Nation-level aggregation for app
│   └── utils.py             — Shared utilities
├── Makefile
├── requirements.txt
├── Dockerfile
└── README.md

app/                         — React SPA (frontend-only, real data)
├── src/
│   ├── components/
│   │   ├── Pitch.tsx        — SVG pitch with markings
│   │   ├── ZoneGrid.tsx     — 5×4 zone heatmap
│   │   ├── ShotMap.tsx      — Player shot scatter
│   │   ├── MatchCard.tsx    — Reveal-gated match card
│   │   ├── NationPicker.tsx — Nation selector
│   │   └── SpoilerToggle.tsx — Global spoiler-free toggle
│   ├── pages/
│   │   ├── Dashboard.tsx    — Main nation dashboard
│   │   └── MatchList.tsx    — Match list with reveal gates
│   ├── data/                — Real pipeline output (JSON)
│   ├── App.tsx
│   └── main.tsx
├── public/
└── package.json
```

## Data Schema (Normalized)
Every shot row must have:
- `shot_id` — StatsBomb event UUID
- `match_id` — StatsBomb match ID
- `competition`, `season` — names
- `team`, `player`, `player_id`
- `x`, `y` — normalized pitch coords (0-120, 0-80 StatsBomb)
- `x_m`, `y_m` — metres on 105×68 pitch
- `end_x`, `end_y` — shot end location (for PSxG)
- `minute`, `second`, `period`
- `body_part` — RightFoot / LeftFoot / Head / Other
- `play_pattern` — RegularPlay / FromCorner / FromFreeKick / FromThrowIn / FromCounter / FromGoalKick / FromKeeper / FromKickOff / Other
- `under_pressure` — boolean (REAL flag from StatsBomb)
- `shot_type` — OpenPlay / Penalty / FreeKick / Corner
- `technique` — Normal / Volley / HalfVolley / OverheadKick / Lob / Backheel / DivingHeader / Other
- `n_defenders_in_cone` — count from freeze frame
- `nearest_defender_dist` — metres from freeze frame
- `gk_distance_to_goal` — GK distance from goal line
- `gk_angle_offset` — GK angle from shot-goal axis
- `distance_to_goal` — metres from shot location to goal centre
- `shot_angle` — radians, angular width of goal mouth
- `is_goal` — boolean label
- `is_on_target` — for PSxG
- `statsbomb_xg` — StatsBomb's own xG (external benchmark)
- `model_xg` — our model's prediction
- `model_xg_lower`, `model_xg_upper` — bootstrap uncertainty
- `psxg` — post-shot xG (from PSxG model)
- `source` — always "StatsBomb Open Data"
- `data_stamp` — "REAL"

## Feature Engineering
1. Convert StatsBomb coords (120×80) to metres (105×68)
2. Distance to goal centre: sqrt(x_m² + y_m²)
3. Shot angle: atan2(x_m * goal_width, x_m² + (goal_width/2 - y_m)*(goal_width/2 + y_m))
4. Freeze frame processing:
   - Identify defenders in shot cone (between shot and goal posts)
   - Find nearest defender distance
   - GK: distance from goal line, angle from shot-goal axis
5. Categorical encodings: body_part, play_pattern, under_pressure, technique
6. Penalty override: flat 0.76, not modeled

## Model
- XGBoost classifier → isotonic regression calibration
- Match-level train/test split (group by match_id)
- Features: distance, angle, body_part, play_pattern, under_pressure, technique, n_defenders_in_cone, nearest_defender_dist, gk_distance, gk_angle_offset
- Exclude penalties from training (use override)
- Evaluate: log-loss, Brier score, ECE, AUC
- Reliability diagram + feature importance
- Benchmark vs StatsBomb xG
- Distance-only logistic baseline
- Bootstrap 100 samples for per-shot uncertainty
- Export: ONNX + sidecar JSON metadata

## Evaluation Gate
- ECE < threshold (configurable, default 0.05)
- Must beat distance-only logistic baseline on Brier
- Reliability diagram must show calibration
- Match-level split integrity verified

## Post-Shot xG (PSxG)
- Train separate model on on-target shots only
- Features: distance, angle, end_x, end_y, body_part, gk_position
- Label: is_goal (given on target)
- PSxG - xG = finishing skill

## Web App (React SPA)
Since backend is sandbox-limited, use static JSON from pipeline output.

### Pages
1. **Dashboard** (`/dashboard/:nation`)
   - Nation selector sidebar
   - 5×4 zone grid: goals - xG coloring, shot counts per cell
   - Top 4 player shot maps
   - Full pitch markings
   
2. **Match List** (`/matches`)
   - Match cards with reveal-gated scores
   - Default: `score: { hidden: true }`
   - Reveal button fetches real score (from static data with reveal flag)
   - Persist per-match reveal in localStorage
   - Global spoiler-free toggle
   - "Hide again" button

### Components
- **Pitch**: SVG with goal mouth, 6-yard box, penalty area, spot, D, center circle arc
- **ZoneGrid**: 5 cols × 4 rows, color by residual, shot count labels
- **ShotMap**: Scatter with goals (filled red) vs misses (hollow white), size by xG
- **MatchCard**: Blurred •–•, Reveal button, animated score reveal
- **SpoilerToggle**: Global toggle for session

### Data Flow
Static JSON files in `src/data/`:
- `nations.json` — nation list with metadata
- `zones/{code}.json` — per-nation zone aggregates
- `shots/{code}.json` — per-nation shot data
- `matches.json` — match list with scores (gated)

## Reveal Gate Contract
```typescript
// Default (no reveal)
interface MatchScore {
  hidden: true;
}

// After reveal
interface MatchScore {
  hidden: false;
  home: number;
  away: number;
}

// xG always visible, never gated
interface MatchXG {
  home: number;
  away: number;
}
```

## Build & Run
```bash
# Pipeline
cd project && make data   # Pull + process
make train                # Train + calibrate + export ONNX
make aggregate            # Nation-level aggregates

# App
cd app && npm install && npm run dev  # Dev server
npm run build                        # Production build
```

## Docker
Single Dockerfile serving the built React app via nginx.

## Metadata Sidecar (every artifact)
```json
{
  "source": "StatsBomb Open Data",
  "data_stamp": "REAL",
  "n_rows": 45000,
  "competitions": ["FIFA World Cup 2022", "UEFA Euro 2024"],
  "date_built": "2025-06-09",
  "metrics": {"auc": 0.82, "brier": 0.052, "ece": 0.03},
  "commit": "abc123",
  "model_version": "1.0.0"
}
```
