"""
Synthetic penalty-shootout dataset generator.

Real shot-by-shot data (exact placement zone, kicking foot, keeper dive
direction, and a "pressure" rating for every penalty across major
tournaments) does not exist as a clean public dataset -- it would have to be
hand-coded from match footage one kick at a time. Instead, this script builds
a large, statistically realistic SYNTHETIC dataset: the marginal distributions
(conversion rate ~75-78%, placement bias toward the kicker's "natural side",
keeper dive tendencies, pressure effects on accuracy) are calibrated to widely
reported real-world penalty research (e.g. keepers diving the "wrong" way on
~40% of saves, right-footed kickers favouring their left-to-right natural
side, conversion rates dropping in sudden-death rounds, etc).

Output: data/penalty_shootouts.csv

Run:
    python generate_dataset.py
"""

import numpy as np
import pandas as pd

RNG_SEED = 26
rng = np.random.default_rng(RNG_SEED)

# ---------------------------------------------------------------------------
# Reference pools -- "major tournament" shootouts since 1990s, named players
# kept generic/historical-style so we are not inventing quotes or claims about
# real living people; these are stand-ins that let the dashboard feel real.
# ---------------------------------------------------------------------------

TOURNAMENTS = [
    ("World Cup", 0.0),
    ("Euros", 0.05),
    ("Copa America", 0.03),
    ("Champions League", -0.04),
    ("Africa Cup of Nations", 0.02),
    ("Copa Libertadores", -0.02),
]

ROUNDS = [
    ("Round of 16", -0.03),
    ("Quarter-final", 0.0),
    ("Semi-final", 0.04),
    ("Final", 0.08),
]

PLACEMENT_ZONES = [
    "Low Left", "Low Center", "Low Right",
    "Mid Left", "Mid Center", "Mid Right",
    "High Left", "High Right",
]

DIVE_DIRECTIONS = ["Dive Left", "Stay Center", "Dive Right"]

# 40 generic player identities (20 outfield / "kicker" archetypes, 20 keepers)
FIRST_NAMES = ["Marco", "Luca", "Diego", "Hugo", "Theo", "Mateo", "Iker", "Bruno",
               "Pedro", "Niko", "Kai", "Sami", "Jonas", "Andre", "Felix", "Omar",
               "Tariq", "Renan", "Stefan", "Mikael"]
LAST_NAMES = ["Reyes", "Costa", "Bianchi", "Moreau", "Adler", "Sousa", "Varga",
              "Nilsson", "Okafor", "Demir", "Castro", "Ferro", "Lindgren",
              "Bergamo", "Halil", "Marin", "Petrov", "Oduya", "Salinas", "Wren"]

def make_names(n, seed_offset):
    local_rng = np.random.default_rng(RNG_SEED + seed_offset)
    first = local_rng.choice(FIRST_NAMES, size=n, replace=True)
    last = local_rng.choice(LAST_NAMES, size=n, replace=True)
    names = [f"{f}. {l}" for f, l in zip(first, last)]
    # de-duplicate by appending a tournament-style number suffix if needed
    seen = {}
    out = []
    for nm in names:
        seen[nm] = seen.get(nm, 0) + 1
        out.append(nm if seen[nm] == 1 else f"{nm} {seen[nm]}")
    return out

KICKERS = make_names(24, seed_offset=1)
KEEPERS = make_names(16, seed_offset=2)

# Per-kicker latent attributes (drive the synthetic distributions)
kicker_profiles = pd.DataFrame({
    "player": KICKERS,
    "preferred_foot": rng.choice(["Right", "Left"], size=len(KICKERS), p=[0.78, 0.22]),
    # Skill: how good they are at placing it away from where they "telegraph"
    "skill": rng.normal(0.0, 1.0, size=len(KICKERS)),
    # How much they favour their natural side (right-footers -> keeper's left, etc.)
    "side_bias": rng.beta(3, 2, size=len(KICKERS)),
    # How much they favour placing it low
    "low_bias": rng.beta(3, 2, size=len(KICKERS)),
    # Composure under pressure (negative = chokes more in sudden death)
    "composure": rng.normal(0.0, 1.0, size=len(KICKERS)),
})

keeper_profiles = pd.DataFrame({
    "keeper": KEEPERS,
    "skill": rng.normal(0.0, 1.0, size=len(KEEPERS)),
    # How often they commit to a side vs stay central
    "commit_rate": rng.beta(4, 2, size=len(KEEPERS)),
    # Tendency to dive towards kicker's natural side (scouting / handedness reads)
    "natural_side_read": rng.beta(3, 2, size=len(KEEPERS)),
    "composure": rng.normal(0.0, 1.0, size=len(KEEPERS)),
})

ZONE_TO_HEIGHT = {z: ("Low" if z.startswith("Low") else "Mid" if z.startswith("Mid") else "High") for z in PLACEMENT_ZONES}
ZONE_TO_SIDE = {z: ("Left" if z.endswith("Left") else "Right" if z.endswith("Right") else "Center") for z in PLACEMENT_ZONES}


def sample_placement(kicker, foot, pressure):
    """Sample a placement zone from the kicker's tendencies."""
    # Natural side: right-footers tend to roll the ball to the keeper's right
    # (kicker's left-to-right diagonal), left-footers the mirror.
    natural_side = "Right" if foot == "Right" else "Left"
    off_side = "Left" if natural_side == "Right" else "Right"

    side_bias = kicker["side_bias"]
    low_bias = kicker["low_bias"]
    composure = kicker["composure"]

    # Pressure erodes precision: nudges placement toward "safe" low-natural-side
    # shots and increases the chance of a central, more saveable strike.
    pressure_effect = pressure * (0.12 - 0.05 * composure)

    side_p = {
        natural_side: 0.40 + 0.22 * side_bias + 0.5 * pressure_effect,
        "Center": 0.20 - 0.3 * pressure_effect,
        off_side: 0.40 - 0.22 * side_bias - 0.2 * pressure_effect,
    }
    sides = list(side_p.keys())
    probs = np.clip(np.array([side_p[s] for s in sides]), 0.02, None)
    probs = probs / probs.sum()
    side = rng.choice(sides, p=probs)

    height_p = np.array([
        0.45 + 0.25 * low_bias + 0.6 * pressure_effect,   # Low
        0.35 - 0.10 * low_bias,                            # Mid
        0.20 - 0.15 * low_bias - 0.6 * pressure_effect,   # High
    ])
    height_p = np.clip(height_p, 0.03, None)
    height_p = height_p / height_p.sum()
    height = rng.choice(["Low", "Mid", "High"], p=height_p)

    if height == "High" and side == "Center":
        # "High Center" basically doesn't happen -- nobody chips it down the
        # middle at height; resample side away from center for high balls.
        side = rng.choice([natural_side, off_side])

    zone = f"{height} {side}" if side != "Center" or height != "High" else f"{height} {natural_side}"
    if zone not in PLACEMENT_ZONES:
        zone = f"{height} Center"
    return zone, natural_side, off_side


def sample_dive(keeper, kicker_natural_side, pressure):
    """Sample the keeper's dive direction."""
    commit = keeper["commit_rate"]
    read = keeper["natural_side_read"]
    composure = keeper["composure"]

    # Pressure makes keepers slightly more likely to "guess early" and commit.
    commit_eff = np.clip(commit + 0.10 * pressure - 0.05 * (1 - composure / 4), 0.05, 0.97)

    p_center = 1 - commit_eff
    # Of the committed dives, weight toward reading the kicker's natural side
    p_natural = commit_eff * (0.5 + 0.35 * read)
    p_off = commit_eff - p_natural

    side_for_dive = {"Right": "Right", "Left": "Left"}
    natural_dive = f"Dive {side_for_dive[kicker_natural_side]}"
    off_dive = f"Dive {'Left' if kicker_natural_side == 'Right' else 'Right'}"

    options = ["Stay Center", natural_dive, off_dive]
    probs = np.clip(np.array([p_center, p_natural, p_off]), 0.02, None)
    probs = probs / probs.sum()
    return rng.choice(options, p=probs)


def resolve_outcome(zone, dive, kicker, keeper, pressure):
    """Decide scored / saved / missed based on placement vs dive and skill gap."""
    side = ZONE_TO_SIDE[zone]
    height = ZONE_TO_HEIGHT[zone]

    dive_side = dive.replace("Dive ", "").replace("Stay ", "")
    keeper_covers_side = (dive_side == side) or (dive == "Stay Center" and side == "Center")

    # Outright miss probability: higher for high/center placements & high pressure
    miss_base = 0.05
    if height == "High":
        miss_base += 0.06
    if side == "Center":
        miss_base += 0.02
    miss_p = np.clip(miss_base + 0.04 * pressure - 0.02 * kicker["composure"], 0.01, 0.30)

    if rng.random() < miss_p:
        return "Missed"

    # If the keeper guesses the right side, save probability depends on height
    # (low shots are hardest to reach even when guessing correctly) and the
    # skill gap between kicker and keeper.
    if keeper_covers_side:
        save_base = {"Low": 0.30, "Mid": 0.55, "High": 0.45}[height]
        skill_gap = (keeper["skill"] - kicker["skill"]) * 0.08
        save_p = np.clip(save_base + skill_gap - 0.05 * pressure, 0.05, 0.85)
        return "Saved" if rng.random() < save_p else "Scored"

    # Wrong-footed keeper: tiny chance of a freak recovery save on a poor strike
    recovery_p = 0.03 if height != "Low" else 0.01
    return "Saved" if rng.random() < recovery_p else "Scored"


def pressure_for_kick(kick_index_in_shootout, is_sudden_death, score_diff_before):
    """0..1 pressure score: rises with kick number, sudden death, and tight scorelines."""
    base = min(kick_index_in_shootout / 10.0, 1.0) * 0.5
    sd = 0.35 if is_sudden_death else 0.0
    tight = 0.15 if abs(score_diff_before) <= 1 else 0.0
    return float(np.clip(base + sd + tight, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Generate shootouts
# ---------------------------------------------------------------------------

N_SHOOTOUTS = 260
records = []
shootout_id = 1000

for _ in range(N_SHOOTOUTS):
    tournament, t_adj = TOURNAMENTS[rng.integers(0, len(TOURNAMENTS))]
    rnd, r_adj = ROUNDS[rng.integers(0, len(ROUNDS))]
    year = int(rng.integers(1994, 2027))

    team_a_kickers = list(rng.choice(KICKERS, size=5, replace=False))
    team_b_kickers = list(rng.choice([k for k in KICKERS if k not in team_a_kickers], size=5, replace=False))
    keeper_a = rng.choice(KEEPERS)
    keeper_b = rng.choice([k for k in KEEPERS if k != keeper_a])

    score_a, score_b = 0, 0
    kick_no = 0
    sudden_death = False
    round_num = 1

    # Standard best-of-5 then sudden death, alternating A/B starting with A
    while True:
        for team, kickers, kicker_team_label, opp_keeper, opp_label in (
            ("A", team_a_kickers, "A", keeper_b, "B"),
            ("B", team_b_kickers, "B", keeper_a, "A"),
        ):
            if not sudden_death and round_num > 5:
                continue
            if sudden_death and round_num > 5 and len(kickers) > 0:
                pass

            idx = (round_num - 1) % len(kickers)
            kicker_name = kickers[idx]
            kp = kicker_profiles.loc[kicker_profiles.player == kicker_name].iloc[0]
            kpr = keeper_profiles.loc[keeper_profiles.keeper == opp_keeper].iloc[0]

            kick_no += 1
            score_diff_before = (score_a - score_b) if team == "A" else (score_b - score_a)
            pressure = pressure_for_kick(kick_no, sudden_death, score_diff_before)
            pressure = float(np.clip(pressure + t_adj + r_adj, 0.0, 1.0))

            zone, natural_side, off_side = sample_placement(kp, kp["preferred_foot"], pressure)
            dive = sample_dive(kpr, natural_side, pressure)
            outcome = resolve_outcome(zone, dive, kp, kpr, pressure)

            if outcome == "Scored":
                if team == "A":
                    score_a += 1
                else:
                    score_b += 1

            records.append({
                "shootout_id": shootout_id,
                "year": year,
                "tournament": tournament,
                "round": rnd,
                "kick_number": kick_no,
                "kicking_team": team,
                "player": kicker_name,
                "preferred_foot": kp["preferred_foot"],
                "keeper": opp_keeper,
                "placement_zone": zone,
                "placement_height": ZONE_TO_HEIGHT[zone],
                "placement_side": ZONE_TO_SIDE[zone],
                "keeper_dive": dive,
                "is_sudden_death": sudden_death,
                "pressure_index": round(pressure, 3),
                "score_diff_before_kick": score_diff_before,
                "outcome": outcome,
            })

            # Early stop check (best-of-5 decided early)
            remaining_a = max(0, 5 - round_num) if not sudden_death else 0
            remaining_b = remaining_a
            if not sudden_death and round_num <= 5:
                if score_a > score_b + remaining_b and team == "A":
                    pass
                if score_b > score_a + remaining_a and team == "B":
                    pass

        # decide whether to continue
        if not sudden_death:
            remaining_rounds = 5 - round_num
            if remaining_rounds <= 0:
                if score_a != score_b:
                    break
                else:
                    sudden_death = True
                    round_num += 1
                    continue
            # mathematically decided?
            if score_a > score_b + remaining_rounds or score_b > score_a + remaining_rounds:
                break
            round_num += 1
        else:
            if score_a != score_b:
                break
            round_num += 1
            if round_num > 14:  # safety cap
                break

    shootout_id += 1

df = pd.DataFrame.from_records(records)
out_path = "data/penalty_shootouts.csv"
df.to_csv(out_path, index=False)
print(f"Wrote {len(df):,} kicks across {df.shootout_id.nunique()} shootouts to {out_path}")
print(df["outcome"].value_counts(normalize=True).round(3))
