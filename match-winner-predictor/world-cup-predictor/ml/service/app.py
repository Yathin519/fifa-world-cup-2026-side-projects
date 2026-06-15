"""
FastAPI ML prediction service — port 3002.
Loaded by the TypeScript backend via HTTP.
"""
import json
import os
import pickle
import sys
import time
import warnings
warnings.filterwarnings("ignore")

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "models", "world_cup_predictor.pkl")
METRICS_PATH = os.path.join(BASE_DIR, "models", "model_metrics.json")
IMPORTANCE_PATH = os.path.join(BASE_DIR, "reports", "feature_importance.json")

app = FastAPI(title="World Cup Predictor ML Service", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── State ─────────────────────────────────────────────────────────────────────
_model = None
_features: list[str] = []
_metrics: dict = {}
_feature_importance: list[dict] = []
_loaded_at: float = 0.0
_model_version: str = "unknown"


def load_model(force: bool = False):
    global _model, _features, _metrics, _feature_importance, _loaded_at, _model_version
    if _model is not None and not force:
        return
    if not os.path.exists(MODEL_PATH):
        raise RuntimeError(f"Model not found at {MODEL_PATH}. Run train_model.py first.")
    with open(MODEL_PATH, "rb") as f:
        obj = pickle.load(f)
    _model = obj["model"]
    _features = obj["features"]
    _model_version = obj.get("version", "unknown")
    _loaded_at = time.time()

    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH) as f:
            _metrics = json.load(f)

    if os.path.exists(IMPORTANCE_PATH):
        with open(IMPORTANCE_PATH) as f:
            _feature_importance = json.load(f)

    print(f"[ML Service] Model {_model_version} loaded with {len(_features)} features", flush=True)


@app.on_event("startup")
def startup():
    try:
        load_model()
    except RuntimeError as e:
        print(f"[ML Service] WARNING: {e}", file=sys.stderr, flush=True)


# ── Schemas ───────────────────────────────────────────────────────────────────
class PredictRequest(BaseModel):
    homeTeam: str
    awayTeam: str
    # Rolling features — if not provided, defaults to league average
    home_avg_goals_for: float = 1.4
    home_avg_goals_against: float = 1.2
    home_avg_xg: float = 1.3
    home_avg_xga: float = 1.2
    home_avg_shots: float = 12.0
    home_avg_sot: float = 4.5
    home_avg_wins: float = 0.42
    home_avg_draws: float = 0.26
    home_avg_losses: float = 0.32
    home_goal_diff: float = 0.2
    home_form_score: float = 1.52
    away_avg_goals_for: float = 1.3
    away_avg_goals_against: float = 1.3
    away_avg_xg: float = 1.2
    away_avg_xga: float = 1.3
    away_avg_shots: float = 11.5
    away_avg_sot: float = 4.2
    away_avg_wins: float = 0.38
    away_avg_draws: float = 0.27
    away_avg_losses: float = 0.35
    away_goal_diff: float = 0.0
    away_form_score: float = 1.41
    xg_diff: float = 0.1
    goal_diff_diff: float = 0.2
    form_diff: float = 0.11
    shots_diff: float = 0.5
    defense_diff: float = 0.0


class PredictResponse(BaseModel):
    homeWin: float
    draw: float
    awayWin: float
    prediction: str
    confidence: float
    topFactors: list[dict]
    modelVersion: str


# ── Helpers ───────────────────────────────────────────────────────────────────
FEATURE_ORDER = [
    "home_avg_goals_for", "home_avg_goals_against",
    "home_avg_xg", "home_avg_xga",
    "home_avg_shots", "home_avg_sot",
    "home_avg_wins", "home_avg_draws", "home_avg_losses",
    "home_goal_diff", "home_form_score",
    "away_avg_goals_for", "away_avg_goals_against",
    "away_avg_xg", "away_avg_xga",
    "away_avg_shots", "away_avg_sot",
    "away_avg_wins", "away_avg_draws", "away_avg_losses",
    "away_goal_diff", "away_form_score",
    "xg_diff", "goal_diff_diff", "form_diff", "shots_diff", "defense_diff",
]

CLASS_NAMES = ["Home Win", "Draw", "Away Win"]

FEATURE_LABELS = {
    "home_avg_xg": "Home xG (attack quality)",
    "away_avg_xg": "Away xG (attack quality)",
    "home_avg_goals_for": "Home goals scored",
    "away_avg_goals_for": "Away goals scored",
    "home_avg_goals_against": "Home goals conceded",
    "away_avg_goals_against": "Away goals conceded",
    "home_form_score": "Home recent form",
    "away_form_score": "Away recent form",
    "home_goal_diff": "Home goal difference",
    "away_goal_diff": "Away goal difference",
    "xg_diff": "xG advantage (home − away)",
    "form_diff": "Form advantage (home − away)",
    "goal_diff_diff": "Goal diff advantage",
    "shots_diff": "Shots advantage",
    "defense_diff": "Defensive superiority",
}


def build_feature_vector(req: PredictRequest) -> np.ndarray:
    data = req.model_dump()
    vec = []
    for feat in FEATURE_ORDER:
        if feat in data:
            vec.append(float(data[feat]))
        elif feat in _features:
            vec.append(0.0)
    # Ensure length matches model
    if len(vec) != len(_features):
        # Pad/truncate to match model's expected features
        expected = len(_features)
        if len(vec) < expected:
            vec.extend([0.0] * (expected - len(vec)))
        else:
            vec = vec[:expected]
    return np.array(vec, dtype=np.float32).reshape(1, -1)


def get_top_factors(proba: np.ndarray) -> list[dict]:
    """Return top influencing factors based on feature importance + prediction."""
    pred_class = int(np.argmax(proba))
    top_features = _feature_importance[:5] if _feature_importance else []

    factors = []
    for f in top_features:
        feat = f["feature"]
        label = FEATURE_LABELS.get(feat, feat.replace("_", " ").title())
        factors.append({
            "feature": feat,
            "label": label,
            "importance": round(f["mean_abs_shap"], 4),
        })

    # If no feature importance loaded, use generic factors
    if not factors:
        factors = [
            {"feature": "xg_diff", "label": "xG advantage", "importance": 0.0},
            {"feature": "form_diff", "label": "Form advantage", "importance": 0.0},
            {"feature": "goal_diff_diff", "label": "Goal difference", "importance": 0.0},
        ]

    return factors


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": _model is not None,
        "model_version": _model_version,
        "features": len(_features),
    }


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not loaded. Run train_model.py first.")

    X = build_feature_vector(req)
    proba = _model.predict_proba(X)[0]  # [home_win, draw, away_win]

    pred_class = int(np.argmax(proba))
    confidence = float(proba[pred_class])

    return PredictResponse(
        homeWin=round(float(proba[0]), 4),
        draw=round(float(proba[1]), 4),
        awayWin=round(float(proba[2]), 4),
        prediction=CLASS_NAMES[pred_class],
        confidence=round(confidence, 4),
        topFactors=get_top_factors(proba),
        modelVersion=_model_version,
    )


@app.get("/metrics")
def metrics():
    return _metrics if _metrics else {"error": "metrics not loaded"}


@app.post("/reload")
def reload():
    load_model(force=True)
    return {"status": "reloaded", "version": _model_version}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("ML_PORT", 3002))
    uvicorn.run(app, host="0.0.0.0", port=port)
