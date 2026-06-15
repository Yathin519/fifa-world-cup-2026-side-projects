#!/usr/bin/env python3
"""
Pull real shot data from StatsBomb Open Data.
Parallel downloads, SHA256 content-addressable cache, incremental checkpoints.
"""

import hashlib
import json
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request
import urllib.error
import threading

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path("/mnt/agents/output/project-v2")
CACHE_DIR = PROJECT_ROOT / "data" / "cache"
OUTPUT_DIR = PROJECT_ROOT / "data"
CHECKPOINT_PATH = OUTPUT_DIR / "shots_checkpoint.json"
FINAL_OUTPUT_PATH = OUTPUT_DIR / "raw_shots.json"
BATCH_SIZE = 5
MAX_DOWNLOAD_WORKERS = 8
HTTP_TIMEOUT = 300  # 5 minutes per file

COMPETITIONS = [
    {"competition_id": 43, "season_id": 106, "name": "FIFA World Cup 2022", "expected_matches": 64},
    {"competition_id": 55, "season_id": 282, "name": "UEFA Euro 2024", "expected_matches": 51},
    {"competition_id": 223, "season_id": 282, "name": "Copa America 2024", "expected_matches": 32},
    {"competition_id": 43, "season_id": 3, "name": "FIFA World Cup 2018", "expected_matches": 64},
]

GOAL_LINE_X = 120.0
print_lock = threading.Lock()

# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def sha256_hex(content):
    return hashlib.sha256(content).hexdigest()

def cache_path(key):
    return CACHE_DIR / key[:2] / key[2:]

def read_from_cache(url):
    key = sha256_hex(url.encode("utf-8"))
    cpath = cache_path(key)
    if cpath.exists():
        return cpath.read_bytes()
    return None

def write_to_cache(url, content):
    key = sha256_hex(url.encode("utf-8"))
    cpath = cache_path(key)
    cpath.parent.mkdir(parents=True, exist_ok=True)
    cpath.write_bytes(content)

# ---------------------------------------------------------------------------
# HTTP fetch with cache + retry
# ---------------------------------------------------------------------------

def fetch_json(url, max_retries=5):
    """Fetch JSON from URL with caching and retries."""
    cached = read_from_cache(url)
    if cached is not None:
        return json.loads(cached.decode("utf-8"))

    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "StatsBomb-Data-Puller/1.0"})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                content = resp.read()
                write_to_cache(url, content)
                return json.loads(content.decode("utf-8"))
        except urllib.error.HTTPError as e:
            with print_lock:
                print(f"  HTTP {e.code} for {url}", file=sys.stderr)
            if attempt < max_retries - 1:
                time.sleep(2 * (attempt + 1))
            else:
                raise RuntimeError(f"Failed to fetch {url}: HTTP {e.code}") from e
        except Exception as e:
            with print_lock:
                print(f"  Error fetching {url}: {e}", file=sys.stderr)
            if attempt < max_retries - 1:
                time.sleep(2 * (attempt + 1))
            else:
                raise RuntimeError(f"Failed to fetch {url}: {e}") from e

    raise RuntimeError(f"Unreachable: {url}")

def fetch_json_cached_only(url):
    """Only read from cache, don't hit network."""
    cached = read_from_cache(url)
    if cached is not None:
        return json.loads(cached.decode("utf-8"))
    return None

# ---------------------------------------------------------------------------
# Shot extraction
# ---------------------------------------------------------------------------

def classify_body_part(bp):
    if not bp:
        return "Other"
    bp_id = bp.get("id", 0)
    mapping = {40: "RightFoot", 38: "LeftFoot", 39: "Head", 93: "Head"}
    return mapping.get(bp_id, "Other")

def classify_play_pattern(pp):
    if not pp:
        return "Other"
    pp_id = pp.get("id", 0)
    mapping = {
        1: "RegularPlay",
        2: "FromCorner",
        3: "FromFreeKick",
        4: "FromThrowIn",
        6: "FromCounter",
    }
    return mapping.get(pp_id, "Other")

def extract_shot_features(event, match_id, comp_name):
    shot = event.get("shot", {})
    if not shot:
        return None

    location = event.get("location", [None, None])
    x, y = location[0], location[1]

    end_location = shot.get("end_location", [None, None, None])
    end_x = end_location[0] if len(end_location) > 0 else None
    end_y = end_location[1] if len(end_location) > 1 else None

    outcome = shot.get("outcome", {})
    outcome_name = outcome.get("name", "")
    is_goal = 1 if outcome_name == "Goal" else 0
    is_on_target = 1 if outcome_name in ("Goal", "Saved", "Saved To Post") else 0

    body_part = classify_body_part(shot.get("body_part"))
    play_pattern = classify_play_pattern(event.get("play_pattern"))

    shot_type = "Penalty" if shot.get("type", {}).get("id") == 88 else "OpenPlay"

    # Freeze-frame processing
    freeze_frame = shot.get("freeze_frame", [])
    n_defenders_in_cone = None
    nearest_defender_dist = None
    gk_distance_to_goal = None

    if freeze_frame:
        defenders = [ff for ff in freeze_frame if not ff.get("teammate", False)]

        defenders_in_cone = [d for d in defenders if d.get("location", [0])[0] > x]
        n_defenders_in_cone = len(defenders_in_cone)

        min_dist = float("inf")
        for d in defenders:
            dl = d.get("location", [])
            if len(dl) >= 2:
                dx = dl[0] - x
                dy = dl[1] - y
                dist = (dx ** 2 + dy ** 2) ** 0.5
                if dist < min_dist:
                    min_dist = dist
        nearest_defender_dist = min_dist if min_dist != float("inf") else None

        for d in defenders:
            pos = d.get("position", {})
            if pos.get("name", "").lower() in ("goalkeeper", "gk"):
                dl = d.get("location", [])
                if len(dl) >= 1:
                    gk_distance_to_goal = GOAL_LINE_X - dl[0]
                break

    return {
        "shot_id": event["id"],
        "match_id": match_id,
        "competition": comp_name,
        "team": event.get("team", {}).get("name", ""),
        "player": event.get("player", {}).get("name", ""),
        "player_id": event.get("player", {}).get("id"),
        "x": x,
        "y": y,
        "end_x": end_x,
        "end_y": end_y,
        "minute": event.get("minute"),
        "period": event.get("period"),
        "body_part": body_part,
        "play_pattern": play_pattern,
        "under_pressure": bool(event.get("under_pressure", False)),
        "shot_type": shot_type,
        "n_defenders_in_cone": n_defenders_in_cone,
        "nearest_defender_dist": nearest_defender_dist,
        "gk_distance_to_goal": gk_distance_to_goal,
        "is_goal": is_goal,
        "is_on_target": is_on_target,
        "statsbomb_xg": shot.get("statsbomb_xg"),
    }

# ---------------------------------------------------------------------------
# Checkpoint helpers
# ---------------------------------------------------------------------------

def load_checkpoint():
    if CHECKPOINT_PATH.exists():
        with open(CHECKPOINT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"shots": [], "processed_match_ids": []}

def save_checkpoint(state):
    tmp = CHECKPOINT_PATH.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    tmp.replace(CHECKPOINT_PATH)

# ---------------------------------------------------------------------------
# Download helper for parallel fetching
# ---------------------------------------------------------------------------

def download_match_events(match_info):
    """Download events for a single match. Returns (match_id, events_json or None)."""
    match_id = match_info["match_id"]
    comp_name = match_info["comp_name"]
    events_url = (
        f"https://raw.githubusercontent.com/statsbomb/open-data/master/"
        f"data/events/{match_id}.json"
    )
    try:
        events = fetch_json(events_url)
        return {"match_id": match_id, "comp_name": comp_name, "events": events, "error": None}
    except Exception as e:
        return {"match_id": match_id, "comp_name": comp_name, "events": None, "error": str(e)}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    state = load_checkpoint()
    processed_match_ids = set(state["processed_match_ids"])
    all_shots = state["shots"]

    total_matches_expected = sum(c["expected_matches"] for c in COMPETITIONS)
    print(f"Starting pull from {len(COMPETITIONS)} competitions (~{total_matches_expected} matches)")
    print(f"Already processed: {len(processed_match_ids)} matches, {len(all_shots)} shots in checkpoint\n")

    for comp in COMPETITIONS:
        comp_name = comp["name"]
        comp_id = comp["competition_id"]
        season_id = comp["season_id"]

        match_list_url = (
            f"https://raw.githubusercontent.com/statsbomb/open-data/master/"
            f"data/matches/{comp_id}/{season_id}.json"
        )
        print(f"Fetching match list: {comp_name}")
        try:
            matches = fetch_json(match_list_url)
        except RuntimeError as e:
            print(f"CRITICAL FAILURE: {e}", file=sys.stderr)
            sys.exit(1)

        print(f"  -> {len(matches)} matches found")

        matches_to_process = [m for m in matches if m["match_id"] not in processed_match_ids]
        total_remaining = len(matches_to_process)
        print(f"  -> {total_remaining} matches remaining to process")

        if not matches_to_process:
            print(f"  Done with {comp_name}: all matches already processed\n")
            continue

        # Process in batches of BATCH_SIZE, with parallel downloads within each batch
        total_batches = max(1, (total_remaining + BATCH_SIZE - 1) // BATCH_SIZE)
        batch_idx = 0

        for i in range(0, total_remaining, BATCH_SIZE):
            batch = matches_to_process[i : i + BATCH_SIZE]
            batch_idx += 1
            batch_shots = 0

            # Download batch events in parallel
            match_infos = [{"match_id": m["match_id"], "comp_name": comp_name} for m in batch]

            with ThreadPoolExecutor(max_workers=min(len(match_infos), MAX_DOWNLOAD_WORKERS)) as executor:
                future_to_info = {
                    executor.submit(download_match_events, mi): mi for mi in match_infos
                }
                for future in as_completed(future_to_info):
                    result = future.result()
                    match_id = result["match_id"]

                    if result["error"]:
                        print(f"  CRITICAL FAILURE fetching events for match {match_id}: {result['error']}", file=sys.stderr)
                        sys.exit(1)

                    events = result["events"]
                    for event in events:
                        if event.get("type", {}).get("name") == "Shot":
                            shot_feat = extract_shot_features(event, match_id, comp_name)
                            if shot_feat:
                                all_shots.append(shot_feat)
                                batch_shots += 1

                    processed_match_ids.add(match_id)

            # Save checkpoint after every batch
            state["shots"] = all_shots
            state["processed_match_ids"] = sorted(list(processed_match_ids))
            save_checkpoint(state)

            print(f"  {comp_name}: batch {batch_idx}/{total_batches}, +{batch_shots} shots (total: {len(all_shots)})")

        print(f"  Done with {comp_name}: {len(all_shots)} total shots so far\n")

    # Final output
    with open(FINAL_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(all_shots, f, indent=2)

    # Summary
    n_shots = len(all_shots)
    n_goals = sum(1 for s in all_shots if s["is_goal"] == 1)
    goal_rate = n_goals / n_shots * 100 if n_shots else 0

    from collections import Counter
    comp_counts = Counter(s["competition"] for s in all_shots)
    ff_coverage = sum(1 for s in all_shots if s["n_defenders_in_cone"] is not None) / n_shots * 100 if n_shots else 0
    xg_coverage = sum(1 for s in all_shots if s["statsbomb_xg"] is not None) / n_shots * 100 if n_shots else 0
    unique_players = len(set(s["player_id"] for s in all_shots if s["player_id"] is not None))
    unique_matches = len(set(s["match_id"] for s in all_shots))

    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total shots pulled:      {n_shots}")
    print(f"Goals:                   {n_goals} ({goal_rate:.1f}%)")
    print(f"Unique players:          {unique_players}")
    print(f"Unique matches:          {unique_matches}")
    print(f"Freeze frame coverage:   {ff_coverage:.1f}%")
    print(f"StatsBomb xG coverage:   {xg_coverage:.1f}%")
    print()
    print("Shots per competition:")
    for cn, count in sorted(comp_counts.items()):
        print(f"  {cn}: {count}")
    print()
    print(f"Checkpoint saved to:     {CHECKPOINT_PATH}")
    print(f"Final output saved to:   {FINAL_OUTPUT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
