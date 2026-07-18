"""Football data providers.

Every provider implements the same interface and declares which capabilities it
actually supports. Providers differ enormously in depth -- StatsBomb gives shot
coordinates and freeze frames, a results feed gives final scores and nothing
spatial -- so callers must check capabilities rather than assume a uniform shape.
Adding a paid provider later means implementing this interface; nothing
downstream changes.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
import urllib.error
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterator

CACHE_DIR = Path(__file__).parent / ".cache"


class Capability:
    FIXTURES = "fixtures"           # scheduled and completed matches
    RESULTS = "results"             # final scores
    SHOT_EVENTS = "shot_events"     # individual shots with pitch coordinates
    FREEZE_FRAMES = "freeze_frames" # defender/keeper positions at shot time
    BENCHMARK_XG = "benchmark_xg"   # provider's own xG, for evaluation
    LINEUPS = "lineups"
    LIVE = "live"


@dataclass
class Competition:
    provider: str
    competition_id: str
    season_id: str
    name: str
    season: str
    country: str | None = None

    @property
    def key(self) -> str:
        """Stable identifier used as the competition key across the platform."""
        return f"{self.name}-{self.season}".lower().replace(" ", "-").replace("/", "-")


@dataclass
class Shot:
    """Canonical shot, provider-independent. Coordinates in metres, goal at origin."""
    competition_key: str
    match_id: str
    team: str
    player: str
    minute: int
    x_m: float
    y_m: float
    is_goal: int
    body_part: str
    play_pattern: str
    shot_type: str
    under_pressure: bool = False
    n_defenders_in_cone: int | None = None
    nearest_defender_dist: float | None = None
    gk_distance_to_goal: float | None = None
    benchmark_xg: float | None = None


@dataclass
class Match:
    competition_key: str
    match_id: str
    home_team: str
    away_team: str
    home_goals: int
    away_goals: int
    date: str | None = None


class FootballDataProvider(ABC):
    name: str = "base"
    capabilities: frozenset[str] = frozenset()

    def supports(self, capability: str) -> bool:
        return capability in self.capabilities

    def require(self, *capabilities: str) -> None:
        missing = [c for c in capabilities if not self.supports(c)]
        if missing:
            raise NotImplementedError(
                f"{self.name} does not support: {', '.join(missing)}. "
                f"Supported: {', '.join(sorted(self.capabilities)) or 'none'}"
            )

    @abstractmethod
    def competitions(self) -> list[Competition]: ...

    @abstractmethod
    def matches(self, competition: Competition) -> list[Match]: ...

    @abstractmethod
    def shots(self, competition: Competition, match: Match) -> Iterator[Shot]: ...


def _fetch_json(url: str, timeout: int = 60) -> object:
    """Fetch with content-addressed cache. Fails loudly -- never returns partial data."""
    key = hashlib.sha256(url.encode()).hexdigest()
    path = CACHE_DIR / key[:2] / key[2:]
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": "scoringzone/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw, encoding="utf-8")
    return json.loads(raw)


# StatsBomb pitch is 120x80; convert to metres with the goal centre at the origin.
SB_LENGTH, SB_WIDTH = 120.0, 80.0
PITCH_LENGTH_M, PITCH_WIDTH_M = 105.0, 68.0


def _to_metres(x: float, y: float) -> tuple[float, float]:
    x_m = (SB_LENGTH - x) * (PITCH_LENGTH_M / SB_LENGTH)
    y_m = (y - SB_WIDTH / 2) * (PITCH_WIDTH_M / SB_WIDTH)
    return x_m, y_m


class StatsBombProvider(FootballDataProvider):
    """StatsBomb Open Data -- deep event data, historical coverage only.

    Free coverage is genuinely limited (verified 2026-07-18): Premier League
    exists for 2015/16 and 2003/04 only. There is no current-season PL data.
    What it does give is unmatched among free sources: per-shot coordinates,
    freeze frames, and StatsBomb's own xG to benchmark against.
    """

    name = "statsbomb"
    capabilities = frozenset({
        Capability.FIXTURES, Capability.RESULTS, Capability.SHOT_EVENTS,
        Capability.FREEZE_FRAMES, Capability.BENCHMARK_XG, Capability.LINEUPS,
    })
    BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

    def competitions(self) -> list[Competition]:
        out = []
        for c in _fetch_json(f"{self.BASE}/competitions.json"):
            out.append(Competition(
                provider=self.name,
                competition_id=str(c["competition_id"]),
                season_id=str(c["season_id"]),
                name=c["competition_name"],
                season=c["season_name"],
                country=c.get("country_name"),
            ))
        return out

    def matches(self, competition: Competition) -> list[Match]:
        url = f"{self.BASE}/matches/{competition.competition_id}/{competition.season_id}.json"
        return [
            Match(
                competition_key=competition.key,
                match_id=str(m["match_id"]),
                home_team=m["home_team"]["home_team_name"],
                away_team=m["away_team"]["away_team_name"],
                home_goals=m["home_score"],
                away_goals=m["away_score"],
                date=m.get("match_date"),
            )
            for m in _fetch_json(url)
        ]

    def shots(self, competition: Competition, match: Match) -> Iterator[Shot]:
        events = _fetch_json(f"{self.BASE}/events/{match.match_id}.json")
        for e in events:
            if e.get("type", {}).get("name") != "Shot":
                continue
            shot = e.get("shot", {})
            shot_type = shot.get("type", {}).get("name", "Open Play")
            if shot_type == "Penalty":
                continue  # handled by a flat override, never trained on
            loc = e.get("location") or []
            if len(loc) < 2:
                continue
            x_m, y_m = _to_metres(loc[0], loc[1])
            ff = shot.get("freeze_frame") or []
            yield Shot(
                competition_key=competition.key,
                match_id=match.match_id,
                team=e.get("team", {}).get("name", ""),
                player=e.get("player", {}).get("name", ""),
                minute=e.get("minute", 0),
                x_m=round(x_m, 3),
                y_m=round(y_m, 3),
                is_goal=int(shot.get("outcome", {}).get("name") == "Goal"),
                body_part=shot.get("body_part", {}).get("name", "Other"),
                play_pattern=e.get("play_pattern", {}).get("name", "Other"),
                shot_type=shot_type,
                under_pressure=bool(e.get("under_pressure", False)),
                **_freeze_frame_features(ff, loc),
                benchmark_xg=shot.get("statsbomb_xg"),
            )


def _freeze_frame_features(freeze_frame: list, shot_loc: list) -> dict:
    """Spatial features from defender/keeper positions at the moment of the shot."""
    if not freeze_frame:
        return {"n_defenders_in_cone": None, "nearest_defender_dist": None,
                "gk_distance_to_goal": None}

    sx, sy = shot_loc[0], shot_loc[1]
    post_a, post_b = (SB_LENGTH, 36.0), (SB_LENGTH, 44.0)

    def in_cone(px: float, py: float) -> bool:
        def side(a, b, p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        d1 = side((sx, sy), post_a, (px, py))
        d2 = side(post_a, post_b, (px, py))
        d3 = side(post_b, (sx, sy), (px, py))
        neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
        pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
        return not (neg and pos)

    n_cone, nearest, gk_dist = 0, None, None
    for p in freeze_frame:
        if p.get("teammate", True):
            continue
        loc = p.get("location") or []
        if len(loc) < 2:
            continue
        px, py = loc
        dist = ((px - sx) ** 2 + (py - sy) ** 2) ** 0.5
        nearest = dist if nearest is None else min(nearest, dist)
        if in_cone(px, py):
            n_cone += 1
        if p.get("position", {}).get("name") == "Goalkeeper":
            gk_dist = ((SB_LENGTH - px) ** 2 + (40.0 - py) ** 2) ** 0.5

    scale = PITCH_LENGTH_M / SB_LENGTH
    return {
        "n_defenders_in_cone": n_cone,
        "nearest_defender_dist": round(nearest * scale, 3) if nearest is not None else None,
        "gk_distance_to_goal": round(gk_dist * scale, 3) if gk_dist is not None else None,
    }


PROVIDERS: dict[str, type[FootballDataProvider]] = {
    StatsBombProvider.name: StatsBombProvider,
}


def get_provider(name: str) -> FootballDataProvider:
    if name not in PROVIDERS:
        raise KeyError(f"Unknown provider '{name}'. Available: {', '.join(PROVIDERS)}")
    return PROVIDERS[name]()
