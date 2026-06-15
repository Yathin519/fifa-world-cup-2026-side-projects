"""
Train XGBoost classifier on the engineered football dataset.
Saves model, metrics, and feature importance.
"""
import json
import os
import sys
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, log_loss, brier_score_loss
)
from sklearn.preprocessing import label_binarize
import pickle
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "training_dataset.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)

FEATURE_COLS = [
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

LABELS = {0: "Home Win", 1: "Draw", 2: "Away Win"}


def check_leakage(df: pd.DataFrame, feature_cols: list) -> None:
    """Flag potential data leakage: features perfectly correlated with target."""
    print("\n[Leakage Check]")
    for col in feature_cols:
        corr = abs(df[col].corr(df["outcome"]))
        if corr > 0.8:
            print(f"  WARNING: {col} correlation with outcome = {corr:.3f} — possible leakage!")
    print("  Leakage check complete.")


def compute_brier_multiclass(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Average Brier score across classes (one-vs-rest)."""
    n_classes = y_prob.shape[1]
    y_bin = label_binarize(y_true, classes=list(range(n_classes)))
    scores = []
    for k in range(n_classes):
        scores.append(brier_score_loss(y_bin[:, k], y_prob[:, k]))
    return float(np.mean(scores))


def train(data_path: str = DATA_PATH, version: str = None):
    print("=" * 60)
    print("XGBoost Training")
    print("=" * 60)

    df = pd.read_csv(data_path)
    print(f"Dataset: {len(df)} rows, {df.shape[1]} columns")

    available_features = [f for f in FEATURE_COLS if f in df.columns]
    missing = [f for f in FEATURE_COLS if f not in df.columns]
    if missing:
        print(f"  Missing features (will skip): {missing}")

    X = df[available_features].values.astype(np.float32)
    y = df["outcome"].values.astype(int)

    print(f"\nFeatures: {len(available_features)}")
    print(f"Samples:  {len(X)}")
    print(f"Outcome distribution: {dict(zip(*np.unique(y, return_counts=True)))}")

    # Baseline: most-common class
    baseline = max(np.bincount(y)) / len(y)
    print(f"Baseline accuracy (majority): {baseline:.3f}")

    check_leakage(df, available_features)

    # XGBoost params (conservative to avoid overfitting on small data)
    params = {
        "n_estimators": 300,
        "max_depth": 4,
        "learning_rate": 0.05,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "min_child_weight": 5,
        "gamma": 1.0,
        "reg_alpha": 0.1,
        "reg_lambda": 1.0,
        "objective": "multi:softprob",
        "num_class": 3,
        "eval_metric": "mlogloss",
        "random_state": 42,
        "n_jobs": -1,
    }

    model = xgb.XGBClassifier(**params)

    # Cross-validation (stratified 5-fold)
    print("\nRunning 5-fold stratified cross-validation...")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    y_prob_cv = cross_val_predict(model, X, y, cv=cv, method="predict_proba")
    y_pred_cv = np.argmax(y_prob_cv, axis=1)

    acc       = accuracy_score(y, y_pred_cv)
    prec      = precision_score(y, y_pred_cv, average="weighted", zero_division=0)
    rec       = recall_score(y, y_pred_cv, average="weighted", zero_division=0)
    f1        = f1_score(y, y_pred_cv, average="weighted", zero_division=0)
    ll        = log_loss(y, y_prob_cv)
    brier     = compute_brier_multiclass(y, y_prob_cv)

    print(f"\n[Cross-Validation Metrics]")
    print(f"  Accuracy:       {acc:.4f}  (baseline: {baseline:.4f})")
    print(f"  Precision (W):  {prec:.4f}")
    print(f"  Recall (W):     {rec:.4f}")
    print(f"  F1 (W):         {f1:.4f}")
    print(f"  Log Loss:       {ll:.4f}  (lower=better, random~1.099)")
    print(f"  Brier Score:    {brier:.4f} (lower=better, random~0.444)")

    if acc <= baseline + 0.01:
        print("\n  WARNING: Model barely beats baseline — check feature quality or data volume.")

    # Train final model on all data
    print("\nTraining final model on full dataset...")
    model.fit(X, y)

    # Feature importance
    importance = dict(zip(available_features, model.feature_importances_.tolist()))
    importance_sorted = dict(sorted(importance.items(), key=lambda x: -x[1]))

    print("\n[Top 10 Feature Importances]")
    for feat, imp in list(importance_sorted.items())[:10]:
        print(f"  {feat:<35} {imp:.4f}")

    # Save model
    if version is None:
        existing = [f for f in os.listdir(MODELS_DIR) if f.startswith("model_v") and f.endswith(".pkl")]
        version = f"v{len(existing) + 1}"

    model_filename = f"model_{version}.pkl"
    model_path = os.path.join(MODELS_DIR, model_filename)
    latest_path = os.path.join(MODELS_DIR, "world_cup_predictor.pkl")

    with open(model_path, "wb") as f:
        pickle.dump({"model": model, "features": available_features, "version": version}, f)
    with open(latest_path, "wb") as f:
        pickle.dump({"model": model, "features": available_features, "version": version}, f)

    print(f"\nModel saved: {model_filename}")

    # Save metrics
    metrics = {
        "version": version,
        "training_date": datetime.utcnow().isoformat(),
        "dataset_size": int(len(df)),
        "features_used": len(available_features),
        "cv_folds": 5,
        "accuracy": round(acc, 4),
        "baseline_accuracy": round(baseline, 4),
        "precision_weighted": round(prec, 4),
        "recall_weighted": round(rec, 4),
        "f1_weighted": round(f1, 4),
        "log_loss": round(ll, 4),
        "brier_score": round(brier, 4),
        "feature_importance": importance_sorted,
        "params": params,
    }

    metrics_path = os.path.join(MODELS_DIR, "model_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Metrics saved: model_metrics.json")

    return model, available_features, metrics


if __name__ == "__main__":
    if not os.path.exists(DATA_PATH):
        print(f"ERROR: {DATA_PATH} not found. Run feature_engineering.py first.")
        sys.exit(1)
    train()
