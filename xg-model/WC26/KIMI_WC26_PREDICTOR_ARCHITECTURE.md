# WC 2026 Match Outcome Predictor — Master Architecture & Build Prompt

**Target agent:** Kimi K2.6, acting as lead engineer.
**How to read this:** Part 1 is the design reference. Part 2 is the prompt you paste into the agent. Where it says "you," it means you, building the thing. Read Part 1 first. Part 2 is the execution contract.

---

## Part 1 — Architecture

### Start here: honest read on what was built

A working prediction pipeline already exists in this project folder. Here is what it actually did and where it fell short — don't repeat the gaps.

**What worked:**
- Pulled 49,445 real international match results from the `martj42/international_results` dataset on GitHub.
- Computed chronological Elo ratings from scratch — K=40, goal-difference multiplier, +100 rating-point home-pitch bonus — ensuring each training row uses only pre-match information (no leakage).
- Engineered five features per match: Elo differential, rolling 5-match form differential, goals-scored differential, goals-conceded differential, and a signed home-advantage flag (±1 for the three host nations on their own turf, 0 for neutrals).
- Trained a multinomial logistic regression on matches from June 2016 onward (~9,455 rows), chronological 80/20 split. Test accuracy 60.3% vs. 47.9% majority-class baseline. Log-loss 0.855.
- Predicted all 72 group-stage matches of the 2026 World Cup with full probability distributions.
- Handled the host-nation neutral-venue edge case with a signed rather than binary flag.

**Where it's thin — and why these matter:**

1. **Logistic regression on five features.** That's a decent starting point, but Elo + form explains most of the variance a linear boundary can find. The ceiling for this model class on this feature set is probably around 62%. There's real signal being left behind in more expressive features and a non-linear model.

2. **No shot/xG data.** Match-level results encode a team's ability + variance + luck. Expected goals from actual shot data encode ability more cleanly. The xG model work already started in this project folder (`xG_model_brief_for_Kimi.md`) should feed directly into this predictor. A team's rolling xG-for and xG-against in recent matches is a strictly better predictor than goals scored/conceded.

3. **No squad-level features.** Whether Mbappe or Harry Kane is injured wipes out more predictive power than any rolling average can recover. The 2026 roster lists, star-player availability, and key absences belong in the model. The xG work in this project already matched players to World Cup squads — that data should flow here.

4. **Group stage only.** The user asked for all World Cup 2026 matches. That's 104 — 72 group-stage plus 32 knockout. Knockout prediction requires simulating the group stage first, propagating probability distributions into the bracket, and predicting at each stage who advances.

5. **No tournament simulation.** You can ask "who wins Group A?" right now only by reading the strongest predicted outcomes. You cannot ask "given this probability distribution over outcomes, what are each team's championship odds?" That's a Monte Carlo sim on top of the match-level probabilities.

6. **No calibration check.** The model was never assessed for reliability — whether a 70% predicted win probability actually wins ~70% of the time. Log-loss and accuracy together tell you something but not this. Brier score and a calibration curve would.

7. **No web app.** The deliverable is a CSV and a Python script. A prediction system this structured deserves a real UI: group tables, probability bars, knockout bracket, team-by-team deep dives.

8. **No live updating.** The tournament started June 11. Group-stage results are coming in right now. The model should be able to ingest real results as they happen, update Elo ratings, recalculate qualification probabilities, and refresh the knockout picture.

---

### What you're building

A full-tournament prediction and simulation engine for the 2026 FIFA World Cup — group stage through final — that ingests live results as they happen, uses shot-quality (xG) features alongside Elo, and surfaces everything in a web app where you can browse group standings, knockout bracket odds, and per-team win paths.

Three audiences: a fan who wants to see who is likely to win their group and what the bracket looks like; an analyst who wants calibrated probability distributions and model internals; an engineer who wants a reproducible pipeline they can point at the next World Cup without changes.

---

### System shape

```
┌──────────────────────────────────────────────────────────────────────┐
│  L1  DATA                                                             │
│      martj42 match results (1872–present, auto-refreshed via GitHub   │
│      API).  StatsBomb / Understat xG data (the xG pipeline already   │
│      started in xG_model_brief_for_Kimi.md — reuse its output).      │
│      2026 squad lists + injury/availability feed (Wikipedia scrape,  │
│      update daily during tournament).                                 │
└──────────────────────────────▲───────────────────────────────────────┘
                               │
┌──────────────────────────────┴───────────────────────────────────────┐
│  L2  FEATURES                                                         │
│      Elo (chronological, K=40, goal-diff multiplier, home bonus).    │
│      Rolling xG-for, xG-against (last 10 matches, decay-weighted).   │
│      Recent form (pts/game last 5), goals scored/conceded.            │
│      Squad strength index (weighted by individual player ratings).    │
│      Key-player availability flag (top-5 players in / out).           │
│      Fatigue / fixture density over past 30 days.                     │
│      Head-to-head record (last 6 meetings).                           │
│      Venue/host flag (signed ±1 for WC26 host nations).              │
└──────────────────────────────▲───────────────────────────────────────┘
                               │
┌──────────────────────────────┴───────────────────────────────────────┐
│  L3  MODEL                                                            │
│      XGBoost (or LightGBM) classifier — 3-class multinomial.        │
│      Tournament-level holdout (never test on a tournament            │
│      partially in training). Calibrated (isotonic regression).       │
│      Brier + log-loss + calibration curve. Ensemble of 5 seeds for  │
│      uncertainty. Compared against logistic regression baseline.     │
└──────────────────────────────▲───────────────────────────────────────┘
                               │
┌──────────────────────────────┴───────────────────────────────────────┐
│  L4  SIMULATION ENGINE                                                │
│      Group-stage sim: for each of the 12 groups, run N=50,000 Monte  │
│      Carlo draws from the match-level probability distributions,     │
│      compute each team's expected points, goal differential,         │
│      advancement probability, group-winner probability.              │
│      Knockout sim: propagate the group advancement distributions     │
│      through the 32-team bracket round by round. Output per-team     │
│      win probabilities for every stage (R32 → final → champion).    │
└──────────────────────────────▲───────────────────────────────────────┘
                               │
┌──────────────────────────────┴───────────────────────────────────────┐
│  L5  SERVING                                                          │
│      FastAPI backend. Stateless. Model bundle loaded at boot.        │
│      Results cache refreshed when new match data lands.              │
│      Every response carries model_version + calibrated flag.        │
└──────────────────────────────▲───────────────────────────────────────┘
                               │
┌──────────────────────────────┴───────────────────────────────────────┐
│  L6  WEB APP                                                          │
│      React. Three views: Group Stage, Knockout Bracket, Team Deep    │
│      Dive. Live tournament mode: group tables show actual results    │
│      for played matches, probability bars for unplayed ones.         │
└──────────────────────────────────────────────────────────────────────┘
```

---

### Layer specs

#### L1 — Data

Three sources, each gets an adapter with a fixed output contract. Never mix in a metric without the source stamped.

**Match results** (`martj42/international_results`): download the CSV on first run, cache it, check the GitHub API for last-commit date on each run. If the tournament is in progress, pull daily. Each row: date, home_team, away_team, home_score, away_score, tournament, city, neutral.

**xG data** (StatsBomb Open + Understat via the xG pipeline in `xG_model_brief_for_Kimi.md`): this work already started. Re-use the adapter output. You need per-match rolling xG-for and xG-against per team: aggregate the shot-level xG data up to team-match level, compute rolling 10-match exponentially weighted means, and join onto the match results by team + approximate date. This is the single highest-value feature upgrade.

**Squad data** (Wikipedia `2026 FIFA World Cup squads`): scrape the squad tables at the start of the tournament, fuzzy-match player names to a player-ratings source (FIFA Ultimate Team ratings or Sofascore — use whichever is scrapable), compute a squad-strength index as the mean of the top-11 available players' ratings. Poll for injury updates daily during the tournament; flag a team as "missing key player" if any of their top 5 are ruled out.

Hard rule: if a source fails, the pipeline stops and says why. No silent synthetic fallback. A `--no-xg` flag may skip the xG features and fall back to goals-based proxies for development, but it stamps every artifact `NO_XG_DATA` and warns the user in the app.

#### L2 — Features

Build the feature store as a function `features(home_team, away_team, date) → dict`. All features are computed from data available before `date` — no leakage.

Features ordered by expected signal:

| Feature | Notes |
|---|---|
| `elo_diff` | Pre-match Elo difference. Chronological, K=40, GD multiplier, +100 home bonus for non-neutral |
| `xg_for_diff` | Rolling 10-match exp-weighted xG-for, home minus away |
| `xg_against_diff` | Rolling 10-match exp-weighted xG-against (lower is better) |
| `form_diff` | Pts/game last 5 matches, home minus away |
| `gs_diff` | Actual goals scored rolling 5, for baseline compatibility |
| `gc_diff` | Actual goals conceded rolling 5 |
| `squad_strength_diff` | Mean top-11 rating, home minus away. 0 if squad data unavailable |
| `key_player_out_h` | Binary: 1 if top-5 home player absent |
| `key_player_out_a` | Binary: 1 if top-5 away player absent |
| `h2h_wins_h` | Home wins in last 6 head-to-head meetings, fraction |
| `fatigue_diff` | Matches played by home team in past 30 days minus away team |
| `home_adv` | Signed ±1 for WC26 host nations at home venue, 0 neutral |
| `tournament_weight` | 1.0 for WC/Euros/CONMEBOL, 0.5 for qualifiers, 0.25 for friendlies — use as sample weight, not a feature |

Standardize all continuous features. Fit the scaler on the training set only, never on test or prediction data.

#### L3 — Model

Replace the logistic regression with **LightGBM** (or XGBoost — compare both). Three-class output: 0=home win, 1=draw, 2=away win.

Training rules that the existing model skipped:

- **Tournament holdout.** For each held-out fold, drop the entire tournament (e.g., all matches from one World Cup or Euros) from training and test on it. Report the mean and variance across folds. Random-row splits are wrong here.
- **Sample weighting.** Tournament matches should carry more weight than friendlies. Use `tournament_weight` from the feature table above as `sample_weight` in `fit()`.
- **Calibration.** Wrap the fitted model in `CalibratedClassifierCV(method='isotonic', cv='prefit')` on a validation fold. Report reliability curve, Brier score, and ECE before and after.
- **Ensemble.** Train 5 seeds, average probabilities. Return both the mean probability and the std across seeds as an uncertainty estimate on each prediction.
- **Evaluation headline.** Lead with Brier score and log-loss on the tournament holdout, not just accuracy. Accuracy on 3 noisy classes is a weak signal. The comparison that matters is: `this model's Brier` vs. `distance-only Elo model's Brier` vs. `always-predict-home-win baseline`.
- **Leakage check.** Assert that no match in the test set has a `date` earlier than the latest `date` in its training fold.

Export the trained bundle: weights, calibrator, scaler, feature schema (ordered list of feature names + expected dtypes), metrics card (source, date, row counts, Brier, log-loss, ECE, accuracy). Serialize with joblib. Generate a `model_version` string: `wc26-v{semver}-{sha8}`.

#### L4 — Simulation engine

This is what separates the deliverable from a "run predictions one at a time" script.

**Group stage simulation:**
```
for each of the 12 groups:
    for N = 50,000 Monte Carlo draws:
        for each of the 6 group matches:
            sample outcome from P(home_win, draw, away_win)
            update simulated points and goal_diff for both teams
        rank the 4 teams: top 2 advance, resolve ties by GD then goals then H2H
    aggregate over N draws:
        team.p_advance, team.p_group_winner, team.expected_points
```

**Knockout simulation:**
```
build a bracket where each slot holds a probability distribution over teams
for each round from R32 → R16 → QF → SF → Final:
    for each match:
        home_team = sample from home_slot distribution
        away_team = sample from away_slot distribution
        outcome = sample from P(home_win, draw, away_win)
            (draws go to extra time / penalties: treat as 50/50 between the two teams)
        propagate winning team to next round slot
aggregate: per-team probability of reaching each stage through the champion
```

Persist the simulation results. If any group-stage match has already been played, lock in its real result before sampling. This is how the app stays live during the tournament.

#### L5 — Serving

FastAPI. Pydantic models on every request and response. The model bundle loads once at boot. Stateless: each request is independent.

Endpoints:

| Method + Path | Returns |
|---|---|
| `GET /api/health` | status, model_version, dataset_date, calibrated flag |
| `GET /api/groups` | all 12 groups with current standings (real + simulated) |
| `GET /api/groups/{group}` | group detail: teams, match schedule, probabilities, real scores for played matches |
| `GET /api/match/{id}` | single match: probabilities, features used, uncertainty |
| `GET /api/knockout` | full bracket with per-team advancement probabilities at every round |
| `GET /api/team/{code}` | team deep dive: Elo history, recent form, xG trend, WC path probabilities |
| `POST /api/predict` | custom match prediction: body = {home, away, date, neutral} |
| `POST /api/update` | ingest a completed match result, re-run simulation, update cache |

Every prediction response includes `model_version`, `calibrated: true/false`, `uncertainty: {std}`.

#### L6 — Web app

React + Vite. Three main views. Keep it clean — probability bars are more honest than predicted-winner labels.

**Group stage view.** A card per group. Each card shows the current standings table (real points for played, expected points for unplayed), the six match tiles (played matches show actual score; unplayed show `P(H) / P(D) / P(A)` as color-coded bars), and each team's advancement probability and group-winner probability as a percentage. The most important insight visible at a glance: is this group a done deal or is it wide open?

**Knockout bracket view.** A proper bracket diagram. Each slot shows the most likely team to occupy it, with their probability as a fraction (e.g., "Brazil 38%"). As real matches complete, the bracket locks in. Clicking a slot shows the full distribution — all teams with a nonzero chance.

**Team deep dive view.** Search or pick any team. Shows: Elo rating over time (line chart), rolling xG-for and xG-against (area chart), remaining schedule with win probabilities, and championship probability trend since the draw.

**Live tournament mode.** A refresh indicator shows when data was last pulled. A "Mark result" control lets the user enter a just-finished score — the app calls `POST /api/update`, recalculates, and re-renders. This is how you use the app during the actual tournament.

---

### Files in this project — read before writing a line

The following files already exist and must be referenced, not recreated:

```
wc2026_predictor.py                  ← existing Python pipeline (logistic regression baseline)
wc2026_group_stage_predictions.csv  ← existing 72-match group-stage predictions (use as a sanity check)
wc2026_predictor_README.md          ← methodology summary, feature descriptions, model stats
xG_model_brief_for_Kimi.md          ← the xG pipeline spec (StatsBomb + Understat, 5 stages)
KIMI_K2_MASTER_ARCHITECTURE.md      ← xG model + World Cup scoring-zone app architecture
KIMI_K2.6_MASTER_ARCHITECTURE.md    ← penalty shootout predictor architecture (v2.6)
penalty-predictor/data/generate_dataset.py
penalty-predictor/models/train_models.py
penalty-predictor/backend/app.py
penalty-predictor/backend/requirements.txt
```

Elo computation in `wc2026_predictor.py` is correct — reuse the `compute_elo` function directly. The feature engineering scaffolding in `build_features()` is the right shape; extend it with xG features rather than rewriting from scratch. The 72-match fixture list in `GROUP_STAGE_FIXTURES` is the canonical schedule — do not alter it.

The xG adapter and squad-matching code described in `xG_model_brief_for_Kimi.md` and `KIMI_K2_MASTER_ARCHITECTURE.md` should be treated as a dependency. If that pipeline has already run and produced shot-level output, consume its checkpoint CSVs directly. If not, run it first.

---

### Massive improvements, prioritized

Do these in order. Stopping after Tier 1 is already a major upgrade over what exists.

**Tier 1 — changes that make the model real**

1. Add xG features (rolling xG-for / xG-against from the shot data pipeline). This is the single highest-leverage improvement. A team with strong Elo but collapsing xG numbers is a regression target that the goals-only model misses entirely.
2. Switch from logistic regression to LightGBM with tournament-level holdout and sample weighting. The existing model has a linear decision boundary on 5 features; the new one should handle non-linear interactions (e.g., high Elo + bad form is a different situation than high Elo + good form) and weight competitive matches more than friendlies.
3. Calibrate and report Brier score. The existing model has no reliability curve. Add one.

**Tier 2 — changes that make it a system**

4. Knockout-stage coverage. The 32 knockout matches are currently missing entirely. The sim engine in L4 is the mechanism.
5. Monte Carlo group simulation. "Brazil has a 94% chance of advancing" is a better product than "Brazil beat Morocco 45%/30%/25%."
6. Live tournament mode: ingest real results as they happen, lock them in, recalculate.

**Tier 3 — changes that make it a product**

7. Web app (the six endpoints + React UI). The CSV is not a product. A real app with group tables and a bracket that updates during the tournament is.
8. Squad strength + key-player availability features. This is where the squad-list scraping from the xG pipeline pays off.
9. Head-to-head feature. Historical context between specific pairs of nations carries signal the pooled-team stats miss.

**Tier 4 — nice to have**

10. Home-crowd attendance proxy (host-city games tend to have fuller, more lopsided crowds; encode expected match_day attendance or just distance from team's home base).
11. Confederation strength bias correction (CONMEBOL and UEFA matches may have different underlying Elo dynamics; a confederation-level intercept in the model helps).
12. Exportable report per team: a single-page PDF or HTML card showing the team's group situation, match probabilities, and paths to the final.

---

### Acceptance criteria

Done when:

- The model is evaluated on at least one full World Cup it never trained on, with Brier and log-loss reported alongside accuracy. The Brier beats the Elo-only logistic baseline.
- A reliability curve exists showing the model is calibrated.
- All 104 WC2026 matches (72 group + 32 knockout) have predictions with full probability distributions.
- Every team has a championship probability computed from the Monte Carlo sim.
- `POST /api/update` accepts a completed match result and correctly recalculates group standings and knockout odds.
- The web app renders correctly, shows group tables and bracket odds, and marks the difference between real (completed) and predicted (upcoming) matches visually.
- The whole thing runs from `make data && make train && make serve` from a clean clone.
- Every artifact carries a metadata sidecar stating source, row counts, date, and whether xG data was present.

---

## Part 2 — Master prompt for Kimi K2.6

*Paste everything below into the agent. It's written to be executed.*

---

You are rebuilding and massively extending the FIFA World Cup 2026 match outcome predictor that already exists in this project folder. Read the rules, then work stage by stage. After each stage, print what you produced, the data source, and the row counts.

**The project folder already contains:**
- `wc2026_predictor.py` — working logistic regression baseline. The `compute_elo()` function in it is correct; reuse it. The fixture list in `GROUP_STAGE_FIXTURES` is canonical; do not alter it.
- `wc2026_group_stage_predictions.csv` — 72-match group-stage predictions from the existing model (use as a sanity check: your upgraded model's group-stage predictions should be in the same neighborhood, not radically different, unless you have a principled reason).
- `xG_model_brief_for_Kimi.md` — detailed spec for the xG shot data pipeline (StatsBomb open data + Understat). Read it. Run it or consume its output.
- `KIMI_K2_MASTER_ARCHITECTURE.md` — architecture for the xG + World Cup scoring-zone web app. The squad-matching code described there should feed into this pipeline.
- `KIMI_K2.6_MASTER_ARCHITECTURE.md` — the penalty shootout predictor v2.6 architecture, which has a reveal-gate UI pattern you can reuse.

**Non-negotiable rules:**
- Never fabricate data. Every match in the training set must trace to a real event in a real source.
- Never report a metric you didn't compute on real data. If a data source is unreachable, STOP and report the error — do not silently fall back to invented numbers.
- Leakage is a disqualifying failure. Every training example must use only information available before the match date. Run an explicit leakage check.
- Reproducibility is a feature. Pin every dependency. Every stage must run from a single documented command. Use seed 42 everywhere.

**Stage 1 — Data.** Pull the martj42 international results CSV from GitHub. Cache it locally; check the last-commit date on each run and re-download only if it changed. Parse dates, drop rows with missing scores, sort chronologically. This is your core match table. Separately: consume the shot-level xG data from the xG pipeline (described in `xG_model_brief_for_Kimi.md`) — if the pipeline hasn't run yet, run Stage 1 of it first. Aggregate xG to team-match level: for each (team, match_date), compute xG_for = sum of xG on shots taken; xG_against = sum of xG on shots conceded. Join onto the match table.

**Stage 2 — Features.** Reuse the `compute_elo()` function from `wc2026_predictor.py` verbatim. Then extend `build_features()` to add: rolling 10-match exponentially-weighted xG_for differential, xG_against differential, and rolling 5-match goals-scored and goals-conceded differentials (preserve these for baseline comparison). Keep the signed home-advantage flag (±1 for WC26 host nations). Add head-to-head win fraction over last 6 meetings. Use tournament type as a sample weight (1.0 for World Cup / continental championship, 0.5 for qualifier, 0.25 for friendly) — sample weight, not a feature. Verify: no feature for a match dated D uses any information from matches dated ≥ D.

**Stage 3 — Model.** Train two models: (a) logistic regression using only the features in the existing `wc2026_predictor.py` — this is your baseline. (b) LightGBM with the full feature set, sample weights, and a tournament-level holdout: for each evaluation fold, drop one complete World Cup or continental championship from training and test on it. Report log-loss, Brier, ECE, and accuracy on each fold. Calibrate the LightGBM with isotonic regression on a dedicated validation fold. Train 5 seeds and ensemble. The headline metric is tournament-holdout Brier — beat the logistic baseline or explain why you can't. Plot a reliability curve comparing before/after calibration. Print a metrics card: source, training date range, row counts, tournament holdout results, calibration ECE. Save the model bundle (weights + calibrator + scaler + feature schema + metrics card) with version string `wc26-v2-{sha8}`.

**Stage 4 — Group-stage predictions.** For all 72 group-stage matches in `GROUP_STAGE_FIXTURES`, generate predictions with the calibrated LightGBM ensemble. For each match output: `p_home_win`, `p_draw`, `p_away_win`, `elo_diff`, `xg_diff`, `predicted_outcome`, `confidence`, `uncertainty` (std across the 5-seed ensemble). Save to `wc2026_group_stage_predictions_v2.csv`. Spot-check: compare this file's predicted_outcome column against the existing `wc2026_group_stage_predictions.csv` — flag any match where the two models disagree by more than 20pp in confidence and explain why.

**Stage 5 — Monte Carlo tournament simulation.** For the 12 groups, run N=50,000 draws: sample each of the 6 group matches from the match-level probability distribution, accumulate points, rank teams (points → GD → goals scored → H2H tiebreaker), record who advances. Output per-team: `p_advance`, `p_group_winner`, `expected_points`, `p_advance_as_runner_up`. Then simulate the knockout bracket from the advancement distributions: carry each round's probability distributions as input to the next, sample match outcomes (treat draws in knockout as a 50/50 coin flip between the two teams for advancement). Output per-team probabilities for R32, R16, QF, SF, Final, Champion. Save as `wc2026_tournament_sim.json` with metadata (model_version, n_draws, run_date). Print the top 10 teams by championship probability with their Elo ratings.

**Stage 6 — FastAPI backend.** Build a `backend/app.py` using FastAPI with Pydantic schemas. Load the model bundle and simulation results at startup. Implement these endpoints: `GET /api/health` (model_version, calibrated, dataset_date), `GET /api/groups` (all 12 groups with standings, probabilities, and real scores for any already-played matches), `GET /api/groups/{group}` (group detail), `GET /api/knockout` (full bracket with advancement probabilities per team per round), `GET /api/team/{code}` (team deep dive: Elo, xG trend, remaining schedule, championship probability), `POST /api/predict` (custom match: body = {home, away, date, neutral}), `POST /api/update` (ingest a completed result: re-run the sim, update the cache). Every response carries `model_version` and `calibrated` fields. Test every endpoint with sample inputs before moving on.

**Stage 7 — React web app.** Build a React + Vite frontend in `frontend/`. Three views: Group Stage (card per group showing standings, match probability bars for unplayed matches, and advancement percentages), Knockout Bracket (visual bracket with team name + probability per slot — clicking a slot shows the full distribution), Team Deep Dive (searchable by name; shows Elo chart, xG trend, remaining fixtures, path-to-final probabilities). Distinguish played matches (show actual score) from unplayed (show probability bars). A "Refresh" button hits `POST /api/update` with today's completed results from the martj42 feed and re-renders. Keep the UI honest: never show a single "predicted winner" label without the probability next to it — the uncertainty is the product.

**Stage 8 — Ship it.** Write a `Makefile` with `make data`, `make train`, `make serve`. Write a `Dockerfile` that builds an image serving both backend and frontend. Pin all Python dependencies in `requirements.txt`. Pin all JS dependencies in `package-lock.json`. Write a `README.md` that a stranger can follow from clone to running app: prerequisites, commands, expected output, how to update with live results during the tournament. The whole build from clean must be one documented sequence.

**Then propose (but do not implement):** head-to-head feature expansion using match context (competition stakes, venue, margin of last meeting), a squad strength index from scraped FIFA/Sofascore player ratings joined to the WC2026 squad lists, a per-player availability API that flags key absences and quantifies their impact on team Elo, and a live mode that polls the martj42 feed every 30 minutes during match days and auto-refreshes the app.

Print a final summary: every artifact produced, its source, its row count, its model version, and the command to reproduce it from scratch.
