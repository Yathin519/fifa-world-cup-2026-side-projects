export interface Nation {
  name: string;
  code: string;
  shots: number;
  goals: number;
  xg: number;
  goals_minus_xg: number;
}

export interface Zone {
  col: number;
  row: number;
  x_min: number;
  x_max: number;
  y_min: number;
  y_max: number;
  shots: number;
  goals: number;
  xg: number;
  residual: number;
}

export interface Shot {
  x_m: number;
  y_m: number;
  model_xg: number;
  is_goal: number;
  player: string;
  minute: number;
  body_part: string;
  shot_type: string;
}

export interface Match {
  match_id: string;
  competition: string;
  home_team: string;
  away_team: string;
  home_goals: number;
  away_goals: number;
  home_xg: number;
  away_xg: number;
}

export interface Metadata {
  source: string;
  data_stamp: string;
  n_shots: number;
  n_matches: number;
  n_nations: number;
  n_players: number;
  competitions: string[];
  date_built: string;
  metrics: Record<string, number>;
  split: string;
  calibration: string;
  model: string;
  penalty_override: number;
}
