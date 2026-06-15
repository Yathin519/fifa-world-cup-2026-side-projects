# Plan: xG Model + World Cup Scoring-Zone Dashboards

## Objective
Build a 5-stage pipeline exactly as specified in the brief:
1. Pull shot data from Understat (Big-5 leagues, 3 seasons)
2. Engineer features (distance, angle, categoricals, pressure proxy)
3. Train calibrated XGBoost, benchmark vs Understat xG
4. Scrape WC 2026 squads from Wikipedia, fuzzy-match players
5. Build per-nation matplotlib dashboards (PNG)

## Approach
- Use soccerdata.Understat for Stage 1 (primary) or direct HTTP fallback
- Follow the spec precisely for features, model, evaluation
- Real data only — if a source fails, report it and stop
- 5 independent scripts with checkpoint CSVs for resumability

## Stages
1. **Stage 1** (data_puller): Install packages, pull Understat data → raw_shots.csv
2. **Stage 2** (ml_engineer): Feature engineering → shots_features.csv  
3. **Stage 3** (ml_engineer): Train XGBoost + evaluate → shots_scored.csv + xg_model.joblib
4. **Stage 4** (web_scraper): Scrape WC squads + match → wc_player_matches.csv
5. **Stage 5** (viz_builder): Build matplotlib dashboards → dashboards/*.png

## Output
- raw_shots.csv, shots_features.csv, shots_scored.csv, xg_model.joblib
- wc_player_matches.csv, skipped_nations.log
- dashboards/*.png (one per qualifying nation)
