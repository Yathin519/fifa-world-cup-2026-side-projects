import cron from 'node-cron';
import { fetchLiveMatches } from '../services/espn.js';
import { supabase } from '../db/supabase.js';

let io = null;

export function initLiveUpdater(socketIo) {
  io = socketIo;

  // Poll every 5 minutes
  cron.schedule('*/5 * * * *', runUpdate);

  // Also run immediately on startup
  runUpdate();
}

async function runUpdate() {
  try {
    const matches = await fetchLiveMatches();
    if (matches.length === 0) return;

    const rows = matches.map(m => ({ ...m, last_updated: new Date().toISOString() }));

    const { error } = await supabase
      .from('live_matches')
      .upsert(rows, { onConflict: 'id' });

    if (error) {
      console.error('[cron] Supabase upsert error:', error.message);
      return;
    }

    // Broadcast to all connected clients
    if (io) {
      io.emit('live_update', { matches, timestamp: Date.now() });
    }

    const live = matches.filter(m => m.status === 'in');
    console.log(`[cron] Updated ${matches.length} matches (${live.length} live)`);
  } catch (err) {
    console.error('[cron] Live update failed:', err.message);
  }
}
