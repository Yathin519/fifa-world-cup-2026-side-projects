/**
 * Seeds Supabase with the static JSON data from the frontend.
 * Run once: node src/db/seed.js
 */
import { createClient } from '@supabase/supabase-js';
import { readFileSync } from 'fs';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __dirname = dirname(fileURLToPath(import.meta.url));
const DATA_DIR = join(__dirname, '../../../app/src/data');

const supabase = createClient(
  process.env.SUPABASE_URL,
  process.env.SUPABASE_SERVICE_KEY
);

function load(file) {
  return JSON.parse(readFileSync(join(DATA_DIR, file), 'utf8'));
}

async function seed() {
  console.log('Seeding nations...');
  const nations = load('nations.json');
  const { error: nErr } = await supabase.from('nations').upsert(nations, { onConflict: 'code' });
  if (nErr) throw nErr;
  console.log(`  ✓ ${nations.length} nations`);

  console.log('Seeding zones...');
  const zonesByNation = load('zones.json');
  const zoneRows = Object.entries(zonesByNation).flatMap(([nation_name, zones]) =>
    zones.map(z => ({ ...z, nation_name }))
  );
  // Batch in chunks of 500 to avoid request size limits
  for (let i = 0; i < zoneRows.length; i += 500) {
    const { error } = await supabase.from('zones').upsert(zoneRows.slice(i, i + 500));
    if (error) throw error;
  }
  console.log(`  ✓ ${zoneRows.length} zones`);

  console.log('Seeding shots...');
  const shotsByNation = load('shots.json');
  const shotRows = Object.entries(shotsByNation).flatMap(([nation_name, shots]) =>
    shots.map(s => ({ ...s, nation_name }))
  );
  for (let i = 0; i < shotRows.length; i += 500) {
    const { error } = await supabase.from('shots').upsert(shotRows.slice(i, i + 500));
    if (error) throw error;
  }
  console.log(`  ✓ ${shotRows.length} shots`);

  console.log('Seeding matches...');
  const matchesObj = load('matches.json');
  const matchRows = Object.values(matchesObj);
  for (let i = 0; i < matchRows.length; i += 500) {
    const { error } = await supabase.from('matches').upsert(matchRows.slice(i, i + 500), { onConflict: 'match_id' });
    if (error) throw error;
  }
  console.log(`  ✓ ${matchRows.length} matches`);

  console.log('Seeding metadata...');
  const meta = load('metadata.json');
  const metaRows = Object.entries(meta).map(([key, value]) => ({
    key,
    value: typeof value === 'object' ? JSON.stringify(value) : String(value)
  }));
  const { error: mErr } = await supabase.from('metadata').upsert(metaRows, { onConflict: 'key' });
  if (mErr) throw mErr;
  console.log(`  ✓ metadata`);

  console.log('\nSeed complete.');
}

seed().catch(err => { console.error(err); process.exit(1); });
