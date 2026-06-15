import { Router } from 'express';
import { supabase } from '../db/supabase.js';

const router = Router();

// GET /api/matches?competition=xxx&sort=desc&limit=50&offset=0
router.get('/', async (req, res) => {
  const { competition, sort = 'desc', limit = '100', offset = '0' } = req.query;

  let query = supabase
    .from('matches')
    .select('match_id, competition, home_team, away_team, home_goals, away_goals, home_xg, away_xg')
    .order('match_id', { ascending: sort === 'asc' })
    .range(parseInt(offset), parseInt(offset) + parseInt(limit) - 1);

  if (competition && competition !== 'all') {
    query = query.eq('competition', competition);
  }

  const { data, error } = await query;
  if (error) return res.status(500).json({ error: error.message });
  res.json(data);
});

// GET /api/matches/competitions — distinct competition names
router.get('/competitions', async (req, res) => {
  const { data, error } = await supabase
    .from('matches')
    .select('competition');

  if (error) return res.status(500).json({ error: error.message });

  const unique = [...new Set(data.map(r => r.competition))].sort();
  res.json(unique);
});

// GET /api/matches/live — cached live matches from ESPN
router.get('/live', async (req, res) => {
  const { data, error } = await supabase
    .from('live_matches')
    .select('*')
    .order('start_time', { ascending: true });

  if (error) return res.status(500).json({ error: error.message });
  res.json(data);
});

export default router;
