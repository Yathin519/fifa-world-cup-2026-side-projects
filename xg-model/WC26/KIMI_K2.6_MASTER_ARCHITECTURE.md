# Penalty Shootout Predictor: Master Architecture (v2.6)

**Audience:** Kimi K2.6, acting as lead engineer.
**How to read this:** Everything below is a build directive. Where it says "you," it means you, the model doing the build. Follow the build order at the end. Don't skip the critique section; it's the reason for half the decisions here.

---

## 0. Mission in one paragraph

We predict what happens on a single penalty kick, and by extension how a full shootout plays out. Inputs are the shooter, the keeper, and the situation (tournament, round, scoreline, sudden death or not). Outputs are a probability distribution over where the ball goes, a distribution over which way the keeper dives, and the combined chance the kick is scored. v1 of this already exists and works end to end. Your job is to rebuild it as a clean, layered system, fix the things v1 got wrong, and add a feature that hides match scores until the user asks to see them.

---

## 1. Honest read on v1 (don't repeat these)

v1 shipped: a synthetic data generator, two LightGBM models, a Flask API with five endpoints, and a React dashboard deployed at kimi.page. It runs. But the numbers tell you where it's thin:

- **The placement model scored ~20% accuracy on 8 classes.** Random is 12.5%. So it learned almost nothing the situation features couldn't already give it. Log-loss 2.20 confirms it.
- **The dive model hit ~54% on 3 classes.** Better, but a keeper guessing "stay center less, pick a side" gets close to that on its own.
- **All of it trained on synthetic data.** This is the real problem. A model trained on data from a rules-based generator can only ever recover the generator's rules. The accuracy ceiling isn't a modeling failure, it's baked in the moment you decide the ground truth is fake. Every "the model learned X" claim in v1 is circular.
- **Two separate models, combined by a double sum over an empirical lookup table.** That's a reasonable hack, but it treats placement and dive as independent given features, which they aren't. Keepers read shooters. Shooters counter-read keepers.
- **No calibration check, no uncertainty, no held-out tournament.** Accuracy and log-loss on a random split tell you very little when the rows are generated, not observed.

Keep what worked: the layered separation (data → models → API → UI), the fixed seed for reproducibility, LightGBM as the right tool for tabular structured data, and the clean five-endpoint API surface. Throw out the assumption that synthetic data is good enough to call this a predictor.

---

## 2. Target architecture

Five layers. Each one owns its contracts and can be rebuilt without touching the others.

```
┌─────────────────────────────────────────────────────────────┐
│  L5  PRESENTATION                                             │
│      React dashboard. Player/keeper pickers, situation        │
│      presets, probability charts. Owns the REVEAL gate (§4).  │
└───────────────▲───────────────────────────────────────────────┘
                │ REST / JSON
┌───────────────┴───────────────────────────────────────────────┐
│  L4  SERVING                                                   │
│      FastAPI (replaces Flask). Stateless. Loads model bundle   │
│      at boot, validates inputs with Pydantic, returns          │
│      distributions + a model_version stamp on every response.  │
└───────────────▲───────────────────────────────────────────────┘
                │ in-process call / model registry
┌───────────────┴───────────────────────────────────────────────┐
│  L3  INFERENCE                                                 │
│      One joint model over (placement, dive, outcome) instead   │
│      of two siblings glued by a lookup table. Calibrated.      │
│      Emits per-prediction uncertainty.                         │
└───────────────▲───────────────────────────────────────────────┘
                │ training artifacts (versioned)
┌───────────────┴───────────────────────────────────────────────┐
│  L2  FEATURE + TRAINING                                        │
│      Feature store: shooter form, keeper tendencies, fatigue,  │
│      kick index within shootout, pressure. Training pipeline   │
│      with tournament-level holdout and calibration.            │
└───────────────▲───────────────────────────────────────────────┘
                │ ingestion
┌───────────────┴───────────────────────────────────────────────┐
│  L1  DATA                                                      │
│      Real event data where it exists; synthetic only as a      │
│      clearly-labeled fallback. Same schema either way.         │
└─────────────────────────────────────────────────────────────┘
```

The contract between layers is the thing to protect. L2 publishes a versioned feature schema. L3 publishes a model bundle (weights, encoders, calibration map, feature schema hash, metrics card). L4 never computes features itself; it asks L3. L5 never assumes a probability is calibrated; it reads the `model_version` and `calibrated` flags off the response.

---

## 3. Component specs

### L1: Data

The single biggest upgrade you can make. In priority order:

1. **Real penalty data.** StatsBomb open data has shot/freeze-frame data including penalties for several competitions. Scrape or ingest what's legally available. This alone moves the project from "toy" to "defensible."
2. **If real data is unavailable for a slice, generate synthetic but stamp every row** with `source = synthetic` and never mix the two in a metric without saying so. Calibrate the generator against published conversion rates (~75–78% in major tournaments, natural-side bias, keeper wrong-way dives common under pressure) and treat those rates as the only thing the synthetic data is allowed to claim.
3. **One schema for both sources.** A row is one kick: shooter_id, keeper_id, foot, tournament, round, kick_index (1..N within the shootout), score_state, sudden_death (bool), placement_zone (8), keeper_dive (3), outcome (scored/saved/missed).

### L2: Features + training

Features v1 never had, that actually carry signal:

- **Shooter history:** career conversion rate, conversion under sudden death, preferred zone given foot.
- **Keeper history:** save rate, dive-direction bias, how often they wait vs. commit early.
- **Matchup memory:** has this shooter faced this keeper before, and what happened.
- **Fatigue and order:** kick index, minutes played before the shootout, whether the shooter is a designated taker or a tail-ender forced into it.
- **Pressure as a real variable**, not a preset multiplier: must-score, must-save, dead-rubber, first kick.

Training rules: split by tournament, not by row, so you never test on a shootout you partially trained on. Report calibration (reliability curve, Brier score) alongside accuracy. Accuracy on 8 noisy classes is close to meaningless on its own; a well-calibrated 30% can be more useful than a miscalibrated 45%.

### L3: Inference

Move from two independent models to **one joint model**. Options, pick based on data volume:

- Low data: a single multiclass model over the 24 (placement × dive) combinations, with outcome derived deterministically from whether dive matches placement side.
- More data: a small sequence model over the shootout, so each kick's prediction conditions on what already happened in this shootout (momentum, keeper adjustments).

Every prediction returns: placement distribution, dive distribution, scoring probability, **and** an uncertainty estimate (e.g., spread across an ensemble or quantiles). The serving layer needs this to drive the reveal UI honestly.

### L4: Serving

Replace Flask with **FastAPI** for typed request/response and free OpenAPI docs. Keep the five-endpoint shape, add versioning:

- `GET /api/players`, `GET /api/keepers`, `GET /api/situations`: reference data.
- `POST /api/predict`: returns placement dist, dive dist, scoring prob, uncertainty, `model_version`, `calibrated`.
- `GET /api/health`: status, dataset stats, loaded model version.
- New: `POST /api/shootout`: simulate a full shootout kick by kick, returns the running state **and a per-match `match_id`** so the frontend can gate reveal per match (see §4).

Stateless, model bundle loaded once at boot. No feature computation in the API; that lives in L3's bundle.

### L5: Presentation

React dashboard, same pickers and charts as v1, plus the reveal gate below.

---

## 4. Required feature: scores hidden until "Reveal"

This is a hard requirement, not a nice-to-have. The user wants to predict a match without the result spoiling itself.

**Behavior:**

- When a match (a full shootout) is predicted or simulated, the UI shows everything *except* the final score and the per-kick outcomes. Placement and dive distributions, player names, the situation, the probability bars: all visible. The actual scoreline and whether each kick went in: hidden behind a blur or a placeholder.
- Each match card carries its own **"Reveal it"** button. Pressing it uncovers the score for that match only. Other matches stay hidden.
- Reveal state is **per match**, keyed by `match_id`, and persists across reloads (store it in `localStorage`, keyed by match). A revealed match stays revealed; a hidden one stays hidden until pressed.
- Optional but recommended: a "Hide again" toggle so a user can re-cover a match, and a "Reveal all" for when they're done predicting.

**Implementation notes for you:**

- The `POST /api/shootout` response should always include the real outcome; the gate is purely a frontend concern. Don't try to enforce secrecy server-side, that just complicates replays.
- Don't render the score into the DOM and hide it with `display:none` if you care about a user not peeking via devtools. If that matters, fetch the score lazily only when Reveal is pressed (a separate `GET /api/shootout/{match_id}/result`). If it doesn't matter, a CSS blur is fine and simpler. State which one you chose and why.
- The reveal control must be obvious and labeled exactly **"Reveal it"** per the user's wording.

---

## 5. Massive improvements, prioritized

Ordered by payoff per unit effort. Do them top down.

**Tier 1: changes that make it real**

1. Ingest real penalty data (StatsBomb open or similar). Without this, nothing else matters.
2. Split by tournament and report calibration + Brier, not just accuracy.
3. Per-match reveal gate (§4).

**Tier 2: changes that make it trustworthy**

4. Joint placement/dive/outcome model replacing the two-model lookup hack.
5. Per-prediction uncertainty surfaced in the API and shown in the UI (wider bars = less confidence).
6. FastAPI + Pydantic validation + `model_version` on every response.
7. Real shooter/keeper history features.

**Tier 3: changes that make it a product**

8. Full-shootout simulator with kick-by-kick momentum (the sequence model).
9. "What if" controls: swap the fifth taker, change the keeper, watch the win probability move.
10. Model registry + a metrics card per version so you can compare v2.6 against v1 honestly.
11. Caching of reference data and predictions; the API is stateless so this is cheap.

**Tier 4: polish**

12. Reliability/calibration plot in the dashboard so a user can see the model is honest.
13. Export a match prediction as a shareable card (with the score still gated).

---

## 6. Build order

Don't parallelize blindly the way v1 did, where the frontend changes failed to persist and had to be rebuilt. Build the contracts first, then fan out.

1. Lock the L1 schema and the L4 API contract (request/response shapes, including `match_id` and the result endpoint). Write these down before any code.
2. Ingest real data into the schema. Fall back to labeled synthetic only for slices with no real data.
3. Train the joint model with tournament holdout. Produce a metrics card. If calibration is bad, fix it before moving on.
4. Stand up FastAPI against the model bundle. Test every endpoint.
5. Build the React dashboard last, against the now-stable API. Implement the reveal gate with per-match `localStorage` state.
6. End-to-end test, then deploy.

---

## 7. Acceptance criteria

You're done when:

- Every metric in the README says whether it came from real or synthetic data.
- The model is evaluated on a tournament it never saw in training, with a calibration curve and Brier score reported.
- `POST /api/predict` and `POST /api/shootout` return a `model_version` and an uncertainty estimate.
- Each match card hides its score until its **"Reveal it"** button is pressed, the state is per match, and it survives a page reload.
- The whole pipeline runs from a clean checkout with a documented command sequence and a fixed seed.

---

## 8. Reproducibility

Keep v1's fixed seed (42) across data, training, and any sampling. Pin dependencies. The build should be one command per layer, documented in the README, runnable from scratch.
