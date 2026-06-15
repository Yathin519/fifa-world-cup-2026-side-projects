import { fetch } from 'undici';

const ESPN_BASE = 'https://site.api.espn.com/apis/site/v2/sports/soccer';

// ESPN league slugs to try for WC2026
const WC_SLUGS = ['fifa.world', 'fifa.worldq', 'fifa.world.2026'];

function parseEvent(event) {
  const comp = event.competitions?.[0];
  if (!comp) return null;

  const home = comp.competitors?.find(c => c.homeAway === 'home');
  const away = comp.competitors?.find(c => c.homeAway === 'away');
  if (!home || !away) return null;

  const status = event.status?.type;

  return {
    id: event.id,
    home_team: home.team?.displayName ?? home.team?.name ?? 'Unknown',
    away_team: away.team?.displayName ?? away.team?.name ?? 'Unknown',
    home_score: parseInt(home.score ?? '0', 10),
    away_score: parseInt(away.score ?? '0', 10),
    home_logo: home.team?.logo ?? null,
    away_logo: away.team?.logo ?? null,
    status: status?.state ?? 'pre',           // pre | in | post
    status_detail: status?.shortDetail ?? '', // "45'", "FT", etc.
    minute: status?.state === 'in' ? parseInt(status?.shortDetail ?? '0') || null : null,
    competition: event.season?.slug ?? 'FIFA World Cup 2026',
    venue: comp.venue?.fullName ?? null,
    start_time: event.date ?? null,
  };
}

export async function fetchLiveMatches() {
  for (const slug of WC_SLUGS) {
    try {
      const res = await fetch(`${ESPN_BASE}/${slug}/scoreboard`, {
        signal: AbortSignal.timeout(8000),
        headers: { 'User-Agent': 'WC26-ScoringZone/1.0' },
      });
      if (!res.ok) continue;

      const data = await res.json();
      const events = data.events ?? [];
      const parsed = events.map(parseEvent).filter(Boolean);

      if (parsed.length > 0) return parsed;
    } catch {
      // try next slug
    }
  }
  return [];
}
