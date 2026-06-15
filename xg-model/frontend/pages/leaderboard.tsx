import { useEffect, useState } from 'react';
import { api, type LeaderboardEntry } from '@/lib/api';

export default function Leaderboard() {
  const [board, setBoard] = useState<LeaderboardEntry[]>([]);
  const [myUsername, setMyUsername] = useState('');

  useEffect(() => {
    api.leaderboard.get().then(setBoard).catch(console.error);
    const token = localStorage.getItem('token');
    if (token) {
      api.auth.me().then((u) => setMyUsername(u.username)).catch(() => {});
    }
  }, []);

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Leaderboard</h1>

      {board.length === 0 ? (
        <p className="text-gray-400 text-sm">No predictions revealed yet.</p>
      ) : (
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="text-left px-4 py-3 font-medium text-gray-500">Rank</th>
                <th className="text-left px-4 py-3 font-medium text-gray-500">Player</th>
                <th className="text-right px-4 py-3 font-medium text-gray-500">Points</th>
                <th className="text-right px-4 py-3 font-medium text-gray-500">Correct</th>
                <th className="text-right px-4 py-3 font-medium text-gray-500">Accuracy</th>
              </tr>
            </thead>
            <tbody>
              {board.map((entry) => (
                <tr
                  key={entry.user_id}
                  className={`border-b border-gray-100 last:border-0 ${entry.username === myUsername ? 'bg-yellow-50' : 'hover:bg-gray-50'}`}
                >
                  <td className="px-4 py-3 font-bold text-gray-500">
                    {entry.rank === 1 ? '🥇' : entry.rank === 2 ? '🥈' : entry.rank === 3 ? '🥉' : `#${entry.rank}`}
                  </td>
                  <td className="px-4 py-3 font-medium text-gray-900">
                    {entry.username}
                    {entry.username === myUsername && <span className="ml-2 text-xs text-yellow-600">(you)</span>}
                  </td>
                  <td className="px-4 py-3 text-right font-bold text-purple-700">{entry.total_points}</td>
                  <td className="px-4 py-3 text-right text-gray-600">{entry.predictions_correct}/{entry.predictions_total}</td>
                  <td className="px-4 py-3 text-right text-gray-500">{(entry.accuracy * 100).toFixed(0)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="mt-6 bg-gray-50 rounded-xl p-4 text-xs text-gray-500">
        <p className="font-semibold text-gray-700 mb-1">Scoring</p>
        <p>✅ Correct outcome (win/draw/loss): <strong>3 pts</strong></p>
        <p>🎯 Correct scoreline: <strong>+2 pts</strong></p>
        <p>⚡ Correct first scorer: <strong>+5 pts</strong></p>
      </div>
    </div>
  );
}
