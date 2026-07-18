import { useEffect, useState } from 'react'
import { getModelMetrics, getMLHealth, ModelMetrics } from '../api/ml'

function MetricBox({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div style={{
      background: '#111c33',
      border: '1px solid #24324d',
      borderRadius: 8,
      padding: '16px 20px',
      minWidth: 140,
    }}>
      <div style={{ fontSize: 12, color: '#8aa0bf', marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 24, fontWeight: 700, color: '#e2e8f0' }}>{value}</div>
      {note && <div style={{ fontSize: 11, color: '#7c92b2', marginTop: 4 }}>{note}</div>}
    </div>
  )
}

function ImportanceBar({ feature, value, max }: { feature: string; value: number; max: number }) {
  const pct = (value / max) * 100
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
      <div style={{ width: 200, fontSize: 13, color: '#cbd5e1', flexShrink: 0, fontFamily: 'monospace' }}>
        {feature}
      </div>
      <div style={{ flex: 1, background: '#1c2942', borderRadius: 3, height: 14, overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${pct}%`, background: '#3b82f6', borderRadius: 3 }} />
      </div>
      <div style={{ width: 55, textAlign: 'right', fontSize: 12, color: '#94a3b8' }}>
        {(value * 100).toFixed(2)}%
      </div>
    </div>
  )
}

export default function ModelPerformancePage() {
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null)
  const [health, setHealth] = useState<{ alive: boolean; version: string } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([getModelMetrics(), getMLHealth()])
      .then(([m, h]) => {
        setMetrics(m.data)
        setHealth(h.data)
      })
      .catch(() => setError('ML service unavailable. Start it with: python ml/service/app.py'))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p style={{ padding: 24 }}>Loading model metrics...</p>

  return (
    <div style={{ maxWidth: 860, margin: '40px auto', padding: '0 16px' }}>
      <h2>Model Performance</h2>

      {/* Service status */}
      <div style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 8,
        padding: '6px 14px',
        borderRadius: 20,
        background: health?.alive ? '#0f2a1f' : '#2a1414',
        marginBottom: 24,
        fontSize: 13,
      }}>
        <span style={{
          width: 8, height: 8, borderRadius: '50%',
          background: health?.alive ? '#22c55e' : '#ef4444',
          display: 'inline-block',
        }} />
        {health?.alive
          ? `ML service online — model ${health.version}`
          : 'ML service offline'}
      </div>

      {error && (
        <div style={{ background: '#2a2410', border: '1px solid #b8860b', borderRadius: 6, padding: '12px 16px', marginBottom: 20, fontSize: 13 }}>
          {error}
        </div>
      )}

      {metrics && (
        <>
          {/* Key metrics */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginBottom: 32 }}>
            <MetricBox
              label="Accuracy"
              value={metrics.accuracy !== undefined ? `${(metrics.accuracy * 100).toFixed(1)}%` : '—'}
              note={`Baseline: ${metrics.baseline_accuracy !== undefined ? (metrics.baseline_accuracy * 100).toFixed(1) + '%' : '—'}`}
            />
            <MetricBox
              label="F1 (weighted)"
              value={metrics.f1_weighted !== undefined ? metrics.f1_weighted.toFixed(4) : '—'}
              note="Harmonic mean P/R"
            />
            <MetricBox
              label="Log Loss"
              value={metrics.log_loss !== undefined ? metrics.log_loss.toFixed(4) : '—'}
              note="Lower = better"
            />
            <MetricBox
              label="Brier Score"
              value={metrics.brier_score !== undefined ? metrics.brier_score.toFixed(4) : '—'}
              note="Prob calibration"
            />
            <MetricBox
              label="Training samples"
              value={metrics.dataset_size !== undefined ? metrics.dataset_size.toLocaleString() : '—'}
              note="5-fold CV"
            />
            <MetricBox
              label="Version"
              value={metrics.version ?? '—'}
              note={metrics.training_date ? new Date(metrics.training_date).toLocaleDateString() : ''}
            />
          </div>

          {/* Feature importance */}
          {metrics.feature_importance && Object.keys(metrics.feature_importance).length > 0 && (
            <>
              <h3 style={{ marginBottom: 16 }}>Feature Importance (XGBoost gain)</h3>
              <div style={{ background: '#111c33', border: '1px solid #1c2942', borderRadius: 8, padding: '20px 24px' }}>
                {(() => {
                  const entries = Object.entries(metrics.feature_importance!)
                    .sort((a, b) => b[1] - a[1])
                    .slice(0, 20)
                  const max = entries[0]?.[1] ?? 1
                  return entries.map(([feat, val]) => (
                    <ImportanceBar key={feat} feature={feat} value={val} max={max} />
                  ))
                })()}
              </div>
            </>
          )}

          {/* Interpretation */}
          <div style={{ marginTop: 32, padding: '16px 20px', background: '#15233f', borderRadius: 8, fontSize: 13, lineHeight: 1.6 }}>
            <strong>Model notes:</strong>
            <ul style={{ margin: '8px 0 0', paddingLeft: 20 }}>
              <li>Trained on {metrics.dataset_size?.toLocaleString()} StatBomb open-data matches (3,961 total, post-NaN drop).</li>
              <li>Features: 10-match rolling averages — goals, xG, shots, win/draw/loss rates, form score, plus differential features.</li>
              <li>Algorithm: XGBoost multi-class (Home Win / Draw / Away Win) with 5-fold stratified CV.</li>
              <li>Accuracy {((metrics.accuracy ?? 0) * 100).toFixed(1)}% vs majority-class baseline {((metrics.baseline_accuracy ?? 0) * 100).toFixed(1)}%.</li>
            </ul>
          </div>
        </>
      )}
    </div>
  )
}
