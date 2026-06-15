import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import { api, type Match } from '@/lib/api';

export default function Predict() {
  const router = useRouter();
  const { id } = router.query as { id: string };
  const [match, setMatch] = useState<Match | null>(null);
  const [homeGoals, setHomeGoals] = useState('');
  const [awayGoals, setAwayGoals] = useState('');
  const [firstScorer, setFirstScorer] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState<{ id: string; hash: string } | null>(null);

  useEffect(() => {
    if (!id) return;
    api.matches.get(id).then(setMatch).catch(console.error);
  }, [id]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setError('');
    setLoading(true);
    try {
      const res = await api.predictions.create({
        match_id: id,
        prediction_payload: {
          home_goals: parseInt(homeGoals),
          away_goals: parseInt(awayGoals),
          first_scorer: firstScorer,
        },
      });
      setDone({ id: res.id, hash: res.prediction_hash });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit');
    } finally {
      setLoading(false);
    }
  };

  if (done) {
    return (
      <div className="max-w-lg mx-auto px-4 py-12 text-center">
        <div className="text-4xl mb-4">🔒</div>
        <h2 className="text-xl font-bold text-gray-900 mb-2">Prediction Locked</h2>
        <p className="text-gray-600 mb-4">
          Your prediction is now private. Nobody can see it until you reveal it after the match.
        </p>
        <div className="bg-gray-100 rounded-lg p-3 text-left mb-6">
          <p className="text-xs text-gray-500 font-mono break-all">Hash: {done.hash}</p>
          <p className="text-xs text-gray-400 mt-1">This hash proves your prediction was made before kickoff.</p>
        </div>
        <div className="flex gap-3 justify-center">
          <button onClick={() => router.push('/matches')} className="bg-gray-900 text-white px-4 py-2 rounded-lg text-sm hover:bg-gray-700">
            Back to Matches
          </button>
          <button onClick={() => router.push('/my-predictions')} className="border border-gray-300 text-gray-700 px-4 py-2 rounded-lg text-sm hover:border-gray-900">
            My Predictions
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-lg mx-auto px-4 py-8">
      {match && (
        <div className="bg-gray-900 text-white rounded-xl p-4 mb-6 text-center">
          <p className="text-sm text-gray-400 mb-1">{new Date(match.kickoff_at).toLocaleString()}</p>
          <p className="text-2xl font-bold">{match.home_team} vs {match.away_team}</p>
        </div>
      )}

      <div className="bg-yellow-50 border border-yellow-200 rounded-lg px-4 py-3 mb-6 text-sm text-yellow-800">
        🔒 Your prediction will be <strong>hidden from everyone</strong> until you choose to reveal it after the match ends.
      </div>

      <form onSubmit={submit} className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
        <h2 className="font-bold text-gray-900 text-lg">Make Your Prediction</h2>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              {match?.home_team || 'Home'} goals
            </label>
            <input
              type="number" min="0" max="15" required value={homeGoals}
              onChange={(e) => setHomeGoals(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-center text-lg font-bold focus:outline-none focus:ring-2 focus:ring-gray-900"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              {match?.away_team || 'Away'} goals
            </label>
            <input
              type="number" min="0" max="15" required value={awayGoals}
              onChange={(e) => setAwayGoals(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-center text-lg font-bold focus:outline-none focus:ring-2 focus:ring-gray-900"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">First goal scorer (optional)</label>
          <input
            type="text" value={firstScorer} onChange={(e) => setFirstScorer(e.target.value)}
            placeholder="e.g. Vinicius Jr"
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
          />
        </div>

        {error && <p className="text-red-500 text-sm">{error}</p>}

        <button
          type="submit" disabled={loading}
          className="w-full bg-gray-900 text-white py-3 rounded-lg font-medium hover:bg-gray-700 disabled:opacity-50"
        >
          {loading ? 'Submitting…' : 'Submit Hidden Prediction'}
        </button>
      </form>
    </div>
  );
}
