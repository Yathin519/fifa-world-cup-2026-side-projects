"""
Penalty Shootout Data Generator v4.0
Generates synthetic penalty kick data with pressure cascade features.
"""

import random
import uuid
import numpy as np
import pandas as pd

# ─── Fixed random seed ────────────────────────────────────────────────────────
SEED = 42
random.seed(SEED)
np.random.seed(SEED)

# ─── Archetype Names ──────────────────────────────────────────────────────────
KICKER_NAMES = [
    "R. Adler", "M. Costa", "J. Bauer", "L. Santos", "K. Okafor",
    "T. Jensen", "A. Petrov", "D. Kumar", "Y. Tanaka", "P. Novak",
    "E. Svensson", "H. Cohen", "F. Rossi", "N. Dupont", "B. Schmidt",
    "W. Larsson", "G. Fernandez", "C. Ivanov", "V. Andersen", "S. Müller",
    "I. Kowalski", "O. Johansson", "Z. Silva", "Q. Murphy", "X. Klein",
    "U. Fischer", "A. Moreau", "R. Wagner", "M. Lopez", "J. Smith",
    "L. Brown", "K. Davis", "T. Wilson", "Y. Martinez", "P. Taylor",
    "E. Thomas", "H. Jackson", "F. White", "N. Harris", "B. Martin",
    "W. Thompson", "G. Garcia", "C. Robinson", "V. Clark", "S. Rodriguez",
    "I. Lewis", "O. Lee", "Z. Walker", "Q. Hall", "X. Allen",
    "U. Young", "A. Hernandez", "R. King", "M. Wright", "J. Scott",
    "L. Green", "K. Baker", "T. Adams", "Y. Nelson", "P. Carter",
    "E. Mitchell", "H. Roberts", "F. Turner", "N. Phillips", "B. Campbell",
    "W. Parker", "G. Evans", "C. Edwards", "V. Collins", "S. Stewart",
    "I. Sanchez", "O. Morris", "Z. Rogers", "Q. Reed", "X. Cook",
    "U. Morgan", "A. Bell", "R. Murphy", "M. Rivera", "J. Cooper",
    "L. Richardson", "K. Cox", "T. Ward", "Y. Torres", "P. Peterson",
    "E. Gray", "H. Ramirez", "F. James", "N. Watson", "B. Brooks",
    "W. Kelly", "G. Sanders", "C. Price", "V. Bennett", "S. Wood",
    "I. Barnes", "O. Henderson", "Z. Coleman", "Q. Jenkins", "X. Perry",
    "U. Powell", "A. Long", "R. Patterson", "M. Hughes", "J. Flores",
    "L. Washington", "K. Butler", "T. Simmons", "Y. Foster", "P. Gonzales",
    "E. Bryant", "H. Alexander", "F. Russell", "N. Griffin", "B. Diaz",
    "W. Hayes", "G. Myers", "C. Ortiz", "V. Sullivan", "S. Cruz",
    "I. Reynolds", "O. Kim", "Z. Lee", "Q. Park", "X. Choi",
    "U. Jung", "A. Singh", "R. Patel", "M. Sharma", "J. Gupta",
    "L. Khan", "K. Ahmed", "T. Hassan", "Y. Ali", "P. Mohamed",
    "E. Osei", "H. Mensah", "F. Owusu", "N. Boateng", "B. Agyemang",
    "W. Toure", "G. Diallo", "C. Traore", "V. Ouedraogo", "S. Nkosi",
    "I. Moyo", "O. Ndlovu", "Z. Sithole", "Q. Molefe", "X. Kgosikgolo",
    "U. Adebayo", "A. Okafor", "R. Mensah", "M. Addo", "J. Boadu",
    "L. Sowah", "K. Tagoe", "T. Ankrah", "Y. Fosu", "P. Kuffour",
    "E. Asamoah", "H. Owusu-Ansah", "F. Poku", "N. Gyasi", "B. Afful",
    "W. Saeed", "G. Al-Farsi", "C. Al-Rashid", "V. Al-Harbi", "S. Al-Qahtani",
    "I. Nasser", "O. Al-Mutairi", "Z. Al-Shehri", "Q. Al-Dosari", "X. Al-Bishi",
    "U. Hosseini", "A. Karimi", "R. Rezaei", "M. Ghaderi", "J. Akbari",
    "L. Safari", "K. Moradi", "T. Rahmani", "Y. Ebrahimi", "P. Mohammadi",
]

KEEPER_NAMES = [
    "A. Winter", "B. Stone", "C. Frost", "D. Knight", "E. Storm",
    "F. Cloud", "G. Steel", "H. Blaze", "I. Shadow", "J. Hawk",
    "K. River", "L. Canyon", "M. Flint", "N. Drake", "O. Wolfe",
    "P. Crane", "Q. Raven", "R. Talon", "S. Pike", "T. Fox",
    "U. Bear", "V. Lynx", "W. Shark", "X. Falcon", "Y. Eagle",
    "Z. Condor", "A. Ridge", "B. Marsh", "C. Reef", "D. Dune",
    "E. Thorn", "F. Birch", "G. Cedar", "H. Ash", "I. Elm",
    "J. Pine", "K. Willow", "L. Maple", "M. Oak", "N. Spruce",
    "O. Cypress", "P. Sequoia", "Q. Redwood", "R. Aspen", "S. Laurel",
    "T. Sage", "U. Reed", "V. Fern", "W. Moss", "X. Ivy",
    "Y. Clover", "Z. Thistle", "A. Orion", "B. Sirius", "C. Vega",
    "D. Altair", "E. Rigel", "F. Antares", "G. Castor", "H. Pollux",
    "I. Deneb", "J. Arcturus", "K. Spica", "L. Regulus", "M. Aldebaran",
    "N. Capella", "O. Procyon", "P. Achernar", "Q. Fomalhaut", "R. Hadar",
    "S. Acrux", "T. Mimosa", "U. Gacrux", "V. Avior", "W. Menkent",
]

# ─── Constants ────────────────────────────────────────────────────────────────
YEARS = list(range(2014, 2025))
TOURNAMENTS = ["World Cup", "Euro", "Copa América", "AFCON", "AFC Asian Cup"]
ROUNDS = ["Round of 16", "Quarter-final", "Semi-final", "Final"]
FEET = ["Left", "Right"]
PLACEMENT_ZONES = ["Low Left", "Low Center", "Low Right", "High Left", "High Center", "High Right", "Mid Left", "Mid Right"]
PLACEMENT_HEIGHTS = ["Low", "Mid", "High"]
PLACEMENT_SIDES = ["Left", "Center", "Right"]
KEEPER_DIVES = ["Left", "Center", "Right"]
SOURCES = ["synthetic"]

# ─── Simulation helpers ───────────────────────────────────────────────────────

def generate_shootout():
    """Generate one complete penalty shootout with pressure cascade features."""
    year = random.choice(YEARS)
    tournament = random.choice(TOURNAMENTS)
    round_name = random.choice(ROUNDS)
    shootout_id = str(uuid.uuid4())

    # Teams alternate kicks; Team A goes first
    team_a_kickers = random.sample(KICKER_NAMES, 11)
    team_b_kickers = random.sample([k for k in KICKER_NAMES if k not in team_a_kickers], 11)
    keeper_a = random.choice(KEEPER_NAMES)
    keeper_b = random.choice([k for k in KEEPER_NAMES if k != keeper_a])

    # Each kicker's attributes
    kicker_attrs = {}
    for k in set(team_a_kickers + team_b_kickers):
        kicker_attrs[k] = {
            "foot": random.choice(FEET),
            "accuracy": np.random.beta(7, 3),  # ~70% base accuracy
            "nerves": np.random.beta(3, 7),    # ~30% nerve penalty
            "placement_pref": random.choice(PLACEMENT_ZONES),
        }

    kicks = []
    score_a, score_b = 0, 0
    kick_num = 0
    sudden_death = False

    # Pressure cascade tracking
    prev_kick_outcome = "None"
    prev_kick_team = "None"
    team_kick_history = {"A": [], "B": []}  # outcomes for momentum

    while True:
        # Determine round: first 5 each, then sudden death
        if kick_num < 10:
            is_team_a_turn = (kick_num % 2 == 0)
            current_round = (kick_num // 2) + 1
        else:
            sudden_death = True
            is_team_a_turn = (kick_num % 2 == 0)
            current_round = 5 + ((kick_num - 10) // 2) + 1

        team = "A" if is_team_a_turn else "B"
        kicker = team_a_kickers[current_round - 1] if is_team_a_turn else team_b_kickers[current_round - 1]
        keeper = keeper_b if is_team_a_turn else keeper_a
        attrs = kicker_attrs[kicker]

        kick_num += 1
        score_diff_before = score_a - score_b if is_team_a_turn else score_b - score_a

        # ── Pressure cascade features ──
        # Team momentum: rolling score rate of last 3 kicks by this team
        team_hist = team_kick_history[team]
        if len(team_hist) >= 3:
            team_momentum = sum(1 for o in team_hist[-3:] if o == "Scored") / 3.0
        else:
            team_momentum = 0.0

        # Must score: behind and this is last kick of round for team (not sudden_death)
        must_score = False
        if not sudden_death:
            kicks_remaining_for_team = 5 - (len(team_hist))
            if score_diff_before < 0 and kicks_remaining_for_team <= 1:
                must_score = True

        # Opposition just missed
        opposition_just_missed = False
        if prev_kick_outcome in ("Saved", "Missed") and prev_kick_team != team and prev_kick_team != "None":
            opposition_just_missed = True

        # ── Pressure index calculation ──
        sudden_death_bonus = 0.15 if sudden_death else 0.0
        tightness_bonus = 0.10 if abs(score_diff_before) <= 1 else 0.0
        base_pressure = min(1.0, kick_num / 10.0 + sudden_death_bonus + tightness_bonus)

        if opposition_just_missed:
            base_pressure -= 0.10
        if must_score:
            base_pressure += 0.15
        if prev_kick_outcome == "Missed" and prev_kick_team == team:
            base_pressure += 0.08
        if prev_kick_outcome == "Scored" and prev_kick_team != team and prev_kick_team != "None":
            base_pressure += 0.05
        pressure_index = max(0.0, min(1.0, base_pressure))

        # ── Determine placement ──
        # Kicker preference + pressure noise
        pref_zone = attrs["placement_pref"]
        if random.random() < (0.6 - pressure_index * 0.2):
            placement_zone = pref_zone
        else:
            placement_zone = random.choice(PLACEMENT_ZONES)

        placement_height, placement_side = placement_zone.split(" ")

        # ── Determine keeper dive ──
        # Keepers tend to dive toward kicker's preferred side
        keeper_reads = random.random()
        if keeper_reads < 0.35:
            keeper_dive = placement_side
        elif keeper_reads < 0.65:
            keeper_dive = random.choice(KEEPER_DIVES)
        else:
            # Dive opposite (anticipating kicker changes under pressure)
            opp_sides = [d for d in KEEPER_DIVES if d != placement_side]
            keeper_dive = random.choice(opp_sides) if opp_sides else placement_side

        # ── Determine outcome ──
        # Base accuracy modulated by pressure
        effective_accuracy = attrs["accuracy"] - attrs["nerves"] * pressure_index * 0.3
        effective_accuracy = max(0.35, min(0.95, effective_accuracy))

        # Placement vs dive interaction
        covers = (keeper_dive == placement_side)
        if covers and keeper_dive != "Center":
            effective_accuracy -= 0.25  # Keeper going right way reduces score chance
        elif placement_zone == "High Center":
            effective_accuracy -= 0.05  # Risky placement
        elif placement_zone in ("Mid Left", "Mid Right"):
            effective_accuracy += 0.05  # Good placement

        effective_accuracy = max(0.15, min(0.95, effective_accuracy))

        roll = random.random()
        if roll < effective_accuracy:
            outcome = "Scored"
        elif roll < effective_accuracy + 0.15:
            outcome = "Saved"
        else:
            outcome = "Missed"

        # Update scores
        if outcome == "Scored":
            if is_team_a_turn:
                score_a += 1
            else:
                score_b += 1

        # Record kick
        kick_id = str(uuid.uuid4())
        kicks.append({
            "shootout_id": shootout_id,
            "kick_id": kick_id,
            "year": year,
            "tournament": tournament,
            "round": round_name,
            "kick_number": kick_num,
            "kicking_team": team,
            "player": kicker,
            "preferred_foot": attrs["foot"],
            "keeper": keeper,
            "placement_zone": placement_zone,
            "placement_height": placement_height,
            "placement_side": placement_side,
            "keeper_dive": keeper_dive,
            "is_sudden_death": sudden_death,
            "pressure_index": round(pressure_index, 4),
            "score_diff_before": score_diff_before,
            "outcome": outcome,
            "source": "synthetic",
            "prev_kick_outcome": prev_kick_outcome,
            "prev_kick_team": prev_kick_team,
            "team_momentum": round(team_momentum, 4),
            "must_score": must_score,
            "opposition_just_missed": opposition_just_missed,
        })

        # Update cascade state
        prev_kick_outcome = outcome
        prev_kick_team = team
        team_kick_history[team].append(outcome)

        # ── Check termination ──
        # After first 5 rounds each, check if winner decided
        if kick_num >= 10 and kick_num % 2 == 0:
            remaining_each = 5 - (kick_num // 2)
            if score_a != score_b and abs(score_a - score_b) > remaining_each:
                break
            if kick_num >= 10 and score_a == score_b and kick_num % 2 == 0:
                # Sudden death - continue if tied
                if kick_num >= 20:  # Cap at 20 kicks to avoid infinite loops
                    break
                # Continue in sudden death

    return kicks


def main():
    total_kicks = 0
    all_kicks = []

    # Generate ~1500 shootouts to get ~15k-20k kicks
    n_shootouts = 1600
    print(f"Generating {n_shootouts} synthetic penalty shootouts...")

    for i in range(n_shootouts):
        if (i + 1) % 200 == 0:
            print(f"  ... generated {i + 1} shootouts")
        shootout_kicks = generate_shootout()
        all_kicks.extend(shootout_kicks)
        total_kicks += len(shootout_kicks)

    df = pd.DataFrame(all_kicks)

    # Save to parquet
    output_path = "penalty_events.parquet"
    df.to_parquet(output_path, index=False)

    print("\n" + "=" * 60)
    print("Penalty Shootout Dataset v4.0 - Generation Complete")
    print("=" * 60)
    print(f"Total shootouts: {n_shootouts}")
    print(f"Total kicks:     {total_kicks}")
    print(f"Unique kickers:  {df['player'].nunique()}")
    print(f"Unique keepers:  {df['keeper'].nunique()}")
    print(f"\nOutcome distribution:")
    print(df['outcome'].value_counts(normalize=True).round(4))
    print(f"\nPressure index stats:")
    print(df['pressure_index'].describe().round(4))
    print(f"\nTeam momentum stats:")
    print(df['team_momentum'].describe().round(4))
    print(f"\nMust score frequency: {df['must_score'].mean():.4f}")
    print(f"Opposition just missed frequency: {df['opposition_just_missed'].mean():.4f}")
    print(f"\nSaved to: {output_path}")


if __name__ == "__main__":
    main()
