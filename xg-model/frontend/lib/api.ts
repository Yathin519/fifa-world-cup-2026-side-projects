const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3001';

function token() {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('token');
}

async function request<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const t = token();
  const res = await fetch(`${BASE}${path}`, {
    ...opts,
    headers: {
      'Content-Type': 'application/json',
      ...(t ? { Authorization: `Bearer ${t}` } : {}),
      ...(opts.headers || {}),
    },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Request failed');
  return data as T;
}

export const api = {
  auth: {
    register: (body: { email: string; username: string; password: string }) =>
      request<{ token: string; user: { id: string; email: string; username: string } }>('/api/auth/register', { method: 'POST', body: JSON.stringify(body) }),
    login: (body: { email: string; password: string }) =>
      request<{ token: string; user: { id: string; email: string; username: string } }>('/api/auth/login', { method: 'POST', body: JSON.stringify(body) }),
    me: () => request<{ id: string; email: string; username: string }>('/api/auth/me'),
  },
  matches: {
    list: () => request<Match[]>('/api/matches'),
    get: (id: string) => request<Match>(`/api/matches/${id}`),
  },
  predictions: {
    create: (body: { match_id: string; prediction_payload: PredictionPayload }) =>
      request<{ id: string; state: string; prediction_hash: string }>('/api/predictions', { method: 'POST', body: JSON.stringify(body) }),
    update: (id: string, body: { prediction_payload: PredictionPayload }) =>
      request<{ state: string; prediction_hash: string }>(`/api/predictions/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    list: () => request<PredictionWithMatch[]>('/api/predictions'),
    get: (id: string) => request<PredictionWithMatch>(`/api/predictions/${id}`),
    reveal: (id: string) => request<RevealResult>(`/api/predictions/${id}/reveal`, { method: 'POST' }),
    verify: (id: string) => request<VerifyResult>(`/api/predictions/${id}/verify`),
  },
  leaderboard: {
    get: () => request<LeaderboardEntry[]>('/api/leaderboard'),
  },
};

export interface Match {
  id: string;
  home_team: string;
  away_team: string;
  kickoff_at: string;
  status: string;
  result_home_goals?: number;
  result_away_goals?: number;
  result_first_scorer?: string;
}

export interface PredictionPayload {
  home_goals: number;
  away_goals: number;
  first_scorer: string;
}

export interface PredictionWithMatch {
  id: string;
  match_id: string;
  prediction_payload: PredictionPayload;
  prediction_hash: string;
  state: string;
  created_at: string;
  locked_at?: string;
  revealed_at?: string;
  score?: number;
  salt?: string;
  match: Match;
}

export interface RevealResult {
  state: string;
  prediction_payload: PredictionPayload;
  prediction_hash: string;
  salt: string;
  verified: boolean;
  score: number;
  revealed_at: string;
  match: {
    home_team: string;
    away_team: string;
    result_home_goals: number;
    result_away_goals: number;
    result_first_scorer: string;
  };
}

export interface VerifyResult {
  prediction_id: string;
  prediction_hash: string;
  salt: string;
  computed_hash: string;
  verified: boolean;
  payload: PredictionPayload;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  username: string;
  total_points: number;
  predictions_correct: number;
  predictions_total: number;
  accuracy: number;
}
