import { Router } from 'express';
import { supabase } from '../db/supabase.js';

const router = Router();

// GET /api/nations
router.get('/', async (req, res) => {
  const { data, error } = await supabase
    .from('nations')
    .select('name, code, shots, goals, xg, goals_minus_xg')
    .order('goals_minus_xg', { ascending: false });

  if (error) return res.status(500).json({ error: error.message });
  res.json(data);
});

// GET /api/nations/:code
router.get('/:code', async (req, res) => {
  const { data, error } = await supabase
    .from('nations')
    .select('name, code, shots, goals, xg, goals_minus_xg')
    .eq('code', req.params.code.toUpperCase())
    .single();

  if (error) return res.status(404).json({ error: 'Nation not found' });
  res.json(data);
});

// GET /api/nations/:code/zones
router.get('/:code/zones', async (req, res) => {
  const nation = await getNationName(req.params.code);
  if (!nation) return res.status(404).json({ error: 'Nation not found' });

  const { data, error } = await supabase
    .from('zones')
    .select('col, row, x_min, x_max, y_min, y_max, shots, goals, xg, residual')
    .eq('nation_name', nation);

  if (error) return res.status(500).json({ error: error.message });
  res.json(data);
});

// GET /api/nations/:code/shots?player=xxx
router.get('/:code/shots', async (req, res) => {
  const nation = await getNationName(req.params.code);
  if (!nation) return res.status(404).json({ error: 'Nation not found' });

  let query = supabase
    .from('shots')
    .select('player, x_m, y_m, model_xg, is_goal, minute, body_part, shot_type')
    .eq('nation_name', nation);

  if (req.query.player) {
    query = query.ilike('player', `%${req.query.player}%`);
  }

  const { data, error } = await query;
  if (error) return res.status(500).json({ error: error.message });
  res.json(data);
});

async function getNationName(code) {
  const { data } = await supabase
    .from('nations')
    .select('name')
    .eq('code', code.toUpperCase())
    .single();
  return data?.name ?? null;
}

export default router;
