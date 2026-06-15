import { Router } from 'express';
import { supabase } from '../db/supabase.js';

const router = Router();

// GET /api/search?q=mbappe
router.get('/', async (req, res) => {
  const q = (req.query.q ?? '').trim();
  if (q.length < 2) return res.status(400).json({ error: 'Query must be at least 2 characters' });

  const [playersResult, nationsResult] = await Promise.all([
    supabase
      .from('shots')
      .select('player, nation_name')
      .ilike('player', `%${q}%`)
      .limit(20),
    supabase
      .from('nations')
      .select('name, code')
      .ilike('name', `%${q}%`)
      .limit(10),
  ]);

  if (playersResult.error) return res.status(500).json({ error: playersResult.error.message });
  if (nationsResult.error) return res.status(500).json({ error: nationsResult.error.message });

  // Deduplicate players
  const playerMap = new Map();
  for (const row of playersResult.data) {
    if (!playerMap.has(row.player)) {
      playerMap.set(row.player, { player: row.player, nation: row.nation_name });
    }
  }

  res.json({
    players: Array.from(playerMap.values()),
    nations: nationsResult.data,
  });
});

export default router;
