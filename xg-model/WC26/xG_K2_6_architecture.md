# xG Model — K2.6 Architecture Brief

## Why K2.0 falls short

| Problem | K2.0 | K2.6 target |
|---|---|---|
| Dataset size | 1,535 shots | 100,000+ shots |
| ROC-AUC | 0.751 | ≥ 0.790 |
| Benchmark gap | -0.085 vs StatsBomb model | ≤ -0.030 |
| Probability calibration | None | Isotonic regression |
| Evaluation rigor | Single 80/20 split | 5-fold stratified CV |
| Freeze-frame usage | 2 derived features | 9 derived features |
| Preceding-action context | None | 4 features |
| Dashboard visuals | Rectangular grids, low res | KDE heatmaps + mplsoccer |

---

## Stage 1 — Data: pull ALL StatsBomb open data

K2.0 used only WC2022 (1,444 shots) + Euro2024 (91 shots). The `statsbomb/open-data` GitHub repo hosts dozens of competitions for free — La Liga 2004–2020 alone gives 100k+ shots.

**Install:**
```
pip install statsbombpy mplsoccer lightgbm shap scikit-learn rapidfuzz requests beautifulsoup4
```

**Pull everything:**
```python
from statsbombpy import sb

# Get every competition in open data
comps = sb.competitions()

all_shots = []
for _, row in comps.iterrows():
    cid, sid = row["competition_id"], row["season_id"]
    try:
        matches = sb.matches(competition_id=cid, season_id=sid)
        for mid in matches["match_id"]:
            events = sb.events(match_id=mid, split=True, flatten_attrs=False)
            shots = events.get("shots", pd.DataFrame())
            if not shots.empty:
                shots["match_id"] = mid
                shots["competition_id"] = cid
                shots["season_id"] = sid
                shots["competition_name"] = row["competition_name"]
                shots["home_team"] = matches.loc[matches.match_id == mid, "home_team"].iloc[0]
                shots["away_team"] = matches.loc[matches.match_id == mid, "away_team"].iloc[0]
                all_shots.append(shots)
    except Exception as e:
        print(f"  skip {cid}/{sid}: {e}")

df = pd.concat(all_shots, ignore_index=True)
df.to_parquet("raw_shots.parquet")
```

**Expected yield:** ~80,000–150,000 shots across 50+ competitions. La Liga 2004–2020 is by far the largest chunk.

**Checkpoint columns to verify before proceeding:**
`location`, `shot.end_location`, `shot.body_part.name`, `shot.technique.name`,
`shot.type.name`, `shot.first_time`, `under_pressure`, `shot.freeze_frame`,
`play_pattern.name`, `minute`, `period`, `team`, `player.name`, `shot.outcome.name`

---

## Stage 2 — Feature engineering

StatsBomb coordinates: pitch is **120 × 80 yards**, goal centre is at **(120, 40)**. All distances in yards.

### 2.1 Shot geometry
```python
GOAL_CENTER = np.array([120.0, 40.0])
GOAL_LEFT   = np.array([120.0, 36.0])
GOAL_RIGHT  = np.array([120.0, 44.0])

loc = np.array(df["location"].tolist())  # shape (N, 2)
dx = GOAL_CENTER[0] - loc[:, 0]
dy = GOAL_CENTER[1] - loc[:, 1]

df["distance"] = np.sqrt(dx**2 + dy**2)

# Angle subtended by the goal mouth (8 yards wide)
a = np.sqrt((loc[:, 0] - GOAL_LEFT[0])**2  + (loc[:, 1] - GOAL_LEFT[1])**2)
b = np.sqrt((loc[:, 0] - GOAL_RIGHT[0])**2 + (loc[:, 1] - GOAL_RIGHT[1])**2)
c = 8.0
angle = np.arccos((a**2 + b**2 - c**2) / (2*a*b + 1e-8))
df["angle"] = np.degrees(angle)
```

### 2.2 Direct categorical features (no parsing needed)
```python
df["body_part"]     = df["shot.body_part.name"]       # Head / Right Foot / Left Foot / No Touch
df["technique"]     = df["shot.technique.name"]       # Normal / Volley / Header / Half Volley /
                                                       # Overhead Kick / Backheel / Diving Header
df["shot_type"]     = df["shot.type.name"]            # Open Play / Free Kick / Corner / Penalty / Kick Off
df["play_pattern"]  = df["play_pattern.name"]         # Regular / From Corner / From Free Kick /
                                                       # From Counter / From Goal Kick / From Keeper /
                                                       # From Throw In
df["first_time"]    = df["shot.first_time"].fillna(False).astype(int)
df["under_pressure"]= df["under_pressure"].fillna(False).astype(int)
df["period"]        = df["period"]
df["minute"]        = df["minute"]
# score state at time of shot
df["score_diff"]    = df["shot.statsbomb_xg"]         # placeholder — compute from match events
# (see below for score_diff computation)
```

### 2.3 Score difference at time of shot
```python
def get_score_diff(events_for_match, shot_index, team_name):
    prior = events_for_match[
        (events_for_match.index < shot_index) & 
        (events_for_match["type.name"] == "Shot") &
        (events_for_match["shot.outcome.name"] == "Goal")
    ]
    team_goals = (prior["team.name"] == team_name).sum()
    opp_goals  = (prior["team.name"] != team_name).sum()
    return int(team_goals - opp_goals)
```

### 2.4 Freeze-frame features — the main quality lever

StatsBomb `shot.freeze_frame` is a list of dicts: `{location: [x,y], player: {...}, position: {...}, teammate: bool}`.

```python
def parse_freeze_frame(shot_loc, ff):
    if not ff or not isinstance(ff, list):
        return {"n_def_in_triangle": 0, "n_att_in_area": 0,
                "dist_nearest_def": 30.0, "gk_dist_to_goal_line": 0.0,
                "gk_dist_to_shot": 30.0, "n_def_close": 0}

    sx, sy = shot_loc
    defenders = [p for p in ff if not p["teammate"] and
                 p.get("position", {}).get("name") != "Goalkeeper"]
    goalkeepers = [p for p in ff if not p["teammate"] and
                   p.get("position", {}).get("name") == "Goalkeeper"]
    attackers = [p for p in ff if p["teammate"]]

    def in_triangle(px, py):
        """Is point in the triangle defined by shot loc and both goal posts?"""
        # Cross-product winding check
        def cross(ax, ay, bx, by, cx, cy):
            return (bx-ax)*(cy-ay) - (by-ay)*(cx-ax)
        g1x, g1y = 120, 36
        g2x, g2y = 120, 44
        d1 = cross(sx, sy, g1x, g1y, px, py)
        d2 = cross(g1x, g1y, g2x, g2y, px, py)
        d3 = cross(g2x, g2y, sx, sy, px, py)
        has_neg = (d1<0) or (d2<0) or (d3<0)
        has_pos = (d1>0) or (d2>0) or (d3>0)
        return not (has_neg and has_pos)

    n_def_in_triangle = sum(in_triangle(p["location"][0], p["location"][1]) for p in defenders)
    n_att_in_area = sum(
        105 <= p["location"][0] <= 120 and 18 <= p["location"][1] <= 62
        for p in attackers
    )

    def dist(p): return np.sqrt((p["location"][0]-sx)**2 + (p["location"][1]-sy)**2)
    dists = [dist(p) for p in defenders]
    dist_nearest_def = min(dists) if dists else 30.0
    n_def_close = sum(d < 3 for d in dists)  # defenders within 3 yards = genuine pressure

    gk_dist_to_goal_line = 120 - goalkeepers[0]["location"][0] if goalkeepers else 0.0
    gk_dist_to_shot = dist(goalkeepers[0]) if goalkeepers else 30.0

    return {
        "n_def_in_triangle": n_def_in_triangle,
        "n_att_in_area": n_att_in_area,
        "dist_nearest_def": dist_nearest_def,
        "gk_dist_to_goal_line": gk_dist_to_goal_line,
        "gk_dist_to_shot": gk_dist_to_shot,
        "n_def_close": n_def_close,
    }

ff_feats = pd.DataFrame([
    parse_freeze_frame(row["location"], row.get("shot.freeze_frame"))
    for _, row in df.iterrows()
])
df = pd.concat([df.reset_index(drop=True), ff_feats], axis=1)
```

**Note:** ~60% of StatsBomb open data shots have freeze frames. For shots without them, impute with medians (not zeros — a missing freeze frame is not the same as no defenders).

### 2.5 Label
```python
df["is_goal"] = (df["shot.outcome.name"] == "Goal").astype(int)
```

Exclude own goals (`shot.outcome.name == "Own Goal For"`) and flag penalties separately rather than removing them — they're real shots.

---

## Stage 3 — Model: LightGBM with calibration

### 3.1 Feature matrix
```python
NUM_FEATS = [
    "distance", "angle", "minute", "period", "score_diff",
    "first_time", "under_pressure",
    "n_def_in_triangle", "n_def_close", "dist_nearest_def",
    "n_att_in_area",
    "gk_dist_to_goal_line", "gk_dist_to_shot",
]
CAT_FEATS = ["body_part", "technique", "shot_type", "play_pattern"]
```

### 3.2 Train with calibration
```python
import lightgbm as lgb
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder
from sklearn.compose import ColumnTransformer
from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss

pre = ColumnTransformer([
    ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CAT_FEATS),
], remainder="passthrough")

base = lgb.LGBMClassifier(
    n_estimators=800,
    max_depth=5,
    learning_rate=0.03,
    num_leaves=31,
    subsample=0.8,
    colsample_bytree=0.8,
    min_child_samples=30,
    class_weight="balanced",
    random_state=42,
    n_jobs=-1,
)

# Calibrate probabilities — critical for xG to be a proper probability, not just a score
calibrated = CalibratedClassifierCV(base, method="isotonic", cv=3)
pipe = Pipeline([("pre", pre), ("clf", calibrated)])

# 5-fold CV for honest evaluation
skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
aucs = cross_val_score(pipe, X, y, cv=skf, scoring="roc_auc", n_jobs=5)
print(f"5-fold AUC: {aucs.mean():.4f} ± {aucs.std():.4f}")

pipe.fit(X, y)
df["model_xg"] = pipe.predict_proba(X)[:, 1]
```

### 3.3 Validation plots to generate
Three plots that prove the model is doing real work:

**Plot A — Calibration curve:** expected vs actual goal rate binned into 10 deciles of model_xg. A properly calibrated model sits on the diagonal. Compare our curve against StatsBomb's published `shot.statsbomb_xg`.

**Plot B — Feature importance (SHAP):**
```python
import shap
# Get the underlying LGB model from inside the calibration wrapper
# (booster = pipe["clf"].calibrated_classifiers_[0].estimator)
explainer = shap.TreeExplainer(booster)
shap_values = explainer.shap_values(X_test_transformed)
shap.summary_plot(shap_values[1], X_test_transformed, feature_names=all_feature_names)
```

**Plot C — Goals vs xG by nation (residual check):** bar chart of `goals_scored - sum(model_xg)` sorted descending — sanity check that the residuals are not systematically biased by competition or team.

### 3.4 Benchmark comparison
On the test fold, compare four models:

| Model | AUC | Log-loss |
|---|---|---|
| Logistic regression (distance only) | baseline | baseline |
| Our LightGBM (no freeze frames) | — | — |
| Our LightGBM (all features incl. FF) | **target** | **target** |
| StatsBomb published xG | ceiling | ceiling |

If our model with freeze frames doesn't beat the no-freeze-frame version by ≥ +0.010 AUC, the freeze-frame features are being dropped by the encoder somehow — debug before proceeding.

---

## Stage 4 — World Cup 2026 squad matching

Kimi's fuzzy matching was solid (threshold 88, token_sort_ratio). The main upgrades:

**1. Pre-built override dict for known hard cases:**
```python
MANUAL_OVERRIDES = {
    "Vinícius Júnior": "Vinicius Junior",
    "Pedri González": "Pedri",
    "Gavi": "Pablo Martín Páez Gavira",  # StatsBomb often uses full name
    "Jude Bellingham": "Jude Bellingham",
    "Rodri": "Rodrigo Hernandez",
    "Rúben Neves": "Ruben Neves",
    "Renato Veiga": "Renato Veiga",
}
```

**2. Multi-strategy matching:** if token_sort_ratio < 88, fall back to `partial_ratio`, then `WRatio`. If still < 75, try matching surname only against the shot dataset.

**3. Deduplicate by WC nation + position:** a player matched to multiple nations (unlikely but possible if name collision) should keep only the highest-score match.

**4. Report honest coverage:** output a table showing, per nation, how many strikers/midfielders were matched vs squad size, and total matched shots. Nations with < 30 matched shots get logged as `INSUFFICIENT_DATA` but not silently skipped.

---

## Stage 5 — Dashboard: K2.6 visual spec

Use **mplsoccer** for the pitch. It handles StatsBomb's 120×80 coordinate system natively, produces professional-looking field markings, and takes 3 lines to set up.

```python
from mplsoccer import Pitch, VerticalPitch
```

### Per-nation dashboard layout (one PNG per qualifying nation)

```
┌─────────────────────────────────────────────────────────┐
│  [COUNTRY FLAG + NAME]   n shots | n goals | xG sum    │
├────────────────┬────────────────┬───────────────────────┤
│  SHOT DENSITY  │  xG HOTSPOTS   │   OVER-PERFORMANCE   │
│   (KDE heat)   │  (model_xg/shot│  goals − model_xg    │
│                │   per zone)    │  (green>0, red<0)    │
├────────┬───────┴────────┬───────┴───────────────────────┤
│ Player │ Player 2       │ Player 3   │ Player 4         │
│  shot  │  shot scatter  │            │                  │
│  map   │  (goals=red,   │            │                  │
│        │  miss=hollow,  │            │                  │
│        │  size=xG)      │            │                  │
│        │  + profile bar │            │                  │
└────────┴────────────────┴────────────┴──────────────────┘
```

**Row 1 — three aggregate panels:**
```python
pitch = VerticalPitch(pitch_type="statsbomb", pitch_color="#0e1117", line_color="#ced4da",
                      line_zorder=2, half=True)
fig, axs = pitch.grid(nrows=2, ncols=4, figheight=14, ...)

# Panel 1: Shot density KDE
pitch.kdeplot(team_shots["x"], team_shots["y"], ax=axs[0][0],
              fill=True, cmap="Blues", levels=100, thresh=0.05, alpha=0.8)

# Panel 2: Average xG per zone (bin_statistic)
stats = pitch.bin_statistic(team_shots["x"], team_shots["y"],
                             values=team_shots["model_xg"],
                             statistic="mean", bins=(12, 8))
pitch.heatmap(stats, ax=axs[0][1], cmap="YlOrRd", edgecolors="#0e1117")
pitch.label_heatmap(stats, ax=axs[0][1], color="white", fontsize=6, ha="center")

# Panel 3: Goals minus xG (over-performance) per zone
stats_op = pitch.bin_statistic(team_shots["x"], team_shots["y"],
                                values=team_shots["residual"],
                                statistic="sum", bins=(12, 8))
pitch.heatmap(stats_op, ax=axs[0][2], cmap="RdYlGn", edgecolors="#0e1117",
              vmin=-2, vmax=2)
```

**Row 2 — top 4 individual players:**
```python
for k, player in enumerate(top4_players):
    ax = axs[1][k]
    pd = team_shots[team_shots["matched_player"] == player]
    goals, misses = pd[pd.is_goal == 1], pd[pd.is_goal == 0]
    pitch.scatter(misses["x"], misses["y"], ax=ax,
                  s=misses["model_xg"]*400 + 15,
                  facecolors="none", edgecolors="#adb5bd", linewidths=0.8, alpha=0.7)
    pitch.scatter(goals["x"], goals["y"], ax=ax,
                  s=goals["model_xg"]*400 + 30,
                  c="#ff5b3b", edgecolors="white", linewidths=0.8, zorder=5)
    # annotate shots/goals/xG/residual
    ax.set_title(f"{player}\n{len(pd)} sh | {int(goals.is_goal.sum())}G "
                 f"| {pd.model_xg.sum():.1f}xG ({pd.residual.sum():+.1f})",
                 color="white", fontsize=8.5)
```

**Styling details:**
- Figure background `#0e1117`, all text white
- Country flag emoji in suptitle (pull from a `{country: emoji}` dict)
- Subtle annotation: 6-yard box + penalty spot labelled
- Footer: "Source: StatsBomb Open Data | Model: LightGBM xG (K2.6) | WC26 Project"
- Save at `dpi=150`, `bbox_inches="tight"`, `facecolor="#0e1117"`

---

## Summary table across all nations (single combined PNG)

After building individual dashboards, generate one overview table showing all qualifying nations sorted by `goals - model_xg` (over-performers to under-performers). Rows: country name + flag. Columns: total shots, goals, sum_xG, G-xG, best player (most shots), top over-performing player (highest residual).

```python
fig, ax = plt.subplots(figsize=(16, len(eligible)*0.4 + 2), facecolor="#0e1117")
# Render as a styled matplotlib table with red/green residual coloring
```

---

## Tech stack (full)
```
statsbombpy        # open data pull (no auth needed)
pandas, numpy      # data wrangling
lightgbm           # gradient boosting (faster + better calibration than XGBoost for tabular)
scikit-learn       # pipeline, calibration, CV, metrics
shap               # feature importance
mplsoccer          # professional pitch visualizations
matplotlib         # all other plots
rapidfuzz          # fuzzy name matching
requests + bs4     # World Cup squad scraping from Wikipedia
joblib             # model persistence
```

---

## What K2.6 should deliver

1. `raw_shots.parquet` — 80k–150k shots from all StatsBomb open competitions
2. `shots_features.parquet` — with all 17 engineered features + is_goal + statsbomb_xg (benchmark)
3. `xg_model_k26.joblib` — calibrated LightGBM pipeline
4. `model_evaluation.png` — calibration curve + SHAP summary + residuals by competition
5. `shots_scored.parquet` — every shot with `model_xg` and `residual`
6. `wc_player_matches.csv` — confirmed player→nation→position mapping
7. `dashboards/<Country>.png` — per-nation dashboard, one per qualifying nation with ≥ 30 matched shots
8. `wc2026_overview_table.png` — single cross-nation comparison table

Target: ≥ 0.790 AUC (5-fold), calibration curve R² ≥ 0.97 vs diagonal.
