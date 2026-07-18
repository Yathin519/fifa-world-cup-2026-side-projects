import { useEffect, useState } from 'react'
import { getLeaderboard, LeaderboardEntry } from '../api/leaderboard'

export default function LeaderboardPage() {
  const [entries, setEntries] = useState<LeaderboardEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    getLeaderboard()
      .then(r => setEntries(r.data))
      .catch(() => setError('Failed to load leaderboard'))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p style={{ padding: 24 }}>Loading...</p>
  if (error) return <p style={{ padding: 24, color: 'red' }}>{error}</p>

  return (
    <div style={{ maxWidth: 600, margin: '40px auto', padding: '0 16px' }}>
      <h2>Leaderboard</h2>
      {entries.length === 0 && <p>No scores yet. Predictions need to be scored first.</p>}
      {entries.length > 0 && (
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid #24324d', textAlign: 'left' }}>
              <th style={{ padding: '10px 8px' }}>Rank</th>
              <th style={{ padding: '10px 8px' }}>Username</th>
              <th style={{ padding: '10px 8px' }}>Points</th>
              <th style={{ padding: '10px 8px' }}>Exact</th>
              <th style={{ padding: '10px 8px' }}>Scored</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e, i) => (
              <tr
                key={e.userId}
                style={{
                  borderBottom: '1px solid #1c2942',
                  background: i === 0 ? '#1a2440' : 'transparent',
                }}
              >
                <td style={{ padding: '10px 8px', fontWeight: i < 3 ? 700 : 400 }}>
                  {i === 0 ? 'ðŸ¥‡' : i === 1 ? 'ðŸ¥ˆ' : i === 2 ? 'ðŸ¥‰' : `#${i + 1}`}
                </td>
                <td style={{ padding: '10px 8px', fontWeight: 500 }}>{e.username}</td>
                <td style={{ padding: '10px 8px', fontWeight: 600 }}>{e.totalPoints}</td>
                <td style={{ padding: '10px 8px' }}>{e.exactPredictions}</td>
                <td style={{ padding: '10px 8px' }}>{e.predictionsScored}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
