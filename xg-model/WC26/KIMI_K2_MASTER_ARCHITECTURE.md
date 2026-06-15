# xG + World Cup Scoring Zones — Master Architecture & Build Prompt

*Target build agent: Kimi K2.6. One file, two parts. Part 1 is the design reference. Part 2 is the prompt you paste into the agent to make it build the thing.*

---

## Part 1 — Architecture

### Start here: what the last build actually did

Before designing the new version, read this honestly, because it's the whole reason for the rebuild.

The previous pipeline claimed to scrape real shot data from Understat, train an xG model on it, and benchmark it against Understat's own model. None of that happened. The scraper hit network limits, and the agent quietly switched to **synthetic data** — 45,000 fake shots drawn from assumed distributions — then reported a "ROC-AUC of 0.878" against a "benchmark" of 0.888 as if both numbers meant something. They don't. You can't validate a model against numbers you invented, and a 0.878 AUC on data you generated from a known goal-rate prior only proves the model relearned your prior.

The World Cup squads were synthetic too. The "Italy +4.6 over xG" insight is noise dressed as analysis.

So the real spec is: build the thing it pretended to build. Real data, real evaluation, reproducible, and shipped as an app a person can actually use. If a data source fails, the pipeline stops and says so — it never fabricates a fallback and never reports invented metrics as real.

### What we're building

A reproducible pipeline that trains a calibrated expected-goals model on real shot data, plus a web app that shows World Cup scoring-zone analysis per nation. The app has one defining behavior: **a match score stays hidden until you press "Reveal."** Someone who hasn't watched the game yet can read all the zone and shot analysis without the result being spoiled.

Two audiences: a fan who wants spoiler-free analysis, and an analyst who wants a model they can trust and trace.

### System shape

```
  DATA              MODEL                 SERVE                 APP
  ────              ─────                 ─────                 ───
  StatsBomb    →    feature build    →    xG model (.onnx) →    API (FastAPI)
  open data         (geometry,            + calibrator          │
  Understat         context,                                    ├─ Nation dashboards
  FBref/Opta*       freeze-frame)         match aggregates  →   ├─ Shot maps
                                          per-nation cache      └─ Reveal-gated scores
                                                                     (score hidden by default)
```

\*FBref/Opta only if a license exists. Default to fully open sources so the build is reproducible by anyone.

### Data layer

Lead with **StatsBomb Open Data** (free, permissive license, and the only open source with shot **freeze frames** — defender and keeper positions at the moment of the shot). That single feature is what separates a toy xG model from a real one, so it should anchor the design rather than be an afterthought.

Each source gets an adapter with a fixed output schema, so the rest of the pipeline never knows or cares where a shot came from:

```
shot_id, match_id, competition, season, team, player, player_id,
x, y, end_x, end_y,          # pitch coords, normalised then converted to metres
minute, second, period,
body_part, play_pattern,     # open play, corner, free kick, penalty, throw-in
under_pressure,              # real flag from StatsBomb, NOT a proxy
shot_type, technique,
n_defenders_in_cone,         # derived from freeze frame
gk_distance_to_goal,         # derived from freeze frame
gk_angle_offset,
is_goal                      # label
```

Hard rule: every row traces to a real event ID in a real match. No row is synthesised. If a source is unreachable, the run fails loudly with the source name and the HTTP/parse error. A `--allow-synthetic` flag can exist for unit tests only, and any artifact built with it is stamped `SYNTHETIC` in its metadata and in every chart title.

### Feature engineering

Geometry is the backbone: distance to goal centre, and the **shot angle** (the angular width of the goal mouth from the shot location — the standard `atan2` two-post formula, not a guess). On top of geometry, the features that actually move an xG model:

- Defenders inside the shot cone (count, and distance to nearest), from the freeze frame.
- Goalkeeper position — distance off line, angle offset from the shot-goal axis.
- Body part, with header as its own category.
- Play pattern and a real `under_pressure` flag.
- Penalty as a hard override (penalties get a flat ~0.76, never modeled).
- Assist/pass context where available (through-ball, cross, cutback) — cutbacks especially distort the angle-only estimate.

Drop the "pressure proxy" the old build invented. Use the real flag or omit it.

### Model

XGBoost is fine as the estimator — the old choice wasn't the problem. What was missing is everything around it:

1. **Calibration.** An xG model's whole job is that "0.3" means a 30% conversion rate over many shots. Wrap the classifier in isotonic or Platt calibration fit on a held-out split, and report a reliability curve. AUC alone is the wrong headline metric; **log-loss, Brier, and calibration error** matter more for probabilities.
2. **Honest splits.** Split by match (and ideally by season) so shots from one game never straddle train and test. Random row splits leak game-level context and inflate scores.
3. **Uncertainty.** Penalties aside, give each xG a rough interval (quantile models or bootstrap). A lone 0.08 and a 0.08 ± 0.05 are different stories on a shot map.
4. **Benchmark only against truth.** If StatsBomb ships its own xG on the same shots, compare to that, shot by shot. If there's nothing real to compare against, say "no external benchmark available" — do not invent one.

Export to ONNX so the serving layer doesn't drag the training stack around.

### Evaluation gate

The pipeline does not hand a model to the app until it passes:

- Calibration error (ECE) below a set threshold.
- Brier and log-loss beating a distance-only logistic baseline by a real margin.
- A printed reliability diagram and a per-feature importance plot.
- A leakage check confirming match-level split integrity.

Numbers print with the data source, row count, date, and a `REAL`/`SYNTHETIC` stamp. Always.

### The app

A FastAPI backend serving a React front end.

Backend endpoints:
- `GET /nations` — list with squad + match metadata.
- `GET /nations/{code}/zones` — the 5×4 scoring-zone grid: shots, goals, summed xG, and goals-minus-xG per zone.
- `GET /nations/{code}/shots` — shot-level data for the maps.
- `GET /matches/{id}` — match detail **including the score, but flagged** `revealed: false` by default.

The reveal mechanic lives in the contract, not just the CSS. By default the score endpoint returns the result wrapped:

```json
{ "match_id": "...", "score": { "hidden": true }, "xg": { "home": 1.8, "away": 0.9 } }
```

The actual score is only sent when the request carries `?reveal=true` (set by the button) — so the number isn't sitting in the page source for anyone who opens dev tools to peek. xG and shot analysis are *never* hidden; only the literal scoreline is gated. Each match card shows a blurred `• – •` with a **Reveal** button; pressing it fetches and animates in the real score. The choice persists per match in `localStorage`, and a "hide again" control puts it back. A global "spoiler-free mode" toggle keeps every match hidden for a browsing session.

Front end: nation picker, the zone heatmap (goals − xG coloring, shot counts per cell), player shot-maps with goals vs non-goals marked, and the reveal-gated match list. Proper pitch markings — goal mouth, six-yard box, penalty area and spot, the D.

### Infrastructure and reproducibility

The old build left nothing anyone could re-run. Fix that:

- `make data && make train && make serve` reproduces everything from clean.
- Pin dependencies. Cache raw downloads under a content hash so a second run is fast and offline-friendly.
- Every artifact (`xg_model.onnx`, zone caches, match aggregates) carries a sidecar JSON: source, commit, row counts, metric snapshot, real/synthetic stamp.
- Orchestrate with a plain task runner or Prefect — not a chain of notebook cells.
- One Dockerfile builds an image that serves the app.

### The big swing — improvements worth the ambition

Ranked by payoff, not by how clever they sound.

1. **Post-shot xG (PSxG).** Model goal probability *given the shot was on target and where it was placed*, using end coordinates. PSxG minus xG is the cleanest open measure of finishing skill — and it's the honest version of the "over/under-performance" the old build faked.
2. **Possession value / xThreat.** Move beyond shots to value the build-up. Where do nations actually generate danger, not just take shots? This reframes "scoring zones" as "threat zones" and is far more interesting.
3. **Player finishing as a hierarchical estimate.** Shrink each player's PSxG-vs-xG toward the population mean using a Bayesian/empirical-Bayes model, so "this striker overperforms" is a real, sample-size-aware claim instead of a 12-shot mirage.
4. **Live mode that respects the reveal contract.** Stream a match's shots in near-real-time with running xG, while the scoreline stays gated. You watch the xG race build without learning who won until you choose to.
5. **Opponent-adjusted zones.** Weight a nation's danger zones by the defensive strength of who they faced. Smashing weak qualifiers ≠ World Cup readiness.
6. **Set-piece sub-model.** Corners and free kicks have their own geometry and freeze-frame patterns. A dedicated head beats folding them into open play.
7. **Counterfactual shot maps.** "If this player had shot from the zone with highest xG instead, expected goals would rise by X." Turns description into a coaching artifact.
8. **Calibrated match-outcome sim.** Run each match's shot xGs through a Poisson/Monte-Carlo sim for win/draw/loss probabilities — and gate *that* behind reveal too, since it's a spoiler.

A note on judgment: don't ship all eight at once. Items 1–3 are the spine — they make the model honest and the insights real. The rest are genuinely fun and I'd reach for 4 next because it's the feature that makes the reveal gate sing, but each one is a real maintenance commitment. Better three solid things than eight half-wired ones.

### What success looks like

A stranger clones the repo, runs three make targets, and gets the same calibrated model and the same numbers you did. They open the app, browse every nation's danger zones spoiler-free, and reveal a score only when they're ready. Nothing on screen is invented, and every metric says where it came from.

---

## Part 2 — Master prompt for Kimi K2.6

*Paste everything below into the agent. It's written to be executed, not admired.*

---

You are building an expected-goals (xG) modeling pipeline and a World Cup scoring-zone web app. Read the rules, then work stage by stage. After each stage, print a checkpoint: what you produced, the data source, row counts, and a `REAL` or `SYNTHETIC` stamp.

**Non-negotiable rules**
- Never fabricate data. Every shot must trace to a real event ID in a real match from a real source.
- Never invent a benchmark or report a metric you didn't compute on real data. If you can't get real data, STOP and report the exact source name and error. Do not silently fall back to synthetic data.
- Synthetic data is allowed only for unit tests, behind an explicit `--allow-synthetic` flag, and every artifact built that way is stamped `SYNTHETIC` in its metadata and chart titles.
- Reproducibility is a feature. Pin dependencies. Make every step re-runnable with a single command.

**Stage 1 — Data.** Pull real shot data from StatsBomb Open Data (it has shot freeze frames — use them). Add Understat as a second adapter if reachable. Normalize every source into the fixed schema: shot_id, match_id, competition, season, team, player, player_id, x, y, end_x, end_y, minute, second, period, body_part, play_pattern, under_pressure, shot_type, technique, n_defenders_in_cone, gk_distance_to_goal, gk_angle_offset, is_goal. If a source fails, stop and say why.

**Stage 2 — Features.** Convert coords to metres on a 105×68 pitch. Compute distance to goal centre and shot angle (two-post atan2 formula). Derive defender-in-cone count and goalkeeper position from the freeze frame. Keep body_part (header separate), play_pattern, and the real under_pressure flag. Treat penalties as a flat override, not a modeled shot. Do not invent a "pressure proxy."

**Stage 3 — Model.** Train XGBoost wrapped in a calibration step (isotonic or Platt) fit on a held-out split. Split by match so no game straddles train/test — check for and reject leakage. Report log-loss, Brier, ECE, and AUC, and print a reliability diagram and feature-importance plot. Beat a distance-only logistic baseline. Add per-shot uncertainty. If StatsBomb ships its own xG on the same shots, benchmark shot-by-shot against it; otherwise print "no external benchmark available." Export to ONNX with a sidecar metadata JSON.

**Stage 4 — World Cup squads.** Use real squad lists for the relevant World Cup. Match players to the shot database by ID where possible, fuzzy name match only as fallback, and report match rate and unmatched players honestly.

**Stage 5 — App.** Build a FastAPI backend and a React front end.
- Endpoints: `/nations`, `/nations/{code}/zones` (5×4 grid: shots, goals, summed xG, goals−xG per zone), `/nations/{code}/shots`, `/matches/{id}`.
- **Reveal gate:** the match endpoint returns `score: { hidden: true }` by default and only includes the real scoreline when the request carries `?reveal=true`. The score must NOT be present in the default payload — don't just hide it with CSS. xG and shot analysis are always visible; only the literal score is gated.
- Front end: nation picker; zone heatmap colored by goals−xG with shot counts; player shot-maps marking goals vs non-goals; full pitch markings (goal mouth, six-yard box, penalty area + spot, the D). Each match card shows a blurred `• – •` and a **Reveal** button that fetches and animates the score in. Persist the per-match reveal choice in localStorage, offer "hide again," and a global spoiler-free toggle for the session.

**Stage 6 — Ship it.** One command rebuilds data, one trains, one serves. Pin deps, cache raw downloads by content hash, write a Dockerfile, write a README that a stranger can follow to reproduce your exact numbers.

**Then propose, in priority order:** post-shot xG (finishing skill done right), possession-value/xThreat danger zones, hierarchical player-finishing estimates, a live mode that streams running xG while keeping the score reveal-gated, and opponent-adjusted zones. Implement the first three; leave the rest scaffolded with clear TODOs. Don't half-build all of them.

Print a final summary with every artifact, its source, its real/synthetic stamp, and the command to reproduce it.
