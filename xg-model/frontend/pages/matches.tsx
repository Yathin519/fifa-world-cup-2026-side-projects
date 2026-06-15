import { useEffect, useState } from 'react';
import Link from 'next/link';
import { api, type Match } from '@/lib/api';

const STATUS_COLOR: Record<string, string> = {
  SCHEDULED: 'bg-blue-100 text-blue-800',
  IN_PROGRESS: 'bg-yellow-100 text-yellow-800',
  COMPLETED: 'bg-green-100 text-green-800',
};

export default function Matches() {
  const [matches, setMatches] = useState<Match[]>([]);
  const [filter, setFilter] = useState<string>('ALL');

  useEffect(() => {
    api.matches.list().then(setMatches).catch(console.error);
  }, []);

  const filtered = filter === 'ALL' ? matches : matches.filter((m) => m.status === filter);

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">World Cup 2026</h1>

      <div className="flex gap-2 mb-6">
        {['ALL', 'SCHEDULED', 'IN_PROGRESS', 'COMPLETED'].map((s) => (
          <button
            key={s}
            onClick={() => setFilter(s)}
            className={`px-3 py-1 rounded-full text-xs font-medium border ${filter === s ? 'bg-gray-900 text-white border-gray-900' : 'border-gray-300 text-gray-600 hover:border-gray-900'}`}
          >
            {s.replace('_', ' ')}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {filtered.map((m) => (
          <div key={m.id} className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
            <div>
              <p className="font-semibold text-gray-900">
                {m.home_team} vs {m.away_team}
              </p>
              <p className="text-sm text-gray-500 mt-1">
                {new Date(m.kickoff_at).toLocaleString()} · {' '}
                <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${STATUS_COLOR[m.status] || ''}`}>
                  {m.status}
                </span>
              </p>
              {m.status === 'COMPLETED' && m.result_home_goals !== undefined && (
                <p className="text-sm font-bold text-gray-700 mt-1">
                  Final: {m.result_home_goals} – {m.result_away_goals}
                  {m.result_first_scorer && ` · First goal: ${m.result_first_scorer}`}
                </p>
              )}
            </div>
            <div className="flex flex-col gap-2 items-end">
              {m.status === 'SCHEDULED' && (
                <Link
                  href={`/predict/${m.id}`}
                  className="bg-gray-900 text-white text-xs px-3 py-1.5 rounded-lg hover:bg-gray-700"
                >
                  Predict
                </Link>
              )}
              {m.status === 'COMPLETED' && (
                <span className="text-xs text-gray-400">Match ended</span>
              )}
            </div>
          </div>
        ))}
        {filtered.length === 0 && (
          <p className="text-gray-500 text-sm">No matches found.</p>
        )}
      </div>
    </div>
  );
}
