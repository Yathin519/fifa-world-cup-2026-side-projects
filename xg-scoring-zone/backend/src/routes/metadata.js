import { Router } from 'express';
import { supabase } from '../db/supabase.js';

const router = Router();

// GET /api/metadata
router.get('/', async (req, res) => {
  const { data, error } = await supabase.from('metadata').select('key, value');
  if (error) return res.status(500).json({ error: error.message });

  const result = Object.fromEntries(
    data.map(({ key, value }) => {
      try { return [key, JSON.parse(value)]; }
      catch { return [key, value]; }
    })
  );
  res.json(result);
});

export default router;
