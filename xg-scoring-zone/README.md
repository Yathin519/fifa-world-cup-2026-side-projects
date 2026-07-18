# xG ScoringZone

Expected-goals (xG) analytics for the FIFA World Cup 2022, built on real [StatsBomb Open Data](https://github.com/statsbomb/open-data) — 877 shots, 40 matches, 32 nations, and a custom XGBoost xG model evaluated honestly against StatsBomb's own.

**Start here → [app/README.md](app/README.md)** — the full project readme with features, model evaluation, architecture, and roadmap.

| Folder | What it is |
|---|---|
| [`app/`](app/) | The React dashboard (Vite + TypeScript). Fully static — all analytics precomputed. |
| [`docs/ml-pipeline.md`](docs/ml-pipeline.md) | How the xG model was built, evaluated, and calibrated — with honest limitations. |
| [`project-v2/`](project-v2/) | The data pipeline that produced the shipped dataset (StatsBomb pull, features, model metadata). |
| [`backend/`](backend/) | Optional API layer (Express + Supabase). Not required — the app runs fully static. |
| `k26/`, `k4/`, `k4_site/` | Earlier modelling experiments (LightGBM, spatial CNN). **Not** the shipped model. |

> Match scores shown in the app are reconstructed from shot events — penalties and own goals excluded. Explained in the [pipeline doc](docs/ml-pipeline.md#why-app-scores-differ-from-official-results).
