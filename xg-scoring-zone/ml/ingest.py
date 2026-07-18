"""Ingest a competition through the provider interface into canonical JSON.

Usage:
    python ingest.py <provider> <competition_name> <season>

Provider-agnostic: any provider declaring SHOT_EVENTS works here unchanged.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

from providers import get_provider, Capability

OUT_DIR = Path(__file__).parent / "data"


def ingest(provider_name: str, competition_name: str, season: str) -> dict:
    provider = get_provider(provider_name)
    provider.require(Capability.SHOT_EVENTS, Capability.RESULTS)

    comps = [
        c for c in provider.competitions()
        if c.name == competition_name and c.season == season
    ]
    if not comps:
        raise SystemExit(f"No competition '{competition_name}' season '{season}' from {provider_name}")
    comp = comps[0]

    matches = provider.matches(comp)
    print(f"{comp.name} {comp.season}: {len(matches)} matches", flush=True)

    all_shots, failed = [], []
    for i, m in enumerate(matches, 1):
        try:
            all_shots.extend(provider.shots(comp, m))
        except Exception as exc:
            failed.append((m.match_id, type(exc).__name__))
        if i % 25 == 0 or i == len(matches):
            print(f"  {i}/{len(matches)} matches | {len(all_shots)} shots", flush=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = comp.key

    (OUT_DIR / f"{stem}-shots.json").write_text(
        json.dumps([asdict(s) for s in all_shots]), encoding="utf-8")
    (OUT_DIR / f"{stem}-matches.json").write_text(
        json.dumps([asdict(m) for m in matches]), encoding="utf-8")

    teams = sorted({s.team for s in all_shots})
    meta = {
        "competition_key": stem,
        "competition": comp.name,
        "season": comp.season,
        "country": comp.country,
        "provider": provider.name,
        "capabilities": sorted(provider.capabilities),
        "n_matches": len(matches),
        "n_shots": len(all_shots),
        "n_teams": len(teams),
        "n_players": len({s.player for s in all_shots}),
        "n_goals": sum(s.is_goal for s in all_shots),
        "freeze_frame_coverage": round(
            sum(s.n_defenders_in_cone is not None for s in all_shots) / max(len(all_shots), 1), 4),
        "benchmark_xg_coverage": round(
            sum(s.benchmark_xg is not None for s in all_shots) / max(len(all_shots), 1), 4),
        "failed_matches": failed,
    }
    (OUT_DIR / f"{stem}-meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(json.dumps(meta, indent=2), flush=True)
    return meta


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    ingest(sys.argv[1], sys.argv[2], sys.argv[3])
