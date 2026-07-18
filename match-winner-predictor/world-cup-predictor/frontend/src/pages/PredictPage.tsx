import React, { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { getMatch, Match } from '../api/matches'
import { createPrediction } from '../api/predictions'
import MLPredictionCard from '../components/MLPredictionCard'

export default function PredictPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [match, setMatch] = useState<Match | null>(null)
  const [homeGoals, setHomeGoals] = useState(0)
  const [awayGoals, setAwayGoals] = useState(0)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!id) return
    getMatch(id)
      .then(r => setMatch(r.data))
      .catch(() => setError('Match not found'))
      .finally(() => setLoading(false))
  }, [id])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    setError('')
    setSubmitting(true)
    try {
      await createPrediction(id, homeGoals, awayGoals)
      navigate('/my-predictions')
    } catch (err: unknown) {
      const e = err as { response?: { data?: { error?: string } } }
      setError(e.response?.data?.error ?? 'Failed to submit prediction')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <p style={{ padding: 24 }}>Loading...</p>
  if (!match && error) return <p style={{ padding: 24, color: 'red' }}>{error}</p>

  return (
    <div style={{ maxWidth: 420, margin: '60px auto', padding: '0 16px' }}>
      <h2>Submit Prediction</h2>
      {match && (
        <div style={{ marginBottom: 24, padding: '12px 16px', background: '#111c33', borderRadius: 6 }}>
          <p style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>
            {match.homeTeam} vs {match.awayTeam}
          </p>
          <p style={{ margin: '4px 0 0', fontSize: 13, color: '#94a3b8' }}>
            Kickoff: {new Date(match.kickoffTime).toLocaleString()}
          </p>
        </div>
      )}
      {match && <MLPredictionCard homeTeam={match.homeTeam} awayTeam={match.awayTeam} />}
      {error && <p style={{ color: 'red', marginBottom: 12, marginTop: 12 }}>{error}</p>}
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 16, marginTop: 16 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <label style={{ flex: 1 }}>
            <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500 }}>{match?.homeTeam} Goals</div>
            <input
              type="number"
              min={0}
              max={20}
              value={homeGoals}
              onChange={e => setHomeGoals(Number(e.target.value))}
            />
          </label>
          <span style={{ fontSize: 20, marginTop: 18 }}>–</span>
          <label style={{ flex: 1 }}>
            <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500 }}>{match?.awayTeam} Goals</div>
            <input
              type="number"
              min={0}
              max={20}
              value={awayGoals}
              onChange={e => setAwayGoals(Number(e.target.value))}
            />
          </label>
        </div>
        <button type="submit" disabled={submitting} style={{ padding: '10px 0', fontSize: 15 }}>
          {submitting ? 'Submitting...' : 'Submit Prediction'}
        </button>
      </form>
    </div>
  )
}
