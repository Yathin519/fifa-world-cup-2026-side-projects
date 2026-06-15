
import requests, json, hashlib, time
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
CACHE_DIR = Path("/mnt/agents/output/project-v2/data/cache")
CKPT = Path("/mnt/agents/output/project-v2/data/shots_checkpoint.json")

def cached_json(url):
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    data = r.json()
    with open(path, "w") as f:
        json.dump(data, f)
    return data

# Load checkpoint
with open(CKPT) as f:
    ck = json.load(f)
shots = ck["shots"]
processed = set(ck["processed_match_ids"])

# Target: WC 2022 (43/106), Euro 2024 (55/282), Copa America 2024 (223/282), WC 2018 (43/3)
COMPS = [
    (43, 106, "FIFA World Cup 2022"),
    (55, 282, "UEFA Euro 2024"),
    (223, 282, "Copa America 2024"),
    (43, 3, "FIFA World Cup 2018"),
]

for cid, sid, cname in COMPS:
    try:
        matches = cached_json(f"{BASE_URL}/matches/{cid}/{sid}.json")
        remaining = [m for m in matches if m["match_id"] not in processed]
        print(f"[{cname}] {len(remaining)}/{len(matches)} remaining")

        for i, match in enumerate(remaining):
            mid = match["match_id"]
            try:
                events = cached_json(f"{BASE_URL}/events/{mid}.json")
                for e in events:
                    if e.get("type", {}).get("name") == "Shot":
                        s = e.get("shot", {})
                        loc = e.get("location", [None, None])
                        end = s.get("end_location", [None, None])
                        ff = s.get("freeze_frame", [])
                        n_def, near_d, gk_d = 0, None, None
                        if ff:
                            defenders = []
                            for p in ff:
                                if p.get("teammate", True): continue
                                ploc = p.get("location", [None, None])
                                if ploc[0] is None: continue
                                pname = p.get("position", {}).get("name", "")
                                dist = ((ploc[0]-loc[0])**2 + (ploc[1]-loc[1])**2)**0.5
                                if "Goalkeeper" in pname:
                                    gk_d = 120 - ploc[0]
                                else:
                                    defenders.append(ploc[0])
                                    if near_d is None or dist < near_d:
                                        near_d = dist
                            n_def = sum(1 for dx in defenders if dx > loc[0])
                        bp = {38: "LeftFoot", 40: "RightFoot", 39: "Head", 93: "Head"}.get(
                            s.get("body_part", {}).get("id"), "Other")
                        shots.append({
                            "shot_id": e["id"], "match_id": mid,
                            "competition": cname,
                            "team": e.get("team", {}).get("name"),
                            "player": e.get("player", {}).get("name"),
                            "player_id": e.get("player", {}).get("id"),
                            "x": loc[0], "y": loc[1],
                            "end_x": end[0] if len(end) > 0 else None,
                            "end_y": end[1] if len(end) > 1 else None,
                            "minute": e.get("minute"), "period": e.get("period"),
                            "body_part": bp,
                            "play_pattern": {1:"RegularPlay",2:"FromCorner",3:"FromFreeKick",4:"FromThrowIn",5:"Other",6:"FromCounter"}.get(
                                e.get("play_pattern", {}).get("id",1), "Other"),
                            "under_pressure": e.get("under_pressure", False),
                            "shot_type": "Penalty" if s.get("type",{}).get("id")==88 else "OpenPlay",
                            "n_defenders_in_cone": n_def,
                            "nearest_defender_dist": round(near_d, 2) if near_d else None,
                            "gk_distance_to_goal": round(gk_d, 2) if gk_d else None,
                            "is_goal": int(s.get("outcome",{}).get("name")=="Goal"),
                            "is_on_target": int(s.get("outcome",{}).get("name") in ["Goal","Saved","Saved To Post"]),
                            "statsbomb_xg": s.get("statsbomb_xg"),
                        })
                processed.add(mid)
            except Exception as ex:
                print(f"  WARN {mid}: {ex}")

            if (i + 1) % 5 == 0:
                with open(CKPT, "w") as f:
                    json.dump({"shots": shots, "processed_match_ids": sorted(list(processed))}, f)
                goals = sum(s["is_goal"] for s in shots)
                print(f"  [{cname}] {i+1}/{len(remaining)} done, {len(shots)} shots total, {goals} goals")

        with open(CKPT, "w") as f:
            json.dump({"shots": shots, "processed_match_ids": sorted(list(processed))}, f)
        print(f"  [{cname}] COMPLETE: {len(shots)} total shots")
    except Exception as e:
        print(f"  FAILED [{cname}]: {e}")

# Final save
with open(CKPT, "w") as f:
    json.dump({"shots": shots, "processed_match_ids": sorted(list(processed))}, f)
with open("/mnt/agents/output/project-v2/data/raw_shots.json", "w") as f:
    json.dump(shots, f)

print(f"\nFINAL: {len(shots)} shots from {len(processed)} matches")
goals = sum(s["is_goal"] for s in shots)
print(f"Goals: {goals} ({goals/len(shots)*100:.1f}%)")
