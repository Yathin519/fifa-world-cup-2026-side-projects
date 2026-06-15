"""
World Cup 2026 Match Outcome Predictor
======================================
Pulls 10 years of international match results, builds Elo ratings, recent-form,
goals-scored and home-advantage features, trains a multinomial logistic regression
(home win / draw / away win), and predicts all 72 group-stage matches of the
2026 FIFA World Cup (Mexico-USA-Canada).

Tech stack: pandas, scikit-learn, requests, seaborn
"""

import io
import requests
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, log_loss, confusion_matrix

# ----------------------------------------------------------------------------
# 1. PULL DATA
# ----------------------------------------------------------------------------
DATA_URL = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"

def load_results() -> pd.DataFrame:
    """Download the full international results history (1872-present)."""
    resp = requests.get(DATA_URL, timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text), parse_dates=["date"])
    df = df.dropna(subset=["home_score", "away_score"])
    df["neutral"] = df["neutral"].astype(bool)
    return df.sort_values("date").reset_index(drop=True)


# ----------------------------------------------------------------------------
# 2. ELO RATINGS  (World-Football-Elo style: K=40, goal-diff multiplier,
#    +100 rating-point home advantage on non-neutral pitches)
# ----------------------------------------------------------------------------
HOME_ADV = 100
K = 40

def goal_diff_multiplier(gd: int) -> float:
    gd = abs(gd)
    if gd <= 1:
        return 1.0
    if gd == 2:
        return 1.5
    return (11 + gd) / 8


def compute_elo(df: pd.DataFrame):
    """Run Elo updates chronologically; return final ratings + per-match pre-match snapshots."""
    ratings = {}
    pre_home, pre_away = [], []

    for row in df.itertuples(index=False):
        rh = ratings.get(row.home_team, 1500.0)
        ra = ratings.get(row.away_team, 1500.0)
        pre_home.append(rh)
        pre_away.append(ra)

        adv = 0 if row.neutral else HOME_ADV
        exp_home = 1 / (1 + 10 ** (-(rh - ra + adv) / 400))
        actual_home = 1.0 if row.home_score > row.away_score else (0.5 if row.home_score == row.away_score else 0.0)
        delta = K * goal_diff_multiplier(row.home_score - row.away_score) * (actual_home - exp_home)

        ratings[row.home_team] = rh + delta
        ratings[row.away_team] = ra - delta

    df = df.copy()
    df["elo_home_pre"] = pre_home
    df["elo_away_pre"] = pre_away
    return df, ratings


# ----------------------------------------------------------------------------
# 3. FEATURE ENGINEERING: recent form, goals scored/conceded, home advantage
# ----------------------------------------------------------------------------
FORM_WINDOW = 5

def build_features(df: pd.DataFrame, cutoff: pd.Timestamp):
    """
    Walk through matches chronologically, keep a rolling history per team, and
    emit one training row per match (only once both teams have >= FORM_WINDOW
    prior matches, and only for matches on/after `cutoff`).
    """
    history = {}  # team -> list of dicts(points, scored, conceded)
    rows = []

    def roll(team, key):
        h = history.get(team, [])
        if len(h) < FORM_WINDOW:
            return None
        chunk = h[-FORM_WINDOW:]
        return float(np.mean([x[key] for x in chunk]))

    for row in df.itertuples(index=False):
        h_hist = history.setdefault(row.home_team, [])
        a_hist = history.setdefault(row.away_team, [])

        if row.date >= cutoff and len(h_hist) >= FORM_WINDOW and len(a_hist) >= FORM_WINDOW:
            if row.home_score > row.away_score:
                label = 0   # home win
            elif row.home_score == row.away_score:
                label = 1   # draw
            else:
                label = 2   # away win

            rows.append({
                "date": row.date, "home": row.home_team, "away": row.away_team,
                "elo_diff": row.elo_home_pre - row.elo_away_pre,
                "form_diff": roll(row.home_team, "points") - roll(row.away_team, "points"),
                "gs_diff": roll(row.home_team, "scored") - roll(row.away_team, "scored"),
                "gc_diff": roll(row.home_team, "conceded") - roll(row.away_team, "conceded"),
                "home_adv": 0 if row.neutral else 1,
                "label": label,
            })

        # update rolling history AFTER recording features (no leakage)
        h_pts = 3 if row.home_score > row.away_score else (1 if row.home_score == row.away_score else 0)
        a_pts = 3 if row.away_score > row.home_score else (1 if row.home_score == row.away_score else 0)
        h_hist.append({"points": h_pts, "scored": row.home_score, "conceded": row.away_score})
        a_hist.append({"points": a_pts, "scored": row.away_score, "conceded": row.home_score})

    return pd.DataFrame(rows), history


# ----------------------------------------------------------------------------
# 4. TRAIN / EVALUATE LOGISTIC REGRESSION
# ----------------------------------------------------------------------------
FEATURE_COLS = ["elo_diff", "form_diff", "gs_diff", "gc_diff", "home_adv"]
SCALED_COLS = ["elo_diff", "form_diff", "gs_diff", "gc_diff"]   # home_adv stays binary/-1/0/1

def train_model(features: pd.DataFrame):
    features = features.sort_values("date")
    X = features[FEATURE_COLS].copy()
    y = features["label"].values

    # chronological 80/20 split (no shuffling -> avoids look-ahead leakage)
    split = int(len(features) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y[:split], y[split:]

    scaler = StandardScaler()
    X_train_scaled = X_train.copy()
    X_test_scaled = X_test.copy()
    X_train_scaled[SCALED_COLS] = scaler.fit_transform(X_train[SCALED_COLS])
    X_test_scaled[SCALED_COLS] = scaler.transform(X_test[SCALED_COLS])

    model = LogisticRegression(multi_class="multinomial", max_iter=2000, C=1.0)
    model.fit(X_train_scaled, y_train)

    preds = model.predict(X_test_scaled)
    proba = model.predict_proba(X_test_scaled)
    acc = accuracy_score(y_test, preds)
    ll = log_loss(y_test, proba, labels=[0, 1, 2])
    majority_acc = (y_test == 0).mean()

    print(f"Test accuracy:        {acc:.3f}")
    print(f"Majority-class baseline: {majority_acc:.3f}")
    print(f"Log loss:             {ll:.3f}")

    # --- seaborn visualisations -------------------------------------------
    cm = confusion_matrix(y_test, preds, labels=[0, 1, 2])
    plt.figure(figsize=(5, 4))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                xticklabels=["Home win", "Draw", "Away win"],
                yticklabels=["Home win", "Draw", "Away win"])
    plt.title("Confusion matrix (held-out test set)")
    plt.ylabel("Actual")
    plt.xlabel("Predicted")
    plt.tight_layout()
    plt.savefig("confusion_matrix.png", dpi=150)
    plt.close()

    coefs = pd.DataFrame(model.coef_, columns=FEATURE_COLS,
                         index=["Home win", "Draw", "Away win"])
    plt.figure(figsize=(7, 4))
    sns.heatmap(coefs, annot=True, cmap="coolwarm", center=0)
    plt.title("Logistic regression coefficients by class")
    plt.tight_layout()
    plt.savefig("model_coefficients.png", dpi=150)
    plt.close()

    return model, scaler


# ----------------------------------------------------------------------------
# 5. PREDICT 2026 WORLD CUP GROUP-STAGE FIXTURES
# ----------------------------------------------------------------------------
HOST_NATIONS = {"Mexico", "Canada", "United States"}

# (group, home_team, away_team, city, host_advantage)
#   host_advantage: +1 -> listed home team is the true host nation
#                   -1 -> listed away team is the true host nation (advantage flips)
#                    0 -> neutral venue for both teams
GROUP_STAGE_FIXTURES = [
    ("A", "Mexico", "South Africa", "Mexico City", 1),
    ("A", "South Korea", "Czech Republic", "Zapopan", 0),
    ("B", "Canada", "Bosnia and Herzegovina", "Toronto", 1),
    ("D", "United States", "Paraguay", "Los Angeles", 1),
    ("B", "Qatar", "Switzerland", "Santa Clara", 0),
    ("C", "Brazil", "Morocco", "New Jersey", 0),
    ("C", "Haiti", "Scotland", "Foxborough", 0),
    ("D", "Australia", "Turkey", "Vancouver", 0),
    ("E", "Germany", "Curaçao", "Houston", 0),
    ("F", "Netherlands", "Japan", "Arlington", 0),
    ("E", "Ivory Coast", "Ecuador", "Philadelphia", 0),
    ("F", "Sweden", "Tunisia", "Guadalupe", 0),
    ("H", "Spain", "Cape Verde", "Atlanta", 0),
    ("G", "Belgium", "Egypt", "Seattle", 0),
    ("H", "Saudi Arabia", "Uruguay", "Miami", 0),
    ("G", "Iran", "New Zealand", "Los Angeles", 0),
    ("I", "France", "Senegal", "New Jersey", 0),
    ("I", "Iraq", "Norway", "Foxborough", 0),
    ("J", "Argentina", "Algeria", "Kansas City", 0),
    ("J", "Austria", "Jordan", "Santa Clara", 0),
    ("K", "Portugal", "DR Congo", "Houston", 0),
    ("L", "England", "Croatia", "Arlington", 0),
    ("L", "Ghana", "Panama", "Toronto", 0),
    ("K", "Uzbekistan", "Colombia", "Mexico City", 0),
    ("A", "Czech Republic", "South Africa", "Atlanta", 0),
    ("B", "Switzerland", "Bosnia and Herzegovina", "Los Angeles", 0),
    ("B", "Canada", "Qatar", "Vancouver", 1),
    ("A", "Mexico", "South Korea", "Zapopan", 1),
    ("D", "United States", "Australia", "Seattle", 1),
    ("C", "Scotland", "Morocco", "Foxborough", 0),
    ("C", "Brazil", "Haiti", "Philadelphia", 0),
    ("D", "Turkey", "Paraguay", "Santa Clara", 0),
    ("F", "Netherlands", "Sweden", "Houston", 0),
    ("E", "Germany", "Ivory Coast", "Toronto", 0),
    ("E", "Ecuador", "Curaçao", "Kansas City", 0),
    ("F", "Tunisia", "Japan", "Guadalupe", 0),
    ("H", "Spain", "Saudi Arabia", "Atlanta", 0),
    ("G", "Belgium", "Iran", "Los Angeles", 0),
    ("H", "Uruguay", "Cape Verde", "Miami", 0),
    ("G", "New Zealand", "Egypt", "Vancouver", 0),
    ("J", "Argentina", "Austria", "Arlington", 0),
    ("I", "France", "Iraq", "Philadelphia", 0),
    ("I", "Norway", "Senegal", "Toronto", 0),
    ("J", "Jordan", "Algeria", "Santa Clara", 0),
    ("K", "Portugal", "Uzbekistan", "Houston", 0),
    ("L", "England", "Ghana", "Foxborough", 0),
    ("L", "Panama", "Croatia", "Foxborough", 0),
    ("K", "Colombia", "DR Congo", "Zapopan", 0),
    ("B", "Switzerland", "Canada", "Vancouver", -1),
    ("B", "Bosnia and Herzegovina", "Qatar", "Seattle", 0),
    ("C", "Morocco", "Haiti", "Atlanta", 0),
    ("C", "Scotland", "Brazil", "Miami", 0),
    ("A", "South Africa", "South Korea", "Guadalupe", 0),
    ("A", "Czech Republic", "Mexico", "Mexico City", -1),
    ("E", "Curaçao", "Ivory Coast", "Philadelphia", 0),
    ("E", "Ecuador", "Germany", "New Jersey", 0),
    ("F", "Tunisia", "Netherlands", "Kansas City", 0),
    ("F", "Japan", "Sweden", "Arlington", 0),
    ("D", "Turkey", "United States", "Los Angeles", -1),
    ("D", "Paraguay", "Australia", "Santa Clara", 0),
    ("I", "Norway", "France", "Foxborough", 0),
    ("I", "Senegal", "Iraq", "Toronto", 0),
    ("H", "Cape Verde", "Saudi Arabia", "Houston", 0),
    ("H", "Uruguay", "Spain", "Zapopan", 0),
    ("G", "New Zealand", "Belgium", "Vancouver", 0),
    ("G", "Egypt", "Iran", "Seattle", 0),
    ("L", "Panama", "England", "New Jersey", 0),
    ("L", "Croatia", "Ghana", "Philadelphia", 0),
    ("K", "Colombia", "Portugal", "Miami", 0),
    ("K", "DR Congo", "Uzbekistan", "Atlanta", 0),
    ("J", "Algeria", "Austria", "Kansas City", 0),
    ("J", "Jordan", "Argentina", "Arlington", 0),
]


def current_team_stats(history: dict, ratings: dict):
    stats = {}
    for team, hist in history.items():
        if len(hist) < FORM_WINDOW:
            continue
        chunk = hist[-FORM_WINDOW:]
        stats[team] = {
            "elo": ratings[team],
            "form": float(np.mean([x["points"] for x in chunk])),
            "gs": float(np.mean([x["scored"] for x in chunk])),
            "gc": float(np.mean([x["conceded"] for x in chunk])),
        }
    return stats


def predict_fixtures(model, scaler, team_stats):
    rows = []
    for group, home, away, city, host_adv in GROUP_STAGE_FIXTURES:
        h, a = team_stats[home], team_stats[away]
        raw = pd.DataFrame([{
            "elo_diff": h["elo"] - a["elo"],
            "form_diff": h["form"] - a["form"],
            "gs_diff": h["gs"] - a["gs"],
            "gc_diff": h["gc"] - a["gc"],
            "home_adv": host_adv,
        }])
        scaled = raw.copy()
        scaled[SCALED_COLS] = scaler.transform(raw[SCALED_COLS])
        p_home, p_draw, p_away = model.predict_proba(scaled[FEATURE_COLS])[0]

        outcome = max([(p_home, home), (p_draw, "Draw"), (p_away, away)])[1]
        rows.append({
            "group": group, "home": home, "away": away, "venue": city,
            "p_home_win": round(p_home, 3), "p_draw": round(p_draw, 3), "p_away_win": round(p_away, 3),
            "elo_diff": round(raw["elo_diff"].iloc[0]),
            "predicted_outcome": outcome,
            "confidence": round(max(p_home, p_draw, p_away), 3),
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------
def main():
    print("Downloading match history...")
    results = load_results()

    print("Computing Elo ratings...")
    results, final_ratings = compute_elo(results)

    cutoff = results["date"].max() - pd.DateOffset(years=10)
    print(f"Building features for matches since {cutoff.date()}...")
    features, history = build_features(results, cutoff)
    print(f"Training examples: {len(features)}")

    print("Training logistic regression model...")
    model, scaler = train_model(features)

    print("Predicting 2026 World Cup group-stage outcomes...")
    team_stats = current_team_stats(history, final_ratings)
    predictions = predict_fixtures(model, scaler, team_stats)
    predictions.to_csv("wc2026_group_stage_predictions.csv", index=False)
    print(predictions.to_string(index=False))
    print("\nSaved predictions to wc2026_group_stage_predictions.csv")
    print("Saved charts to confusion_matrix.png and model_coefficients.png")


if __name__ == "__main__":
    main()
