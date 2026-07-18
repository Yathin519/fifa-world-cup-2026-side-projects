"""Train and evaluate an xG model on canonical shot data.

Competition-agnostic: takes a competition_key, reads the ingested shots, and
writes model + metrics. Evaluation is deliberately adversarial -- the model is
compared against both a distance-only baseline and the provider's own xG, and
every metric is reported on a held-out set split by match so no match straddles
train and test.

Usage:
    python train.py <competition_key>
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss
from sklearn.model_selection import GroupShuffleSplit
from xgboost import XGBClassifier

DATA_DIR = Path(__file__).parent / "data"
GOAL_HALF_WIDTH = 3.66  # metres; goal is 7.32m wide

NUMERIC = ["distance", "angle", "n_defenders_in_cone",
           "nearest_defender_dist", "gk_distance_to_goal", "under_pressure"]
CATEGORICAL = ["body_part", "play_pattern"]


def expected_calibration_error(y_true, y_prob, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.digitize(y_prob, bins) - 1
    ece = 0.0
    for b in range(n_bins):
        mask = idx == b
        if not mask.any():
            continue
        ece += (mask.sum() / len(y_prob)) * abs(y_true[mask].mean() - y_prob[mask].mean())
    return float(ece)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Geometry from shot position; the rest come straight from the provider."""
    df = df.copy()
    df["distance"] = np.hypot(df["x_m"], df["y_m"])
    # Angular width of the goal mouth as seen from the shot location.
    a = np.hypot(df["x_m"], df["y_m"] - GOAL_HALF_WIDTH)
    b = np.hypot(df["x_m"], df["y_m"] + GOAL_HALF_WIDTH)
    cos = (a**2 + b**2 - (2 * GOAL_HALF_WIDTH) ** 2) / (2 * a * b)
    df["angle"] = np.arccos(np.clip(cos, -1.0, 1.0))
    df["under_pressure"] = df["under_pressure"].astype(int)
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df[NUMERIC] = df[NUMERIC].fillna(df[NUMERIC].median())
    return df


def evaluate(name: str, y, p) -> dict:
    return {
        "model": name,
        "auc": round(float(roc_auc_score(y, p)), 4),
        "logloss": round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "ece": round(expected_calibration_error(y, p), 4),
    }


def main(competition_key: str) -> None:
    shots = pd.DataFrame(json.loads((DATA_DIR / f"{competition_key}-shots.json").read_text()))
    print(f"{competition_key}: {len(shots)} shots, {shots.is_goal.sum()} goals "
          f"({shots.is_goal.mean():.1%} conversion)")

    df = build_features(shots)
    X = pd.get_dummies(df[NUMERIC + CATEGORICAL], columns=CATEGORICAL)
    y = df["is_goal"].to_numpy()
    groups = df["match_id"].to_numpy()

    # Split by match so no match appears in both train and test.
    train_idx, test_idx = next(
        GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(X, y, groups))
    X_tr, X_te, y_tr, y_te = X.iloc[train_idx], X.iloc[test_idx], y[train_idx], y[test_idx]
    print(f"train {len(X_tr)} shots / {len(set(groups[train_idx]))} matches | "
          f"test {len(X_te)} shots / {len(set(groups[test_idx]))} matches")

    base = XGBClassifier(
        n_estimators=300, max_depth=4, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=5,
        eval_metric="logloss", random_state=42,
    )
    # Calibrate on held-out folds of the training data only.
    model = CalibratedClassifierCV(base, method="sigmoid", cv=5)
    model.fit(X_tr, y_tr)
    p_model = model.predict_proba(X_te)[:, 1]

    dist_only = LogisticRegression(max_iter=1000)
    dist_only.fit(X_tr[["distance"]], y_tr)
    p_base = dist_only.predict_proba(X_te[["distance"]])[:, 1]

    results = [evaluate("this_model", y_te, p_model),
               evaluate("distance_baseline", y_te, p_base)]

    bench = df.iloc[test_idx]["benchmark_xg"]
    if bench.notna().all():
        results.append(evaluate("statsbomb_benchmark", y_te, bench.to_numpy()))

    meta = json.loads((DATA_DIR / f"{competition_key}-meta.json").read_text())
    out = {
        "competition_key": competition_key,
        "competition": meta["competition"],
        "season": meta["season"],
        "provider": meta["provider"],
        "n_shots": int(len(df)),
        "n_train_shots": int(len(X_tr)),
        "n_test_shots": int(len(X_te)),
        "n_train_matches": int(len(set(groups[train_idx]))),
        "n_test_matches": int(len(set(groups[test_idx]))),
        "split": "match_level_groupshufflesplit",
        "calibration": "sigmoid_platt_cv5",
        "model": "xgboost",
        "features": NUMERIC + CATEGORICAL,
        "penalties": "excluded from training",
        "results": results,
    }
    (DATA_DIR / f"{competition_key}-model-metrics.json").write_text(json.dumps(out, indent=2))

    print("\n{:<22} {:>7} {:>9} {:>8} {:>8}".format("model", "AUC", "logloss", "brier", "ECE"))
    for r in results:
        print("{:<22} {:>7.4f} {:>9.4f} {:>8.4f} {:>8.4f}".format(
            r["model"], r["auc"], r["logloss"], r["brier"], r["ece"]))

    # Score every shot for the app, using out-of-fold-style honesty: the model
    # saw only training matches, so test-match xG values are genuine predictions.
    df["model_xg"] = model.predict_proba(X)[:, 1]
    df[["competition_key", "match_id", "team", "player", "minute", "x_m", "y_m",
        "is_goal", "body_part", "play_pattern", "model_xg", "benchmark_xg"]] \
        .to_json(DATA_DIR / f"{competition_key}-shots-scored.json", orient="records")
    print(f"\nwrote {competition_key}-shots-scored.json and -model-metrics.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
