# xG + World Cup Scoring Zones v2 — Complete Rebuild Plan

## Honest Assessment of v1
v1 used synthetic data, invented benchmarks, and produced static PNGs. v2 rebuilds from scratch with real data, honest evaluation, and a real web app.

## Architecture
```
DATA (StatsBomb Open Data) → FEATURES → MODEL → APP
                                         ↓
                                    ONNX + metadata
```

## Stage 1: Data Pipeline
- Pull ALL StatsBomb Open Data: WC 2018, WC 2022, Euro 2020, Euro 2024, Copa America 2024, all available league seasons
- Extract shot events with freeze frames
- Normalize to fixed schema: shot_id, match_id, x, y, end_x, end_y, body_part, play_pattern, under_pressure, n_defenders_in_cone, gk_distance, gk_angle, is_goal, statsbomb_xg
- Cache raw downloads by content hash
- REAL stamp on all artifacts

## Stage 2: Feature Engineering
- 105×68m pitch coordinates
- Distance to goal centre, shot angle (two-post atan2)
- Defender-in-cone count from freeze frame
- GK position: distance off line, angle offset
- Body part, play pattern, under_pressure (real flag)
- Penalty flat override (0.76)
- No "pressure proxy" — real data only

## Stage 3: Calibrated xG Model
- XGBoost + isotonic calibration
- Match-level train/test split (no game straddles)
- Evaluate: log-loss, Brier, ECE, AUC + reliability diagram
- Benchmark vs StatsBomb xG (real external benchmark)
- Beat distance-only logistic baseline
- Per-shot uncertainty via bootstrap
- Export to ONNX + sidecar metadata JSON
- Evaluation gate: ECE threshold, beat baseline

## Stage 4: World Cup Squads
- Extract squads from 2022 WC match lineups (StatsBomb has real lineup data)
- Map to shot database by player_id
- Nation-level aggregation

## Stage 5: Web App (FastAPI + React)
- `/nations` — list nations
- `/nations/{code}/zones` — 5×4 zone grid
- `/nations/{code}/shots` — shot maps
- `/matches/{id}` — reveal-gated scores (score: {hidden: true} by default, ?reveal=true to show)
- React front: nation picker, zone heatmap, player shot maps, spoiler-free match cards
- Reveal mechanic: blurred •–•, Reveal button, localStorage persistence, global spoiler-free toggle
- Full pitch markings

## Stage 6: Ship
- `make data && make train && make serve`
- Dockerfile
- Pinned dependencies
- README with reproduction steps
- Sidecar metadata on every artifact

## Post-shot xG (PSxG) — Priority 1
- Model goal probability given shot was on target and where it went
- PSxG minus xG = honest finishing skill measure
- Requires end_x, end_y from StatsBomb

## xThreat Danger Zones — Priority 2
- Move beyond shots to value build-up
- Where do nations generate threat, not just take shots?

## Hierarchical Finishing — Priority 3
- Bayesian shrinkage of player PSxG-vs-xG toward population mean
- Sample-size-aware claims

## Implementation Order
1. Data pipeline (real data pull + feature engineering)
2. Model training + calibration + evaluation
3. WC squad extraction + nation aggregation
4. FastAPI backend
5. React frontend
6. Docker + Makefile + README
7. PSxG model
8. xThreat + hierarchical finishing (scaffolded)

## Skills to Load
- vibecoding-general-swarm (pipeline + model)
- vibecoding-webapp-swarm (FastAPI + React app)
