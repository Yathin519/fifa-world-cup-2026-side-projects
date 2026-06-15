#!/usr/bin/env python3
"""
Stage 1: Pull shot-level event data from Understat via direct HTTP requests.
Uses HTML parsing to extract hex-escaped JSON data from match pages.
"""

import time
import json
import re
import html
import requests
import pandas as pd

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

LEAGUES = {
    "ENG-Premier League": "EPL",
    "ESP-La Liga": "La_liga",
    "GER-Bundesliga": "Bundesliga",
    "ITA-Serie A": "Serie_A",
    "FRA-Ligue 1": "Ligue_1",
}
SEASONS = ["2223", "2324", "2425"]

OUTPUT_PATH = "/root/work-stage1-data/raw_shots.csv"
PROJECT_PATH = "/mnt/agents/output/project/raw_shots.csv"


def decode_hex_json(hex_str):
    """Decode a hex-escaped JSON string like \\x7B\\x22... to a Python object."""
    try:
        # Convert \xNN sequences to bytes
        hex_clean = hex_str.replace("\\x", "")
        decoded = bytes.fromhex(hex_clean).decode("utf-8")
        return json.loads(decoded)
    except Exception:
        return None


def extract_vars_from_page(page_text):
    """Extract all var = JSON.parse('\\x...') variables from a page."""
    results = {}
    pattern = r"var\s+(\w+)\s*=\s*JSON\.parse\('((?:\\x[0-9a-fA-F]{2})+)'\)"
    for name, hex_data in re.findall(pattern, page_text):
        decoded = decode_hex_json(hex_data)
        if decoded is not None:
            results[name] = decoded
    return results


def get_match_ids_for_league_season(league_code, season):
    """Get match IDs by scraping the league page."""
    url = f"https://understat.com/league/{league_code}/{season}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    
    vars_data = extract_vars_from_page(resp.text)
    
    # Try datesData first (contains match info)
    if "datesData" in vars_data:
        matches = vars_data["datesData"]
        match_ids = []
        for m in matches:
            if isinstance(m, dict) and m.get("isResult"):
                match_ids.append(str(m["id"]))
        return match_ids
    
    # Fallback: try to find match IDs from any other data
    # Also try extracting from script tags more broadly
    scripts = re.findall(r"<script>(.*?)</script>", resp.text, re.DOTALL)
    for script in scripts:
        ids = re.findall(r"match_id\s*:\s*(\d+)", script)
        if ids:
            return list(set(ids))
    
    return []


def get_shots_for_match(match_id):
    """Get shot data for a single match."""
    url = f"https://understat.com/match/{match_id}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    
    vars_data = extract_vars_from_page(resp.text)
    
    if "shotsData" in vars_data:
        shots = vars_data["shotsData"]
        # shotsData is a dict with 'h' and 'a' keys (home/away)
        all_shots = []
        for side in ["h", "a"]:
            if side in shots and isinstance(shots[side], list):
                for shot in shots[side]:
                    shot["side"] = side
                    shot["match_id"] = match_id
                all_shots.extend(shots[side])
        return all_shots
    
    return []


def main():
    print("=" * 60)
    print("Stage 1: Pulling shot data from Understat (direct HTTP)")
    print(f"Leagues: {len(LEAGUES)} | Seasons: {len(SEASONS)}")
    print("=" * 60)
    
    all_shots = []
    failed_combos = []
    total_matches = 0
    
    for league_name, league_code in LEAGUES.items():
        for season in SEASONS:
            # Convert season format: "2223" -> "2022" for Understat URL
            season_year = "20" + season[:2]
            
            print(f"\n[{league_name} | {season}]")
            try:
                match_ids = get_match_ids_for_league_season(league_code, season_year)
                print(f"  Found {len(match_ids)} matches")
                
                if not match_ids:
                    failed_combos.append((league_name, season, "no matches found"))
                    continue
                
                league_shots = []
                for i, mid in enumerate(match_ids):
                    try:
                        shots = get_shots_for_match(mid)
                        league_shots.extend(shots)
                        total_matches += 1
                        if (i + 1) % 10 == 0:
                            print(f"  Processed {i+1}/{len(match_ids)} matches...")
                    except Exception as e:
                        print(f"  [Warning] Match {mid}: {e}")
                    time.sleep(0.5)  # Be polite
                
                print(f"  Collected {len(league_shots)} shots")
                
                # Tag with league/season
                for shot in league_shots:
                    shot["league"] = league_name
                    shot["season"] = season
                
                all_shots.extend(league_shots)
                
            except Exception as e:
                print(f"  [FAILED] {league_name} {season}: {e}")
                failed_combos.append((league_name, season, str(e)))
            
            time.sleep(1)
    
    print("\n" + "=" * 60)
    
    if all_shots:
        df = pd.DataFrame(all_shots)
        df.to_csv(OUTPUT_PATH, index=False)
        df.to_csv(PROJECT_PATH, index=False)
        
        print(f"[FINAL RESULTS]")
        print(f"  Total matches processed: {total_matches}")
        print(f"  Total shots: {len(df)}")
        print(f"  Shape: {df.shape}")
        print(f"  Columns: {list(df.columns)}")
        
        # Preview key columns
        key_cols = ["player", "team", "X", "Y", "xG", "result", "situation", "shotType", "lastAction"]
        available = [c for c in key_cols if c in df.columns]
        if available:
            print(f"\n[Preview - key columns]")
            print(df[available].head(3).to_string())
        
        print(f"\n[Saved to]")
        print(f"  {OUTPUT_PATH}")
        print(f"  {PROJECT_PATH}")
    else:
        print("[ERROR] No shots collected!")
        df = None
    
    if failed_combos:
        print(f"\n[Failed combinations: {len(failed_combos)}]")
        for ln, s, r in failed_combos:
            print(f"  - {ln} | {s}: {r}")
    
    return df


if __name__ == "__main__":
    main()
