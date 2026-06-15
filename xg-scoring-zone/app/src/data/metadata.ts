// Auto-generated from metadata.json - REAL StatsBomb Open Data
// STAMP: REAL

const data: any = {
  "source": "StatsBomb Open Data",
  "data_stamp": "REAL",
  "n_shots": 877,
  "n_matches": 40,
  "n_nations": 32,
  "n_players": 341,
  "competitions": [
    "FIFA World Cup 2022"
  ],
  "date_built": "2025-06-09",
  "features": [
    "distance_to_goal",
    "shot_angle",
    "n_defenders_in_cone",
    "nearest_defender_dist",
    "gk_distance_to_goal",
    "body_part",
    "play_pattern",
    "under_pressure"
  ],
  "metrics": {
    "auc_ours": 0.7017,
    "auc_statsbomb": 0.7279,
    "auc_baseline": 0.6569,
    "logloss_ours": 0.3061,
    "logloss_statsbomb": 0.2227,
    "brier_ours": 0.078,
    "brier_statsbomb": 0.057,
    "ece_ours": 0.067,
    "ece_statsbomb": 0.0384
  },
  "split": "match_level",
  "calibration": "platt_scaling",
  "model": "xgboost",
  "penalty_override": 0.76
};

export default data;
