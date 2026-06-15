"""
Download StatBomb open data: competitions, matches, events.
Saves raw JSON to ml/data/raw/ and compiled CSVs to ml/data/processed/.
"""
import json
import os
import sys
import warnings
warnings.filterwarnings("ignore")

import pandas as pd
from statsbombpy import sb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(PROC_DIR, exist_ok=True)

# StatBomb open-data competitions available without credentials
# Uses local cached JSON from statsbombpy package
CREDS = {"user": "guest", "passwd": "guest"}

def get_competitions():
    print("Fetching competitions...")
    comps = sb.competitions()
    path = os.path.join(RAW_DIR, "competitions.csv")
    comps.to_csv(path, index=False)
    print(f"  {len(comps)} competitions saved")
    return comps

def get_all_matches(comps: pd.DataFrame) -> pd.DataFrame:
    """Pull match metadata for all open-data competitions."""
    all_matches = []
    total = len(comps)
    for i, (_, row) in enumerate(comps.iterrows()):
        cid = int(row["competition_id"])
        sid = int(row["season_id"])
        try:
            matches = sb.matches(competition_id=cid, season_id=sid)
            if matches is not None and len(matches) > 0:
                matches["competition_id"] = cid
                matches["season_id"] = sid
                matches["competition_name"] = row["competition_name"]
                all_matches.append(matches)
                print(f"  [{i+1}/{total}] {row['competition_name']} {row['season_name']}: {len(matches)} matches")
        except Exception as e:
            pass  # Skip unavailable competitions

    if not all_matches:
        print("No matches found!")
        return pd.DataFrame()

    df = pd.concat(all_matches, ignore_index=True)
    path = os.path.join(RAW_DIR, "all_matches.csv")
    df.to_csv(path, index=False)
    print(f"\n  Total: {len(df)} matches saved to {path}")
    return df

def get_shot_xg_summary(matches_df: pd.DataFrame, max_matches: int = 2000) -> pd.DataFrame:
    """
    For each match, pull shot events and aggregate xG per team.
    Returns a DataFrame with match_id, team, total_xg, shots, shots_on_target.
    Limits to max_matches to avoid extremely long runtimes.
    """
    print(f"\nFetching xG data (up to {max_matches} matches)...")
    records = []
    sample = matches_df.head(max_matches)
    total = len(sample)

    for i, (_, row) in enumerate(sample.iterrows()):
        mid = int(row["match_id"])
        try:
            events = sb.events(match_id=mid)
            shots = events[events["type"] == "Shot"] if "type" in events.columns else pd.DataFrame()
            if len(shots) == 0:
                continue

            for team in shots["team"].unique():
                t_shots = shots[shots["team"] == team]
                xg_col = "shot_statsbomb_xg" if "shot_statsbomb_xg" in t_shots.columns else None
                total_xg = t_shots[xg_col].sum() if xg_col else 0.0
                sot = t_shots[t_shots.get("shot_outcome", pd.Series()) == "Goal"].shape[0] if "shot_outcome" in t_shots.columns else 0
                records.append({
                    "match_id": mid,
                    "team": team,
                    "xg": round(float(total_xg), 4),
                    "shots": len(t_shots),
                    "shots_on_target": int(t_shots["shot_outcome"].isin(["Goal", "Saved"]).sum()) if "shot_outcome" in t_shots.columns else 0,
                })
            if (i + 1) % 100 == 0:
                print(f"  Processed {i+1}/{total} matches...")
        except Exception:
            pass

    df = pd.DataFrame(records)
    path = os.path.join(PROC_DIR, "xg_by_team_match.csv")
    df.to_csv(path, index=False)
    print(f"  xG data: {len(df)} team-match records saved")
    return df

if __name__ == "__main__":
    print("=" * 60)
    print("StatBomb Open Data Download")
    print("=" * 60)

    comps = get_competitions()
    matches = get_all_matches(comps)

    if len(matches) > 0:
        # Save processed match list
        key_cols = [c for c in [
            "match_id","match_date","kick_off","competition_id","competition_name",
            "season_id","home_team","away_team","home_score","away_score",
            "match_status","match_week","competition_stage"
        ] if c in matches.columns]
        matches[key_cols].to_csv(os.path.join(PROC_DIR, "matches_processed.csv"), index=False)

        # Fetch xG — limit to keep runtime reasonable
        max_m = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
        get_shot_xg_summary(matches, max_matches=max_m)

    print("\nDownload complete.")
