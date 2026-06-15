CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  email VARCHAR(255) UNIQUE NOT NULL,
  username VARCHAR(255) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE matches (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  home_team VARCHAR(255) NOT NULL,
  away_team VARCHAR(255) NOT NULL,
  kickoff_at TIMESTAMP NOT NULL,
  status VARCHAR(50) DEFAULT 'SCHEDULED',
  result_home_goals INT,
  result_away_goals INT,
  result_first_scorer VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT status_check CHECK (status IN ('SCHEDULED','IN_PROGRESS','COMPLETED'))
);

CREATE TABLE predictions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  match_id UUID NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
  prediction_payload JSONB NOT NULL,
  prediction_canonical TEXT NOT NULL,
  prediction_hash VARCHAR(255) NOT NULL,
  salt VARCHAR(64) NOT NULL,
  state VARCHAR(50) DEFAULT 'DRAFT',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  locked_at TIMESTAMP,
  revealed_at TIMESTAMP,
  score INT,
  CONSTRAINT state_check CHECK (state IN ('DRAFT','LOCKED','HIDDEN','REVEALED','SCORED','ARCHIVED')),
  CONSTRAINT unique_user_match UNIQUE (user_id, match_id)
);

CREATE TABLE prediction_audit_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  prediction_id UUID NOT NULL REFERENCES predictions(id) ON DELETE CASCADE,
  action VARCHAR(50) NOT NULL,
  acted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE leaderboard_entries (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  total_points INT DEFAULT 0,
  predictions_correct INT DEFAULT 0,
  predictions_total INT DEFAULT 0,
  last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_predictions_user    ON predictions(user_id);
CREATE INDEX idx_predictions_match   ON predictions(match_id);
CREATE INDEX idx_predictions_state   ON predictions(state);
CREATE INDEX idx_predictions_created ON predictions(created_at);
CREATE INDEX idx_matches_kickoff     ON matches(kickoff_at);
CREATE INDEX idx_audit_prediction    ON prediction_audit_log(prediction_id);
