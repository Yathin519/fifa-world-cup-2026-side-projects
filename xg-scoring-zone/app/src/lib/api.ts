import type { Nation, Zone, Shot, Match, Metadata } from '@/types';

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:3001';

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error ?? 'API error');
  }
  return res.json();
}

export interface LiveMatch {
  id: string;
  home_team: string;
  away_team: string;
  home_score: number;
  away_score: number;
  status: 'pre' | 'in' | 'post';
  status_detail: string;
  minute: number | null;
  competition: string;
  venue: string | null;
  home_logo: string | null;
  away_logo: string | null;
  start_time: string | null;
  last_updated: string;
}

export interface SearchResult {
  players: { player: string; nation: string }[];
  nations: { name: string; code: string }[];
}

export const api = {
  nations: {
    list: ()                      => get<Nation[]>('/api/nations'),
    get: (code: string)           => get<Nation>(`/api/nations/${code}`),
    zones: (code: string)         => get<Zone[]>(`/api/nations/${code}/zones`),
    shots: (code: string, player?: string) =>
      get<Shot[]>(`/api/nations/${code}/shots${player ? `?player=${encodeURIComponent(player)}` : ''}`),
  },
  matches: {
    list: (competition?: string)  => get<Match[]>(`/api/matches${competition && competition !== 'all' ? `?competition=${encodeURIComponent(competition)}` : ''}`),
    competitions: ()              => get<string[]>('/api/matches/competitions'),
    live: ()                      => get<LiveMatch[]>('/api/matches/live'),
  },
  search: (q: string)             => get<SearchResult>(`/api/search?q=${encodeURIComponent(q)}`),
  metadata: ()                    => get<Metadata>('/api/metadata'),
};
