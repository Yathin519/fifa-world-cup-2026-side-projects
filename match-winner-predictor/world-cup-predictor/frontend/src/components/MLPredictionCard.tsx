import { useEffect, useState } from 'react'
import { predictMatch, MLPrediction } from '../api/ml'

interface Props {
  homeTeam: string
  awayTeam: string
}

const OUTCOME_COLOR: Record<string, string> = {
  'Home Win': '#1a6b2e',
  'Draw': '#7a6000',
  'Away Win': '#6b1a1a',
}

function ProbBar({ label, value, highlight }: { label: string; value: number; highlight: boolean }) {
  const pct = Math.round(value * 100)
  return (
    <div style={{ flex: 1, textAlign: 'center' }}>
      <div style={{ fontSize: 12, color: '#555', marginBottom: 4 }}>{label}</div>
      <div style={{
        background: highlight ? '#dff0e8' : '#f5f5f5',
        borderRadius: 4,
        overflow: 'hidden',
        height: 8,
        marginBottom: 4,
      }}>
        <div style={{
          height: '100%',
          width: `${pct}%`,
          background: highlight ? '#2ecc71' : '#ccc',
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
    background: '#f9f9f9',
    border: '1px solid #e0e0e0',
    borderRadius: 8,
    padding: '16px 20px',
    marginTop: 16,
  }

  if (loading) {
    return (
      <div style={containerStyle}>
        <p style={{ margin: 0, fontSize: 13, color: '#888' }}>Loading AI prediction...</p>
      </div>
    )
  }

  if (!data) return null

  const predColor = OUTCOME_COLOR[data.prediction] ?? '#333'

  return (
    <div style={containerStyle}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontSize: 13, fontWeight: 600, color: '#444', letterSpacing: 0.5 }}>
          AI MODEL PREDICTION
        </span>
        <span style={{ fontSize: 11, color: '#aaa' }}>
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
      <div style={{ marginBottom: 12, padding: '8px 12px', background: '#fff', border: '1px solid #e5e5e5', borderRadius: 6 }}>
        <span style={{ fontSize: 13, color: '#555' }}>Model predicts: </span>
        <span style={{ fontWeight: 700, color: predColor }}>{data.prediction}</span>
        <span style={{ fontSize: 12, color: '#888', marginLeft: 8 }}>
          ({Math.round(data.confidence * 100)}% confidence)
        </span>
      </div>

      {/* Top factors */}
      {data.topFactors.length > 0 && (
        <div>
          <div style={{ fontSize: 12, color: '#888', marginBottom: 6 }}>Key factors</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {data.topFactors.slice(0, 3).map((f, i) => (
              <span key={i} style={{
                fontSize: 11,
                background: '#eef2ff',
                color: '#3a4fd9',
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
