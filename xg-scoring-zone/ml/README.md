# ML pipeline

Provider-abstracted ingestion, xG training, and export. Every stage is
competition-agnostic — adding a competition is a command, not a code change.

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt

python ingest.py     statsbomb "Premier League" "2015/2016"   # pull + normalise
python train.py      premier-league-2015-2016                 # train + evaluate
python export_app.py premier-league-2015-2016                 # write app JSON
```

## Provider abstraction

`providers.py` defines `FootballDataProvider` plus a capability model. Providers
differ enormously in depth, so callers declare what they need and fail loudly
rather than silently producing an empty heatmap:

```python
provider.require(Capability.SHOT_EVENTS, Capability.RESULTS)
```

| Capability | Meaning |
|---|---|
| `fixtures` / `results` | scheduled matches / final scores |
| `shot_events` | individual shots with pitch coordinates — required for heatmaps |
| `freeze_frames` | defender and keeper positions at the shot — required for the full feature set |
| `benchmark_xg` | the provider's own xG, used as an evaluation benchmark |
| `lineups`, `live` | squad lists, live updates |

Adding a paid provider means implementing this interface. `ingest.py`,
`train.py`, `export_app.py`, the schema, and the frontend do not change.

### Free-provider reality (verified 2026-07-18)

| Provider | Status |
|---|---|
| **StatsBomb Open Data** | Implemented. Deep event data, **historical only** — Premier League exists for 2015/16 and 2003/04, nothing current. |
| **API-Football** free tier | Not implemented. 100 requests/day; xG coverage is inconsistent and not a standard field. Viable for a daily fixtures/table refresh, not for event data. |
| **football-data.co.uk** | Not implemented. Unreachable from the build environment (connection reset via two independent clients). Results and odds only — no shot coordinates. |
| **Kaggle CSVs** | Deliberately excluded. Many Premier League datasets there are FBref/Understat scrapes redistributed without clear rights, and provenance can't be audited. |

Current-season Premier League event data is not available free from any source.

## Model

XGBoost, Platt-calibrated (5-fold, fitted on training data only), split by match
via `GroupShuffleSplit` so no match straddles train and test. Penalties are
excluded from training. Features: distance, angle, defenders in the shooting
cone, nearest-defender distance, goalkeeper distance, body part, play pattern,
under-pressure flag.

### Premier League 2015/16 — 9,817 shots, held-out test of 2,006 shots / 76 matches

| Model | AUC ↑ | Log loss ↓ | Brier ↓ | ECE ↓ |
|---|---|---|---|---|
| Distance-only baseline | 0.7145 | 0.2930 | 0.0830 | 0.0185 |
| **This model** | **0.7579** | **0.2839** | **0.0800** | **0.0118** |
| StatsBomb production xG | 0.7884 | 0.2651 | 0.0745 | 0.0102 |

The model beats the baseline on all four metrics, and its calibration error
(0.0118) is close to StatsBomb's own (0.0102). StatsBomb still leads overall,
which is expected — proprietary features and years of refinement.

For context, the earlier WC2022 model scored AUC 0.7017 with ECE 0.0670 on a
153-shot test set, and lost to the distance baseline on every calibration
metric. Eleven times the training data resolved that.

## Outputs

`data/<key>-shots.json`, `-matches.json`, `-meta.json`, `-shots-scored.json`,
`-model-metrics.json`, and app-ready JSON under
`app/src/data/competitions/<key>/`.

Not committed: `.cache/` (~1.1 GB of raw StatsBomb events, rebuilt on demand and
content-addressed) and `.venv/`.
