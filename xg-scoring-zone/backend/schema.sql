-- WC26 ScoringZone Database Schema
-- Run this in your Supabase SQL editor

CREATE TABLE IF NOT EXISTS nations (
  id        SERIAL PRIMARY KEY,
  name      TEXT UNIQUE NOT NULL,
  code      TEXT UNIQUE NOT NULL,
  shots     INTEGER DEFAULT 0,
  goals     INTEGER DEFAULT 0,
  xg        DECIMAL(10,4) DEFAULT 0,
  goals_minus_xg DECIMAL(10,4) DEFAULT 0
);

CREATE TABLE IF NOT EXISTS zones (
  id          SERIAL PRIMARY KEY,
  nation_name TEXT NOT NULL REFERENCES nations(name) ON DELETE CASCADE,
  col         INTEGER NOT NULL,
  row         INTEGER NOT NULL,
  x_min       DECIMAL(10,4),
  x_max       DECIMAL(10,4),
  y_min       DECIMAL(10,4),
  y_max       DECIMAL(10,4),
  shots       INTEGER DEFAULT 0,
  goals       INTEGER DEFAULT 0,
  xg          DECIMAL(10,4) DEFAULT 0,
  residual    DECIMAL(10,4) DEFAULT 0
);

CREATE INDEX IF NOT EXISTS zones_nation_idx ON zones(nation_name);

CREATE TABLE IF NOT EXISTS shots (
  id          SERIAL PRIMARY KEY,
  nation_name TEXT NOT NULL REFERENCES nations(name) ON DELETE CASCADE,
  player      TEXT NOT NULL,
  x_m         DECIMAL(10,4),
  y_m         DECIMAL(10,4),
  model_xg    DECIMAL(10,4),
  is_goal     INTEGER DEFAULT 0,
  minute      INTEGER,
  body_part   TEXT,
  shot_type   TEXT
);

CREATE INDEX IF NOT EXISTS shots_nation_idx ON shots(nation_name);
CREATE INDEX IF NOT EXISTS shots_player_idx ON shots(player);

CREATE TABLE IF NOT EXISTS matches (
  match_id    TEXT PRIMARY KEY,
  competition TEXT,
  home_team   TEXT,
  away_team   TEXT,
  home_goals  INTEGER DEFAULT 0,
  away_goals  INTEGER DEFAULT 0,
  home_xg     DECIMAL(10,4) DEFAULT 0,
  away_xg     DECIMAL(10,4) DEFAULT 0
);

-- Live matches cache (refreshed every 5 minutes from ESPN API)
CREATE TABLE IF NOT EXISTS live_matches (
  id           TEXT PRIMARY KEY,
  home_team    TEXT NOT NULL,
  away_team    TEXT NOT NULL,
  home_score   INTEGER DEFAULT 0,
  away_score   INTEGER DEFAULT 0,
  status       TEXT DEFAULT 'scheduled',
  status_detail TEXT DEFAULT '',
  minute       INTEGER,
  competition  TEXT,
  venue        TEXT,
  home_logo    TEXT,
  away_logo    TEXT,
  start_time   TIMESTAMPTZ,
  last_updated TIMESTAMPTZ DEFAULT NOW()
);

-- Metadata about the xG model
CREATE TABLE IF NOT EXISTS metadata (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
