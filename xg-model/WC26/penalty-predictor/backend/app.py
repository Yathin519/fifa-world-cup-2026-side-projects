"""
Flask API for the Penalty Shootout Predictor.

Endpoints
---------
GET  /api/players          -> list of kicker names + preferred foot
GET  /api/keepers          -> list of keeper names
GET  /api/situations       -> dropdown options (tournament, round, pressure presets)
POST /api/predict          -> given {player, keeper, tournament, round,
                                      is_sudden_death, pressure_index,
                                      score_diff_before_kick, kick_number}
                              returns:
                                - placement prediction (zone probabilities)
                                - keeper dive prediction (direction probabilities)
                                - combined probability the penalty is scored

Run:
    pip install -r requirements.txt
    python app.py
Then the API listens on http://localhost:5000
"""

import os
import numpy as np
import pandas as pd
import joblib
from flask import Flask, jsonify, request
from flask_cors import CORS

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "models")
DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "penalty_shootouts.csv")

app = Flask(__name__)
CORS(app)

# ---------------------------------------------------------------------------
# Load artifacts once at startup
# ---------------------------------------------------------------------------
placement_model = joblib.load(os.path.join(MODEL_DIR, "placement_model.joblib"))
dive_model = joblib.load(os.path.join(MODEL_DIR, "dive_model.joblib"))
encoders = joblib.load(os.path.join(MODEL_DIR, "encoders.joblib"))
extra = joblib.load(os.path.join(MODEL_DIR, "matchup_stats.joblib"))
matchup_stats = extra["matchup_stats"]
overall_score_rate = extra["overall_score_rate"]
placement_features = extra["placement_features"]
dive_features = extra["dive_features"]

raw = pd.read_csv(DATA_PATH)

ZONE_TO_HEIGHT = {
    z: ("Low" if z.startswith("Low") else "Mid" if z.startswith("Mid") else "High")
    for z in encoders["placement_zone"].classes_
}
ZONE_TO_SIDE = {
    z: ("Left" if z.endswith("Left") else "Right" if z.endswith("Right") else "Center")
    for z in encoders["placement_zone"].classes_
}


def encode(col, value):
    le = encoders[col]
    if value not in le.classes_:
        # Unseen category -> fall back to the most frequent class for that column
        value = raw[col].mode().iloc[0]
    return int(le.transform([value])[0])


def player_lookup(name):
    row = raw.loc[raw.player == name].iloc[0]
    return row["preferred_foot"], ("Right" if row["preferred_foot"] == "Right" else "Left")


def dive_matches(side, dive_label):
    dive_side = dive_label.replace("Dive ", "").replace("Stay ", "")
    return (dive_side == side) or (dive_label == "Stay Center" and side == "Center")


def score_rate_for(height, matched):
    row = matchup_stats[(matchup_stats.placement_height == height) & (matchup_stats.dive_matches == matched)]
    if len(row):
        return float(row.iloc[0]["score_rate"])
    return overall_score_rate


@app.get("/api/players")
def players():
    out = (
        raw[["player", "preferred_foot"]]
        .drop_duplicates()
        .sort_values("player")
        .to_dict(orient="records")
    )
    return jsonify(out)


@app.get("/api/keepers")
def keepers():
    out = sorted(raw["keeper"].unique().tolist())
    return jsonify(out)


@app.get("/api/situations")
def situations():
    return jsonify({
        "tournaments": sorted(raw["tournament"].unique().tolist()),
        "rounds": sorted(raw["round"].unique().tolist(), key=lambda r: ["Round of 16", "Quarter-final", "Semi-final", "Final"].index(r)),
        "pressure_presets": [
            {"label": "Early kick, calm scoreline", "is_sudden_death": False, "pressure_index": 0.15, "score_diff_before_kick": 0, "kick_number": 1},
            {"label": "Mid shootout, level scores", "is_sudden_death": False, "pressure_index": 0.45, "score_diff_before_kick": 0, "kick_number": 4},
            {"label": "Must-score to stay alive", "is_sudden_death": False, "pressure_index": 0.7, "score_diff_before_kick": -1, "kick_number": 5},
            {"label": "Sudden death", "is_sudden_death": True, "pressure_index": 0.9, "score_diff_before_kick": 0, "kick_number": 7},
        ],
    })


@app.post("/api/predict")
def predict():
    body = request.get_json(force=True) or {}

    player = body.get("player")
    keeper = body.get("keeper")
    tournament = body.get("tournament", raw["tournament"].mode().iloc[0])
    round_ = body.get("round", raw["round"].mode().iloc[0])
    is_sudden_death = bool(body.get("is_sudden_death", False))
    pressure_index = float(body.get("pressure_index", 0.3))
    score_diff_before_kick = int(body.get("score_diff_before_kick", 0))
    kick_number = int(body.get("kick_number", 1))

    if player is None or keeper is None:
        return jsonify({"error": "Both 'player' and 'keeper' are required."}), 400
    if player not in raw["player"].unique():
        return jsonify({"error": f"Unknown player '{player}'."}), 404
    if keeper not in raw["keeper"].unique():
        return jsonify({"error": f"Unknown keeper '{keeper}'."}), 404

    preferred_foot, natural_side = player_lookup(player)

    common = {
        "player_enc": encode("player", player),
        "preferred_foot_enc": encode("preferred_foot", preferred_foot),
        "natural_side_enc": encode("natural_side", natural_side),
        "keeper_enc": encode("keeper", keeper),
        "tournament_enc": encode("tournament", tournament),
        "round_enc": encode("round", round_),
        "is_sudden_death": int(is_sudden_death),
        "pressure_index": pressure_index,
        "score_diff_before_kick": score_diff_before_kick,
        "kick_number": kick_number,
    }

    placement_row = pd.DataFrame([{k: common[k] for k in placement_features}])
    dive_row = pd.DataFrame([{k: common[k] for k in dive_features}])

    placement_proba = placement_model.predict_proba(placement_row)[0]
    dive_proba = dive_model.predict_proba(dive_row)[0]

    placement_classes = encoders["placement_zone"].inverse_transform(np.arange(len(placement_proba)))
    dive_classes = encoders["keeper_dive"].inverse_transform(np.arange(len(dive_proba)))

    placement_ranked = sorted(zip(placement_classes, placement_proba), key=lambda kv: -kv[1])
    dive_ranked = sorted(zip(dive_classes, dive_proba), key=lambda kv: -kv[1])

    top_zone, top_zone_p = placement_ranked[0]
    top_dive, top_dive_p = dive_ranked[0]

    # Combined scoring probability:
    #   sum over placement zones z, dive directions d of
    #     P(player picks z) * P(keeper dives d) * P(scored | height(z), dive matches z)
    p_score = 0.0
    for zone, p_zone in zip(placement_classes, placement_proba):
        height = ZONE_TO_HEIGHT[zone]
        side = ZONE_TO_SIDE[zone]
        for dive, p_dive in zip(dive_classes, dive_proba):
            matched = dive_matches(side, dive)
            p_score += p_zone * p_dive * score_rate_for(height, matched)

    return jsonify({
        "input": {
            "player": player, "preferred_foot": preferred_foot, "natural_side": natural_side,
            "keeper": keeper, "tournament": tournament, "round": round_,
            "is_sudden_death": is_sudden_death, "pressure_index": pressure_index,
            "score_diff_before_kick": score_diff_before_kick, "kick_number": kick_number,
        },
        "placement_prediction": {
            "top_choice": top_zone,
            "top_probability": round(float(top_zone_p), 4),
            "distribution": [{"zone": z, "probability": round(float(p), 4)} for z, p in placement_ranked],
        },
        "dive_prediction": {
            "top_choice": top_dive,
            "top_probability": round(float(top_dive_p), 4),
            "distribution": [{"direction": d, "probability": round(float(p), 4)} for d, p in dive_ranked],
        },
        "scoring_probability": round(float(p_score), 4),
        "baseline_score_rate": round(overall_score_rate, 4),
    })


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "kicks_loaded": int(len(raw))})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
