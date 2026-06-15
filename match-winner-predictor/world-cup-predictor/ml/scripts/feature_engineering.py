"""
Feature engineering: build rolling team statistics from StatBomb match data.
Produces ml/data/training_dataset.csv with features + target.

Target: 0=Home Win, 1=Draw, 2=Away Win
"""
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
DATA_DIR = os.path.join(BASE_DIR, "data")


def load_data():
    matches_path = os.path.join(PROC_DIR, "matches_processed.csv")
    xg_path = os.path.join(PROC_DIR, "xg_by_team_match.csv")

    if not os.path.exists(matches_path):
        raise FileNotFoundError(f"Run download_statsbomb.py first: {matches_path}")

    matches = pd.read_csv(matches_path)
    xg_df = pd.read_csv(xg_path) if os.path.exists(xg_path) else pd.DataFrame()
    return matches, xg_df


def compute_outcome(row):
    """0=Home Win, 1=Draw, 2=Away Win"""
    h, a = row["home_score"], row["away_score"]
    if pd.isna(h) or pd.isna(a):
        return np.nan
    h, a = int(h), int(a)
    if h > a:
        return 0
    elif h == a:
        return 1
    else:
        return 2


def build_team_history(matches: pd.DataFrame, xg_df: pd.DataFrame) -> pd.DataFrame:
    """
    For each match, compute rolling 10-match stats for each team
    using only matches BEFORE the current match date (no leakage).
    """
    # Normalize team columns
    matches = matches.copy()
    matches["match_date"] = pd.to_datetime(matches["match_date"], errors="coerce")
    matches["home_score"] = pd.to_numeric(matches["home_score"], errors="coerce")
    matches["away_score"] = pd.to_numeric(matches["away_score"], errors="coerce")
    matches["outcome"] = matches.apply(compute_outcome, axis=1)
    matches = matches.dropna(subset=["outcome", "match_date"])
    matches = matches.sort_values("match_date").reset_index(drop=True)

    # Normalize team names (handle nested dicts from statsbombpy)
    for col in ["home_team", "away_team"]:
        if col in matches.columns:
            if matches[col].dtype == object:
                try:
                    parsed = matches[col].apply(lambda x: eval(x)["home_team_name"] if col == "home_team" else eval(x)["away_team_name"] if isinstance(x, str) and x.startswith("{") else x)
                    matches[col] = parsed
                except Exception:
                    pass

    # Merge xG data
    has_xg = len(xg_df) > 0
    if has_xg:
        xg_df["team"] = xg_df["team"].astype(str).str.strip()

    # Build flat team-match records
    records = []
    for _, row in matches.iterrows():
        mid = row["match_id"]
        date = row["match_date"]
        home = str(row.get("home_team", "")).strip()
        away = str(row.get("away_team", "")).strip()
        hs = row["home_score"]
        as_ = row["away_score"]

        home_xg, away_xg = 0.0, 0.0
        home_shots, away_shots = 0, 0
        home_sot, away_sot = 0, 0

        if has_xg:
            mxg = xg_df[xg_df["match_id"] == mid]
            h_xg_row = mxg[mxg["team"] == home]
            a_xg_row = mxg[mxg["team"] == away]
            if len(h_xg_row):
                home_xg = float(h_xg_row["xg"].iloc[0])
                home_shots = int(h_xg_row["shots"].iloc[0])
                home_sot = int(h_xg_row["shots_on_target"].iloc[0])
            if len(a_xg_row):
                away_xg = float(a_xg_row["xg"].iloc[0])
                away_shots = int(a_xg_row["shots"].iloc[0])
                away_sot = int(a_xg_row["shots_on_target"].iloc[0])

        records.append({
            "match_id": mid, "match_date": date,
            "home_team": home, "away_team": away,
            "home_score": hs, "away_score": as_,
            "home_xg": home_xg, "away_xg": away_xg,
            "home_shots": home_shots, "away_shots": away_shots,
            "home_sot": home_sot, "away_sot": away_sot,
            "outcome": int(row["outcome"]),
        })

    df = pd.DataFrame(records)
    return df


def rolling_team_stats(df: pd.DataFrame, window: int = 10) -> pd.DataFrame:
    """
    For each match i, compute rolling-window stats for home and away team
    using only matches before match i. No data leakage.
    """
    # Build per-team match history (from either home or away perspective)
    team_records = []
    for _, row in df.iterrows():
        # Home perspective
        team_records.append({
            "team": row["home_team"], "date": row["match_date"],
            "match_id": row["match_id"],
            "goals_for": row["home_score"], "goals_against": row["away_score"],
            "xg": row["home_xg"], "xga": row["away_xg"],
            "shots": row["home_shots"], "sot": row["home_sot"],
            "win": 1 if row["outcome"] == 0 else 0,
            "draw": 1 if row["outcome"] == 1 else 0,
            "loss": 1 if row["outcome"] == 2 else 0,
        })
        # Away perspective
        team_records.append({
            "team": row["away_team"], "date": row["match_date"],
            "match_id": row["match_id"],
            "goals_for": row["away_score"], "goals_against": row["home_score"],
            "xg": row["away_xg"], "xga": row["home_xg"],
            "shots": row["away_shots"], "sot": row["away_sot"],
            "win": 1 if row["outcome"] == 2 else 0,
            "draw": 1 if row["outcome"] == 1 else 0,
            "loss": 1 if row["outcome"] == 0 else 0,
        })

    team_df = pd.DataFrame(team_records).sort_values(["team", "date"]).reset_index(drop=True)
    STAT_COLS = ["goals_for", "goals_against", "xg", "xga", "shots", "sot", "win", "draw", "loss"]

    # Explicit loop avoids pandas 3.x groupby.apply column-drop behavior
    parts = []
    for team in team_df["team"].unique():
        g = team_df[team_df["team"] == team].copy().reset_index(drop=True)
        rolled = g[STAT_COLS].shift(1).rolling(window, min_periods=1).mean()
        rolled.columns = [f"avg_{c}" for c in STAT_COLS]
        result = pd.concat([g[["team", "date", "match_id"]], rolled], axis=1)
        parts.append(result)

    team_stats = pd.concat(parts, ignore_index=True)
    team_stats["avg_goal_diff"] = team_stats["avg_goals_for"] - team_stats["avg_goals_against"]
    team_stats["form_score"] = team_stats["avg_win"] * 3 + team_stats["avg_draw"] * 1
    return team_stats


def build_features(df: pd.DataFrame, team_stats: pd.DataFrame) -> pd.DataFrame:
    """Join match rows with pre-match team statistics."""
    rows = []
    for _, row in df.iterrows():
        mid = row["match_id"]
        home = row["home_team"]
        away = row["away_team"]

        h_stats = team_stats[(team_stats["match_id"] == mid) & (team_stats["team"] == home)]
        a_stats = team_stats[(team_stats["match_id"] == mid) & (team_stats["team"] == away)]

        if len(h_stats) == 0 or len(a_stats) == 0:
            continue

        h = h_stats.iloc[0]
        a = a_stats.iloc[0]

        feat = {
            "match_id": mid,
            "home_team": home,
            "away_team": away,
            "outcome": row["outcome"],
            # Home team features
            "home_avg_goals_for":     h["avg_goals_for"],
            "home_avg_goals_against": h["avg_goals_against"],
            "home_avg_xg":            h["avg_xg"],
            "home_avg_xga":           h["avg_xga"],
            "home_avg_shots":         h["avg_shots"],
            "home_avg_sot":           h["avg_sot"],
            "home_avg_wins":          h["avg_win"],
            "home_avg_draws":         h["avg_draw"],
            "home_avg_losses":        h["avg_loss"],
            "home_goal_diff":         h["avg_goal_diff"],
            "home_form_score":        h["form_score"],
            # Away team features
            "away_avg_goals_for":     a["avg_goals_for"],
            "away_avg_goals_against": a["avg_goals_against"],
            "away_avg_xg":            a["avg_xg"],
            "away_avg_xga":           a["avg_xga"],
            "away_avg_shots":         a["avg_shots"],
            "away_avg_sot":           a["avg_sot"],
            "away_avg_wins":          a["avg_win"],
            "away_avg_draws":         a["avg_draw"],
            "away_avg_losses":        a["avg_loss"],
            "away_goal_diff":         a["avg_goal_diff"],
            "away_form_score":        a["form_score"],
            # Differential features
            "xg_diff":           h["avg_xg"] - a["avg_xg"],
            "goal_diff_diff":    h["avg_goal_diff"] - a["avg_goal_diff"],
            "form_diff":         h["form_score"] - a["form_score"],
            "shots_diff":        h["avg_shots"] - a["avg_shots"],
            "defense_diff":      a["avg_goals_against"] - h["avg_goals_against"],
        }
        rows.append(feat)

    return pd.DataFrame(rows)


def main():
    print("=" * 60)
    print("Feature Engineering")
    print("=" * 60)

    matches, xg_df = load_data()
    print(f"Loaded {len(matches)} matches, {len(xg_df)} xG records")

    df = build_team_history(matches, xg_df)
    print(f"Built {len(df)} match records with scores")

    team_stats = rolling_team_stats(df, window=10)
    print(f"Computed rolling stats for {team_stats['team'].nunique()} teams")

    features = build_features(df, team_stats)
    print(f"Built {len(features)} feature rows")

    # Drop rows with too many NaNs
    feat_cols = [c for c in features.columns if c not in ["match_id","home_team","away_team","outcome"]]
    features = features.dropna(subset=feat_cols, how="any")
    print(f"After NaN drop: {len(features)} rows")

    out_path = os.path.join(DATA_DIR, "training_dataset.csv")
    features.to_csv(out_path, index=False)
    print(f"\nDataset saved: {out_path}")
    print(f"Shape: {features.shape}")
    print(f"Outcome distribution:\n{features['outcome'].value_counts().sort_index()}")


if __name__ == "__main__":
    main()
