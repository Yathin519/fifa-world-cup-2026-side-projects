-- World Cup 2026 sample matches

-- Completed matches (for testing reveal flow immediately)
INSERT INTO matches (id, home_team, away_team, kickoff_at, status, result_home_goals, result_away_goals, result_first_scorer)
VALUES
  ('11111111-0000-0000-0000-000000000001', 'Brazil', 'Spain',    '2026-06-14 15:00:00', 'COMPLETED', 2, 1, 'Vinicius Jr'),
  ('11111111-0000-0000-0000-000000000002', 'France', 'Argentina','2026-06-15 19:00:00', 'COMPLETED', 1, 2, 'Mbappe'),
  ('11111111-0000-0000-0000-000000000003', 'England','Germany',  '2026-06-16 19:00:00', 'COMPLETED', 3, 2, 'Bellingham');

-- Upcoming matches (for creating predictions)
INSERT INTO matches (id, home_team, away_team, kickoff_at, status)
VALUES
  ('22222222-0000-0000-0000-000000000001', 'Portugal',   'Netherlands', NOW() + INTERVAL '2 days',  'SCHEDULED'),
  ('22222222-0000-0000-0000-000000000002', 'Italy',      'Uruguay',     NOW() + INTERVAL '3 days',  'SCHEDULED'),
  ('22222222-0000-0000-0000-000000000003', 'USA',        'Mexico',      NOW() + INTERVAL '4 days',  'SCHEDULED'),
  ('22222222-0000-0000-0000-000000000004', 'Japan',      'Croatia',     NOW() + INTERVAL '5 days',  'SCHEDULED'),
  ('22222222-0000-0000-0000-000000000005', 'Morocco',    'Senegal',     NOW() + INTERVAL '6 days',  'SCHEDULED');
