#!/usr/bin/env python3
"""
Stage 1: Pull shot-level event data from Understat via soccerdata.
Loops over 5 leagues x 3 seasons, concatenates results, and saves to CSV.
"""

import time
import pandas as pd
import soccerdata as sd

# Configuration
LEAGUES = [
    "ENG-Premier League",
    "ESP-La Liga",
    "GER-Bundesliga",
    "ITA-Serie A",
    "FRA-Ligue 1",
]
SEASONS = ["2223", "2324", "2425"]

OUTPUT_PATH = "/root/work-stage1-data/raw_shots.csv"
PROJECT_PATH = "/mnt/agents/output/project/raw_shots.csv"

all_dfs = []
failed = []

print("=" * 60)
print("Stage 1: Pulling shot data from Understat")
print(f"Leagues: {len(LEAGUES)} | Seasons: {len(SEASONS)} | Total: {len(LEAGUES) * len(SEASONS)}")
print("=" * 60)

for league in LEAGUES:
    for season in SEASONS:
        print(f"\n[Pulling] {league} | {season}")
        try:
            us = sd.Understat(leagues=league, seasons=season)
            shots = us.read_shot_events()

            if shots is None or shots.empty:
                print(f"  [Warning] No data returned for {league} {season}")
                failed.append((league, season, "empty result"))
                continue

            # Tag with source info
            shots = shots.copy()
            shots["league"] = league
            shots["season"] = season

            all_dfs.append(shots)
            print(f"  [Success] {len(shots)} rows")

        except Exception as e:
            print(f"  [FAILED] {league} {season}: {e}")
            failed.append((league, season, str(e)))

        # Be polite to the API
        time.sleep(1)

print("\n" + "=" * 60)
print("Concatenating all DataFrames...")

if all_dfs:
    combined = pd.concat(all_dfs, ignore_index=True)
    combined.to_csv(OUTPUT_PATH, index=False)
    combined.to_csv(PROJECT_PATH, index=False)

    print(f"\n[Final DataFrame]")
    print(f"  Shape: {combined.shape}")
    print(f"  Columns: {list(combined.columns)}")

    print(f"\n[Preview - first 3 rows of key columns]")
    key_cols = ["player", "team", "X", "Y", "xG", "result", "situation", "shotType", "lastAction"]
    available_cols = [c for c in key_cols if c in combined.columns]
    print(combined[available_cols].head(3).to_string())

    print(f"\n[Saved to]")
    print(f"  {OUTPUT_PATH}")
    print(f"  {PROJECT_PATH}")
else:
    print("[ERROR] No dataframes collected!")
    combined = None

if failed:
    print(f"\n[Failed combinations: {len(failed)}]")
    for league, season, reason in failed:
        print(f"  - {league} | {season}: {reason}")
else:
    print("\n[SUCCESS] All combinations pulled successfully!")
