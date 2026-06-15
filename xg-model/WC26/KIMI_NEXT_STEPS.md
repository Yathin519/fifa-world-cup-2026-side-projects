# Next Steps for Kimi: Penalty Shootout Predictor (post v2.6)

**Audience:** Kimi K2.6, same lead-engineer role as the v2.6 build.
**How to read this:** A directive, ordered. Do them top down. Each step says what "done" looks like so you don't move on while something is still half-built. Don't open these in parallel; the data steps change what the model can learn, and the model changes what the API returns.

---

## Where v2.6 actually landed

You shipped all five layers, the joint 24-class model, FastAPI with seven endpoints, and the "Reveal it" gate with per-match persistence. That's real. But your own assessment marked four things as weak or limited, and they're the same four that decide whether this is a predictor or a demo:

1. **Real data is 28 kicks.** Everything else is synthetic. The model is still mostly learning the generator.
2. **10.16% accuracy on 24 classes.** Above random, but barely useful, and the Brier of 0.054 looks good only because 24-class probabilities are spread thin.
3. **Calibration is fitted but never shown.** The reliability data sits in the bundle and no one can see it.
4. **"Deployed" means the frontend is up but the backend runs on localhost.** A visitor sees "API not running." That's not deployed.

The next phase closes those four. Nothing here is new architecture. It's making the architecture you built tell the truth.

---

## Step 1: Get real penalty data in volume

This is the one that matters. Until it's done, every metric below is provisional.

The StatsBomb API timed out during bulk extraction, so don't hit the live API in a loop. Clone the open-data repo once (`github.com/statsbomb/open-data`), read the JSON off disk, and filter for penalty events. That removes the timeout failure mode entirely. Pull every shootout in the open competitions, not just the four World Cup 2022 matches you got.

While you're in there, derive `placement_zone` from `end_location` for all of them, not the 7 of 28 you managed last time. The coordinate-to-zone mapping is already written; run it over every shot with an end location.

**Done when:** real kicks number in the hundreds, not the dozens; `source="real"` covers more than one tournament; and the metrics card reports real-only accuracy separately from the synthetic-blended number. If real-only is too small to evaluate, say so in the card rather than hiding it inside the blend.

---

## Step 2: Re-evaluate honestly on the bigger real set

Once real data is in volume, the tournament holdout becomes meaningful. Right now you hold out Copa America and Copa Libertadores, but those are largely synthetic, so the holdout tests the generator, not the model.

Rebuild the split so the held-out tournament is real. Report three numbers side by side: train accuracy, real-holdout accuracy, and the random baseline. If real-holdout collapses toward random, that's the honest result and it tells you the synthetic data was carrying the model. Better to know.

**Done when:** the metrics card shows real-holdout performance against a real baseline, and the README states plainly which number a reader should trust.

---

## Step 3: Simplify the target if 24 classes is too sparse

10% on 24 classes with a few hundred real kicks means most class cells are nearly empty. Two options, pick by data volume:

- Collapse placement from 8 zones to a 2x2 (left/right x high/low) plus center, so the joint target is more like 9 or 12 classes instead of 24. More samples per cell, more learnable structure.
- Or keep 24 but predict placement and dive with a shared backbone and two heads, so the sparse joint cells borrow strength from the marginals.

Whichever you choose, compare it head to head against the current 24-class model on the real holdout and keep the one that calibrates better, not the one with the higher raw accuracy.

**Done when:** there's a documented comparison between the new target shape and the v2.6 model, decided on calibration and real-holdout, with the loser archived not deleted.

---

## Step 4: Surface calibration instead of burying it

The isotonic calibrator and reliability data already exist in the bundle. Expose them.

Add the reliability curve points to the `/api/health` response or a new `/api/metrics` endpoint, and render the curve in the dashboard. A user should be able to look at the model and see whether a "70% to score" actually scores about 70% of the time. This is also the most honest thing the product can show, given the accuracy is modest. A calibrated model that knows it's uncertain beats a confident wrong one.

**Done when:** the dashboard has a reliability plot driven by live data, and the prediction bars visually reflect the uncertainty you already compute (wider or fainter when the ensemble disagrees).

---

## Step 5: Actually deploy the backend

The frontend at kimi.page is useless while the API is on localhost. Containerize the FastAPI app, load the model bundle at boot, and host it somewhere the frontend can reach. Point the frontend's API base URL at the hosted backend, not `localhost:8000`.

The bundle is 93MB, which is fine for a container image but check it loads inside your memory limit before assuming it deploys. If the host caps below that, prune the ensemble from five models to three and re-measure; the calibration usually survives.

**Done when:** opening the public URL with no local setup shows live predictions, and `/api/health` answers from the hosted backend.

---

## Step 6: Polish the things that are now worth polishing

Only after 1 through 5. These were Tier 3/4 in the original architecture and they're earned now, not before:

- "What if" controls: swap the fifth taker or the keeper and watch win probability move.
- Kick-by-kick momentum in the shootout sim, conditioning each kick on what already happened.
- Shareable match card that keeps the score gated behind "Reveal it" even when shared.

**Done when:** each is testable end to end against the hosted backend, and none of them re-expose a score that the reveal gate is supposed to hide.

---

## What not to do

- Don't re-architect. The five layers and the contracts are fine. The problem was never the structure.
- Don't chase accuracy by training on more synthetic data. That number is already inflated by it.
- Don't call it deployed until a stranger with no local setup can use it.
- Don't delete v2.6. Keep it in the registry so every claim about the new version is a comparison, not an assertion.

---

## One-line summary for each step

1. Real data in volume, from the cloned repo, not the live API.
2. Honest re-evaluation on a real holdout.
3. Simpler target if 24 classes is too sparse, decided on calibration.
4. Show the calibration curve in the UI.
5. Host the backend so the public frontend works.
6. Polish, once the above is real.
