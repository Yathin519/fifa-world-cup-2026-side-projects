import { useEffect, useState } from 'react'
import { predictMatch, MLPrediction } from '../api/ml'

interface Props {
  homeTeam: string
  awayTeam: string
}

const OUTCOME_COLOR: Record<string, string> = {
  'Home Win': '#34d399',
  'Draw': '#fbbf24',
  'Away Win': '#f87171',
}

function ProbBar({ label, value, highlight }: { label: string; value: number; highlight: boolean }) {
  const pct = Math.round(value * 100)
  return (
    <div style={{ flex: 1, textAlign: 'center' }}>
      <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>{label}</div>
      <div style={{
        background: highlight ? '#0f2a1f' : '#111c33',
        borderRadius: 4,
        overflow: 'hidden',
        height: 8,
        marginBottom: 4,
      }}>
        <div style={{
          height: '100%',
          width: `${pct}%`,
          background: highlight ? '#22c55e' : '#24324d',
          transition: 'width 0.4s',
        }} />
      </div>
      <div style={{ fontWeight: highlight ? 700 : 400, fontSize: 15 }}>{pct}%</div>
    </div>
  )
}

export default function MLPredictionCard({ homeTeam, awayTeam }: Props) {
  const [data, setData] = useState<MLPrediction | null>(null)
  const [loading, setLoading] = useState(true)
  const [unavailable, setUnavailable] = useState(false)

  useEffect(() => {
    predictMatch(homeTeam, awayTeam)
      .then(r => setData(r.data))
      .catch(() => setUnavailable(true))
      .finally(() => setLoading(false))
  }, [homeTeam, awayTeam])

  if (unavailable) return null

  const containerStyle: React.CSSProperties = {
    background: '#111c33',
    border: '1px solid #1e2b45',
    borderRadius: 8,
    padding: '16px 20px',
    marginTop: 16,
  }

  if (loading) {
    return (
      <div style={containerStyle}>
        <p style={{ margin: 0, fontSize: 13, color: '#8aa0bf' }}>Loading AI prediction...</p>
      </div>
    )
  }

  if (!data) return null

  const predColor = OUTCOME_COLOR[data.prediction] ?? '#cbd5e1'

  return (
    <div style={containerStyle}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontSize: 13, fontWeight: 600, color: '#cbd5e1', letterSpacing: 0.5 }}>
          AI MODEL PREDICTION
        </span>
        <span style={{ fontSize: 11, color: '#7c92b2' }}>
          {data.modelVersion}
        </span>
      </div>

      {/* Probability bars */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 14 }}>
        <ProbBar label={homeTeam} value={data.homeWin} highlight={data.prediction === 'Home Win'} />
        <ProbBar label="Draw" value={data.draw} highlight={data.prediction === 'Draw'} />
        <ProbBar label={awayTeam} value={data.awayWin} highlight={data.prediction === 'Away Win'} />
      </div>

      {/* Predicted outcome */}
      <div style={{ marginBottom: 12, padding: '8px 12px', background: '#0b1220', border: '1px solid #24324d', borderRadius: 6 }}>
        <span style={{ fontSize: 13, color: '#94a3b8' }}>Model predicts: </span>
        <span style={{ fontWeight: 700, color: predColor }}>{data.prediction}</span>
        <span style={{ fontSize: 12, color: '#8aa0bf', marginLeft: 8 }}>
          ({Math.round(data.confidence * 100)}% confidence)
        </span>
      </div>

      {/* Top factors */}
      {data.topFactors.length > 0 && (
        <div>
          <div style={{ fontSize: 12, color: '#8aa0bf', marginBottom: 6 }}>Key factors</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {data.topFactors.slice(0, 3).map((f, i) => (
              <span key={i} style={{
                fontSize: 11,
                background: '#15233f',
                color: '#6366f1',
                borderRadius: 4,
                padding: '2px 8px',
              }}>
                {f.label}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
