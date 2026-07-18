import React, { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { getPrediction, revealPrediction, Prediction } from '../api/predictions'

const rowStyle: React.CSSProperties = {
  display: 'flex',
  borderBottom: '1px solid #1c2942',
  padding: '10px 0',
}

const labelStyle: React.CSSProperties = {
  width: 140,
  fontWeight: 600,
  flexShrink: 0,
  color: '#cbd5e1',
}

export default function PredictionDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [prediction, setPrediction] = useState<Prediction | null>(null)
  const [loading, setLoading] = useState(true)
  const [revealing, setRevealing] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!id) return
    getPrediction(id)
      .then(r => setPrediction(r.data))
      .catch(() => setError('Prediction not found'))
      .finally(() => setLoading(false))
  }, [id])

  const handleReveal = async () => {
    if (!id) return
    setRevealing(true)
    setError('')
    try {
      const res = await revealPrediction(id)
      setPrediction(res.data)
    } catch (err: unknown) {
      const e = err as { response?: { data?: { error?: string } } }
      setError(e.response?.data?.error ?? 'Failed to reveal prediction')
    } finally {
      setRevealing(false)
    }
  }

  if (loading) return <p style={{ padding: 24 }}>Loading...</p>
  if (!prediction && error) return <p style={{ padding: 24, color: 'red' }}>{error}</p>
  if (!prediction) return <p style={{ padding: 24 }}>Not found.</p>

  const isHidden = prediction.state === 'DRAFT' || prediction.state === 'LOCKED'
  const canReveal = prediction.state === 'LOCKED'
  const isVerified = prediction.state === 'REVEALED' || prediction.state === 'SCORED'

  return (
    <div style={{ maxWidth: 540, margin: '60px auto', padding: '0 16px' }}>
      <p style={{ marginBottom: 8 }}>
        <Link to="/my-predictions">â† My Predictions</Link>
      </p>

      <h2 style={{ marginBottom: 4 }}>Prediction Detail</h2>

      {prediction.match && (
        <div style={{ marginBottom: 24, padding: '12px 16px', background: '#111c33', borderRadius: 6 }}>
          <p style={{ margin: 0, fontWeight: 600, fontSize: 16 }}>
            {prediction.match.homeTeam} vs {prediction.match.awayTeam}
          </p>
          {prediction.match.homeScore !== null && (
            <p style={{ margin: '4px 0 0', fontSize: 14, color: '#cbd5e1' }}>
              Actual result: {prediction.match.homeScore} – {prediction.match.awayScore}
            </p>
          )}
        </div>
      )}

      <div style={{ marginBottom: 24 }}>
        <div style={rowStyle}>
          <span style={labelStyle}>State</span>
          <span>{prediction.state}</span>
        </div>
        <div style={rowStyle}>
          <span style={labelStyle}>Prediction</span>
          <span>
            {isHidden
              ? <span style={{ color: '#7c92b2', fontStyle: 'italic' }}>Hidden until revealed</span>
              : `${prediction.prediction_payload.homeGoals} – ${prediction.prediction_payload.awayGoals}`}
          </span>
        </div>
        <div style={rowStyle}>
          <span style={labelStyle}>Hash</span>
          <span style={{ fontFamily: 'monospace', fontSize: 12, wordBreak: 'break-all', color: '#94a3b8' }}>
            {prediction.prediction_hash}
          </span>
        </div>
        <div style={rowStyle}>
          <span style={labelStyle}>Verification</span>
          <span style={{ color: isVerified ? '#34d399' : '#7c92b2' }}>
            {isVerified ? '✓ Hash verified — prediction unchanged' : 'Pending reveal'}
          </span>
        </div>
        <div style={rowStyle}>
          <span style={labelStyle}>Points</span>
          <span style={{ fontWeight: prediction.points !== null ? 600 : 400 }}>
            {prediction.points !== null ? prediction.points : '—'}
          </span>
        </div>
      </div>

      {error && <p style={{ color: 'red', marginBottom: 12 }}>{error}</p>}

      {canReveal && (
        <button onClick={handleReveal} disabled={revealing} style={{ padding: '10px 20px', fontSize: 15 }}>
          {revealing ? 'Revealing...' : 'Reveal Prediction'}
        </button>
      )}

      {prediction.state === 'DRAFT' && (
        <p style={{ fontSize: 13, color: '#8aa0bf', marginTop: 12 }}>
          Prediction must be locked before it can be revealed.
        </p>
      )}
    </div>
  )
}
