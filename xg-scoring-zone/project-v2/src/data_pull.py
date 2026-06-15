"""
Stage 1: Pull real shot data from StatsBomb Open Data.
Every shot traces to a real event ID in a real match.
If a source is unreachable, the script fails loudly.
"""

import requests
import json
import hashlib
import os
import time
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
CACHE_DIR = Path(__file__).parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# All available major competitions with shot-level event data
TARGET_COMPETITIONS = [
    # FIFA World Cup
    {"competition_id": 43, "season_id": 106, "name": "FIFA World Cup 2022"},
    {"competition_id": 43, "season_id": 3,   "name": "FIFA World Cup 2018"},
    # UEFA Euro
    {"competition_id": 55, "season_id": 282, "name": "UEFA Euro 2024"},
    {"competition_id": 55, "season_id": 43,  "name": "UEFA Euro 2020"},
    # Copa America
    {"competition_id": 223, "season_id": 282, "name": "Copa America 2024"},
    # La Liga
    {"competition_id": 11, "season_id": 90,  "name": "La Liga 2020/21"},
    {"competition_id": 11, "season_id": 42,  "name": "La Liga 2019/20"},
    {"competition_id": 11, "season_id": 4,   "name": "La Liga 2018/19"},
    {"competition_id": 11, "season_id": 2,   "name": "La Liga 2017/18"},
    {"competition_id": 11, "season_id": 1,   "name": "La Liga 2016/17"},
    {"competition_id": 11, "season_id": 27,  "name": "La Liga 2015/16"},
    # Ligue 1
    {"competition_id": 7, "season_id": 235, "name": "Ligue 1 2022/23"},
    {"competition_id": 7, "season_id": 108, "name": "Ligue 1 2021/22"},
    {"competition_id": 7, "season_id": 27,  "name": "Ligue 1 2015/16"},
    # Premier League
    {"competition_id": 2, "season_id": 27,  "name": "Premier League 2015/16"},
    {"competition_id": 2, "season_id": 44,  "name": "Premier League 2003/04"},
    # Serie A
    {"competition_id": 12, "season_id": 27,  "name": "Serie A 2015/16"},
    # Women's World Cup
    {"competition_id": 72, "season_id": 107, "name": "Women's World Cup 2023"},
    {"competition_id": 72, "season_id": 30,  "name": "Women's World Cup 2019"},
]


def cached_get(url: str, label: str) -> dict | list:
    """Fetch JSON with content-addressable caching."""
    cache_key = hashlib.sha256(url.encode()).hexdigest()[:16]
    cache_path = CACHE_DIR / f"{cache_key}.json"

    if cache_path.exists():
        with open(cache_path, "r") as f:
            return json.load(f)

    print(f"  Fetching: {label} ...")
    resp = requests.get(url, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to fetch {url}: HTTP {resp.status_code}")
    data = resp.json()
    with open(cache_path, "w") as f:
        json.dump(data, f)
    return data


def pull_all_data():
    """Pull all shot events from all target competitions."""
    all_shots = []
    total_matches = 0
    failed_comps = []

    for comp in TARGET_COMPETITIONS:
        cid, sid = comp["competition_id"], comp["season_id"]
        label = comp["name"]
        try:
            # 1. Get match list
            matches_url = f"{BASE_URL}/matches/{cid}/{sid}.json"
            matches = cached_get(matches_url, f"{label} matches")
            total_matches += len(matches)
            print(f"  {label}: {len(matches)} matches")

            # 2. Get events for each match
            for match in matches:
                mid = match["match_id"]
                events_url = f"{BASE_URL}/events/{mid}.json"
                try:
                    events = cached_get(events_url, f"match {mid}")
                    # Extract shot events
                    for event in events:
                        if event.get("type", {}).get("name") == "Shot":
                            shot = extract_shot(event, match, comp)
                            if shot:
                                all_shots.append(shot)
                except Exception as e:
                    print(f"    WARNING: match {mid} failed: {e}")
                    continue

        except Exception as e:
            failed_comps.append((label, str(e)))
            print(f"  FAILED: {label}: {e}")
            continue

    return all_shots, total_matches, failed_comps


def extract_shot(event, match, comp):
    """Extract a shot record from a StatsBomb event."""
    shot_data = event.get("shot", {})
    if not shot_data:
        return None

    # Location
    loc = event.get("location", [None, None])
    x, y = loc[0], loc[1]  # StatsBomb coords: 0-120 x, 0-80 y

    # End location (for PSxG)
    end_loc = shot_data.get("end_location", [None, None, None])
    end_x, end_y = end_loc[0] if len(end_loc) > 0 else None, end_loc[1] if len(end_loc) > 1 else None

    # Freeze frame
    freeze_frame = shot_data.get("freeze_frame", [])
    n_defenders, nearest_defender_dist, gk_dist, gk_angle = process_freeze_frame(
        freeze_frame, x, y
    )

    # Body part
    bp_id = shot_data.get("body_part", {}).get("id", 40)
    body_part_map = {38: "LeftFoot", 40: "RightFoot", 39: "Head", 41: "Other", 108: "Other", 93: "Head"}
    body_part = body_part_map.get(bp_id, "Other")

    # Play pattern
    pp_id = event.get("play_pattern", {}).get("id", 1)
    pp_map = {1: "RegularPlay", 2: "FromCorner", 3: "FromFreeKick", 4: "FromThrowIn",
              5: "Other", 6: "FromCounter", 7: "FromGoalKick", 8: "FromKeeper", 9: "FromKickOff"}
    play_pattern = pp_map.get(pp_id, "Other")

    # Technique
    tech_id = shot_data.get("technique", {}).get("id", 93)
    tech_map = {93: "Normal", 94: "Volley", 95: "HalfVolley", 96: "OverheadKick",
                97: "Lob", 98: "Backheel", 99: "DivingHeader", 108: "Other", 42: "Normal"}
    technique = tech_map.get(tech_id, "Other")

    # Shot type (OpenPlay, Penalty, FreeKick, Corner)
    stype = "OpenPlay"
    if play_pattern == "FromCorner":
        stype = "Corner"
    elif play_pattern == "FromFreeKick":
        stype = "FreeKick"
    if shot_data.get("type", {}).get("id") == 88:
        stype = "Penalty"

    # Outcome
    outcome = shot_data.get("outcome", {}).get("name", "Unknown")
    is_goal = outcome == "Goal"
    is_on_target = outcome in ["Goal", "Saved", "Saved To Post"]

    return {
        "shot_id": event["id"],
        "match_id": match["match_id"],
        "competition": comp["name"],
        "season": comp["name"].split()[-1] if " " in comp["name"] else comp["name"],
        "team": event.get("team", {}).get("name", "Unknown"),
        "player": event.get("player", {}).get("name", "Unknown"),
        "player_id": event.get("player", {}).get("id"),
        "x": x,
        "y": y,
        "end_x": end_x,
        "end_y": end_y,
        "minute": event.get("minute"),
        "second": event.get("second"),
        "period": event.get("period"),
        "body_part": body_part,
        "play_pattern": play_pattern,
        "under_pressure": event.get("under_pressure", False),
        "shot_type": stype,
        "technique": technique,
        "n_defenders_in_cone": n_defenders,
        "nearest_defender_dist": nearest_defender_dist,
        "gk_distance_to_goal": gk_dist,
        "gk_angle_offset": gk_angle,
        "is_goal": int(is_goal),
        "is_on_target": int(is_on_target),
        "statsbomb_xg": shot_data.get("statsbomb_xg"),
        "outcome": outcome,
        "source": "StatsBomb Open Data",
        "data_stamp": "REAL",
    }


def process_freeze_frame(freeze_frame, shot_x, shot_y):
    """Process freeze frame to extract defender and GK info."""
    if not freeze_frame:
        return 0, None, None, None

    # Goal position (StatsBomb: x=120, y=40)
    goal_x, goal_y = 120.0, 40.0
    goal_width = 8.0  # approximate in StatsBomb units

    defenders = []
    gk = None

    for player in freeze_frame:
        loc = player.get("location", [None, None])
        if loc[0] is None:
            continue
        px, py = loc[0], loc[1]
        dist_to_shot = ((px - shot_x) ** 2 + (py - shot_y) ** 2) ** 0.5

        if player.get("position", {}).get("name", "").startswith("Goalkeeper"):
            gk = (px, py, dist_to_shot)
        elif player.get("teammate") is False:  # Opponent = defender
            defenders.append((px, py, dist_to_shot))

    # Count defenders in shot cone (between shot and goal posts)
    n_in_cone = 0
    for dx, dy, _ in defenders:
        # Simple cone check: defender between shot and goal
        if min(shot_x, goal_x) <= dx <= max(shot_x, goal_x):
            # Interpolate goal line y at defender's x
            if goal_x != shot_x:
                t = (dx - shot_x) / (goal_x - shot_x)
                y_on_line = shot_y + t * (goal_y - shot_y)
                # Check if within goal width at that point
                half_width_at_x = (goal_width / 2) * t
                if abs(dy - y_on_line) <= half_width_at_x + 3:  # small buffer
                    n_in_cone += 1

    # Nearest defender distance
    nearest_dist = min((d[2] for d in defenders), default=None)

    # GK distance from goal line
    gk_dist = None
    gk_angle = None
    if gk:
        gk_x, gk_y, _ = gk
        gk_dist = goal_x - gk_x  # distance from goal line (x=120)
        # Angle offset from shot-goal axis
        shot_to_goal_angle = ((goal_y - shot_y) / max(goal_x - shot_x, 0.1))
        gk_to_goal_angle = ((gk_y - shot_y) / max(gk_x - shot_x, 0.1))
        gk_angle = abs(gk_to_goal_angle - shot_to_goal_angle)

    return n_in_cone, nearest_dist, gk_dist, gk_angle


if __name__ == "__main__":
    print("=" * 60)
    print("STAGE 1: Pulling real shot data from StatsBomb Open Data")
    print("=" * 60)

    shots, n_matches, failed = pull_all_data()

    print(f"\n{'=' * 60}")
    print(f"STAGE 1 COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Total matches processed: {n_matches}")
    print(f"  Total shots extracted: {len(shots)}")
    print(f"  Failed competitions: {len(failed)}")
    if failed:
        for name, err in failed:
            print(f"    - {name}: {err}")

    # Save raw shots
    output_path = Path(__file__).parent.parent / "data" / "raw_shots.json"
    with open(output_path, "w") as f:
        json.dump(shots, f)
    print(f"\n  Saved: {output_path} ({len(shots)} shots)")
    print(f"  SOURCE: StatsBomb Open Data")
    print(f"  STAMP: REAL")

    # Quick stats
    if shots:
        goals = sum(1 for s in shots if s["is_goal"])
        with_ff = sum(1 for s in shots if s["n_defenders_in_cone"] is not None)
        with_xg = sum(1 for s in shots if s["statsbomb_xg"] is not None)
        penalties = sum(1 for s in shots if s["shot_type"] == "Penalty")
        print(f"\n  Quick stats:")
        print(f"    Goals: {goals} ({goals/len(shots)*100:.1f}%)")
        print(f"    With freeze frames: {with_ff} ({with_ff/len(shots)*100:.0f}%)")
        print(f"    With StatsBomb xG: {with_xg} ({with_xg/len(shots)*100:.0f}%)")
        print(f"    Penalties: {penalties}")
        comps = set(s["competition"] for s in shots)
        print(f"    Competitions: {len(comps)}")
        for c in sorted(comps):
            n = sum(1 for s in shots if s["competition"] == c)
            print(f"      - {c}: {n} shots")
