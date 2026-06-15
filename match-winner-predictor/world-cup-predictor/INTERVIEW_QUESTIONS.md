# Interview Questions & Answers

## ML Design

**Q: How did you prevent data leakage in your feature engineering?**

Features are built with `shift(1).rolling(10).mean()` — the shift pushes each team's results one position forward before the rolling window, so match N's features only include matches 1 through N-1. The dataset is also sorted chronologically before feature computation, and no match-day statistics (shots, xG) are used from the match being predicted.

**Q: Why XGBoost for this problem?**

Football is a low-signal domain — 53% accuracy on a 3-class problem is meaningful. XGBoost handles tabular data well, doesn't need feature scaling, handles missing values natively, and gives feature importance + SHAP compatibility. Neural networks would overfit on 3,694 rows.

**Q: What do your model metrics mean?**

- **Accuracy 53.3% vs baseline 44.5%**: The model beats the "always predict Home Win" baseline by 8.8 points on 3-class prediction.
- **Log loss 0.979 vs random 1.099**: Better-calibrated probabilities than random guessing.
- **Brier score 0.192**: Mean squared error of predicted probabilities; lower than the random 0.444 benchmark.

**Q: How would you improve the model?**

1. More data: only 300 matches had xG (API rate limit). Full xG coverage would improve the most predictive features.
2. Head-to-head features: historical H2H record, venue advantage.
3. Player-level features: squad strength, injury list, lineup quality.
4. Ensemble: combine XGBoost with a Poisson regression (Dixon-Coles) for calibrated probability output.

## System Design

**Q: Walk me through the prediction state machine.**

`DRAFT` → user can edit score. `LOCKED` → set by auto-cron at kickoff, no edits. `REVEALED` → user triggers reveal after match finishes (requires FINISHED match status), SHA256 hash verified. `SCORED` → points calculated (10/7/5/0). The SHA256 hash is computed at DRAFT time from `userId + matchId + homeGoals + awayGoals + secret`, stored in DB, and re-verified at reveal time to prove the prediction wasn't changed.

**Q: How does authentication work?**

JWT tokens issued at login. The middleware checks `req.cookies?.token` first (httpOnly cookie, XSS-safe), then `Authorization: Bearer <token>` header (for API clients, scripts, mobile). No session state server-side — stateless JWT with a 7-day expiry.

**Q: How does the ML service integrate with the backend?**

The TypeScript backend calls the Python FastAPI service via HTTP on port 3002 using Node's built-in `http` module (no heavy dependency). The backend exposes `/ml/predict`, `/ml/metrics`, `/ml/health` which proxy to the Python service. If the ML service is down, the backend returns 503 and the frontend silently hides the ML card.

**Q: How do you handle the ML service being unavailable?**

The `mlPredictionService.ts` wraps HTTP calls with a 5s timeout and catches `ECONNREFUSED`. The backend route returns `503 ML service unavailable`. The frontend `MLPredictionCard` component catches errors and returns `null` (renders nothing) rather than showing an error to users.

## Trade-offs

**Q: Why not use a third-party API for match data instead of StatBomb?**

StatBomb open data is free and high-quality (event-level data, xG, etc.). Paid APIs like Opta cost thousands/month. The trade-off: StatBomb open data has a limited match set and no live updates. For a production system you'd use a commercial football data API.

**Q: Why Python for ML instead of TensorFlow.js or ONNX in Node?**

Python has a far richer ML ecosystem (sklearn, XGBoost, SHAP, statsbombpy). ONNX would work for inference but not training/SHAP. The service boundary is clean: Python owns ML, TypeScript owns the application. The HTTP interface means either side can be replaced independently.
