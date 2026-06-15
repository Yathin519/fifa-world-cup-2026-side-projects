# xG Model — K3.0 Architecture Brief
## "Top of line" upgrade over K2.6

---

## K2.6 remaining gaps (why K3.0 is needed)

| Problem | K2.6 result | K3.0 fix |
|---|---|---|
| Network timeout on data pull | Still 1,535 shots | Clone the GitHub repo directly — bypasses all network issues |
| AUC gap vs StatsBomb | -0.049 (0.779 vs 0.828) | Post-shot placement features close most of this gap |
| No spatial reasoning on freeze frames | Tabular only | PyTorch spatial MLP over freeze-frame player positions |
| Single model | One LightGBM | Two-stage ensemble: pre-shot + post-shot → meta-learner |
| Random CV leaks future data | Optimistic AUC | Temporal split: train pre-2020, test 2020-2024 |
| Static PNG dashboards | Can't interact | Interactive Plotly HTML — hover shots, filter by player/situation |
| No data augmentation | 1,535 shots | Horizontal mirror flip doubles training set |

---

## Stage 0 — Data acquisition: clone the repo, don't stream it

Every K-version before this tried `statsbombpy` over a live connection. It times out on large pulls. The fix is one line:

```bash
git clone https://github.com/statsbomb/open-data.git --depth=1 ./statsbomb_open_data
```

This downloads ~2.3 GB once. After that, everything is local JSON reads — no network needed for any subsequent run. The repo contains every competition, every match, and every event file.

```python
import json
from pathlib import Path

DATA_ROOT = Path("./statsbomb_open_data/data")

def load_events_local(match_id):
    f = DATA_ROOT / "events" / f"{match_id}.json"
    return json.loads(f.read_text())

def load_lineups_local(match_id):
    f = DATA_ROOT / "lineups" / f"{match_id}.json"
    return json.loads(f.read_text())

# All matches across all competitions
matches_dir = DATA_ROOT / "matches"
all_match_ids = []
for comp_dir in matches_dir.iterdir():
    for season_file in comp_dir.iterdir():
        matches = json.loads(season_file.read_text())
        for m in matches:
            all_match_ids.append({
                "match_id": m["match_id"],
                "competition": m["competition"]["competition_name"],
                "season": m["season"]["season_name"],
                "home_team": m["home_team"]["home_team_name"],
                "away_team": m["away_team"]["away_team_name"],
                "match_date": m["match_date"],
            })

print(f"Total matches available: {len(all_match_ids)}")
# Expected: ~800-900 matches across ~60 competitions
# Expected shots: ~75,000-100,000
```

**Expected dataset after local pull:**

| Competition | Matches | Approx. shots |
|---|---|---|
| La Liga 2004-2020 (16 seasons) | ~512 | ~55,000 |
| Premier League 2003-04 | ~38 | ~4,000 |
| Champions League finals + | ~30 | ~3,000 |
| World Cup 2022 | ~64 | ~6,000 |
| Euro 2020, 2024 | ~51 | ~5,000 |
| Women's competitions | ~120 | ~10,000 |
| Others | ~150 | ~12,000 |
| **Total** | **~900** | **~95,000** |

Save as `raw_shots.parquet` (columnar, fast to read back). Shots with freeze frames: ~85% of modern matches.

---

## Stage 1 — Data augmentation: horizontal mirror flip

Doubles training data with zero new information collection. A shot from the left wing at location (x, y) is geometrically equivalent to a right-wing shot mirrored at (x, 80-y) with swapped foot.

```python
def mirror_shot(row):
    mirrored = row.copy()
    # Flip y coordinate (pitch width = 80 yards in StatsBomb)
    mirrored["y"] = 80 - row["y"]
    # Flip end_location y (for post-shot model)
    if pd.notna(row.get("end_y")):
        mirrored["end_y"] = 80 - row["end_y"]
    # Swap body part
    swap = {"Right Foot": "Left Foot", "Left Foot": "Right Foot"}
    mirrored["body_part"] = swap.get(row["body_part"], row["body_part"])
    # Flip freeze-frame y positions
    if isinstance(row.get("freeze_frame_raw"), list):
        mirrored["freeze_frame_raw"] = [
            {**p, "location": [p["location"][0], 80 - p["location"][1]]}
            for p in row["freeze_frame_raw"]
        ]
    mirrored["augmented"] = True
    return mirrored

real_shots = df[df["is_goal"].notna()].copy()
real_shots["augmented"] = False
mirrored = real_shots.apply(mirror_shot, axis=1)
df_augmented = pd.concat([real_shots, mirrored], ignore_index=True)
# Important: train only on real shots for the test set — augmented copies go in train fold only
```

**Why this works:** Shot geometry is symmetric. A left-footed shot from the left edge of the box is the same physical chance as a right-footed shot from the right edge. The model shouldn't learn foot-preference bias from data imbalance.

---

## Stage 2 — Two-model architecture: pre-shot xG + post-shot PSxG

This is the single biggest quality jump. StatsBomb's own model almost certainly incorporates `shot.end_location` — where the ball *went* after the foot/head hit it. Without this, we're limited by chance geometry. With it, we capture whether the striker actually hit the corner of the net or straight at the keeper.

### Model A — Pre-shot xG (chance quality)
Same 17 features from K2.6. This is what you know *before* the shot is struck. Used for scouting and chance creation analysis.

### Model B — Post-shot PSxG (execution quality)
All pre-shot features PLUS shot placement from `shot.end_location`:

```python
# StatsBomb end_location is [x, y, z] — where the ball was when the shot ended
# For shots on target: z ∈ [0, 2.67m] (goal height), y relative to goal center
end_loc = df["shot.end_location"].apply(
    lambda v: v if isinstance(v, list) else [120, 40, 1.0]
)
# Project into goal-mouth coordinates (0,0 = bottom-left post when facing goal)
df["end_y_goal"]  = end_loc.apply(lambda v: v[1] - 36)    # 0 at left post, 8 at right post
df["end_z_goal"]  = end_loc.apply(lambda v: v[2] if len(v) > 2 else 0.0)  # height 0-2.67m

# Normalised: where in the goal frame did it go?
df["end_frac_y"]  = (df["end_y_goal"] / 8).clip(0, 1)
df["end_frac_z"]  = (df["end_z_goal"] / 2.67).clip(0, 1)

# Corner proximity: distance from centre of goal within the goal plane
df["end_corner_dist"] = np.sqrt(
    (df["end_frac_y"] - 0.5)**2 + (df["end_frac_z"] - 0.5)**2
)
# Low/Mid/High shot height category
df["shot_height"] = pd.cut(
    df["end_z_goal"], bins=[-0.1, 0.6, 1.5, 2.67],
    labels=["Ground", "Mid", "High"]
)
```

PSxG is much more predictive (expected AUC 0.83+) but only computable *after* the shot is struck, so it answers a different question: "given that the shot happened *this way*, what's the probability of a goal?" Used for evaluating striker finishing quality vs keeper saving ability.

Train Model B on the same architecture as Model A (LightGBM + isotonic calibration + temporal CV) but with post-shot features included. Only shots that are saved, goal, or blocked have `end_location` — filter accordingly.

---

## Stage 3 — Spatial neural network on freeze-frame positions

The tabular features from K2.6 (`n_def_in_triangle`, `dist_nearest_def`, etc.) summarize the freeze frame. A spatial network reads the raw positions of all players and learns spatial patterns itself.

```python
import torch
import torch.nn as nn

class FreezeFrameMLP(nn.Module):
    """
    Input: up to N player positions relative to the shot location.
    Each player: (rel_x, rel_y, is_teammate, is_goalkeeper) — 4 features.
    Pad to max_players=22 with zeros; mask is applied.
    Output: a single embedding vector of size `out_dim`.
    """
    def __init__(self, player_feats=4, max_players=22, hidden=64, out_dim=16):
        super().__init__()
        self.max_players = max_players
        self.player_encoder = nn.Sequential(
            nn.Linear(player_feats, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
        )
        self.aggregator = nn.Sequential(
            nn.Linear(hidden, out_dim), nn.Tanh()
        )

    def forward(self, x, mask):
        # x: (batch, max_players, 4)  mask: (batch, max_players) bool
        encoded = self.player_encoder(x)          # (batch, max_players, hidden)
        encoded = encoded * mask.unsqueeze(-1)    # zero out padding
        pooled = encoded.sum(dim=1)               # sum-pool across players
        return self.aggregator(pooled)            # (batch, out_dim)


def encode_freeze_frame(row):
    """Returns tensor of shape (max_players, 4)."""
    sx, sy = row["x"], row["y"]
    ff = row.get("freeze_frame_raw") or []
    players = []
    for p in ff[:22]:
        px, py = p["location"]
        is_gk  = float(p.get("position", {}).get("name") == "Goalkeeper")
        is_tm  = float(p.get("teammate", False))
        players.append([px - sx, py - sy, is_tm, is_gk])
    # Pad
    while len(players) < 22:
        players.append([0.0, 0.0, 0.0, 0.0])
    return torch.tensor(players[:22], dtype=torch.float32)
```

**Training strategy:** Train FreezeFrameMLP to predict `is_goal` on its own first (proof of concept), then use its 16-dimensional output as additional features fed into the LightGBM stacking layer.

```python
# Get spatial embeddings for all shots
spatial_embeddings = []
model_spatial.eval()
with torch.no_grad():
    for batch in loader:
        emb = model_spatial(batch["x"], batch["mask"])
        spatial_embeddings.append(emb.numpy())
df["spatial_emb"] = spatial_embeddings  # 16-dim vector per shot
# Unpack into 16 columns for LightGBM
emb_df = pd.DataFrame(
    np.vstack(spatial_embeddings),
    columns=[f"spatial_{i}" for i in range(16)]
)
```

---

## Stage 4 — Stacking ensemble

Three level-0 models feed a logistic regression meta-learner.

```
Pre-shot LightGBM  →  ┐
Post-shot LightGBM →  ├─► Logistic meta-learner → final xG / PSxG
Spatial PyTorch    →  ┘
```

```python
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict

# Get out-of-fold predictions from each base model (prevents leakage)
oof_lgbm_pre  = cross_val_predict(lgbm_pre_pipe,  X_pre,  y, cv=skf, method="predict_proba")[:, 1]
oof_lgbm_post = cross_val_predict(lgbm_post_pipe, X_post, y, cv=skf, method="predict_proba")[:, 1]
oof_spatial   = cross_val_predict(spatial_pipe,   X_spat, y, cv=skf, method="predict_proba")[:, 1]

meta_X = np.column_stack([oof_lgbm_pre, oof_lgbm_post, oof_spatial])
meta_learner = LogisticRegression(C=1.0).fit(meta_X, y)

# Final ensemble prediction
def ensemble_xg(x_pre, x_post, x_spat):
    p_pre  = lgbm_pre_pipe.predict_proba(x_pre)[:, 1]
    p_post = lgbm_post_pipe.predict_proba(x_post)[:, 1]
    p_spat = spatial_pipe.predict_proba(x_spat)[:, 1]
    return meta_learner.predict_proba(np.column_stack([p_pre, p_post, p_spat]))[:, 1]
```

**Expected AUC:** 0.82+ (post-shot placement is the dominant signal; pre-shot and spatial provide orthogonal information the meta-learner can exploit).

---

## Stage 5 — Honest evaluation: temporal CV

Random CV is optimistic because shots from the same match appear in both train and test. Temporal CV is what production models use.

```python
# Split: train on everything before 2020, test on 2020-2024
train_mask = df["match_date"] < "2020-01-01"
test_mask  = ~train_mask

X_train, y_train = X[train_mask], y[train_mask]
X_test,  y_test  = X[test_mask],  y[test_mask]

# Additionally: group-based CV (by match_id) for within-era evaluation
from sklearn.model_selection import GroupKFold
gkf = GroupKFold(n_splits=5)
groups = df["match_id"]
```

Report both metrics — temporal AUC (lower, more honest) and group-k-fold AUC — so Kimi and anyone reading the output knows what they're comparing.

---

## Stage 6 — Interactive Plotly dashboards

Replace static PNG with HTML files the user can open in any browser. Each nation gets one HTML file (~500KB), self-contained, no server needed.

```python
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def build_nation_html(country, df_nation, output_dir):
    fig = make_subplots(
        rows=2, cols=4,
        subplot_titles=[
            "Shot Density", "Avg xG per Zone", "Over-performance (G - xG)",
            "PSxG vs xG (execution vs chance)",
            *[f"{p}" for p in top4_players],
        ],
        specs=[[{"type": "scatter"}]*4, [{"type": "scatter"}]*4],
    )

    # Panel 1: Shot density using 2D histogram
    fig.add_trace(go.Histogram2dContour(
        x=df_nation["x"], y=df_nation["y"],
        colorscale="Blues", reversescale=False,
        xbins=dict(start=60, end=120, size=3),
        ybins=dict(start=0, end=80, size=4),
        opacity=0.7, showscale=False,
    ), row=1, col=1)

    # Individual shot scatter (hover shows player, xG, outcome, minute)
    goals  = df_nation[df_nation.is_goal == 1]
    misses = df_nation[df_nation.is_goal == 0]

    for trace_df, colour, name in [(misses, "rgba(200,200,200,0.5)", "No goal"),
                                    (goals,  "#ff5b3b", "Goal")]:
        fig.add_trace(go.Scatter(
            x=trace_df["x"], y=trace_df["y"],
            mode="markers",
            marker=dict(
                size=trace_df["model_xg"] * 25 + 5,
                color=colour,
                line=dict(width=0.8, color="white"),
            ),
            text=[
                f"{row.player}<br>xG: {row.model_xg:.3f}<br>"
                f"PSxG: {row.get('psxg', 'N/A')}<br>Min: {row.minute}"
                for _, row in trace_df.iterrows()
            ],
            hoverinfo="text",
            name=name,
        ), row=2, col=k+1)

    # Add pitch outline to every scatter subplot
    for col in range(1, 5):
        _add_pitch_shapes(fig, row=2, col=col)

    fig.update_layout(
        paper_bgcolor="#0e1117", plot_bgcolor="#0e1117",
        font_color="white", title_text=f"{country} — WC2026 Scoring Zones",
        height=900, width=1600,
    )
    fig.write_html(f"{output_dir}/{country.replace(' ', '_')}.html",
                   include_plotlyjs="cdn", full_html=True)


def _add_pitch_shapes(fig, row, col):
    """Add pitch lines as Plotly shapes to a subplot."""
    shapes = [
        dict(type="rect", x0=60, y0=0, x1=120, y1=80,
             line=dict(color="white", width=1.5), fillcolor="rgba(0,0,0,0)"),
        dict(type="rect", x0=102, y0=18, x1=120, y1=62,
             line=dict(color="white", width=1), fillcolor="rgba(0,0,0,0)"),
        dict(type="rect", x0=114, y0=30, x1=120, y1=50,
             line=dict(color="white", width=1), fillcolor="rgba(0,0,0,0)"),
        dict(type="line", x0=120, y0=36, x1=120, y1=44,
             line=dict(color="#ff5b3b", width=3)),
    ]
    for s in shapes:
        s.update(xref=f"x{col if col > 1 else ''}", yref=f"y{col if col > 1 else ''}")
        fig.add_shape(s, row=row, col=col)
```

**Additional interactive features per dashboard:**
- Dropdown to filter by situation (Open Play / Set Piece / Counter / Free Kick)
- Toggle between xG and PSxG coloring
- Slider to filter by minute range (first half / second half / extra time)
- Player comparison: select any two players from the squad to overlay their maps

---

## Stage 7 — xG timeline chart (new, not in K2.6)

For each nation that played a tournament (WC2022 or Euro2024), show how xG accumulated vs actual goals over the course of each match. This exposes patterns like: "Argentina consistently built large xG leads before scoring" or "England conceded fewer xG than goals, suggesting keeper over-performance."

```python
def build_xg_timeline(country, match_events_df):
    """
    match_events_df: all events for a team's matches, sorted by (match_id, minute).
    Returns a Plotly figure with one line per match showing cumulative xG vs cumulative goals.
    """
    fig = go.Figure()
    for match_id, grp in match_events_df.groupby("match_id"):
        team_shots = grp[(grp.is_shot) & (grp.team == country)].sort_values("minute")
        opp_shots  = grp[(grp.is_shot) & (grp.team != country)].sort_values("minute")
        minutes = [0] + team_shots["minute"].tolist() + [90]
        cum_xg    = [0] + team_shots["model_xg"].cumsum().tolist()
        cum_goals = [0] + team_shots["is_goal"].cumsum().tolist()
        fig.add_trace(go.Scatter(x=minutes, y=cum_xg, mode="lines",
                                 name=f"{match_id} xG", line=dict(dash="dash")))
        fig.add_trace(go.Scatter(x=minutes, y=cum_goals, mode="lines+markers",
                                 name=f"{match_id} Goals"))
    fig.update_layout(title=f"{country} — xG vs Goals timeline")
    return fig
```

---

## Stage 8 — Nation overview table (upgrade from K2.6)

K2.6 built a static matplotlib table. K3.0 builds an interactive Plotly DataTable + a ranked bar chart.

```python
summary = (
    df_wc.groupby("country")
    .agg(
        shots   =("is_goal",    "count"),
        goals   =("is_goal",    "sum"),
        xg      =("model_xg",  "sum"),
        psxg    =("psxg",      "sum"),
        players =("matched_player", "nunique"),
    )
    .assign(
        g_minus_xg   = lambda d: d.goals - d.xg,
        psxg_minus_xg= lambda d: d.psxg - d.xg,  # positive = striker executes better than chance quality
    )
    .sort_values("g_minus_xg", ascending=False)
)
```

The `psxg - xg` column is especially powerful: it measures **finishing quality independent of chance quality**. A team with high `psxg - xg` generates high-quality strikes from low-quality positions — their strikers are finding corners. A team with negative `psxg - xg` has good chances but squanders them with poor execution.

---

## Target metrics for K3.0

| Metric | K2.6 | K3.0 target |
|---|---|---|
| Training shots | 1,535 (net. timeout) | **90,000+** (local GitHub clone) |
| Pre-shot AUC (temporal) | 0.779 | **≥ 0.790** |
| Post-shot PSxG AUC (temporal) | N/A | **≥ 0.830** |
| Ensemble AUC | N/A | **≥ 0.820** |
| StatsBomb gap (pre-shot) | -0.049 | **≤ -0.020** |
| Calibration (Brier) | 0.081 | **≤ 0.072** |
| Dashboard format | Static PNG | **Interactive HTML** |
| Features | 17 | **24 (+ 7 post-shot + spatial)** |

---

## Full deliverables

| File | Description |
|---|---|
| `raw_shots.parquet` | 90k+ shots from local StatsBomb clone |
| `shots_features.parquet` | 24 engineered features + augmented mirror copies |
| `xg_model_pre.joblib` | Pre-shot LightGBM (chance quality) |
| `xg_model_post.joblib` | Post-shot LightGBM (execution quality) |
| `spatial_encoder.pt` | Freeze-frame PyTorch spatial MLP |
| `ensemble_meta.joblib` | Logistic stacking meta-learner |
| `model_evaluation.png` | Calibration curve + SHAP + temporal vs group-CV comparison |
| `shots_scored.parquet` | Every shot: model_xg, psxg, ensemble_xg, residuals |
| `wc_player_matches.csv` | WC2026 nation → player → position mapping (with manual overrides) |
| `dashboards/<Country>.html` | Interactive Plotly dashboard per nation (hover, filter, compare) |
| `wc2026_overview.html` | Cross-nation ranked table + finishing quality chart |
| `xg_timeline_<Country>.html` | xG vs goals timeline per match per nation |

---

## Tech stack

```
statsbombpy    # open data (list competitions/matches)
pathlib, json  # local file reads from cloned GitHub repo (no network needed)
pandas, numpy  # data wrangling
torch          # spatial freeze-frame MLP
lightgbm       # pre-shot + post-shot gradient boosting
scikit-learn   # calibration, stacking, temporal CV, metrics
shap           # feature importance
plotly         # interactive HTML dashboards
mplsoccer      # if any static plots still needed
rapidfuzz      # fuzzy name matching
requests + bs4 # WC2026 squad scraping from Wikipedia
joblib         # model persistence
```

---

## One-paragraph summary for Kimi

The single line that fixes the data problem is `git clone https://github.com/statsbomb/open-data.git --depth=1`. Do that first, then read local JSON files — no network timeouts, ~95,000 shots available. After that, the biggest quality jump is adding `shot.end_location` as post-shot features (end_y_goal, end_z_goal, corner_dist, shot_height) for a separate PSxG model — this is almost certainly why StatsBomb's benchmark model sits at 0.836 AUC while the pre-shot model tops out around 0.79. The stacking ensemble is the cap: combine pre-shot, post-shot, and spatial embeddings through a logistic meta-learner. Replace every static PNG with Plotly HTML so the dashboards are actually usable rather than just presentable.
