# SPEC.md — xG Model + World Cup Scoring-Zone Dashboards

## Project Overview
Train a gradient-boosting expected-goals (xG) model from real shot data, use it to find where each World Cup 2026 squad's strikers and midfielders most over- or under-perform their expected goals, and render that as per-nation dashboard images.

## Tech Stack
- `soccerdata` — Understat shot event data
- `pandas`, `numpy` — data manipulation
- `scikit-learn` — Pipeline, ColumnTransformer, train_test_split, metrics
- `xgboost` — XGBClassifier
- `matplotlib`, `matplotlib.patches` — pitch diagrams and dashboards
- `requests`, `beautifulsoup4` — Wikipedia squad scraping
- `rapidfuzz` — fuzzy name matching
- `joblib` — model persistence
- `unicodedata`, `re` — text normalization

## Directory Structure
```
/mnt/agents/output/project/
├── 01_pull_data.py          # Stage 1: Pull shot events from Understat
├── 02_feature_engineering.py # Stage 2: Engineer features
├── 03_train_model.py        # Stage 3: Train XGBoost xG model
├── 04_match_squads.py       # Stage 4: Scrape & match WC squads
├── 05_build_dashboards.py   # Stage 5: Build per-nation dashboards
├── config.py                # Shared configuration constants
├── utils.py                 # Shared utility functions
├── raw_shots.csv            # Checkpoint: Stage 1 output
├── shots_features.csv       # Checkpoint: Stage 2 output
├── shots_scored.csv         # Checkpoint: Stage 3 output (all shots with model_xg)
├── xg_model.joblib          # Checkpoint: Stage 3 output (serialized model)
├── wc_player_matches.csv    # Checkpoint: Stage 4 output
├── skipped_nations.log      # Nations skipped due to insufficient data
└── dashboards/              # Stage 5 output: PNG files per nation
    ├── <Country1>.png
    ├── <Country2>.png
    └── ...
```

## Shared Configuration (config.py)
```python
LEAGUES = [
    "ENG-Premier League",
    "ESP-La Liga",
    "GER-Bundesliga",
    "ITA-Serie A",
    "FRA-Ligue 1",
]
SEASONS = ["2223", "2324", "2425"]
PITCH_LENGTH = 105.0  # metres
PITCH_WIDTH = 68.0    # metres
GOAL_WIDTH = 7.32     # metres
GOAL_CENTER_Y = 0.5   # normalized
MIN_SHOTS_PER_NATION = 30  # threshold for dashboard generation
RAPIDFUZZ_THRESHOLD = 88
```

## Stage 1: Pull Shot Data (01_pull_data.py)

**Purpose**: Collect raw shot events from Understat for 5 leagues × 3 seasons.

**Input**: None (pulls from API).
**Output**: `raw_shots.csv`

**Procedure**:
1. Import `soccerdata as sd`, `pandas as pd`, `time`.
2. Loop over `LEAGUES` × `SEASONS`.
3. For each combination:
   - `us = sd.Understat(leagues=league, seasons=season)`
   - `shots = us.read_shot_events()`
   - Add `league` and `season` columns
   - Append to list
   - `time.sleep(1)` between requests
4. Concatenate all DataFrames.
5. Save to `raw_shots.csv` with `index=False`.

**Expected columns from Understat**:
- `id`, `minute`, `X`, `Y`, `xG`, `player`, `h_a`, `player_id`, `season`, `shotType`, `match_id`, `home_goals`, `away_goals`, `lastAction`, `date`, `result`, `situation`, `player_assisted`, `in_game`, `league` (added), `season` (added)

## Stage 2: Feature Engineering (02_feature_engineering.py)

**Purpose**: Convert raw shot data into model-ready features.

**Input**: `raw_shots.csv`
**Output**: `shots_features.csv`

**Procedure**:
1. Read `raw_shots.csv`.
2. Convert normalized coordinates to metres:
   - `x_m = (1 - X) * PITCH_LENGTH`
   - `y_m = (Y - 0.5) * PITCH_WIDTH`
3. Compute distance: `sqrt(x_m^2 + y_m^2)`
4. Compute angle (radians):
   ```
   angle = arctan2(x_m * GOAL_WIDTH,
                   x_m^2 + (GOAL_WIDTH/2 - y_m) * (GOAL_WIDTH/2 + y_m))
   ```
5. Derive categoricals:
   - `body_part` from `shotType`: Head / RightFoot / LeftFoot / Other
   - `assist_type` from `lastAction`:
     - Cross: lastAction contains "Cross"
     - ThroughBall: lastAction == "Through_ball"
     - Pass: lastAction contains "Pass" (but not Cross, not HeadedPass)
     - Rebound: lastAction in ["Rebound", "Blocked", "Save", "Shot"]
     - HeadedPass: lastAction == "Head_pass"
     - Turnover: lastAction in ["Dispossessed", "Tackle", "BallRecovery", "Interception", "Challenge"]
     - None: everything else (including "Standard")
   - `game_situation` from `situation`:
     - OpenPlay: "OpenPlay"
     - SetPiece: "SetPiece"
     - FromCorner: "FromCorner"
     - DirectFreekick: "DirectFreekick"
     - Penalty: "Penalty"
     - Other: everything else
   - `is_penalty` = (situation == "Penalty")
   - `is_home` = (h_a == "h")
   - `pressure_proxy`:
     - Start at 0
     - +1 if assist_type in ("Cross", "ThroughBall")
     - +1 if game_situation == "OpenPlay"
     - -1 if game_situation in ("FromCorner", "SetPiece")
     - 0 for Penalty (override)
   - **Label**: `is_goal` = (result == "Goal")
6. Save to `shots_features.csv`.

**Output columns**:
All original columns plus: `x_m`, `y_m`, `distance`, `angle`, `body_part`, `assist_type`, `game_situation`, `is_penalty`, `is_home`, `pressure_proxy`, `is_goal`

## Stage 3: Train xG Model (03_train_model.py)

**Purpose**: Train an XGBoost classifier to predict goal probability.

**Input**: `shots_features.csv`
**Output**: `shots_scored.csv`, `xg_model.joblib`

**Procedure**:
1. Read `shots_features.csv`.
2. Define feature sets:
   - Numeric: `distance`, `angle`, `minute`, `is_home`, `is_penalty`, `pressure_proxy`
   - Categorical: `body_part`, `assist_type`, `game_situation`
3. Build sklearn Pipeline:
   - ColumnTransformer: StandardScaler for numeric, OneHotEncoder(handle_unknown="ignore") for categorical
   - XGBClassifier: n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, random_state=42, use_label_encoder=False, eval_metric="logloss"
4. Train/test split: 80/20, stratify on `is_goal`, random_state=42.
5. Fit model on training set.
6. Predict probabilities on test set.
7. Evaluate:
   - ROC-AUC (sklearn)
   - Log-loss (sklearn)
   - Brier score (sklearn)
   - Compare Understat xG vs actual on same test rows (treat Understat xG as predicted prob)
8. Print evaluation report.
9. Score **all** shots with trained model → `model_xg` column.
10. Compute `residual = is_goal - model_xg`.
11. Save full scored dataset to `shots_scored.csv`.
12. Save Pipeline to `xg_model.joblib`.

## Stage 4: Match World Cup Squads (04_match_squads.py)

**Purpose**: Scrape 2026 WC squad lists and fuzzy-match to shot data players.

**Input**: `shots_scored.csv` (for player name list), Wikipedia
**Output**: `wc_player_matches.csv`, `skipped_nations.log`

**Procedure**:
1. Read `shots_scored.csv`, extract unique `player` names.
2. Scrape `https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads`:
   - Use `requests.get` + `BeautifulSoup`
   - Find all `<h2>`/`<h3>` headings that look like country names
   - For each country heading, find the next `<table>` with class containing "wikitable"
   - Parse table rows: skip header, extract player name from first cell link/text, position from second cell
3. Position mapping: GK→Goalkeeper, DF→Defender, MF→Midfielder, FW→Striker.
4. Normalize names on both sides:
   - `unicodedata.normalize('NFKD', name).encode('ASCII', 'ignore').decode('ASCII')`
   - Strip punctuation, lowercase, strip extra whitespace
5. Fuzzy-match each WC player to shot-data players using `rapidfuzz.process.extractOne` with `scorer=rapidfuzz.fuzz.token_sort_ratio`, threshold=88.
6. Output `wc_player_matches.csv` with columns: `country`, `wc_player`, `position`, `matched_player`, `match_score`.
7. Log any countries with no matches.

## Stage 5: Build Dashboards (05_build_dashboards.py)

**Purpose**: Generate per-nation scoring-zone dashboard images.

**Input**: `shots_scored.csv`, `wc_player_matches.csv`
**Output**: `dashboards/<Country>.png`, `skipped_nations.log`

**Procedure**:
1. Read both CSVs.
2. Filter `wc_player_matches` to positions MF and FW (Striker) only.
3. For each country:
   - Get matched players for that country.
   - Filter shots to those players.
   - If total shots < `MIN_SHOTS_PER_NATION`, log skip reason and continue.
   - Create figure: 16×10 inches, 2×3 grid (or 2×4 if needed), title = country name.

**Panel 1 (Zone Grid)**:
- Divide attacking third (x_m from 0 to 35m from goal) into 5 (width) × 4 (height) zones.
- For each zone: sum goals, sum model_xg, color by residual (goals - xG).
- Use green for positive (over-performing), red for negative (under-performing), white for zero.
- Annotate with shot counts per zone.
- Draw goal mouth, penalty box, 6-yard box using matplotlib patches.

**Panels 2-5 (Top 4 Players)**:
- For top 4 players by shot volume in the squad:
  - Scatter plot of shot locations (x_m, y_m)
  - Goals: filled red circles
  - Non-goals: hollow white circles (edgecolor white, facecolor none)
  - Size scaled by model_xg (size = xg * 200)
  - Title: `{player} | {shots} shots, {goals}G vs {xG:.2f}xG ({goals-xG:+.2f})`

**Layout**: Panel 1 top-left, panels 2-5 arranged around it. Save as PNG.

**Pitch drawing helpers**:
- `draw_pitch(ax, xmin=0, xmax=35, ymin=-34, ymax=34)`:
  - Draw goal mouth at x=0 (centered on y=0, width GOAL_WIDTH)
  - Draw 6-yard box (5.5m from goal line, 9.16m half-width)
  - Draw penalty area (16.5m from goal line, 20.12m half-width)
  - Draw penalty spot (11m from goal line)
  - All lines white on green background

**Color scheme**:
- Pitch background: '#2d5a27' (green)
- Line color: 'white'
- Goal: red = under-performing, green = over-performing
- Use `matplotlib.colors.TwoSlopeNorm(vcenter=0)` for diverging colormap
