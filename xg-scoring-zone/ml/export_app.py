"""Export scored shots into the JSON shape the React app consumes.

Competition-namespaced so multiple competitions coexist: output lands in
app/src/data/competitions/<competition_key>/. Nothing here is provider-specific.

Usage:
    python export_app.py <competition_key>
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
APP_DATA = Path(__file__).parent.parent / "app" / "src" / "data" / "competitions"

# 5 columns along the goal-distance axis, 4 rows across the pitch width.
N_COLS, N_ROWS = 5, 4
X_MAX, Y_HALF = 35.0, 34.0
COL_W, ROW_H = X_MAX / N_COLS, (Y_HALF * 2) / N_ROWS


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def zone_of(x_m: float, y_m: float) -> tuple[int, int] | None:
    if not (0 <= x_m < X_MAX) or not (-Y_HALF <= y_m < Y_HALF):
        return None
    return int(x_m // COL_W), int((y_m + Y_HALF) // ROW_H)


def build_zones(team_shots: pd.DataFrame) -> list[dict]:
    """Every zone is emitted, including empty ones, so the heatmap grid is complete."""
    agg: dict[tuple[int, int], dict] = {}
    for col in range(N_COLS):
        for row in range(N_ROWS):
            agg[(col, row)] = {
                "col": col, "row": row,
                "x_min": round(col * COL_W, 2), "x_max": round((col + 1) * COL_W, 2),
                "y_min": round(-Y_HALF + row * ROW_H, 2),
                "y_max": round(-Y_HALF + (row + 1) * ROW_H, 2),
                "shots": 0, "goals": 0, "xg": 0.0, "residual": 0.0,
            }
    for s in team_shots.itertuples():
        z = zone_of(s.x_m, s.y_m)
        if z is None:
            continue
        cell = agg[z]
        cell["shots"] += 1
        cell["goals"] += int(s.is_goal)
        cell["xg"] += float(s.model_xg)
    for cell in agg.values():
        cell["xg"] = round(cell["xg"], 4)
        cell["residual"] = round(cell["goals"] - cell["xg"], 4)
    return list(agg.values())


def main(competition_key: str) -> None:
    shots = pd.DataFrame(json.loads((DATA_DIR / f"{competition_key}-shots-scored.json").read_text()))
    matches_raw = json.loads((DATA_DIR / f"{competition_key}-matches.json").read_text())
    meta_in = json.loads((DATA_DIR / f"{competition_key}-meta.json").read_text())
    metrics = json.loads((DATA_DIR / f"{competition_key}-model-metrics.json").read_text())

    out_dir = APP_DATA / competition_key
    out_dir.mkdir(parents=True, exist_ok=True)

    teams, zones_by_team, shots_by_team = [], {}, {}
    for team, g in shots.groupby("team"):
        teams.append({
            "name": team,
            "code": slugify(team),
            "shots": int(len(g)),
            "goals": int(g.is_goal.sum()),
            "xg": round(float(g.model_xg.sum()), 2),
            "goals_minus_xg": round(float(g.is_goal.sum() - g.model_xg.sum()), 2),
        })
        zones_by_team[team] = build_zones(g)
        shots_by_team[team] = [
            {"x_m": round(float(r.x_m), 3), "y_m": round(float(r.y_m), 3),
             "model_xg": round(float(r.model_xg), 5), "is_goal": int(r.is_goal),
             "player": r.player, "minute": int(r.minute),
             "body_part": str(r.body_part).replace(" ", ""),
             "shot_type": str(r.play_pattern).replace(" ", "")}
            for r in g.itertuples()
        ]
    teams.sort(key=lambda t: -t["goals_minus_xg"])

    xg_by_match = defaultdict(lambda: defaultdict(float))
    for r in shots.itertuples():
        xg_by_match[str(r.match_id)][r.team] += float(r.model_xg)

    matches = {}
    for m in matches_raw:
        mid = str(m["match_id"])
        matches[mid] = {
            "match_id": mid,
            "competition": f'{meta_in["competition"]} {meta_in["season"]}',
            "home_team": m["home_team"], "away_team": m["away_team"],
            "home_goals": m["home_goals"], "away_goals": m["away_goals"],
            "home_xg": round(xg_by_match[mid].get(m["home_team"], 0.0), 4),
            "away_xg": round(xg_by_match[mid].get(m["away_team"], 0.0), 4),
        }

    ours = next(r for r in metrics["results"] if r["model"] == "this_model")
    bench = next((r for r in metrics["results"] if r["model"] == "statsbomb_benchmark"), {})
    base = next((r for r in metrics["results"] if r["model"] == "distance_baseline"), {})
    metadata = {
        "competition_key": competition_key,
        "competition": meta_in["competition"],
        "season": meta_in["season"],
        "country": meta_in.get("country"),
        "source": "StatsBomb Open Data",
        "provider": meta_in["provider"],
        "n_shots": meta_in["n_shots"], "n_matches": meta_in["n_matches"],
        "n_teams": meta_in["n_teams"], "n_players": meta_in["n_players"],
        "model": metrics["model"], "split": metrics["split"],
        "calibration": metrics["calibration"],
        "n_test_shots": metrics["n_test_shots"], "n_test_matches": metrics["n_test_matches"],
        "metrics": {
            "auc_ours": ours["auc"], "logloss_ours": ours["logloss"],
            "brier_ours": ours["brier"], "ece_ours": ours["ece"],
            "auc_statsbomb": bench.get("auc"), "logloss_statsbomb": bench.get("logloss"),
            "brier_statsbomb": bench.get("brier"), "ece_statsbomb": bench.get("ece"),
            "auc_baseline": base.get("auc"), "logloss_baseline": base.get("logloss"),
            "brier_baseline": base.get("brier"), "ece_baseline": base.get("ece"),
        },
    }

    for fname, payload in [("teams.json", teams), ("zones.json", zones_by_team),
                           ("shots.json", shots_by_team), ("matches.json", matches),
                           ("metadata.json", metadata)]:
        (out_dir / fname).write_text(json.dumps(payload), encoding="utf-8")

    print(f"{competition_key} -> {out_dir}")
    print(f"  teams {len(teams)} | matches {len(matches)} | shots {len(shots)}")
    print("  best:  " + ", ".join(f'{t["name"]} {t["goals_minus_xg"]:+.1f}' for t in teams[:3]))
    print("  worst: " + ", ".join(f'{t["name"]} {t["goals_minus_xg"]:+.1f}' for t in teams[-3:]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
