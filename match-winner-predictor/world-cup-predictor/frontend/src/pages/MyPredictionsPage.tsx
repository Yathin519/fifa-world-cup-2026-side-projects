import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listMyPredictions, Prediction } from '../api/predictions'

const STATE_LABEL: Record<string, string> = {
  DRAFT: 'Draft',
  LOCKED: 'Locked',
  REVEALED: 'Revealed',
  SCORED: 'Scored',
}

const STATE_COLOR: Record<string, string> = {
  DRAFT: '#94a3b8',
  LOCKED: '#fbbf24',
  REVEALED: '#60a5fa',
  SCORED: '#34d399',
}

export default function MyPredictionsPage() {
  const [predictions, setPredictions] = useState<Prediction[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    listMyPredictions()
      .then(r => setPredictions(r.data))
      .catch(() => setError('Failed to load predictions'))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p style={{ padding: 24 }}>Loading...</p>
  if (error) return <p style={{ padding: 24, color: 'red' }}>{error}</p>

  return (
    <div style={{ maxWidth: 720, margin: '40px auto', padding: '0 16px' }}>
      <h2>My Predictions</h2>
      {predictions.length === 0 && (
        <p>No predictions yet. <Link to="/matches">View matches to predict</Link></p>
      )}
      {predictions.length > 0 && (
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid #24324d', textAlign: 'left' }}>
              <th style={{ padding: '10px 8px' }}>Match</th>
              <th style={{ padding: '10px 8px' }}>Prediction</th>
              <th style={{ padding: '10px 8px' }}>State</th>
              <th style={{ padding: '10px 8px' }}>Points</th>
              <th style={{ padding: '10px 8px' }}></th>
            </tr>
          </thead>
          <tbody>
            {predictions.map(p => {
              const revealed = p.state === 'REVEALED' || p.state === 'SCORED'
              return (
                <tr key={p.id} style={{ borderBottom: '1px solid #1c2942' }}>
                  <td style={{ padding: '10px 8px' }}>
                    {p.match
                      ? `${p.match.homeTeam} vs ${p.match.awayTeam}`
                      : p.matchId.slice(0, 8) + '...'}
                  </td>
                  <td style={{ padding: '10px 8px' }}>
                    {revealed
                      ? `${p.prediction_payload.homeGoals} – ${p.prediction_payload.awayGoals}`
                      : <span style={{ color: '#7c92b2', fontStyle: 'italic' }}>Hidden</span>}
                  </td>
                  <td style={{ padding: '10px 8px', color: STATE_COLOR[p.state], fontWeight: 500 }}>
                    {STATE_LABEL[p.state] ?? p.state}
                  </td>
                  <td style={{ padding: '10px 8px' }}>
                    {p.points !== null ? p.points : '—'}
                  </td>
                  <td style={{ padding: '10px 8px' }}>
                    <Link to={`/predictions/${p.id}`}>View</Link>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}
