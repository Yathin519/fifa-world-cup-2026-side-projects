# ScoringZone ⚽

**Advanced football finishing analytics, built on real StatsBomb event data.**

Which World Cup teams score more than their chances deserve? Where on the pitch do they over- and under-perform — and what should a coach do about it? ScoringZone answers this with a custom Expected Goals (xG) model and zone-level residual analysis.

> 🔗 **Live demo:** _Vercel deploy in progress — URL landing here shortly_

---

## Real data, real model

| | |
|---|---|
| **Data source** | [StatsBomb Open Data](https://github.com/statsbomb/open-data) — FIFA World Cup 2022 |
| **Scale** | 877 shots (penalties excluded) · 40 matches · 32 nations · 341 players |
| **Model** | XGBoost xG classifier, 8 event-level features |
| **Validation** | Match-level train/test split · Platt-scaling calibration |

Every number in the UI is computed from event-level match data. No synthetic statistics.

### Model evaluation — honest comparison vs. StatsBomb's production xG

| Model | AUC ↑ | Log loss ↓ | Brier ↓ | ECE ↓ |
|---|---|---|---|---|
| Distance-only baseline | 0.657 | 0.251 | 0.065 | 0.046 |
| **This project (XGBoost + Platt)** | **0.702** | 0.306 | 0.078 | 0.067 |
| StatsBomb production model | 0.728 | 0.223 | 0.057 | 0.038 |

An open-features model landing within 0.026 AUC of StatsBomb's production xG.
Features: shot distance & angle, defenders in the shooting cone, nearest-defender distance, goalkeeper positioning, body part, play pattern, under-pressure flag. Penalties overridden at 0.76 (league-average conversion).

The simple baseline is better *calibrated* (it wins on log-loss/Brier/ECE); this model's edge is *discrimination* (AUC). Full honest analysis, lineage, and reproduction notes: **[docs/ml-pipeline.md](../docs/ml-pipeline.md)**.

## Features

- **Zone heatmap** — 18-zone pitch grid; green = scoring above xG, red = below
- **Auto-generated insights** — rule-based strengths, weaknesses, and tactical recommendations derived from zone residuals
- **Form trends** — goals vs. xG across each team's last 5 matches
- **Team comparison** — side-by-side heatmaps with head-to-head analysis
- **Scout report export** — downloadable `.txt` report per nation
- **Shot maps** — per-player shot placement for each team's top shooters
- **Spoiler-free mode** — hides scores for viewers still catching up on matches

## Screenshots

<!-- TODO after deploy: dashboard, compare page, scout report -->
_Coming with the live deployment._

## Architecture

```mermaid
flowchart LR
    A["StatsBomb Open Data<br/>(event-level JSON)"] --> B["Python pipeline<br/>feature engineering · XGBoost · calibration"]
    B --> C["Precomputed JSON<br/>nations · zones · shots · matches · metadata"]
    C --> D["React SPA<br/>Vite · TypeScript · Tailwind · Recharts"]
    D --> E["Static deploy<br/>(Vercel)"]
```

All analytics are precomputed offline; the site ships as a fully static SPA — fast, free to host, nothing to break at runtime.

**Stack:** React 19 · TypeScript · Vite 7 · Tailwind CSS · Recharts · React Router

## Honest limitations

- A 40-match tournament is a **small sample** — zone residuals are descriptive (what happened), not predictive (what will happen).
- Match scores are **reconstructed from shot events** — penalties and own goals are excluded, so the final shows 2–1 rather than the official 3–3. Deliberate, and documented in the [pipeline doc](../docs/ml-pipeline.md).
- Insights are **deterministic rules over real numbers**, not an LLM. AI explanations arrive in a later stage, and they will be evidence-grounded when they do.
- The **training pipeline lives outside this repo** today; publishing it — data pull, features, model, evaluation notebook with calibration curve and SHAP analysis — is Stage 2.
- **One competition** today. The roadmap fixes that.

## Roadmap

- [x] **Stage 0** — Ship: static SPA deployed, honest README
- [ ] **Stage 1** — Database + API, with `competition_id` / `season_id` baked into the schema from day one
- [ ] **Stage 2** — Publish the full training pipeline: data pull → features → model → evaluation notebook (calibration curve, SHAP, feature importance)
- [ ] **Stage 3** — More competitions with real event data (Euros, Women's World Cup, La Liga) + competition selector
- [ ] **Stage 4** — Evidence-grounded AI explanations; live data where legally and practically feasible

**Guiding principle:** future-proof what is expensive to retrofit (schema keys, stable IDs, provider abstraction); build features only when real data exists to power them.

## Glossary

- **xG (Expected Goals)** — the probability a shot becomes a goal, judged from the situation (distance, angle, pressure, …) rather than the outcome.
- **Residual (Goals − xG)** — finishing efficiency. Positive means a team scores chances the model expects to be missed; negative means chances are being wasted.
- **ECE (Expected Calibration Error)** — how much the model's predicted probabilities can be trusted at face value.

## Run locally

```bash
git clone https://github.com/Yathin519/xg-scoring-zone.git
cd xg-scoring-zone
npm install
npm run dev      # http://localhost:3000
npm run build    # production build → dist/
```

## Data attribution

Match and event data from [StatsBomb Open Data](https://github.com/statsbomb/open-data), used under their open-data license. This project is not affiliated with StatsBomb.
