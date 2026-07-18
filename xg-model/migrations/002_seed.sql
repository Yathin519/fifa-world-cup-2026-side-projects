-- World Cup 2026 sample matches (real group assignments)

-- Completed matches (for testing reveal flow immediately)
INSERT INTO matches (id, home_team, away_team, kickoff_at, status, result_home_goals, result_away_goals, result_first_scorer)
VALUES
  ('11111111-0000-0000-0000-000000000001', 'Argentina', 'Algeria',  '2026-06-14 15:00:00', 'COMPLETED', 2, 0, 'Messi'),      -- Group J
  ('11111111-0000-0000-0000-000000000002', 'France',    'Norway',   '2026-06-15 19:00:00', 'COMPLETED', 2, 1, 'Mbappé'),     -- Group I
  ('11111111-0000-0000-0000-000000000003', 'Brazil',    'Morocco',  '2026-06-16 19:00:00', 'COMPLETED', 2, 0, 'Vinicius Jr'); -- Group C

-- Upcoming matches (for creating predictions)
INSERT INTO matches (id, home_team, away_team, kickoff_at, status)
VALUES
  ('22222222-0000-0000-0000-000000000001', 'Spain',       'Saudi Arabia', NOW() + INTERVAL '2 days',  'SCHEDULED'), -- Group H
  ('22222222-0000-0000-0000-000000000002', 'Germany',     'Ecuador',      NOW() + INTERVAL '3 days',  'SCHEDULED'), -- Group E
  ('22222222-0000-0000-0000-000000000003', 'England',     'Croatia',      NOW() + INTERVAL '4 days',  'SCHEDULED'), -- Group L
  ('22222222-0000-0000-0000-000000000004', 'Netherlands', 'Japan',        NOW() + INTERVAL '5 days',  'SCHEDULED'), -- Group F
  ('22222222-0000-0000-0000-000000000005', 'Portugal',    'Colombia',     NOW() + INTERVAL '6 days',  'SCHEDULED'); -- Group K
