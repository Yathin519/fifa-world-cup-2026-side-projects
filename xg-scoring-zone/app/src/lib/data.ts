import type { Nation, Zone, Shot, Match, Metadata } from '@/types';
import nationsJson from '@/data/nations.json';
import zonesJson from '@/data/zones.json';
import shotsJson from '@/data/shots.json';
import matchesJson from '@/data/matches.json';
import metadataJson from '@/data/metadata.json';

export const nations: Nation[] = nationsJson;

export const zonesByNation: Record<string, Zone[]> = zonesJson as Record<string, Zone[]>;

export const shotsByNation: Record<string, Shot[]> = shotsJson as Record<string, Shot[]>;

export const matches: Match[] = Object.values(matchesJson) as Match[];

export const metadata: Metadata = metadataJson as Metadata;

export function getNationByCode(code: string): Nation | undefined {
  return nations.find(n => n.code === code);
}

export function getZonesForNation(nationName: string): Zone[] {
  return zonesByNation[nationName] || [];
}

export function getShotsForNation(nationName: string): Shot[] {
  return shotsByNation[nationName] || [];
}

export function getMaxResidual(nationName: string): number {
  const zones = getZonesForNation(nationName);
  if (zones.length === 0) return 1;
  return Math.max(
    ...zones.map(z => Math.abs(z.residual)),
    0.001
  );
}

export function getTopPlayersByShots(nationName: string, limit: number = 4): { player: string; shots: Shot[] }[] {
  const shots = getShotsForNation(nationName);
  const byPlayer: Record<string, Shot[]> = {};
  
  for (const shot of shots) {
    if (!byPlayer[shot.player]) {
      byPlayer[shot.player] = [];
    }
    byPlayer[shot.player].push(shot);
  }
  
  return Object.entries(byPlayer)
    .map(([player, shots]) => ({ player, shots }))
    .sort((a, b) => b.shots.length - a.shots.length)
    .slice(0, limit);
}

export function getSortedNations(): Nation[] {
  return [...nations].sort((a, b) => b.goals_minus_xg - a.goals_minus_xg);
}
