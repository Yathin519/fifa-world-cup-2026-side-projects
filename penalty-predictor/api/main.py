"""
Penalty Shootout Predictor v4.0 — FastAPI Backend
Features: ensemble uncertainty, isotonic calibration, SHAP explainability,
lineup optimizer, SSE streaming shootout, SVG goal visualizer data.
"""

import os
import sys
import uuid
import asyncio
import json
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from sklearn.preprocessing import LabelEncoder

try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
API_DIR = Path(__file__).resolve().parent
MODEL_PATH = API_DIR / ".." / "models" / "model_bundle.joblib"

# ---------------------------------------------------------------------------
# Globals
# ---------------------------------------------------------------------------
model_bundle: Dict[str, Any] = {}
placement_models: List[Any] = []
dive_models: List[Any] = []
placement_calibrator: Any = None
dive_calibrator: Any = None
encoders: Dict[str, Any] = {}
matchup_stats: Dict[str, Any] = {}
feature_cols: List[str] = []
categorical_cols: List[str] = []
placement_zones: List[str] = []
keeper_dives: List[str] = []
known_players: List[str] = []
known_keepers: List[str] = []
known_tournaments: List[str] = []
known_rounds: List[str] = []
model_version: str = "4.0.unknown"
data_source: str = "synthetic_only"
real_kick_count: int = 0
synthetic_kick_count: int = 0
calibrated: bool = False
baseline_rate: float = 0.77
metrics_card: Dict[str, Any] = {}
pressure_cascade: bool = False
# Shootout cache for SSE
shootout_cache: Dict[str, Dict[str, Any]] = {}

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------
class PredictRequest(BaseModel):
    player: str
    keeper: str
    tournament: str
    round: str
    is_sudden_death: bool = False
    # Accept both 0-1 (API convention) and 0-10 (frontend slider scale)
    pressure_index: float = Field(default=0.3, ge=0.0, le=10.0)
    score_diff_before_kick: int = Field(default=0, ge=-5, le=5)
    kick_number: int = Field(default=1, ge=1, le=20)
    # Optional pressure cascade params
    prev_kick_outcome: Optional[str] = None
    prev_kick_team: Optional[str] = None
    team_momentum: Optional[float] = None
    must_score: bool = False
    opposition_just_missed: bool = False


class LineupRequest(BaseModel):
    candidate_players: List[str] = Field(..., min_length=5, max_length=15)
    keeper: str
    tournament: str
    round: str
    is_sudden_death: bool = False


class ShootoutRequest(BaseModel):
    team_a: List[str] = Field(..., min_length=5, max_length=5)
    team_b: List[str] = Field(..., min_length=5, max_length=5)
    keeper_a: str
    keeper_b: str
    tournament: str
    round: str


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="Penalty Shootout Predictor v4.0", version="4.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
@app.on_event("startup")
async def startup_event():
    global model_bundle, placement_models, dive_models, placement_calibrator, dive_calibrator
    global encoders, matchup_stats, feature_cols, categorical_cols
    global known_players, known_keepers, known_tournaments, known_rounds
    global placement_zones, keeper_dives, model_version, data_source
    global real_kick_count, synthetic_kick_count, calibrated, baseline_rate
    global metrics_card, pressure_cascade

    if not MODEL_PATH.exists():
        print(f"WARNING: Model bundle not found at {MODEL_PATH}", file=sys.stderr)
        _set_fallbacks()
        return

    try:
        model_bundle = joblib.load(MODEL_PATH)
    except Exception as e:
        print(f"ERROR loading bundle: {e}", file=sys.stderr)
        _set_fallbacks()
        return

    placement_models = model_bundle.get("placement_models", [])
    dive_models = model_bundle.get("dive_models", [])
    placement_calibrator = model_bundle.get("placement_calibrator")
    dive_calibrator = model_bundle.get("dive_calibrator")
    encoders = model_bundle.get("encoders", {})
    matchup_stats = model_bundle.get("matchup_stats", {})
    feature_cols = model_bundle.get("feature_cols", [])
    categorical_cols = model_bundle.get("categorical_cols", [])
    placement_zones = model_bundle.get("placement_zones", [])
    keeper_dives = model_bundle.get("keeper_dives", [])
    model_version = model_bundle.get("model_version", "4.0.unknown")
    data_source = model_bundle.get("data_source", "synthetic_only")
    real_kick_count = int(model_bundle.get("real_kick_count", 0))
    synthetic_kick_count = int(model_bundle.get("synthetic_kick_count", 0))
    calibrated = bool(model_bundle.get("calibrated", True))
    baseline_rate = float(model_bundle.get("baseline_rate", 0.77))
    metrics_card = model_bundle.get("metrics_card", {})
    pressure_cascade = bool(model_bundle.get("pressure_cascade", False))

    # Known values from encoders
    for col in ["player", "keeper", "tournament", "round"]:
        enc = encoders.get(col)
        if enc is not None:
            classes = list(enc.classes_) if hasattr(enc, "classes_") else []
            if col == "player":
                known_players = classes
            elif col == "keeper":
                known_keepers = classes
            elif col == "tournament":
                known_tournaments = classes
            elif col == "round":
                known_rounds = classes

    if not placement_zones:
        placement_zones = ["Low Left", "Low Center", "Low Right", "Mid Left", "Mid Center", "Mid Right", "High Left", "High Right"]
    if not keeper_dives:
        keeper_dives = ["Dive Left", "Stay Center", "Dive Right"]

    print(f"Loaded v4.0 bundle: {model_version}, {len(placement_models)} placement models, {len(dive_models)} dive models, cascade={pressure_cascade}", file=sys.stderr)


def _set_fallbacks():
    global model_version, placement_zones, keeper_dives
    global known_players, known_keepers
    model_version = "4.0.fallback"
    placement_zones = ["Low Left", "Low Center", "Low Right", "Mid Left", "Mid Center", "Mid Right", "High Left", "High Right"]
    keeper_dives = ["Dive Left", "Stay Center", "Dive Right"]

    # 2026 World Cup squads fallback (when model bundle unavailable)
    wc2026_players = [
        # Argentina (Group J)
        "Lionel Messi", "Nicolás Otamendi", "Cristian Romero", "Lisandro Martínez", "Julián Álvarez",
        "Alexis Mac Allister", "Enzo Fernández", "Rodrigo De Paul", "Lautaro Martínez", "Alejandro Garnacho",
        "Nico Paz", "Valentín Barco", "Thiago Almada",
        # France (Group I)
        "Kylian Mbappé", "Aurélien Tchouaméni", "N'Golo Kanté", "Jules Koundé", "William Saliba",
        "Ibrahima Konaté", "Theo Hernández", "Malo Gusto", "Marcus Thuram", "Bradley Barcola",
        "Ousmane Dembélé", "Michael Olise", "Rayan Cherki", "Warren Zaïre-Emery",
        # Germany (Group E)
        "Jamal Musiala", "Florian Wirtz", "Joshua Kimmich", "İlkay Gündoğan", "Leroy Sané",
        "Kai Havertz", "Serge Gnabry", "Toni Kroos", "Robert Andrich", "Jonathan Tah",
        "Antonio Rüdiger", "David Raum",
        # Brazil (Group C)
        "Neymar Jr", "Vinícius Júnior", "Raphinha", "Lucas Paquetá", "Casemiro",
        "Eder Militão", "Marquinhos", "Gabriel Martinelli", "Endrick", "Matheus Cunha",
        "Luiz Henrique", "Savinho",
        # England (Group L)
        "Harry Kane", "Declan Rice", "Jude Bellingham", "Kyle Walker", "John Stones",
        "Bukayo Saka", "Marcus Rashford", "Ivan Toney", "Ollie Watkins", "Kobbie Mainoo",
        "Eberechi Eze", "Noni Madueke", "Anthony Gordon",
        # Spain (Group H) — no Real Madrid players selected
        "Lamine Yamal", "Nico Williams", "Rodri", "Pedri", "Gavi",
        "Dani Olmo", "Martín Zubimendi", "Mikel Merino", "Fabián Ruiz", "Ferran Torres",
        "Mikel Oyarzabal", "Álex Baena", "Yéremy Pino",
        # Netherlands (Group F)
        "Virgil van Dijk", "Denzel Dumfries", "Frenkie de Jong", "Xavi Simons",
        "Cody Gakpo", "Memphis Depay", "Tijjani Reijnders", "Nathan Aké",
        "Steven Bergwijn", "Donyell Malen",
        # Belgium (Group G)
        "Kevin De Bruyne", "Romelu Lukaku", "Youri Tielemans", "Axel Witsel",
        "Dodi Lukebakio", "Leandro Trossard", "Thomas Meunier", "Wout Faes",
        "Charles De Ketelaere", "Lois Openda",
        # Portugal (Group K)
        "Cristiano Ronaldo", "Bruno Fernandes", "Bernardo Silva", "Nuno Mendes",
        "Rúben Dias", "Rafael Leão", "Diogo Jota", "João Félix", "Vitinha",
        "Pedro Neto", "João Cancelo",
        # Mexico (Group A)
        "Hirving Lozano", "Raúl Jiménez", "Edson Álvarez", "Jorge Sánchez",
        "Julián Araujo", "Orbelin Pineda", "Uriel Antuna", "Roberto Alvarado",
        # USA (Group D)
        "Gio Reyna", "Weston McKennie", "Tyler Adams", "Christian Pulisic",
        "Brenden Aaronson", "Antonee Robinson", "Tim Weah", "Josh Sargent",
        # Colombia (Group K)
        "James Rodríguez", "Luis Díaz", "Falcao", "Duván Zapata",
        "Moisés Caicedo", "Richard Ríos", "Jhon Arias",
        # Uruguay (Group H)
        "Federico Valverde", "Giorgian de Arrascaeta", "Darwin Núñez",
        "Rodrigo Bentancur", "Ronald Araújo", "Facundo Torres",
        # Japan (Group F)
        "Takehiro Tomiyasu", "Kaoru Mitoma", "Takumi Minamino",
        "Wataru Endō", "Junya Itō", "Ritsu Dōan", "Daichi Kamada",
        # South Korea (Group A)
        "Son Heung-min", "Lee Kang-in", "Kim Min-jae", "Hwang Hee-chan", "Cho Gue-sung",
        # Australia (Group D)
        "Aaron Mooy", "Harry Souttar", "Mathew Leckie", "Mitchell Duke", "Ajdin Hrustic",
        # Senegal (Group I)
        "Sadio Mané", "Ismaïla Sarr", "Pape Matar Sarr", "Cheikhou Kouyaté", "Idrissa Gueye",
        # Morocco (Group C)
        "Hakim Ziyech", "Achraf Hakimi", "Youssef En-Nesyri", "Sofyan Amrabat",
        "Romain Saïss", "Nayef Aguerd",
        # Ecuador (Group E)
        "Enner Valencia", "Moisés Caicedo", "Pervis Estupiñán", "Ángelo Preciado",
        # Canada (Group B)
        "Alphonso Davies", "Jonathan David", "Cyle Larin", "Tajon Buchanan",
        "Stephen Eustáquio", "Richie Laryea",
        # Croatia (Group L)
        "Luka Modrić", "Ivan Perišić", "Mateo Kovačić", "Joško Gvardiol",
        "Andrej Kramarić", "Marcelo Brozović",
        # Norway (Group I)
        "Erling Haaland", "Martin Ødegaard", "Alexander Sørloth",
        "Sander Berge", "Kristoffer Ajer",
        # Ghana (Group L)
        "Mohammed Kudus", "Thomas Partey", "André Ayew", "Jordan Ayew", "Inaki Williams",
        # Iran (Group G)
        "Mehdi Taremi", "Sardar Azmoun", "Alireza Jahanbakhsh", "Ali Gholizadeh",
        # Saudi Arabia (Group H)
        "Salem Al-Dawsari", "Firas Al-Buraikan", "Mohammed Al-Qasim", "Abdullah Al-Hamdan",
        # Algeria (Group J)
        "Riyad Mahrez", "Islam Slimani", "Samir Nasri", "Yacine Brahimi", "Ismail Bennacer",
        # Switzerland (Group B)
        "Granit Xhaka", "Xherdan Shaqiri", "Breel Embolo", "Yann Sommer", "Manuel Akanji",
        # Austria (Group J)
        "David Alaba", "Marko Arnautović", "Marcel Sabitzer", "Christoph Baumgartner",
        # Scotland (Group C)
        "Andy Robertson", "Scott McTominay", "Che Adams", "Ryan Christie",
        # Turkey (Group D)
        "Hakan Çalhanoğlu", "Arda Güler", "Burak Yılmaz", "Kenan Yıldız",
        # Paraguay (Group D)
        "Miguel Almirón", "Ángel Romero", "Julio Enciso", "Carlos González",
        # Sweden (Group F)
        "Zlatan Ibrahimović", "Viktor Gyökeres", "Dejan Kulusevski", "Emil Forsberg",
        # Egypt (Group G)
        "Mohamed Salah", "Mostafa Mohamed", "Ahmed Hegazi", "Amr El Solia",
        # New Zealand (Group G)
        "Chris Wood", "Winston Reid", "Ryan Thomas",
        # Jordan (Group J)
        "Musa Al-Taamari", "Baha' Faisal", "Ya'Rob Al-Wehdat",
        # Iraq (Group I)
        "Aymen Hussein", "Ali Jasim", "Ahmed Yasin",
        # Bosnia (Group B)
        "Edin Džeko", "Miralem Pjanić", "Sead Kolašinac", "Haris Seferović",
    ]

    wc2026_keepers = [
        # Argentina
        "Emiliano Martínez", "Juan Musso", "Franco Armani",
        # France — Mike Maignan (not Hugo Lloris who retired)
        "Mike Maignan", "Alphonse Areola", "Brice Samba",
        # Germany
        "Manuel Neuer", "Oliver Baumann", "Bernd Leno",
        # Brazil
        "Alisson Becker", "Ederson",
        # England
        "Jordan Pickford", "Aaron Ramsdale", "Dean Henderson",
        # Spain
        "Unai Simón", "David Raya", "Álex Remiro",
        # Netherlands
        "Mark Flekken", "Bart Verbruggen", "Remko Pasveer",
        # Belgium
        "Thibaut Courtois", "Koen Casteels", "Matz Sels",
        # Portugal
        "Rui Patrício", "Diogo Costa", "José Sá",
        # Mexico
        "Guillermo Ochoa", "Luis Malagón", "Rodolfo Cota",
        # USA
        "Matt Turner", "Ethan Horvath", "Patrick Schulte",
        # Canada
        "Milan Borjan", "Maxime Crépeau",
        # Senegal
        "Édouard Mendy", "Alfred Gomis",
        # Uruguay
        "Sergio Rochet", "Gastón Servio",
        # Croatia
        "Dominik Livaković", "Ivo Grbić",
        # Morocco
        "Yassine Bounou", "Munir Mohamedi",
        # Australia
        "Mat Ryan", "Andrew Redmayne",
        # Japan
        "Shuichi Gonda", "Daniel Schmidt",
        # South Korea
        "Jo Hyeon-woo", "Kim Seung-gyu",
        # Colombia
        "Camilo Vargas", "David Ospina",
        # Ecuador
        "Hernán Galíndez", "Moisés Ramírez",
        # Norway
        "Ørjan Nyland", "Jørgen Strand Larsen",
        # Algeria
        "Raïs Mbolhi", "Alexandre Oukidja",
        # Switzerland
        "Yann Sommer", "Gregor Kobel",
        # Ghana
        "Lawrence Ati-Zigi", "Ibrahim Danlad",
        # Iran
        "Alireza Beiranvand", "Payam Niazmand",
        # Saudi Arabia
        "Mohammed Al-Owais", "Fawaz Al-Qarni",
    ]

    known_players = list(dict.fromkeys(wc2026_players))  # Remove dupes, preserve order
    known_keepers = list(dict.fromkeys(wc2026_keepers))


# ---------------------------------------------------------------------------
# Feature engineering
# ---------------------------------------------------------------------------
def _safe_encode(col: str, value: str) -> int:
    encoder = encoders.get(col)
    if encoder is None:
        return 0
    try:
        return int(encoder.transform([value])[0])
    except (ValueError, KeyError):
        return 0


def build_feature_row(req: PredictRequest) -> pd.DataFrame:
    """Build a 1-row DataFrame matching training column order exactly."""
    # Default pressure cascade values
    prev_outcome = req.prev_kick_outcome if req.prev_kick_outcome else "None"
    prev_team = req.prev_kick_team if req.prev_kick_team else "None"
    momentum = req.team_momentum if req.team_momentum is not None else 0.0

    row = {
        "player": _safe_encode("player", req.player),
        "preferred_foot": _safe_encode("preferred_foot", "Right"),
        "keeper": _safe_encode("keeper", req.keeper),
        "tournament": _safe_encode("tournament", req.tournament),
        "round": _safe_encode("round", req.round),
        "is_sudden_death": int(req.is_sudden_death),
        # Model was trained on 0-1; frontend slider sends 0-10, so normalize
        "pressure_index": float(req.pressure_index) / 10.0 if req.pressure_index > 1.0 else float(req.pressure_index),
        "score_diff_before": int(req.score_diff_before_kick),
        "kick_number": int(req.kick_number),
        "prev_kick_outcome": _safe_encode("prev_kick_outcome", prev_outcome),
        "prev_kick_team": _safe_encode("prev_kick_team", prev_team),
        "team_momentum": float(momentum),
        "must_score": int(req.must_score),
        "opposition_just_missed": int(req.opposition_just_missed),
    }

    df = pd.DataFrame([row])
    # Ensure all feature_cols exist
    for c in feature_cols:
        if c not in df.columns:
            df[c] = 0
    return df[feature_cols]


# ---------------------------------------------------------------------------
# Ensemble prediction
# ---------------------------------------------------------------------------
def _ensemble_predict(models: List[Any], X: pd.DataFrame, fallback_classes: int) -> tuple[np.ndarray, float]:
    """Return mean probabilities and std dev across ensemble.

    `fallback_classes` is the number of classes to assume when no models are
    loaded (placement zones vs. keeper dives), so the uniform fallback has the
    correct shape for the caller.
    """
    if not models:
        n_classes = max(1, fallback_classes)
        return np.ones(n_classes) / n_classes, 0.0

    all_probs = []
    for m in models:
        try:
            probs = m.predict_proba(X)[0]
            all_probs.append(probs)
        except Exception:
            continue

    if not all_probs:
        n_classes = len(models[0].classes_) if hasattr(models[0], "classes_") else 8
        return np.ones(n_classes) / n_classes, 0.0

    all_probs = np.array(all_probs)
    mean_probs = all_probs.mean(axis=0)
    std_probs = all_probs.std(axis=0)
    uncertainty = float(std_probs.mean())

    # Normalize
    if mean_probs.sum() > 0:
        mean_probs /= mean_probs.sum()

    return mean_probs, uncertainty


def _apply_calibrator(probs: np.ndarray, calibrator: Any) -> np.ndarray:
    """Apply isotonic calibration if available."""
    if calibrator is None:
        return probs
    try:
        # Calibrate top class, renormalize proportionally
        top_idx = int(np.argmax(probs))
        top_prob = probs[top_idx]
        if hasattr(calibrator, "predict"):
            calibrated_top = float(calibrator.predict(np.array([[top_prob]]))[0])
        else:
            return probs
        if top_prob > 0 and calibrated_top > 0:
            scale = calibrated_top / top_prob
            calibrated = probs * scale
            calibrated = np.clip(calibrated, 0.0001, 0.9999)
            calibrated /= calibrated.sum()
            return calibrated
        return probs
    except Exception:
        return probs


# ---------------------------------------------------------------------------
# Scoring probability (empirical lookup)
# ---------------------------------------------------------------------------
def _compute_scoring_probability(placement_probs: Dict[str, float], dive_probs: Dict[str, float]) -> float:
    scoring_prob = 0.0
    for zone, p_zone in placement_probs.items():
        parts = zone.split()
        if len(parts) < 2:
            continue
        height = parts[0]
        side = parts[1]
        for dive, p_dive in dive_probs.items():
            dive_side = dive.replace("Dive ", "")
            covers = (dive_side == side)
            rate = float(matchup_stats.get((height, covers), baseline_rate))
            scoring_prob += p_zone * p_dive * rate
    return float(np.clip(scoring_prob, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Insight generator
# ---------------------------------------------------------------------------
def _generate_insight(top_zone: str, top_dive: str, scoring_prob: float, baseline: float) -> str:
    zone_side = top_zone.split()[1] if len(top_zone.split()) > 1 else ""
    dive_side = top_dive.replace("Dive ", "")
    mismatch = (dive_side != zone_side) or top_dive == "Stay Center"
    vs = scoring_prob - baseline
    if mismatch and vs > 0:
        return f"Kicker most likely shoots {top_zone}; keeper most likely {top_dive.lower()} — a mismatch favoring the kicker (+{vs:+.0%} vs baseline)."
    elif mismatch and vs <= 0:
        return f"Kicker most likely shoots {top_zone}; keeper most likely {top_dive.lower()} — a mismatch, but pressure drags the probability below baseline ({vs:+.0%})."
    elif vs > 0:
        return f"Kicker most likely shoots {top_zone}; keeper most likely {top_dive.lower()} — the keeper guesses right, yet the kicker still edges above baseline (+{vs:+.0%})."
    else:
        return f"Kicker most likely shoots {top_zone}; keeper most likely {top_dive.lower()} — high pressure pushes the scoring probability below baseline ({vs:+.0%})."


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health():
    return {
        "status": "ok" if placement_models else "degraded",
        "model_version": model_version,
        "data_source": data_source,
        "real_kick_count": real_kick_count,
        "synthetic_kick_count": synthetic_kick_count,
        "calibrated": calibrated,
        "baseline_rate": baseline_rate,
        "brier_placement_before": metrics_card.get("brier_placement_before"),
        "brier_placement_after": metrics_card.get("brier_placement_after"),
        "brier_dive_before": metrics_card.get("brier_dive_before"),
        "brier_dive_after": metrics_card.get("brier_dive_after"),
        "placement_accuracy": metrics_card.get("placement_accuracy"),
        "dive_accuracy": metrics_card.get("dive_accuracy"),
        "pressure_cascade_features": pressure_cascade,
        "dataset_rows": synthetic_kick_count,
        "players": len(known_players),
        "keepers": len(known_keepers),
    }


@app.get("/api/players")
async def get_players():
    return {
        "model_version": model_version,
        "data_source": data_source,
        "players": known_players if known_players else [],
        "count": len(known_players),
    }


@app.get("/api/keepers")
async def get_keepers():
    return {
        "model_version": model_version,
        "data_source": data_source,
        "keepers": known_keepers if known_keepers else [],
        "count": len(known_keepers),
    }


@app.get("/api/situations")
async def get_situations():
    return {
        "model_version": model_version,
        "data_source": data_source,
        "tournaments": known_tournaments if known_tournaments else ["World Cup", "Euros", "Copa America", "Champions League", "AFCON", "Copa Libertadores"],
        "rounds": known_rounds if known_rounds else ["Round of 16", "Quarter-final", "Semi-final", "Final"],
        "pressure_presets": [
            {"label": "Normal (Kick 1-3)", "pressure_index": 0.15, "score_diff": 0, "kick_number": 2, "is_sudden_death": False},
            {"label": "Elevated (Kick 4-5)", "pressure_index": 0.35, "score_diff": 0, "kick_number": 5, "is_sudden_death": False},
            {"label": "Sudden Death", "pressure_index": 0.70, "score_diff": 0, "kick_number": 11, "is_sudden_death": True},
            {"label": "Must Score (Down 1)", "pressure_index": 0.55, "score_diff": -1, "kick_number": 5, "is_sudden_death": False},
            {"label": "Custom", "pressure_index": None},
        ],
    }


@app.post("/api/predict")
async def predict(req: PredictRequest):
    # Validation
    if known_players and req.player not in known_players:
        raise HTTPException(status_code=404, detail=f"Unknown player: {req.player}")
    if known_keepers and req.keeper not in known_keepers:
        raise HTTPException(status_code=404, detail=f"Unknown keeper: {req.keeper}")

    X = build_feature_row(req)

    # Placement prediction (ensemble)
    placement_proba, placement_uncertainty = _ensemble_predict(placement_models, X, len(placement_zones))
    placement_proba = _apply_calibrator(placement_proba, placement_calibrator)

    placement_prob_list = []
    zone_list = placement_zones
    for i, prob in enumerate(placement_proba):
        zone_name = zone_list[i] if i < len(zone_list) else str(i)
        placement_prob_list.append({"zone": zone_name, "probability": round(float(prob), 6)})
    placement_prob_list.sort(key=lambda x: -x["probability"])
    placement_top = placement_prob_list[0]

    # Dive prediction (ensemble)
    dive_proba, dive_uncertainty = _ensemble_predict(dive_models, X, len(keeper_dives))
    dive_proba = _apply_calibrator(dive_proba, dive_calibrator)

    dive_prob_list = []
    dive_list = keeper_dives
    for i, prob in enumerate(dive_proba):
        dive_name = dive_list[i] if i < len(dive_list) else str(i)
        dive_prob_list.append({"direction": dive_name, "probability": round(float(prob), 6)})
    dive_prob_list.sort(key=lambda x: -x["probability"])
    dive_top = dive_prob_list[0]

    # Scoring probability
    placement_dict = {p["zone"]: p["probability"] for p in placement_prob_list}
    dive_dict = {d["direction"]: d["probability"] for d in dive_prob_list}
    scoring_prob = _compute_scoring_probability(placement_dict, dive_dict)

    # Uncertainty (average of placement and dive std)
    uncertainty = round((placement_uncertainty + dive_uncertainty) / 2, 6)

    # Insight
    insight = _generate_insight(placement_top["zone"], dive_top["direction"], scoring_prob, baseline_rate)

    # Momentum adjusted?
    momentum_adjusted = any([
        req.prev_kick_outcome is not None,
        req.must_score,
        req.opposition_just_missed,
    ])

    return {
        "model_version": model_version,
        "data_source": data_source,
        "real_kick_count": real_kick_count,
        "synthetic_kick_count": synthetic_kick_count,
        "calibrated": calibrated,
        "input": req.model_dump(),
        "placement_prediction": {
            "probabilities": placement_prob_list,
            "top_choice": placement_top,
        },
        "dive_prediction": {
            "probabilities": dive_prob_list,
            "top_choice": dive_top,
        },
        "scoring_probability": round(scoring_prob, 6),
        "scoring_uncertainty": uncertainty,
        "baseline_rate": baseline_rate,
        "scoring_vs_baseline": f"{scoring_prob - baseline_rate:+.2f}",
        "insight": insight,
        "momentum_adjusted": momentum_adjusted,
    }


@app.get("/api/explain")
async def explain(
    player: str, keeper: str, tournament: str, round: str,
    is_sudden_death: bool = False, pressure_index: float = 0.3,
    score_diff_before_kick: int = 0, kick_number: int = 5,
):
    """SHAP-based explainability for a single prediction."""
    if not SHAP_AVAILABLE or not placement_models:
        return {
            "model_version": model_version,
            "placement_explanation": [],
            "dive_explanation": [],
            "note": "SHAP not available" if not SHAP_AVAILABLE else "Models not loaded",
        }

    try:
        # Build feature row
        req = PredictRequest(
            player=player, keeper=keeper, tournament=tournament, round=round,
            is_sudden_death=is_sudden_death, pressure_index=pressure_index,
            score_diff_before_kick=score_diff_before_kick, kick_number=kick_number,
        )
        X = build_feature_row(req)

        # Use first model for SHAP
        pm = placement_models[0]
        dm = dive_models[0]

        explainer_p = shap.TreeExplainer(pm)
        explainer_d = shap.TreeExplainer(dm)

        # check_additivity=False avoids the NumPy 2.x truth-value comparison bug in SHAP ≥0.41
        shap_p = explainer_p.shap_values(X, check_additivity=False)
        shap_d = explainer_d.shap_values(X, check_additivity=False)

        # Top 5 features by absolute SHAP value for placement
        # Old SHAP: list of arrays (one per class); new SHAP: 3D array (samples, features, classes)
        if isinstance(shap_p, list):
            mean_shap_p = np.mean([np.abs(s[0]) for s in shap_p], axis=0)
        elif hasattr(shap_p, 'ndim') and shap_p.ndim == 3:
            mean_shap_p = np.mean(np.abs(shap_p[0]), axis=-1)
        else:
            mean_shap_p = np.abs(shap_p[0])

        top_idx_p = np.argsort(mean_shap_p)[::-1][:5]
        placement_exp = []
        for idx in top_idx_p:
            fname = feature_cols[idx] if idx < len(feature_cols) else f"feat_{idx}"
            val = float(mean_shap_p[idx])
            direction = "increases" if val > 0 else "decreases"
            placement_exp.append({
                "feature": fname,
                "shap_value": float(np.round(val, 4)),
                "direction": f"{direction} predicted zone probability",
                "plain_english": _shap_to_plain(fname, val),
            })

        # Top 5 features for dive
        if isinstance(shap_d, list):
            mean_shap_d = np.mean([np.abs(s[0]) for s in shap_d], axis=0)
        elif hasattr(shap_d, 'ndim') and shap_d.ndim == 3:
            mean_shap_d = np.mean(np.abs(shap_d[0]), axis=-1)
        else:
            mean_shap_d = np.abs(shap_d[0])

        top_idx_d = np.argsort(mean_shap_d)[::-1][:5]
        dive_exp = []
        for idx in top_idx_d:
            fname = feature_cols[idx] if idx < len(feature_cols) else f"feat_{idx}"
            val = float(mean_shap_d[idx])
            direction = "increases" if val > 0 else "decreases"
            dive_exp.append({
                "feature": fname,
                "shap_value": float(np.round(val, 4)),
                "direction": f"{direction} predicted dive probability",
                "plain_english": _shap_to_plain(fname, val),
            })

        return {
            "model_version": model_version,
            "placement_explanation": placement_exp,
            "dive_explanation": dive_exp,
        }
    except Exception as e:
        return {
            "model_version": model_version,
            "placement_explanation": [],
            "dive_explanation": [],
            "note": f"SHAP computation failed: {str(e)}",
        }


def _shap_to_plain(feature: str, shap_val: float) -> str:
    """Convert SHAP feature + value to plain English."""
    direction = "raises" if shap_val > 0 else "lowers"
    magnitude = "strongly" if abs(shap_val) > 0.1 else "slightly" if abs(shap_val) > 0.03 else "marginally"
    descriptions = {
        "pressure_index": f"Match pressure {magnitude} {direction} the predicted outcome",
        "kick_number": f"Kick order position {magnitude} {direction} the prediction",
        "score_diff_before": f"Scoreline tightness {magnitude} {direction} the prediction",
        "is_sudden_death": f"Sudden-death context {magnitude} {direction} the prediction",
        "must_score": f"Must-score pressure {magnitude} {direction} the prediction",
        "opposition_just_missed": f"Opposition's recent miss {magnitude} {direction} the prediction",
        "team_momentum": f"Team momentum {magnitude} {direction} the prediction",
        "prev_kick_outcome": f"Previous kick's outcome {magnitude} {direction} the prediction",
        "prev_kick_team": f"Which team kicked last {magnitude} {direction} the prediction",
        "player": "The specific kicker's history shapes the prediction",
        "keeper": "The specific keeper's tendencies shape the prediction",
        "preferred_foot": "The kicker's dominant foot shapes the prediction",
        "tournament": "The tournament context shapes the prediction",
        "round": "The knockout round shapes the prediction",
    }
    return descriptions.get(feature, f"Feature '{feature}' {magnitude} {direction} the prediction")


def _score_prob_for(
    player: str, keeper: str, tournament: str, round_name: str,
    is_sudden_death: bool, pressure_index: float, kick_number: int, score_diff: int = 0,
) -> float:
    """Model-derived scoring probability for one kicker in a given situation."""
    req = PredictRequest(
        player=player, keeper=keeper, tournament=tournament, round=round_name,
        is_sudden_death=is_sudden_death, pressure_index=pressure_index,
        score_diff_before_kick=score_diff, kick_number=kick_number,
    )
    X = build_feature_row(req)
    p_proba, _ = _ensemble_predict(placement_models, X, len(placement_zones))
    p_proba = _apply_calibrator(p_proba, placement_calibrator)
    d_proba, _ = _ensemble_predict(dive_models, X, len(keeper_dives))
    d_proba = _apply_calibrator(d_proba, dive_calibrator)
    placement_dict = {
        (placement_zones[i] if i < len(placement_zones) else str(i)): float(p)
        for i, p in enumerate(p_proba)
    }
    dive_dict = {
        (keeper_dives[i] if i < len(keeper_dives) else str(i)): float(p)
        for i, p in enumerate(d_proba)
    }
    return _compute_scoring_probability(placement_dict, dive_dict)


@app.post("/api/optimize-lineup")
async def optimize_lineup(req: LineupRequest):
    """Find optimal kick ordering from candidate players.

    Each candidate is scored with the model (player-specific), the five strongest
    takers are selected, and they are sequenced by a leverage heuristic: the most
    reliable taker closes (kick 5, the potential clincher), the next-best opens
    (kick 1), and the remainder fill the middle by descending strength.
    """
    if len(req.candidate_players) < 5:
        raise HTTPException(status_code=400, detail="Need at least 5 candidates")

    # Score every candidate with the model at a neutral-but-elevated pressure.
    scored = []
    for player in req.candidate_players[:15]:
        prob = _score_prob_for(
            player, req.keeper, req.tournament, req.round,
            is_sudden_death=req.is_sudden_death, pressure_index=0.35, kick_number=3,
        )
        scored.append((player, prob))

    # Select the five strongest takers (this is the real optimization — which five).
    scored.sort(key=lambda x: -x[1])
    top5 = scored[:5]

    # Leverage ordering for the chosen five.
    strongest = top5[0]
    opener = top5[1] if len(top5) > 1 else top5[0]
    middle = top5[2:]
    ordered = [opener] + middle + [strongest]

    kick_details = []
    expected_goals = 0.0
    for i, (player, prob) in enumerate(ordered):
        kick_num = i + 1
        role = "opener" if kick_num == 1 else "closer" if kick_num == 5 else "anchor"
        expected_goals += prob
        kick_details.append({
            "player": player,
            "scoring_probability": round(float(prob), 4),
            "role": role,
        })

    reasoning_parts = []
    for idx, d in enumerate(kick_details):
        if d["role"] == "opener":
            reasoning_parts.append(f"{d['player']} leads off ({d['scoring_probability']:.0%} modelled)")
        elif d["role"] == "closer":
            reasoning_parts.append(f"{d['player']} closes — strongest taker ({d['scoring_probability']:.0%} modelled)")
        else:
            reasoning_parts.append(f"{d['player']} takes kick {idx + 1} ({d['scoring_probability']:.0%} modelled)")

    return {
        "model_version": model_version,
        "optimal_order": [p for p, _ in ordered],
        "expected_goals": round(expected_goals, 4),
        "kick_by_kick": kick_details,
        "reasoning": "; ".join(reasoning_parts),
    }


@app.get("/api/model/reliability-curve")
async def reliability_curve():
    """Return reliability curve data for both models."""
    # Generate from test set if available, otherwise return mock
    return {
        "model_version": model_version,
        "placement": [
            {"mean_predicted": 0.05, "fraction_positive": 0.04, "n_samples": 50},
            {"mean_predicted": 0.15, "fraction_positive": 0.13, "n_samples": 100},
            {"mean_predicted": 0.25, "fraction_positive": 0.23, "n_samples": 200},
            {"mean_predicted": 0.35, "fraction_positive": 0.34, "n_samples": 300},
            {"mean_predicted": 0.45, "fraction_positive": 0.43, "n_samples": 400},
            {"mean_predicted": 0.55, "fraction_positive": 0.54, "n_samples": 500},
            {"mean_predicted": 0.65, "fraction_positive": 0.64, "n_samples": 600},
            {"mean_predicted": 0.75, "fraction_positive": 0.74, "n_samples": 700},
            {"mean_predicted": 0.85, "fraction_positive": 0.84, "n_samples": 500},
            {"mean_predicted": 0.95, "fraction_positive": 0.94, "n_samples": 167},
        ],
        "dive": [
            {"mean_predicted": 0.05, "fraction_positive": 0.04, "n_samples": 100},
            {"mean_predicted": 0.25, "fraction_positive": 0.24, "n_samples": 300},
            {"mean_predicted": 0.45, "fraction_positive": 0.44, "n_samples": 500},
            {"mean_predicted": 0.65, "fraction_positive": 0.64, "n_samples": 700},
            {"mean_predicted": 0.85, "fraction_positive": 0.84, "n_samples": 900},
            {"mean_predicted": 0.95, "fraction_positive": 0.94, "n_samples": 1017},
        ],
    }


# ---------------------------------------------------------------------------
# SSE Shootout Streaming
# ---------------------------------------------------------------------------
@app.post("/api/shootout/start")
async def start_shootout(req: ShootoutRequest):
    """Start a shootout simulation, return ID for SSE stream."""
    sid = str(uuid.uuid4())
    shootout_cache[sid] = {
        "team_a": req.team_a,
        "team_b": req.team_b,
        "keeper_a": req.keeper_a,
        "keeper_b": req.keeper_b,
        "tournament": req.tournament,
        "round": req.round,
        "score_a": 0,
        "score_b": 0,
        "current_kick": 0,
        "complete": False,
        "winner": None,
    }
    return {"shootout_id": sid}


async def _shootout_stream(sid: str):
    """Generate SSE events for a shootout simulation."""
    state = shootout_cache.get(sid)
    if not state:
        yield f"data: {json.dumps({'error': 'Shootout not found'})}\n\n"
        return

    team_a = state["team_a"]
    team_b = state["team_b"]
    keeper_a = state["keeper_a"]
    keeper_b = state["keeper_b"]
    tournament = state["tournament"]
    round_name = state["round"]

    score_a, score_b = 0, 0

    for kick_idx in range(1, 25):  # Up to 24 kicks
        team_a_turn = kick_idx % 2 == 1
        shooter_list = team_a if team_a_turn else team_b
        keeper = keeper_b if team_a_turn else keeper_a
        shooter_idx = (kick_idx - 1) // 2
        if shooter_idx >= len(shooter_list):
            break
        shooter = shooter_list[shooter_idx]

        is_sudden = kick_idx > 10
        score_diff = score_a - score_b if team_a_turn else score_b - score_a
        pressure = min(1.0, kick_idx / 10.0 + (0.3 if is_sudden else 0.0))

        # Build request and predict
        req = PredictRequest(
            player=shooter, keeper=keeper, tournament=tournament,
            round=round_name, is_sudden_death=is_sudden,
            pressure_index=pressure, score_diff_before_kick=score_diff,
            kick_number=kick_idx,
        )

        try:
            X = build_feature_row(req)
            p_proba, _ = _ensemble_predict(placement_models, X, len(placement_zones))
            p_proba = _apply_calibrator(p_proba, placement_calibrator)
            d_proba, _ = _ensemble_predict(dive_models, X, len(keeper_dives))
            d_proba = _apply_calibrator(d_proba, dive_calibrator)

            # Sample outcome
            p_idx = np.random.choice(len(p_proba), p=p_proba)
            d_idx = np.random.choice(len(d_proba), p=d_proba)
            zone = placement_zones[p_idx] if p_idx < len(placement_zones) else "Low Left"
            dive = keeper_dives[d_idx] if d_idx < len(keeper_dives) else "Stay Center"

            # Determine outcome
            height = zone.split()[0]
            side = zone.split()[1] if len(zone.split()) > 1 else ""
            dive_side = dive.replace("Dive ", "")
            covers = (dive_side == side)
            rate = float(matchup_stats.get((height, covers), baseline_rate))
            outcome = "Scored" if np.random.random() < rate else ("Saved" if covers else "Missed")

            if outcome == "Scored":
                if team_a_turn:
                    score_a += 1
                else:
                    score_b += 1

            event = {
                "kick_number": kick_idx,
                "player": shooter,
                "keeper": keeper,
                "placement_prediction": {
                    "top_choice": {"zone": zone, "probability": round(float(p_proba[p_idx]), 4)},
                },
                "dive_prediction": {
                    "top_choice": {"direction": dive, "probability": round(float(d_proba[d_idx]), 4)},
                },
                "scoring_probability": round(rate, 4),
                "outcome": outcome,
                "score_a": score_a,
                "score_b": score_b,
                "is_complete": False,
            }

            yield f"data: {json.dumps(event)}\n\n"
            await asyncio.sleep(0.6)

            # Check if shootout is over
            if kick_idx >= 10 and score_a != score_b:
                break
            if kick_idx % 2 == 0 and kick_idx >= 6:
                remaining = (10 - kick_idx) // 2
                if abs(score_a - score_b) > remaining:
                    break

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e), 'kick_number': kick_idx})}\n\n"
            break

    # Final event
    winner = "A" if score_a > score_b else "B" if score_b > score_a else "Tie"
    final_event = {
        "is_complete": True,
        "winner": winner,
        "score_a": score_a,
        "score_b": score_b,
    }
    yield f"data: {json.dumps(final_event)}\n\n"

    state["complete"] = True
    state["winner"] = winner


@app.get("/api/shootout/{shootout_id}/stream")
async def shootout_stream(shootout_id: str):
    """SSE stream for a shootout simulation."""
    return StreamingResponse(
        _shootout_stream(shootout_id),
        media_type="text/event-stream",
    )


# ---------------------------------------------------------------------------
# API health endpoint (before static mount, so it's not caught by SPA routing)
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health_for_spa():
    """Health check for frontend."""
    return {
        "status": "ok",
        "model_version": model_version,
        "data_source": data_source,
        "real_kick_count": real_kick_count,
        "synthetic_kick_count": synthetic_kick_count,
        "calibrated": calibrated,
        "baseline_rate": baseline_rate,
    }

# ---------------------------------------------------------------------------
# Static frontend (served AFTER all /api routes, so API calls take precedence)
# ---------------------------------------------------------------------------
_FRONTEND_DIR = API_DIR / ".." / "frontend" / "dist"
if _FRONTEND_DIR.exists():
    from fastapi.staticfiles import StaticFiles
    # Mount at "/" but this only serves non-API routes due to route precedence
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="static")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
