import { useEffect, useState } from 'react';
import { api, type PredictionWithMatch, type RevealResult } from '@/lib/api';

const STATE_BADGE: Record<string, string> = {
  DRAFT:    'bg-blue-100 text-blue-800',
  LOCKED:   'bg-orange-100 text-orange-800',
  REVEALED: 'bg-green-100 text-green-800',
  SCORED:   'bg-purple-100 text-purple-800',
  ARCHIVED: 'bg-gray-100 text-gray-600',
};

export default function MyPredictions() {
  const [preds, setPreds] = useState<PredictionWithMatch[]>([]);
  const [revealing, setRevealing] = useState<string | null>(null);
  const [revealResult, setRevealResult] = useState<{ id: string; result: RevealResult } | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.predictions.list().then(setPreds).catch((e) => setError(e.message));
  }, []);

  const reveal = async (id: string) => {
    setRevealing(id);
    setError('');
    try {
      const res = await api.predictions.reveal(id);
      setRevealResult({ id, result: res });
      setPreds((prev) => prev.map((p) => p.id === id ? { ...p, state: 'SCORED', score: res.score } : p));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Reveal failed');
    } finally {
      setRevealing(null);
    }
  };

  if (revealResult) {
    const r = revealResult.result;
    const scoreLabel = r.score === 0 ? 'No points' : `+${r.score} points`;
    return (
      <div className="max-w-lg mx-auto px-4 py-12">
        <div className="text-center mb-6">
          <div className="text-4xl mb-3">🎉</div>
          <h2 className="text-2xl font-bold text-gray-900">Prediction Revealed!</h2>
        </div>

        <div className="bg-white border border-gray-200 rounded-xl p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4 text-center">
            <div>
              <p className="text-xs text-gray-500 mb-1">Your Prediction</p>
              <p className="text-3xl font-bold text-gray-900">{r.prediction_payload.home_goals} – {r.prediction_payload.away_goals}</p>
              {r.prediction_payload.first_scorer && (
                <p className="text-sm text-gray-500 mt-1">⚡ {r.prediction_payload.first_scorer}</p>
              )}
            </div>
            <div>
              <p className="text-xs text-gray-500 mb-1">Actual Result</p>
              <p className="text-3xl font-bold text-gray-900">{r.match.result_home_goals} – {r.match.result_away_goals}</p>
              {r.match.result_first_scorer && (
                <p className="text-sm text-gray-500 mt-1">⚡ {r.match.result_first_scorer}</p>
              )}
            </div>
          </div>

          <div className={`rounded-lg p-3 text-center font-bold text-lg ${r.score > 0 ? 'bg-green-50 text-green-700' : 'bg-gray-50 text-gray-500'}`}>
            {scoreLabel}
          </div>

          <div className="bg-gray-50 rounded-lg p-3 space-y-1">
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Cryptographic Verification</p>
            <div className="flex items-center gap-2">
              <span className={`text-sm font-bold ${r.verified ? 'text-green-600' : 'text-red-600'}`}>
                {r.verified ? '✅ Verified' : '❌ Hash mismatch'}
              </span>
            </div>
            <p className="text-xs font-mono text-gray-400 break-all">{r.prediction_hash}</p>
            <p className="text-xs text-gray-400">SHA-256(prediction + salt) proves this was not modified after kickoff.</p>
          </div>
        </div>

        <button
          onClick={() => setRevealResult(null)}
          className="mt-4 w-full border border-gray-300 text-gray-700 py-2 rounded-lg text-sm hover:border-gray-900"
        >
          Back to My Predictions
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">My Predictions</h1>
      {error && <p className="text-red-500 text-sm mb-4">{error}</p>}

      {preds.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <p className="text-4xl mb-3">🔮</p>
          <p>No predictions yet. <a href="/matches" className="text-gray-700 underline">Pick a match</a> to start.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {preds.map((p) => (
            <div key={p.id} className="bg-white border border-gray-200 rounded-xl p-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-semibold text-gray-900">
                    {p.match.home_team} vs {p.match.away_team}
                  </p>
                  <p className="text-sm text-gray-500 mt-0.5">
                    {new Date(p.match.kickoff_at).toLocaleString()}
                  </p>
                </div>
                <span className={`text-xs font-medium px-2 py-1 rounded-full ${STATE_BADGE[p.state] || 'bg-gray-100 text-gray-500'}`}>
                  {p.state}
                </span>
              </div>

              <div className="mt-3">
                {(p.state === 'REVEALED' || p.state === 'SCORED') ? (
                  <div className="space-y-1">
                    <p className="text-sm text-gray-700">
                      <span className="font-medium">Predicted:</span>{' '}
                      {p.prediction_payload.home_goals} – {p.prediction_payload.away_goals}
                      {p.prediction_payload.first_scorer && ` · ${p.prediction_payload.first_scorer}`}
                    </p>
                    {p.score !== undefined && (
                      <p className="text-sm font-bold text-purple-700">Points: +{p.score}</p>
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-gray-400 italic">
                    {p.state === 'DRAFT' ? '🖊 Draft — editable before kickoff' : '🔒 Hidden — locked at kickoff'}
                  </p>
                )}

                <p className="text-xs font-mono text-gray-300 mt-1 break-all">{p.prediction_hash}</p>
              </div>

              {p.state === 'LOCKED' && p.match.status === 'COMPLETED' && (
                <button
                  onClick={() => reveal(p.id)}
                  disabled={revealing === p.id}
                  className="mt-3 w-full bg-yellow-500 text-white py-2 rounded-lg text-sm font-semibold hover:bg-yellow-600 disabled:opacity-50"
                >
                  {revealing === p.id ? 'Revealing…' : '🔓 Reveal Prediction'}
                </button>
              )}

              {p.state === 'LOCKED' && p.match.status !== 'COMPLETED' && (
                <p className="mt-3 text-xs text-gray-400 text-center">Waiting for match to end…</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
