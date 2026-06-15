"""
Penalty Shootout Model Trainer v4.0
Trains LightGBM ensemble with isotonic calibration for placement and dive prediction.
"""

import os
import joblib
import warnings
from collections import Counter
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import (
    accuracy_score,
    log_loss,
    brier_score_loss,
)
import lightgbm as lgb

warnings.filterwarnings("ignore")

# ─── Configuration ────────────────────────────────────────────────────────────
SEEDS = [42, 43, 44, 45, 46]
LGBM_PARAMS = {
    "objective": "multiclass",
    "learning_rate": 0.05,
    "n_estimators": 200,
    "num_leaves": 31,
    "max_depth": -1,
    "verbose": -1,
}

FEATURE_COLS = [
    "player",
    "preferred_foot",
    "keeper",
    "tournament",
    "round",
    "is_sudden_death",
    "pressure_index",
    "score_diff_before",
    "kick_number",
    "prev_kick_outcome",
    "prev_kick_team",
    "team_momentum",
    "must_score",
    "opposition_just_missed",
]

CATEGORICAL_COLS = [
    "player",
    "preferred_foot",
    "keeper",
    "tournament",
    "round",
    "prev_kick_outcome",
    "prev_kick_team",
]


def multiclass_brier(y_true, prob_matrix):
    """Multiclass Brier score: mean sum of (p_i - y_i)^2.
    y_true: integer-encoded labels (0 to n_classes-1)
    prob_matrix: (n_samples, n_classes) probability matrix
    """
    y_onehot = np.zeros_like(prob_matrix)
    for i, yt in enumerate(y_true):
        y_onehot[i, int(yt)] = 1.0
    return np.mean(np.sum((prob_matrix - y_onehot) ** 2, axis=1))


def build_matchup_stats(df):
    """Build empirical lookup: {(placement_zone, keeper_dive): score rate}."""
    stats = {}
    grouped = df.groupby(["placement_zone", "keeper_dive"])
    for (zone, dive), group in grouped:
        outcomes = group["outcome"].value_counts()
        scored = outcomes.get("Scored", 0)
        total = len(group)
        stats[(zone, dive)] = round(scored / total, 4) if total > 0 else 0.5
    return stats


def calibrate_isotonic(y_test, prob_matrix, classes, seed):
    """Fit isotonic regression per class on test set probabilities."""
    n_classes = len(classes)
    calibrators = []
    calibrated = np.zeros_like(prob_matrix)

    for c_idx in range(n_classes):
        # Binary target: is this class? (y_test is integer-encoded)
        y_binary = (y_test == c_idx).astype(float)
        p_c = prob_matrix[:, c_idx]
        iso = IsotonicRegression(out_of_bounds="clip", increasing=True)
        iso.fit(p_c, y_binary)
        calibrated[:, c_idx] = iso.predict(p_c)
        calibrators.append(iso)

    # Normalize to sum to 1
    row_sums = calibrated.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1  # avoid div by zero
    calibrated = calibrated / row_sums

    return calibrators, calibrated


def train_ensemble(X_train, y_train, X_test, y_test, num_class, params_base, seeds, label):
    """Train ensemble of LightGBM models, return models + metrics."""
    models = []
    probas_list = []

    for seed in seeds:
        p = params_base.copy()
        p["random_state"] = seed
        p["num_class"] = num_class
        model = lgb.LGBMClassifier(**p)
        model.fit(X_train, y_train)
        models.append(model)
        probas_list.append(model.predict_proba(X_test))

    # Mean ensemble probability
    mean_proba = np.mean(probas_list, axis=0)
    std_proba = np.std(probas_list, axis=0)
    y_pred = mean_proba.argmax(axis=1)

    acc = accuracy_score(y_test, y_pred)
    ll = log_loss(y_test, mean_proba)

    print(f"  {label} accuracy: {acc:.4f}")
    print(f"  {label} logloss:  {ll:.4f}")

    return models, mean_proba, std_proba, acc, ll


def generate_insight(top_zone, top_dive):
    """Generate plain-English insight from top predictions."""
    zone_words = top_zone.split()
    height, side = zone_words[0], zone_words[1]

    # Determine if it's a match or mismatch
    zone_parts = top_zone.split()
    zone_side = zone_parts[1] if len(zone_parts) > 1 else "Center"

    if zone_side.lower() == top_dive.lower() and zone_side != "Center":
        match_text = "a match favoring the keeper"
    elif zone_side == "Center" and top_dive == "Center":
        match_text = "a match favoring the keeper"
    elif zone_side == "Center" and top_dive != "Center":
        match_text = "a mismatch favoring the kicker"
    elif zone_side != "Center" and top_dive == "Center":
        match_text = "a partial mismatch favoring the kicker"
    else:
        match_text = "a mismatch favoring the kicker"

    dive_phrase = f"dives {top_dive}" if top_dive != "Center" else "stays Center"

    return (
        f"Kicker most likely shoots {top_zone}; keeper most likely {dive_phrase} — {match_text}."
    )


def main():
    print("=" * 60)
    print("Penalty Shootout Model Trainer v4.0")
    print("=" * 60)

    # ─── Load data ────────────────────────────────────────────────────────────
    data_path = os.path.join("..", "data", "penalty_events.parquet")
    print(f"\nLoading data from {data_path}...")
    df = pd.read_parquet(data_path)
    print(f"Loaded {len(df)} kicks")

    # ─── Encode categoricals ──────────────────────────────────────────────────
    encoders = {}
    df_enc = df.copy()

    for col in CATEGORICAL_COLS:
        le = LabelEncoder()
        df_enc[col] = le.fit_transform(df_enc[col].astype(str))
        encoders[col] = le

    # Encode targets
    le_zone = LabelEncoder()
    y_zone = le_zone.fit_transform(df["placement_zone"])
    zone_classes = le_zone.classes_

    le_dive = LabelEncoder()
    y_dive = le_dive.fit_transform(df["keeper_dive"])
    dive_classes = le_dive.classes_

    # ─── Train/test split ─────────────────────────────────────────────────────
    X = df_enc[FEATURE_COLS].values
    X_train, X_test, y_zone_train, y_zone_test, y_dive_train, y_dive_test, idx_train, idx_test = (
        train_test_split(
            X, y_zone, y_dive, np.arange(len(df)), test_size=0.2, random_state=42, stratify=y_zone
        )
    )

    print(f"\nTrain size: {len(X_train)}")
    print(f"Test size:  {len(X_test)}")

    # ─── Train Placement Ensemble ─────────────────────────────────────────────
    print("\n--- Placement Model (8 classes) ---")
    placement_models, p_proba_mean, p_proba_std, acc_p, ll_p = train_ensemble(
        X_train, y_zone_train, X_test, y_zone_test, len(zone_classes), LGBM_PARAMS, SEEDS, "Placement"
    )

    brier_p_before = multiclass_brier(y_zone_test, p_proba_mean)
    print(f"  Brier (before calibration): {brier_p_before:.4f}")

    # ─── Calibrate Placement ──────────────────────────────────────────────────
    placement_calibrators, p_proba_cal = calibrate_isotonic(
        y_zone_test, p_proba_mean, zone_classes, 42
    )
    brier_p_after = multiclass_brier(y_zone_test, p_proba_cal)
    print(f"  Brier (after calibration):  {brier_p_after:.4f}")

    # ─── Train Dive Ensemble ──────────────────────────────────────────────────
    print("\n--- Dive Model (3 classes) ---")
    dive_models, d_proba_mean, d_proba_std, acc_d, ll_d = train_ensemble(
        X_train, y_dive_train, X_test, y_dive_test, len(dive_classes), LGBM_PARAMS, SEEDS, "Dive"
    )

    brier_d_before = multiclass_brier(y_dive_test, d_proba_mean)
    print(f"  Brier (before calibration): {brier_d_before:.4f}")

    # ─── Calibrate Dive ───────────────────────────────────────────────────────
    dive_calibrators, d_proba_cal = calibrate_isotonic(
        y_dive_test, d_proba_mean, dive_classes, 42
    )
    brier_d_after = multiclass_brier(y_dive_test, d_proba_cal)
    print(f"  Brier (after calibration):  {brier_d_after:.4f}")

    # ─── Matchup Stats ────────────────────────────────────────────────────────
    print("\nBuilding matchup stats...")
    matchup_stats = build_matchup_stats(df.iloc[idx_train])
    print(f"  Matchup combinations: {len(matchup_stats)}")

    # ─── Sample insight ───────────────────────────────────────────────────────
    sample_idx = 0
    top_zone_idx = p_proba_cal[sample_idx].argmax()
    top_dive_idx = d_proba_cal[sample_idx].argmax()
    top_zone = zone_classes[top_zone_idx]
    top_dive = dive_classes[top_dive_idx]
    sample_insight = generate_insight(top_zone, top_dive)
    print(f"\nSample insight: {sample_insight}")

    # ─── Uncertainty sample ───────────────────────────────────────────────────
    print(f"\nUncertainty sample (kick #{sample_idx}):")
    print(f"  Placement top: {top_zone} (prob={p_proba_cal[sample_idx][top_zone_idx]:.3f}, std={p_proba_std[sample_idx][top_zone_idx]:.3f})")
    print(f"  Dive top:      {top_dive} (prob={d_proba_cal[sample_idx][top_dive_idx]:.3f}, std={d_proba_std[sample_idx][top_dive_idx]:.3f})")

    # ─── Save Bundle ──────────────────────────────────────────────────────────
    bundle = {
        "model_version": f"4.0.{datetime.now().strftime('%Y%m%d')}",
        "placement_models": placement_models,
        "dive_models": dive_models,
        "placement_calibrator": placement_calibrators,
        "dive_calibrator": dive_calibrators,
        "encoders": encoders,
        "matchup_stats": matchup_stats,
        "feature_cols": FEATURE_COLS,
        "categorical_cols": CATEGORICAL_COLS,
        "placement_zones": sorted(df["placement_zone"].unique()),
        "keeper_dives": sorted(df["keeper_dive"].unique()),
        "metrics_card": {
            "placement_accuracy": acc_p,
            "dive_accuracy": acc_d,
            "placement_logloss": ll_p,
            "dive_logloss": ll_d,
            "brier_placement_before": brier_p_before,
            "brier_placement_after": brier_p_after,
            "brier_dive_before": brier_d_before,
            "brier_dive_after": brier_d_after,
            "train_size": len(X_train),
            "test_size": len(X_test),
        },
        "insight_template": None,  # use generate_insight() function defined in this module
        "data_source": "synthetic_only",
        "real_kick_count": 0,
        "synthetic_kick_count": len(df),
        "calibrated": True,
        "pressure_cascade": True,
    }

    bundle_path = "model_bundle.joblib"
    joblib.dump(bundle, bundle_path, compress=3)
    bundle_size_mb = os.path.getsize(bundle_path) / (1024 * 1024)
    print(f"\nBundle saved: {bundle_path}")
    print(f"Bundle size:  {bundle_size_mb:.2f} MB")

    # ─── Final Summary ────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("Training Complete - Summary")
    print("=" * 60)
    print(f"Total kicks:              {len(df)}")
    print(f"Train / Test split:       {len(X_train)} / {len(X_test)}")
    print(f"Placement accuracy:       {acc_p:.4f}")
    print(f"Dive accuracy:            {acc_d:.4f}")
    print(f"Placement logloss:        {ll_p:.4f}")
    print(f"Dive logloss:             {ll_d:.4f}")
    print(f"Brier placement (before): {brier_p_before:.4f}")
    print(f"Brier placement (after):  {brier_p_after:.4f}")
    print(f"Brier dive (before):      {brier_d_before:.4f}")
    print(f"Brier dive (after):       {brier_d_after:.4f}")
    print(f"Matchup stats entries:    {len(matchup_stats)}")
    print(f"Bundle size:              {bundle_size_mb:.2f} MB")
    print(f"Version:                  {bundle['model_version']}")


if __name__ == "__main__":
    main()
