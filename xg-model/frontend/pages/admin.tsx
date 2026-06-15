import { useEffect, useState } from 'react';
import { api, type Match } from '@/lib/api';

const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3001';

export default function Admin() {
  const [adminKey, setAdminKey] = useState('dev_admin_key');
  const [matches, setMatches] = useState<Match[]>([]);
  const [selected, setSelected] = useState('');
  const [homeGoals, setHomeGoals] = useState('');
  const [awayGoals, setAwayGoals] = useState('');
  const [firstScorer, setFirstScorer] = useState('');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    api.matches.list().then(setMatches);
  }, []);

  const completeMatch = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await fetch(`${BASE}/api/admin/matches/${selected}/complete`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Admin-Key': adminKey },
      body: JSON.stringify({ home_goals: parseInt(homeGoals), away_goals: parseInt(awayGoals), first_scorer: firstScorer }),
    });
    const data = await res.json();
    setMsg(res.ok ? `✅ Match marked as COMPLETED` : `❌ ${data.error}`);
    if (res.ok) api.matches.list().then(setMatches);
  };

  const createDemo = async () => {
    const res = await fetch(`${BASE}/api/admin/matches/demo`, {
      method: 'POST',
      headers: { 'X-Admin-Key': adminKey },
    });
    const data = await res.json();
    setMsg(res.ok ? `✅ Demo match created: ${data.id} (kicks off in 90s)` : `❌ ${data.error}`);
    if (res.ok) api.matches.list().then(setMatches);
  };

  return (
    <div className="max-w-lg mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Admin Panel</h1>
      <p className="text-sm text-gray-500 mb-6">Demo tooling — not for production use.</p>

      <div className="bg-white border border-gray-200 rounded-xl p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Admin Key</label>
          <input
            value={adminKey} onChange={(e) => setAdminKey(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm font-mono"
          />
        </div>

        <button
          onClick={createDemo}
          className="w-full border border-gray-300 text-gray-700 py-2 rounded-lg text-sm hover:border-gray-900"
        >
          ➕ Create Demo Match (kicks off in 90s)
        </button>

        <hr className="border-gray-100" />

        <form onSubmit={completeMatch} className="space-y-3">
          <h3 className="font-semibold text-gray-800">Mark Match Completed</h3>
          <select
            value={selected} onChange={(e) => setSelected(e.target.value)} required
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
          >
            <option value="">Select match…</option>
            {matches.map((m) => (
              <option key={m.id} value={m.id}>
                {m.home_team} vs {m.away_team} ({m.status})
              </option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-gray-500 mb-1">Home Goals</label>
              <input type="number" min="0" max="20" value={homeGoals} onChange={(e) => setHomeGoals(e.target.value)} required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm text-center" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 mb-1">Away Goals</label>
              <input type="number" min="0" max="20" value={awayGoals} onChange={(e) => setAwayGoals(e.target.value)} required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm text-center" />
            </div>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">First Scorer</label>
            <input type="text" value={firstScorer} onChange={(e) => setFirstScorer(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm" />
          </div>
          <button type="submit" className="w-full bg-gray-900 text-white py-2 rounded-lg text-sm hover:bg-gray-700">
            Mark as Completed
          </button>
        </form>

        {msg && <p className={`text-sm ${msg.startsWith('✅') ? 'text-green-600' : 'text-red-500'}`}>{msg}</p>}
      </div>
    </div>
  );
}
