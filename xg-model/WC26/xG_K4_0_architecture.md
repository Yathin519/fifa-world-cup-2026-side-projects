# xG Model — K4.0 Architecture Brief
## Successor to K3.0

---

## K3.0 validated. K4.0 completes it.

K3.0 proved the two-stage architecture — PSxG AUC jumped to 0.908, beating StatsBomb's own benchmark (0.825). What remains:

| Gap | K3.0 | K4.0 fix |
|---|---|---|
| Still 1,535 shots | git clone failed every time | Wyscout Figshare direct download — one URL, 70k+ shots, no auth |
| Pre-shot AUC 0.777 | Only 1,535 shots to train on | 72k+ shots → target 0.820+ |
| Freeze frame read as table | Misses spatial structure | Convolutional spatial encoder (pitch as image) |
| Shot end location visualised as features only | Can't see where balls go | Goal-frame heatmap: where shots actually land |
| No shot sequence context | Ignores the 5 events before the shot | Lead-up chain features (pass type, transition speed, progressive distance) |
| GK ability conflated with striker quality | PSxG credits striker for bad keeper | GK-split PSxG separates finishing from saving |
| Historical model only | No forward projection to WC2026 | FBref recent season stats → WC2026 form scores per player |
| Dashboards show shot outcomes | Can't see what made each shot hard/easy | Per-shot SHAP values visible on hover |

---

## Stage 0 — Data: Wyscout Figshare download (no git, no auth, no TLS binary)

The Wyscout 2017–18 dataset was published as an open academic dataset (Pappalardo et al., Nature Scientific Data 2019). It is downloadable as a direct HTTP zip from Figshare.

```python
import requests, zipfile, io, json
from pathlib import Path

FIGSHARE_URLS = {
    "events_England":  "https://figshare.com/ndownloader/files/14464685",
    "events_Spain":    "https://figshare.com/ndownloader/files/14464698",
    "events_Germany":  "https://figshare.com/ndownloader/files/14464685",
    "events_Italy":    "https://figshare.com/ndownloader/files/14464691",
    "events_France":   "https://figshare.com/ndownloader/files/14464673",
}
# also: players, teams, matches, competitions JSON files

CACHE = Path("./wyscout_cache")
CACHE.mkdir(exist_ok=True)

def download_and_cache(name, url):
    dest = CACHE / f"{name}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    print(f"Downloading {name} ...")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    # Figshare zips contain one JSON file
    fname = [n for n in zf.namelist() if n.endswith(".json")][0]
    data = json.loads(zf.read(fname))
    dest.write_text(json.dumps(data))
    return data

all_events = []
for name, url in FIGSHARE_URLS.items():
    events = download_and_cache(name, url)
    all_events.extend(events)

# Filter to shot events (Wyscout event type ID 10 = shot, subtype IDs vary)
shots_wy = [e for e in all_events if e.get("eventId") == 10]
print(f"Wyscout shots: {len(shots_wy)}")  # expected: ~70,000
```

### Wyscout shot schema → unified feature schema

Wyscout coordinates are **100 × 100** (percentage of pitch). Convert to 120 × 80 yards for consistency with StatsBomb.

```python
def wyscout_to_unified(e):
    pos = e.get("positions", [{}])[0]
    x = pos.get("x", 50) / 100 * 120
    y = pos.get("y", 50) / 100 * 80
    tags = {t["id"] for t in e.get("tags", [])}

    # Wyscout tag IDs: 1801=goal, 1802=on_target, 1803=off_target, 1804=blocked
    # 1601=header, 1602=high, 1603=low; 1401=through_ball, 402=goal_kick, etc.
    return {
        "source":       "wyscout",
        "x":            x,
        "y":            y,
        "is_goal":      int(1801 in tags),
        "body_part":    "Head" if 1601 in tags else "Foot",
        "shot_type":    "Penalty" if 1008 in tags else "Open Play",
        "under_pressure": 0,  # not available in Wyscout
        # No freeze frame in Wyscout — freeze-frame features will be imputed
        "has_freeze_frame": 0,
        "competition":  e.get("competitionId"),
        "match_id":     e.get("matchId"),
        "player_id":    e.get("playerId"),
        "period":       e.get("matchPeriod", "1H"),
        "minute":       e.get("eventSec", 45) / 60,
    }

wyscout_df = pd.DataFrame([wyscout_to_unified(e) for e in shots_wy])
```

### Combined dataset

```python
# StatsBomb shots already have source="statsbomb", has_freeze_frame=1
statsbomb_df["source"] = "statsbomb"
statsbomb_df["has_freeze_frame"] = statsbomb_df["freeze_frame_raw"].notna().astype(int)

df_combined = pd.concat([statsbomb_df, wyscout_df], ignore_index=True)
print(f"Total shots: {len(df_combined)}")  # ~72,000
# Important: augmentation (mirror flip) applied only to StatsBomb portion (has freeze frames)
```

**Two-model strategy for missing freeze frames:**
- Model A (pre-shot geometry, no FF): train on all 72k shots — geometry + body part + situation
- Model B (freeze-frame enriched): train only on StatsBomb shots with freeze frames — adds all 9 FF features
- For shots without freeze frames: use Model A only. For shots with: blend A and B.

---

## Stage 1 — Shot sequence features (what happened before the shot)

StatsBomb events are sorted by index within each match. The 5 events preceding a shot tell you how the chance was created.

```python
def get_sequence_features(events_df, shot_idx, team_name):
    """
    events_df: all events for the match, sorted by index.
    shot_idx: the dataframe index of the shot event.
    Returns dict of sequence features.
    """
    prior = events_df[events_df.index < shot_idx].tail(8)

    # How long did the team have the ball before this shot?
    own_events = prior[prior["team.name"] == team_name]
    if len(own_events) > 0:
        seconds_in_possession = (
            events_df.loc[shot_idx, "timestamp_sec"] -
            own_events.iloc[0]["timestamp_sec"]
        )
    else:
        seconds_in_possession = 0.0

    # Is this a fast break? (< 5 seconds since possession gained, from defensive half)
    is_counter = float(seconds_in_possession < 5.0)

    # Progressive distance of the sequence (how far forward did the ball travel?)
    pass_events = own_events[own_events["type.name"] == "Pass"]
    prog_distance = 0.0
    if len(pass_events) > 1:
        locs = np.array(pass_events["location"].tolist())
        prog_distance = locs[-1, 0] - locs[0, 0]  # x movement toward goal

    # Was the last action a cross, through ball, cutback, or regular pass?
    last_action = prior.iloc[-1] if len(prior) > 0 else None
    last_pass_type = "None"
    if last_action is not None and last_action.get("type.name") == "Pass":
        technique = last_action.get("pass.technique.name", "") or ""
        cross_flag = last_action.get("pass.cross", False)
        through = last_action.get("pass.switch", False)
        if cross_flag:
            last_pass_type = "Cross"
        elif "Through" in str(last_action.get("pass.height.name", "")):
            last_pass_type = "ThroughBall"
        elif abs(last_action.get("location", [0, 0])[1] - 40) > 20:
            last_pass_type = "Wide"  # pass came from the flank
        else:
            last_pass_type = "Central"

    # Number of passes in sequence (build-up vs direct)
    n_passes = len(pass_events)

    return {
        "seconds_in_possession": min(seconds_in_possession, 120),
        "is_counter": is_counter,
        "progressive_distance": prog_distance,
        "last_pass_type": last_pass_type,
        "n_passes_in_sequence": min(n_passes, 15),
    }
```

Add `last_pass_type` to the one-hot categorical features. This captures: did the striker receive a cross/cutback/through ball/build-up pass? A shot after a cross from the right has completely different spatial distribution than a shot after 8 passes from the back.

---

## Stage 2 — Convolutional spatial encoder

Instead of summarising the freeze frame as 6 scalars, project it onto a 2D pitch image and run a small CNN. The CNN learns what spatial configurations are dangerous — overlapping defenders, open lanes, GK off his line — in a way no hand-crafted feature can.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

GRID_H, GRID_W = 24, 16   # 5-yard resolution over the attacking third (60-120, full width)

def freeze_frame_to_grid(shot_x, shot_y, ff, grid_h=GRID_H, grid_w=GRID_W):
    """
    Returns a 4-channel tensor (grid_h × grid_w):
      ch0: shot location marker
      ch1: attacking team positions
      ch2: defending team positions (excl. GK)
      ch3: goalkeeper position
    Coordinates: x ∈ [60, 120], y ∈ [0, 80] mapped to grid.
    """
    grid = torch.zeros(4, grid_h, grid_w)

    def to_cell(x, y):
        ci = int(np.clip((x - 60) / 60 * grid_w, 0, grid_w - 1))
        cj = int(np.clip(y / 80 * grid_h, 0, grid_h - 1))
        return cj, ci

    r, c = to_cell(shot_x, shot_y)
    grid[0, r, c] = 1.0

    if isinstance(ff, list):
        for p in ff:
            px, py = p["location"]
            pr, pc = to_cell(px, py)
            if p.get("teammate"):
                grid[1, pr, pc] += 1.0
            elif p.get("position", {}).get("name") == "Goalkeeper":
                grid[3, pr, pc] += 1.0
            else:
                grid[2, pr, pc] += 1.0

    return grid


class SpatialCNN(nn.Module):
    """
    Lightweight CNN over the 4-channel pitch grid.
    Outputs a 32-dim embedding to be concatenated with tabular features.
    """
    def __init__(self, out_dim=32):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(4, 16, kernel_size=3, padding=1), nn.ReLU(),
            nn.Conv2d(16, 32, kernel_size=3, padding=1), nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1), nn.ReLU(),
            nn.AdaptiveAvgPool2d((3, 3)),
        )
        self.fc = nn.Sequential(
            nn.Linear(64 * 3 * 3, 128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, out_dim),
        )

    def forward(self, x):
        return self.fc(self.conv(x).flatten(1))


class JointModel(nn.Module):
    """
    Multi-input model: CNN on freeze-frame grid + MLP on tabular features → combined head.
    """
    def __init__(self, n_tabular_feats, cnn_out=32, hidden=64):
        super().__init__()
        self.cnn = SpatialCNN(out_dim=cnn_out)
        self.head = nn.Sequential(
            nn.Linear(cnn_out + n_tabular_feats, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden // 2), nn.ReLU(),
            nn.Linear(hidden // 2, 1), nn.Sigmoid(),
        )

    def forward(self, grid, tabular):
        spatial = self.cnn(grid)           # (B, 32)
        combined = torch.cat([spatial, tabular], dim=1)  # (B, 32 + n_tabular)
        return self.head(combined).squeeze(1)
```

**Training:**
```python
# Only shots with freeze frames (~1,300 shots from the 1,535 StatsBomb set)
# Train with BCELoss, Adam, lr=1e-3, 50 epochs, batch=64
# Save: torch.save(joint_model.state_dict(), "spatial_cnn.pt")

# Extract CNN embeddings for stacking:
joint_model.eval()
with torch.no_grad():
    cnn_embs = []
    for grids, tabs in loader:
        emb = joint_model.cnn(grids)   # (B, 32)
        cnn_embs.append(emb.numpy())
df_statsbomb["cnn_embedding"] = list(np.vstack(cnn_embs))
```

---

## Stage 3 — Goalkeeper-split PSxG (GK vs striker performance separation)

PSxG conflates two things: (a) did the striker find the corner? (b) did the goalkeeper save it?

**Goal on target** = shot is `SavedShot` or `Goal` in StatsBomb (`shot.outcome.name`).
**GK performance** = how many goals conceded per shot on target, compared to PSxG.

```python
shots_on_target = df[df["shot.outcome.name"].isin(["Goal", "Saved"])]

# Striker finishing score = PSxG per shot, relative to xG (the chance quality)
# Positive = striker finds corners from bad chances or good chances equally
df["finishing_quality"] = df["psxg"] - df["model_xg"]

# GK save score = PSxG conceded per shot on target, relative to actual goals conceded
# (computed at the team/match level, not individual shot level)
gk_summary = (
    shots_on_target.groupby("opponent_team")
    .agg(
        psxg_conceded=("psxg", "sum"),
        goals_conceded=("is_goal", "sum"),
        shots_faced=("is_goal", "count"),
    )
    .assign(gk_saves_above_expected=lambda d: d.psxg_conceded - d.goals_conceded)
    # Positive = GK saved more than PSxG predicted → overperforming keeper
    .sort_values("gk_saves_above_expected", ascending=False)
)
```

Add a "Keeper Performance" panel to every team dashboard: PSxG faced vs goals conceded per tournament match, colour-coded by whether the keeper is above or below expected.

---

## Stage 4 — Shot trajectory: goal-frame heatmap

This is the most visually striking K4.0 addition. For every player with ≥ 10 shots on target, show a heatmap of where their shots *landed* (in the goal frame), colored by outcome (saved/goal). This directly shows:
- Does this striker favour the near post or far post?
- High or low?
- Do they mix placement or go to the same spot repeatedly?

```python
def build_goal_frame_heatmap(shots_on_target_df, player_name):
    """
    shots_on_target_df: shots where shot.outcome.name in [Goal, Saved]
    end_y_goal: y within goal frame (0 = left post, 8 = right post, in yards)
    end_z_goal: z within goal frame (0 = ground, 2.44 = crossbar, in metres)
    """
    fig, ax = plt.subplots(figsize=(6.4, 4.0), facecolor="#0e1117")
    ax.set_facecolor("#0e1117")

    # Draw goal frame
    ax.add_patch(plt.Rectangle((0, 0), 8, 2.44, fill=False,
                                 edgecolor="white", linewidth=2))
    # Crossbar and posts
    ax.axhline(2.44, color="white", lw=2)
    ax.axvline(0,    color="white", lw=2)
    ax.axvline(8,    color="white", lw=2)
    ax.set_xlim(-0.5, 8.5)
    ax.set_ylim(-0.3, 2.9)

    sub = shots_on_target_df[shots_on_target_df["matched_player"] == player_name].copy()
    goals = sub[sub.is_goal == 1]
    saved = sub[sub.is_goal == 0]

    ax.scatter(saved["end_y_goal"], saved["end_z_goal"],
               s=80, marker="x", c="#4a9eff", linewidths=1.5, label="Saved", zorder=5)
    ax.scatter(goals["end_y_goal"], goals["end_z_goal"],
               s=120, marker="*", c="#ff5b3b", linewidths=0.8, label="Goal", zorder=6)

    # KDE overlay for shot density
    if len(sub) >= 8:
        from scipy.stats import gaussian_kde
        xy = np.vstack([sub["end_y_goal"], sub["end_z_goal"]])
        kde = gaussian_kde(xy, bw_method=0.4)
        yi = np.linspace(0, 8, 80)
        zi = np.linspace(0, 2.44, 48)
        Y, Z = np.meshgrid(yi, zi)
        density = kde(np.vstack([Y.ravel(), Z.ravel()])).reshape(Z.shape)
        ax.contourf(Y, Z, density, levels=8, cmap="RdYlGn", alpha=0.4, zorder=2)

    ax.set_title(f"{player_name} — shot placement ({len(sub)} on target)",
                 color="white", fontsize=10)
    ax.legend(framealpha=0.3, labelcolor="white", fontsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors="white")
    return fig
```

Add this as an additional subplot in each player's panel in the team dashboard.

---

## Stage 5 — WC2026 form score (forward projection)

K3.0 showed historical patterns. K4.0 projects forward. FBref publishes per-player shooting stats for the 2024–25 club season via soccerdata's `read_player_season_stats(stat_type='shooting')` — this works fine (aggregated data, no shot-level scraping needed).

```python
import soccerdata as sd

LEAGUES = ["ENG-Premier League", "ESP-La Liga", "GER-Bundesliga",
           "ITA-Serie A", "FRA-Ligue 1"]
season = "2425"

form_dfs = []
for league in LEAGUES:
    try:
        fb = sd.FBref(leagues=league, seasons=season)
        stats = fb.read_player_season_stats(stat_type="shooting")
        stats = stats.reset_index()
        stats["league"] = league
        form_dfs.append(stats)
    except Exception as e:
        print(f"  {league}: {e}")

form = pd.concat(form_dfs, ignore_index=True)
```

FBref shooting stats include `goals`, `shots`, `shots_on_target`, `shots_on_target_pct`, `goals_per_shot`, `goals_per_shot_on_target`, `avg_shot_distance`, `shots_free_kicks`, `npxg`, `npxg_per_shot`, `goals_minus_xg`.

Map these to WC2026 players via the same rapidfuzz matching used in K2.6/K3.0, then compute a **form score** per player:

```python
# Form score: weighted average of goals_minus_xg and npxg_per_shot (shot efficiency)
# compared to the player's historical average from tournament data
# Positive form score = player is shooting above their career level this season
form["form_score"] = (
    0.4 * form["goals_minus_xg"].fillna(0) +
    0.4 * form["npxg_per_shot"].fillna(form["npxg_per_shot"].median()) * 20 +
    0.2 * form["shots_on_target_pct"].fillna(50) / 100
)
```

Use the form score as a multiplicative modifier on the player's historical xG profile in the dashboard:
- Badge their name with a 🔥 arrow-up if form_score > 0.5, ❄️ arrow-down if < −0.5
- Show their 2024-25 club `npxg_per_shot` vs their career tournament average

---

## Stage 6 — Per-shot SHAP on hover (Plotly)

When a user hovers over a shot dot in the Plotly dashboard, the tooltip should show not just `xG: 0.43` but *why* the model thinks that — the top 3 SHAP contributors for that specific shot.

```python
import shap

# Pre-compute SHAP values for all shots (LightGBM tree explainer is fast)
explainer = shap.TreeExplainer(lgbm_pre_model)
shap_vals = explainer.shap_values(X_features)  # shape: (n_shots, n_features)

# For each shot, get the top 3 contributing features
def top3_shap(row_idx):
    vals = shap_vals[row_idx]
    top3 = np.argsort(np.abs(vals))[-3:][::-1]
    return [
        f"{feature_names[i]}: {vals[i]:+.3f}"
        for i in top3
    ]

df["shap_top3"] = [top3_shap(i) for i in range(len(df))]

# In the Plotly hover template:
hover_text = [
    f"{row.player}<br>"
    f"xG: {row.model_xg:.3f} | PSxG: {row.get('psxg', 'N/A')}<br>"
    f"Min: {row.minute} | {row.body_part} | {row.shot_type}<br>"
    f"<b>Why:</b> {' | '.join(row.shap_top3)}"
    for _, row in df.iterrows()
]
```

This turns the dashboard from a visualisation into an explanation tool — analysts can click on any shot and see: "distance: -0.12, n_def_in_triangle: -0.09, first_time: +0.07" — model's reasoning in plain terms.

---

## Stage 7 — Player fingerprint radar

Each player's shooting profile is reduced to 8 dimensions and shown as a radar chart alongside their shot map. This makes it immediately clear *how* a player shoots, not just *where*.

```python
from mplsoccer import Radar

# 8 dimensions, all normalised 0–1 relative to all players in dataset
RADAR_DIMS = [
    "avg_distance",         # how close they shoot from (inverted: close = high)
    "header_pct",           # share of shots that are headers
    "first_time_pct",       # share of shots that are first-time
    "under_pressure_pct",   # share under pressure (lower = better chances)
    "open_play_pct",        # share in open play vs set pieces
    "from_counter_pct",     # share from fast breaks
    "shot_on_target_pct",   # direction quality
    "finishing_quality",    # goals - xG per 20 shots (normalised)
]

radar = Radar(RADAR_DIMS, min_range=[0]*8, max_range=[1]*8)
fig, ax = radar.setup_axis()
radar.draw_circles(ax, facecolor="#0e1117", edgecolor="white")
radar.draw_radar(
    player_values,         # 8 normalised values for this player
    ax, kwargs_radar=dict(facecolor="#ff5b3b", alpha=0.5),
    kwargs_rings=dict(facecolor="none", edgecolor="#adb5bd"),
)
```

Place this radar as a small inset panel (top-right corner) of each player's column in the dashboard. An analyst can immediately see: "Mbappe: high first-time, high open-play, high counter-attack, moderate finishing quality" vs "Giroud: high headers, low counter, high under-pressure, very high finishing quality."

---

## Expected K4.0 metrics

| Metric | K3.0 | K4.0 target |
|---|---|---|
| Training shots | 1,535 | **72,000+** |
| Pre-shot AUC (group-CV) | 0.777 ± 0.048 | **≥ 0.810 ± 0.020** |
| Post-shot PSxG AUC | 0.908 ± 0.017 | **≥ 0.910 ± 0.010** |
| Features | 17 pre + 3 post | **22 pre + 5 post + 5 sequence + 32 CNN embedding** |
| WC2026 forward projection | No | **Yes (FBref 2024-25 form scores)** |
| GK performance separation | No | **Yes (PSxG vs goals conceded)** |
| Shot placement visualisation | No | **Yes (goal-frame KDE per player)** |
| Per-shot SHAP on hover | No | **Yes (top-3 features shown in tooltip)** |
| Player fingerprint | No | **Yes (8-dim radar chart per player)** |

---

## Full deliverables

| File | Description |
|---|---|
| `raw_shots.parquet` | ~72,000 shots: Wyscout (70k) + StatsBomb (1.5k) |
| `shots_features.parquet` | 64 features total (tabular + sequence + CNN embeddings) |
| `xg_model_pre.joblib` | Pre-shot LightGBM (trained on 72k shots) |
| `xg_model_post.joblib` | Post-shot PSxG LightGBM |
| `spatial_cnn.pt` | PyTorch CNN spatial encoder weights |
| `ensemble_meta.joblib` | Stacking meta-learner |
| `model_evaluation.png` | Calibration + SHAP + residuals + group-CV comparison table |
| `shots_scored.parquet` | All shots with model_xg, psxg, finishing_quality, shap_top3 |
| `wc_player_form.csv` | FBref 2024-25 form scores mapped to WC2026 squads |
| `dashboards/<Country>.html` | Interactive Plotly: shot map + goal frame + radar + SHAP tooltips |
| `wc2026_overview.html` | Cross-nation table with form scores + GK performance |

---

## One-paragraph handoff

**The single first thing to do** is confirm Figshare download works: `requests.get("https://figshare.com/ndownloader/files/14464685", timeout=120)` — if that returns 200, the data problem is solved and you have 70k+ shots. Then: build the joint model (CNN + tabular) on StatsBomb freeze-frame shots, extract 32-dim CNN embeddings, concatenate with tabular features, train the LightGBM stack on all 72k shots (with CNN embeddings only for StatsBomb rows, zero-padded for Wyscout). For PSxG, add `end_y_goal`, `end_z_goal`, `end_corner_dist`, `shot_height` from StatsBomb's `shot.end_location` field. The two additions that unlock the most insight at zero extra modelling cost are goal-frame heatmaps (where shots actually landed — plot `end_y_goal` vs `end_z_goal` as a KDE on a goal-frame schematic) and per-shot SHAP on hover (pre-compute shap values, store top-3 contributors per shot as a string, surface in Plotly tooltip). Both take under 30 lines of code and make the dashboards genuinely useful to a scout or analyst rather than just a data scientist.
