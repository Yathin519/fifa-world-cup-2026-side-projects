import { useEffect, useState } from 'react';
import { api, type LeaderboardEntry } from '@/lib/api';

interface User { id: string; email: string; username: string }

export default function Profile() {
  const [user, setUser] = useState<User | null>(null);
  const [stats, setStats] = useState<LeaderboardEntry | null>(null);

  useEffect(() => {
    api.auth.me().then((u) => {
      setUser(u);
      api.leaderboard.get().then((board) => {
        const entry = board.find((e) => e.user_id === u.id);
        if (entry) setStats(entry);
      });
    }).catch(() => { window.location.href = '/'; });
  }, []);

  if (!user) return <div className="max-w-lg mx-auto px-4 py-8 text-gray-400">Loading…</div>;

  return (
    <div className="max-w-lg mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Profile</h1>

      <div className="bg-white border border-gray-200 rounded-xl p-6 space-y-4">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-full bg-gray-900 text-white flex items-center justify-center text-xl font-bold">
            {user.username[0].toUpperCase()}
          </div>
          <div>
            <p className="font-bold text-gray-900">{user.username}</p>
            <p className="text-sm text-gray-500">{user.email}</p>
          </div>
        </div>

        {stats && (
          <div className="grid grid-cols-3 gap-3 pt-4 border-t border-gray-100">
            <div className="text-center">
              <p className="text-2xl font-bold text-purple-700">{stats.total_points}</p>
              <p className="text-xs text-gray-500 mt-1">Points</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-gray-900">#{stats.rank}</p>
              <p className="text-xs text-gray-500 mt-1">Rank</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-green-600">{(stats.accuracy * 100).toFixed(0)}%</p>
              <p className="text-xs text-gray-500 mt-1">Accuracy</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
