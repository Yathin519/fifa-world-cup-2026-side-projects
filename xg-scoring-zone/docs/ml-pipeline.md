# ML Pipeline — ScoringZone xG Model

This documents the pipeline that produced every number shown in the app. All figures below were read from the pipeline's recorded outputs (`project-v2/`), not reconstructed from memory. Where something is unverified or lost, it says so.

## Provenance

| | |
|---|---|
| **Source** | [StatsBomb Open Data](https://github.com/statsbomb/open-data) — FIFA World Cup 2022 |
| **Traceability** | Every shot traces to a StatsBomb event UUID and match ID; pulls use SHA256 content-addressed caching and fail loudly on unreachable sources |
| **Coverage** | 40 of 64 matches (the incremental background pull was stopped for deployment), 877 shots (penalties excluded), 341 players, 32 nations |
| **Freeze frames** | 100% of shots carry defender + goalkeeper positions |
| **External benchmark** | StatsBomb's own xG, present on every shot |

## Pipeline

```mermaid
flowchart LR
    A["Data pull<br/>(cached, resumable)"] --> B["Feature engineering<br/>8 features from events + freeze frames"]
    B --> C["Match-level split<br/>GroupShuffleSplit by match_id"]
    C --> D["XGBoost training"]
    D --> E["Platt calibration<br/>(sigmoid, on validation split)"]
    E --> F["Evaluation<br/>vs StatsBomb xG + distance baseline"]
    F --> G["JSON export<br/>nations · zones · shots · matches · metadata"]
    G --> H["React app<br/>(static, precomputed)"]
```

## Features

Coordinates are converted from StatsBomb's 120×80 grid to metres (105×68), goal centre at the origin.

| Feature | Definition |
|---|---|
| `distance_to_goal` | Euclidean distance from shot to goal centre (m) |
| `shot_angle` | Angular width of the goal mouth from the shot (two-post atan2, radians) |
| `n_defenders_in_cone` | Defenders between shot and goal, from the freeze frame |
| `nearest_defender_dist` | Distance to the nearest defender (m) |
| `gk_distance_to_goal` | Goalkeeper distance from the goal line (m) |
| `body_part` | RightFoot / LeftFoot / Head / Other |
| `play_pattern` | RegularPlay / FromCorner / FromFreeKick / FromCounter / Other |
| `under_pressure` | StatsBomb's real event annotation — not a proxy |

**Penalties** are excluded from training and assigned a flat 0.76 xG (league-average conversion).

## Training

- **Model:** XGBoost classifier — `n_estimators=200, max_depth=3, learning_rate=0.08, subsample=0.8, colsample_bytree=0.8, min_child_weight=5`
- **Split:** match-level (`GroupShuffleSplit` by `match_id`) — 724 shots / 32 matches train, 153 shots / 8 matches test. No match straddles train and test.
- **Calibration:** Platt scaling fitted on a validation split.

## Evaluation

Computed on the 153-shot held-out test set:

| Metric | This model | StatsBomb xG | Distance-only baseline |
|---|---|---|---|
| ROC-AUC ↑ | **0.7017** | 0.7279 | 0.6569 |
| Log-loss ↓ | 0.3061 | 0.2227 | **0.2508** |
| Brier ↓ | 0.0780 | 0.0570 | **0.0654** |
| ECE (10 bins) ↓ | 0.0670 | 0.0384 | **0.0460** |

**Honest reading:** the model beats the distance-only baseline on *discrimination* (AUC +0.045) but loses to it on every *calibration* metric (log-loss, Brier, ECE). A logistic regression on one feature is inherently well-calibrated; Platt scaling fitted on a small validation split, evaluated on only 153 shots, is not. StatsBomb's proprietary model wins overall, as expected — more data, years of refinement, richer features. With the remaining 24 matches pulled (plus further competitions), these metrics would stabilise.

> Note: the pipeline's original summary claims the model beats the baseline "on AUC and Brier" — its own table contradicts the Brier half. The table is authoritative.

## Why app scores differ from official results

Match scores in the app are **reconstructed from shot events**: penalties and own goals are not open-play shots and are excluded. Verified examples:

| Match | Official | App | Explanation |
|---|---|---|---|
| Argentina – France (final) | 3–3 | 2–1 | Three penalties removed (Messi 23', Mbappé 80' & 118') |
| England – Iran | 6–2 | 6–1 | Taremi's penalty removed |
| Canada – Morocco | 1–2 | 0–2 | Aguerd's own goal removed |

This is deliberate and consistent with the xG focus — the app analyses open-play finishing.

## Lineage — three pipeline generations exist in this repo

| Line | Status | What it is |
|---|---|---|
| v1 (removed) | **Deprecated — synthetic** | Claimed 45k Understat shots; its summary listed fabricated players ("Thomas Benzema", "Heung-min Jesus"). None of its output feeds the app. Removed from the public repository on 2026-07-18 and archived privately. |
| `k26/`, `k4/` | Experimental side-lines | k26: LightGBM + isotonic on 1,535 shots (AUC 0.779 ± 0.019, 5-fold) with its own calibration/SHAP plots; k4: spatial-CNN experiments. **Their artifacts do not describe the shipped model.** |
| `project-v2/` | **Shipped** | The rebuild "using ONLY real data" documented on this page. Its `data/model_metadata.json` matches the app's `metadata.json` exactly. |

## Reproduction

```bash
cd project-v2
python src/pull_data.py        # StatsBomb pull with caching/checkpoints
```

Dependencies: `requests, pandas, numpy, scikit-learn, xgboost, matplotlib`.

**Known gap:** the training/evaluation script was not preserved in `project-v2/src/` (only the pull scripts survive). Recreating it as a committed, reproducible notebook — regenerating the calibration curve and SHAP analysis *for the shipped model* — is Stage 2 of the [roadmap](../app/README.md#roadmap).

## Current limitations

- Trained on the freely available StatsBomb Open Data subset only — 40 of 64 WC2022 matches; richer or newer competitions sit behind commercial licenses.
- The 153-shot test set makes every metric high-variance; treat the comparison table as indicative, not definitive.
- Calibration is the model's weak point: the distance-only baseline is better calibrated (log-loss, Brier, ECE); this model wins on discrimination (AUC) only.
- Penalties are excluded from training and from scoreline reconstruction (flat 0.76 override in aggregates); own goals never appear in shot data.
- This is a shot-quality model, not a possession-value model — no xThreat, no post-shot xG, no pass valuation.
- The training/evaluation script for the shipped model was not preserved; until Stage 2 recreates it as a committed notebook, the recorded metrics are reproducible in principle but not by a single command.

## Already-scaffolded extensions

The pull registry in `project-v2/src/` already defines StatsBomb competition/season IDs for FIFA World Cup 2018, UEFA Euro 2020/2024, Copa America 2024, six La Liga seasons, Ligue 1, and Premier League 2015/16 — the Stage 3 multi-competition expansion consumes these without new architecture. The v2 report also scopes future honest models: post-shot xG (end coordinates already in the data) and Bayesian shrinkage for player finishing skill.

## Attribution

Data from [StatsBomb Open Data](https://github.com/statsbomb/open-data), used under their open-data license terms. This project is not affiliated with StatsBomb.
