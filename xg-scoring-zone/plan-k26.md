# K2.6 Build Plan

## Target Metrics
- Dataset: 80,000-150,000 shots from ALL StatsBomb open data
- AUC: >= 0.790 (5-fold stratified CV)
- Benchmark gap: <= 0.030 vs StatsBomb xG
- Calibration: Isotonic regression, R^2 >= 0.97
- Freeze-frame features: 9 derived features
- Preceding-action context: 4 features

## Stages

### Stage 1: Data Pull (statsbombpy)
- Install: statsbombpy, lightgbm, shap, mplsoccer
- Pull all competitions/seasons from StatsBomb open data
- Save: raw_shots.parquet

### Stage 2: Feature Engineering
- Shot geometry: distance, angle (StatsBomb 120x80 yards)
- Direct categoricals: body_part, technique, shot_type, play_pattern
- Score difference at time of shot
- Freeze-frame features (9): n_def_in_triangle, n_att_in_area, dist_nearest_def, gk_dist_to_goal_line, gk_dist_to_shot, n_def_close, plus 3 preceding-action context
- Save: shots_features.parquet

### Stage 3: Model (LightGBM + Calibration)
- Features: 13 numeric + 4 categorical
- LightGBM 800 trees, depth 5, lr 0.03
- Isotonic calibration (CalibratedClassifierCV)
- 5-fold stratified CV evaluation
- SHAP feature importance
- Benchmark vs StatsBomb xG + distance-only baseline
- Save: xg_model_k26.joblib, model_evaluation.png, shots_scored.parquet

### Stage 4: WC 2026 Squad Matching
- Scrape Wikipedia for squads
- Multi-strategy fuzzy matching (token_sort_ratio, partial_ratio, WRatio)
- Manual overrides for known hard cases
- Save: wc_player_matches.csv

### Stage 5: Dashboards (mplsoccer)
- KDE heatmaps for shot density
- Bin statistics for xG per zone
- Over-performance heatmaps (goals - xG)
- Top 4 player scatter maps
- Professional pitch via mplsoccer
- Save: dashboards/<Country>.png

### Stage 6: Overview Table
- Cross-nation comparison table
- Save: wc2026_overview_table.png
