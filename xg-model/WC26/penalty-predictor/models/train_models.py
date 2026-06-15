"""
Train two gradient boosting models on the synthetic penalty-shootout dataset:

  1. placement_model -- predicts the shot placement zone a player is likely
     to choose (multiclass over the 8 PLACEMENT_ZONES), given the player,
     their preferred foot, the opposing keeper, and situational pressure.

  2. dive_model -- predicts which way a keeper is likely to dive, given the
     keeper, the kicker they're facing (and that kicker's natural side /
     preferred foot), and situational pressure.

Both are LightGBM classifiers (falls back to scikit-learn's
GradientBoostingClassifier if lightgbm isn't installed). We also derive a
simple "scoring probability" estimator that combines:
   P(zone | kicker situation) x P(keeper dives elsewhere | that zone, keeper)
   x (1 - historical save rate when keeper guesses right for that height)

Outputs (written to models/):
   placement_model.joblib, dive_model.joblib, encoders.joblib, matchup_stats.joblib

Run:
    python train_models.py
"""

import json
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, log_loss
import joblib

try:
    from lightgbm import LGBMClassifier
    BOOSTER = "lightgbm"
except ImportError:
    from sklearn.ensemble import GradientBoostingClassifier as LGBMClassifier
    BOOSTER = "sklearn-gbm"

DATA_PATH = "../data/penalty_shootouts.csv"
MODEL_DIR = "."

print(f"Using booster backend: {BOOSTER}")

df = pd.read_csv(DATA_PATH)
print(f"Loaded {len(df):,} kicks")

# ---------------------------------------------------------------------------
# Encode categorical features
# ---------------------------------------------------------------------------
encoders = {}

def encode_col(frame, col):
    le = LabelEncoder()
    frame[col + "_enc"] = le.fit_transform(frame[col].astype(str))
    encoders[col] = le
    return frame

for col in ["player", "preferred_foot", "keeper", "tournament", "round",
            "kicking_team", "placement_zone", "keeper_dive"]:
    df = encode_col(df, col)

df["natural_side"] = np.where(df["preferred_foot"] == "Right", "Right", "Left")
df = encode_col(df, "natural_side")

# ---------------------------------------------------------------------------
# Model 1: placement zone prediction
# ---------------------------------------------------------------------------
placement_features = [
    "player_enc", "preferred_foot_enc", "natural_side_enc", "keeper_enc",
    "tournament_enc", "round_enc", "is_sudden_death", "pressure_index",
    "score_diff_before_kick", "kick_number",
]

X = df[placement_features]
y = df["placement_zone_enc"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=26, stratify=y)

placement_kwargs = dict(n_estimators=300, max_depth=4, learning_rate=0.05, random_state=26)
if BOOSTER == "lightgbm":
    placement_kwargs.update(num_leaves=31, subsample=0.8, colsample_bytree=0.8)
placement_model = LGBMClassifier(**placement_kwargs)
placement_model.fit(X_train, y_train)

pred = placement_model.predict(X_test)
proba = placement_model.predict_proba(X_test)
print("\n[Placement model]")
print(f"  accuracy : {accuracy_score(y_test, pred):.3f}")
print(f"  log-loss : {log_loss(y_test, proba, labels=sorted(y.unique())):.3f}")
print(f"  classes  : {list(encoders['placement_zone'].classes_)}")

# ---------------------------------------------------------------------------
# Model 2: keeper dive direction prediction
# ---------------------------------------------------------------------------
dive_features = [
    "keeper_enc", "player_enc", "preferred_foot_enc", "natural_side_enc",
    "tournament_enc", "round_enc", "is_sudden_death", "pressure_index",
    "score_diff_before_kick", "kick_number",
]

Xd = df[dive_features]
yd = df["keeper_dive_enc"]

Xd_train, Xd_test, yd_train, yd_test = train_test_split(Xd, yd, test_size=0.2, random_state=26, stratify=yd)

dive_kwargs = dict(n_estimators=300, max_depth=4, learning_rate=0.05, random_state=26)
if BOOSTER == "lightgbm":
    dive_kwargs.update(num_leaves=31, subsample=0.8, colsample_bytree=0.8)
dive_model = LGBMClassifier(**dive_kwargs)
dive_model.fit(Xd_train, yd_train)

pred_d = dive_model.predict(Xd_test)
proba_d = dive_model.predict_proba(Xd_test)
print("\n[Keeper dive model]")
print(f"  accuracy : {accuracy_score(yd_test, pred_d):.3f}")
print(f"  log-loss : {log_loss(yd_test, proba_d, labels=sorted(yd.unique())):.3f}")
print(f"  classes  : {list(encoders['keeper_dive'].classes_)}")

# ---------------------------------------------------------------------------
# Empirical matchup stats used by the API to turn "placement vs dive" into a
# scoring probability: for each (placement_height, dive_matches_side) pair,
# what fraction of historical kicks were actually scored?
# ---------------------------------------------------------------------------
def dive_matches_zone(row):
    side = row["placement_side"]
    dive = row["keeper_dive"]
    dive_side = dive.replace("Dive ", "").replace("Stay ", "")
    return (dive_side == side) or (dive == "Stay Center" and side == "Center")

df["dive_matches"] = df.apply(dive_matches_zone, axis=1)
df["scored"] = (df["outcome"] == "Scored").astype(int)

matchup_stats = (
    df.groupby(["placement_height", "dive_matches"])["scored"]
    .agg(["mean", "count"])
    .reset_index()
    .rename(columns={"mean": "score_rate", "count": "n"})
)
print("\n[Empirical score-rate by height & whether keeper dove correctly]")
print(matchup_stats.to_string(index=False))

overall_score_rate = float(df["scored"].mean())

# ---------------------------------------------------------------------------
# Persist everything the API needs
# ---------------------------------------------------------------------------
joblib.dump(placement_model, f"{MODEL_DIR}/placement_model.joblib")
joblib.dump(dive_model, f"{MODEL_DIR}/dive_model.joblib")
joblib.dump(encoders, f"{MODEL_DIR}/encoders.joblib")
joblib.dump({
    "matchup_stats": matchup_stats,
    "overall_score_rate": overall_score_rate,
    "booster": BOOSTER,
    "placement_features": placement_features,
    "dive_features": dive_features,
}, f"{MODEL_DIR}/matchup_stats.joblib")

print(f"\nSaved placement_model.joblib, dive_model.joblib, encoders.joblib, "
      f"matchup_stats.joblib to {MODEL_DIR}/")
