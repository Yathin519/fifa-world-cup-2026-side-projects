import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listMatches, Match } from '../api/matches'
import { useAuth } from '../contexts/AuthContext'

const STATUS_COLOR: Record<string, string> = {
  SCHEDULED: '#94a3b8',
  LIVE: '#f87171',
  FINISHED: '#34d399',
}

export default function MatchesPage() {
  const [matches, setMatches] = useState<Match[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const { user } = useAuth()

  useEffect(() => {
    listMatches()
      .then(r => setMatches(r.data))
      .catch(() => setError('Failed to load matches'))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p style={{ padding: 24 }}>Loading matches...</p>
  if (error) return <p style={{ padding: 24, color: 'red' }}>{error}</p>

  return (
    <div style={{ maxWidth: 720, margin: '40px auto', padding: '0 16px' }}>
      <h2>Matches</h2>
      {matches.length === 0 && <p>No matches available.</p>}
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr style={{ borderBottom: '2px solid #24324d', textAlign: 'left' }}>
            <th style={{ padding: '10px 8px' }}>Match</th>
            <th style={{ padding: '10px 8px' }}>Kickoff</th>
            <th style={{ padding: '10px 8px' }}>Status</th>
            <th style={{ padding: '10px 8px' }}>Score</th>
            {user && <th style={{ padding: '10px 8px' }}></th>}
          </tr>
        </thead>
        <tbody>
          {matches.map(m => (
            <tr key={m.id} style={{ borderBottom: '1px solid #1c2942' }}>
              <td style={{ padding: '10px 8px' }}>
                <strong>{m.homeTeam}</strong> vs <strong>{m.awayTeam}</strong>
              </td>
              <td style={{ padding: '10px 8px', fontSize: 13, color: '#94a3b8' }}>
                {new Date(m.kickoffTime).toLocaleString()}
              </td>
              <td style={{ padding: '10px 8px', color: STATUS_COLOR[m.status] ?? '#94a3b8', fontWeight: 500 }}>
                {m.status}
              </td>
              <td style={{ padding: '10px 8px' }}>
                {m.homeScore !== null ? `${m.homeScore} - ${m.awayScore}` : '—'}
              </td>
              {user && (
                <td style={{ padding: '10px 8px' }}>
                  {m.status === 'SCHEDULED' && (
                    <Link to={`/matches/${m.id}/predict`}>
                      <button>Predict</button>
                    </Link>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {!user && (
        <p style={{ marginTop: 24, fontSize: 14 }}>
          <Link to="/login">Login</Link> to submit predictions.
        </p>
      )}
    </div>
  )
}
