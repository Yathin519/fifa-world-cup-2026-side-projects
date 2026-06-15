"""
Generate SHAP explanations for the trained XGBoost model.
Saves ml/reports/shap_report.html.
"""
import json
import os
import sys
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import pickle
import shap

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "training_dataset.csv")
MODEL_PATH = os.path.join(BASE_DIR, "models", "world_cup_predictor.pkl")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)


def load_model():
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Train model first: {MODEL_PATH}")
    with open(MODEL_PATH, "rb") as f:
        obj = pickle.load(f)
    return obj["model"], obj["features"]


def explain(sample_size: int = 200):
    print("=" * 60)
    print("SHAP Explainability")
    print("=" * 60)

    model, features = load_model()
    df = pd.read_csv(DATA_PATH)
    available = [f for f in features if f in df.columns]
    X = df[available].values.astype(np.float32)

    # Use a subsample for SHAP (TreeExplainer is fast but limit for large sets)
    rng = np.random.RandomState(42)
    idx = rng.choice(len(X), min(sample_size, len(X)), replace=False)
    X_sample = X[idx]

    print(f"Computing SHAP values for {len(X_sample)} samples...")
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_sample)  # shape: (3, n_samples, n_features) or (n_samples, n_features, 3)

    # Handle shape differences between xgboost versions
    if isinstance(shap_values, list):
        # List of arrays: one per class
        shap_arr = np.stack(shap_values, axis=-1)  # (n_samples, n_features, 3)
    else:
        shap_arr = shap_values

    # Mean absolute SHAP per feature (averaged across classes and samples)
    mean_abs_shap = np.abs(shap_arr).mean(axis=(0, -1)) if shap_arr.ndim == 3 else np.abs(shap_arr).mean(axis=0)
    importance_df = pd.DataFrame({
        "feature": available,
        "mean_abs_shap": mean_abs_shap.tolist()
    }).sort_values("mean_abs_shap", ascending=False)

    print("\n[SHAP Feature Importance (top 15)]")
    for _, row in importance_df.head(15).iterrows():
        bar = "#" * int(row["mean_abs_shap"] * 200)
        print(f"  {row['feature']:<35} {row['mean_abs_shap']:.4f} {bar}")

    # Generate prediction example
    print("\n[Sample Prediction Explanation]")
    sample_idx = 0
    sample_X = X_sample[sample_idx:sample_idx+1]
    proba = model.predict_proba(sample_X)[0]
    pred_class = int(np.argmax(proba))
    class_names = ["Home Win", "Draw", "Away Win"]
    print(f"  Prediction: {class_names[pred_class]} ({proba[pred_class]*100:.1f}%)")
    print(f"  Probabilities: Home={proba[0]*100:.1f}% Draw={proba[1]*100:.1f}% Away={proba[2]*100:.1f}%")

    # Top SHAP factors for this prediction
    if shap_arr.ndim == 3:
        sample_shap = shap_arr[sample_idx, :, pred_class]
    else:
        sample_shap = shap_arr[sample_idx, :]

    top_factors = sorted(zip(available, sample_shap.tolist()), key=lambda x: -abs(x[1]))[:5]
    print("  Top factors:")
    for feat, val in top_factors:
        direction = "+" if val > 0 else "-"
        print(f"    {direction} {feat}: {val:+.4f}")

    # Save SHAP report as HTML
    html = generate_shap_html(importance_df, proba, top_factors, class_names, pred_class)
    report_path = os.path.join(REPORTS_DIR, "shap_report.html")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nSHAP report saved: {report_path}")

    # Save importance to JSON for API
    imp_out = importance_df.head(20).to_dict(orient="records")
    imp_path = os.path.join(REPORTS_DIR, "feature_importance.json")
    with open(imp_path, "w") as f:
        json.dump(imp_out, f, indent=2)

    return importance_df


def generate_shap_html(importance_df, sample_proba, top_factors, class_names, pred_class):
    rows = ""
    max_shap = importance_df["mean_abs_shap"].max()
    for _, row in importance_df.head(20).iterrows():
        pct = (row["mean_abs_shap"] / max_shap) * 100
        rows += f"""
        <tr>
          <td style="padding:6px 12px;font-family:monospace;font-size:13px">{row['feature']}</td>
          <td style="padding:6px 12px">
            <div style="background:#4a90d9;height:16px;width:{pct:.1f}%;border-radius:2px"></div>
          </td>
          <td style="padding:6px 12px;text-align:right;font-size:13px">{row['mean_abs_shap']:.4f}</td>
        </tr>"""

    factor_rows = ""
    for feat, val in top_factors:
        color = "#2ecc71" if val > 0 else "#e74c3c"
        factor_rows += f'<li style="margin:6px 0"><span style="color:{color};font-weight:bold">{"▲" if val > 0 else "▼"}</span> {feat}: <code>{val:+.4f}</code></li>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>SHAP Report — World Cup Predictor</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; color: #222; }}
    h1 {{ border-bottom: 2px solid #333; padding-bottom: 8px; }}
    h2 {{ color: #444; margin-top: 32px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th {{ background: #f5f5f5; padding: 8px 12px; text-align: left; font-size: 13px; }}
    tr:hover {{ background: #fafafa; }}
    .prob-bar {{ display: flex; gap: 8px; margin-top: 8px; }}
    .prob-item {{ flex: 1; background: #f0f0f0; border-radius: 4px; padding: 8px; text-align: center; font-size: 13px; }}
    .prob-item.winner {{ background: #d4edda; font-weight: bold; }}
  </style>
</head>
<body>
  <h1>SHAP Report — World Cup Predictor</h1>

  <h2>Sample Prediction</h2>
  <p>Predicted: <strong>{class_names[pred_class]}</strong></p>
  <div class="prob-bar">
    <div class="prob-item {"winner" if pred_class==0 else ""}">Home Win<br><strong>{sample_proba[0]*100:.1f}%</strong></div>
    <div class="prob-item {"winner" if pred_class==1 else ""}">Draw<br><strong>{sample_proba[1]*100:.1f}%</strong></div>
    <div class="prob-item {"winner" if pred_class==2 else ""}">Away Win<br><strong>{sample_proba[2]*100:.1f}%</strong></div>
  </div>

  <h2>Top Factors (This Prediction)</h2>
  <ul>{factor_rows}</ul>

  <h2>Global Feature Importance (Mean |SHAP|)</h2>
  <table>
    <thead><tr><th>Feature</th><th>Importance</th><th>Value</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>

  <p style="color:#888;font-size:12px;margin-top:40px">
    Generated by World Cup Predictor ML Pipeline • SHAP values from XGBoost TreeExplainer
  </p>
</body>
</html>"""


if __name__ == "__main__":
    explain()
