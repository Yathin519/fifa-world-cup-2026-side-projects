# Brief: Build an xG Model + World Cup Scoring-Zone Dashboards

## Objective
Train a gradient-boosting expected-goals (xG) model from real shot data, use it to find where each World Cup 2026 squad's strikers and midfielders most over- or under-perform their expected goals, and render that as a per-nation dashboard.

## Data source — read this first
FBref does **not** expose shot-by-shot location data through the `soccerdata` package (only aggregated season/match shooting totals — no x/y coordinates, body part, or assist type per shot). Don't waste time looking for `read_shot_events` on the FBref class; it doesn't exist.

Use **Understat** instead, via the same `soccerdata` package: `soccerdata.Understat(...).read_shot_events()` returns shot-level rows with `X`, `Y` (normalised pitch coordinates, goal at X=1/Y=0.5), `xG` (Understat's own benchmark model), `shotType` (body part), `situation` (OpenPlay/SetPiece/FromCorner/DirectFreekick/Penalty), `lastAction` (pass/cross/through ball/etc.), `player`, `team`, `result` (Goal/MissedShots/SavedShot/...), `minute`, `h_a`.

Understat covers the Big-5 European leagues (England, Spain, Germany, Italy, France) plus a few others — not every league worldwide. That's fine for training (plenty of shots) but it means not every World Cup squad will have enough matched players; only build dashboards for nations that clear a minimum-shots threshold, and report which ones were skipped and why.

## Pipeline architecture (5 stages, each writes a checkpoint CSV so failures are resumable)

```
[1] Pull shot events  →  raw_shots.csv
        ↓ (Understat, 5 leagues × 3 seasons: 22-23, 23-24, 24-25)
[2] Engineer features →  shots_features.csv
        ↓ (distance, angle, body part, assist type, situation, pressure proxy, label)
[3] Train xG model    →  shots_scored.csv + xg_model.joblib
        ↓ (XGBoost classifier; eval vs Understat's xG as benchmark; score every shot)
[4] Match WC squads   →  wc_player_matches.csv
        ↓ (scrape 2026 WC squad lists from Wikipedia; fuzzy-match names to shot data)
[5] Build dashboards  →  dashboards/<Country>.png
        (filter to ST + MF; per-nation matplotlib pitch maps of over/under-performance)
```

Stage 1 → 2 → 3 builds the model (independent of the World Cup). Stage 4 → 5 applies it.

### Stage 1 — Pull shot data
```python
import soccerdata as sd
us = sd.Understat(leagues="ENG-Premier League", seasons="2425")
shots = us.read_shot_events()
```
Loop over `["ENG-Premier League","ESP-La Liga","GER-Bundesliga","ITA-Serie A","FRA-Ligue 1"]` × `["2223","2324","2425"]`, concatenate, tag with `league`/`season`, save to CSV. Expect tens of thousands of shots — enough to train on. Add `time.sleep(1)` between requests to be polite to the source.

### Stage 2 — Feature engineering
Convert normalised `X`/`Y` (goal at X=1, Y=0.5) to metres on a 105×68m pitch:
- `x_m = (1 - X) * 105`, `y_m = (Y - 0.5) * 68`
- `distance = sqrt(x_m² + y_m²)`
- `angle` = standard xG geometry: angle subtended by the 7.32m goal mouth from the shot location, via `arctan2(x_m * goal_width, x_m² + (goal_width/2 - y_m)*(goal_width/2 + y_m))`

Derive categorical features:
- `body_part` from `shotType` → Head / RightFoot / LeftFoot / Other
- `assist_type` from `lastAction` → Cross / ThroughBall / Pass / Rebound / HeadedPass / Turnover / None
- `game_situation` from `situation` → OpenPlay / SetPiece / FromCorner / DirectFreekick / Penalty / Other (+ `is_penalty` flag)
- `pressure_proxy`: **Understat has no defender-tracking data**, so build a documented approximation — e.g. `+1` if the assist was a cross/through-ball, `+1` if open play, `-1` if from a corner/set piece — and label it clearly as a proxy, not a true pressure metric, in any write-up.

Label: `is_goal = (result == "Goal")`.

### Stage 3 — Train the model
- Features: numeric `[distance, angle, minute, is_home, is_penalty, pressure_proxy]` + one-hot encoded categoricals `[body_part, assist_type, game_situation]`
- Model: `xgboost.XGBClassifier` (e.g. 400 trees, depth 4, lr 0.05, subsample/colsample 0.8) wrapped in an sklearn `Pipeline` with a `ColumnTransformer`
- Split 80/20 stratified by `is_goal`
- Evaluate: ROC-AUC, log-loss, Brier score — and **compare against Understat's own published `xG` column on the same test rows** as a sanity benchmark (a well-built model should land in the same neighborhood, ~0.78-0.82 AUC for shot-only xG models)
- Score every shot with the trained model → `model_xg`; compute `residual = is_goal - model_xg`
- Aggregate by player: `goals - sum(model_xg)` tells you who over/under-performs their chances

### Stage 4 — Match players to World Cup squads
- Scrape `https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads` — parse with BeautifulSoup so each squad table stays linked to its national-team `<h2>/<h3>` heading (plain `pandas.read_html` loses that link)
- Map position codes: GK→Goalkeeper, DF→Defender, MF→Midfielder, FW→Striker
- Normalise names (strip accents/punctuation) on both sides and fuzzy-match with `rapidfuzz.process.extractOne` (token_sort_ratio, threshold ≈ 88) against players in the shot dataset
- Output: `country, wc_player, position, matched_player, club_team, match_score`

### Stage 5 — Dashboards
For each nation with ≥ ~30 matched shots from its strikers/midfielders:
- Draw the attacking-third of a pitch (matplotlib `Rectangle`/`Arc` patches, 105×68m, goal on the right)
- Panel 1: a 5×4 zone grid colored by `goals - sum(model_xg)` per zone (green = over-performing, red = under-performing), annotated with shot counts
- Panels 2-5: scatter maps for the squad's top 4 players by shot volume — goals filled red, non-goals hollow white, point size scaled by `model_xg`, titled with `shots / goals vs xG / over-performance`
- Save as `dashboards/<Country>.png`
- Skip and log nations below the shot threshold, with a note on why (their players are mostly outside the Big-5 leagues Understat covers)

## Tech stack
`soccerdata`, `pandas`, `numpy`, `scikit-learn` (pipeline/encoding/metrics/split), `xgboost`, `matplotlib`, `requests` + `beautifulsoup4` (squad scraping), `rapidfuzz` (name matching), `joblib` (model persistence).

## Reference implementation
Five ready-to-run scripts implementing all of the above (`01_pull_data.py` … `05_build_dashboards.py`) are already sitting in this project folder — Kimi can run them directly rather than rewriting from scratch, or use them as the concrete spec for a from-scratch build.
