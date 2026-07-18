import { useEffect, useState } from 'react'
import { getModelMetrics, getMLHealth, ModelMetrics } from '../api/ml'
import { useAuth } from '../contexts/AuthContext'
import { Navigate } from 'react-router-dom'

export default function AdminModelPage() {
  const { user } = useAuth()
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null)
  const [health, setHealth] = useState<{ alive: boolean; version: string } | null>(null)
  const [loading, setLoading] = useState(true)
  const [reloading, setReloading] = useState(false)
  const [msg, setMsg] = useState('')

  if (!user || user.role !== 'ADMIN') return <Navigate to="/matches" replace />

  useEffect(() => {
    load()
  }, [])

  function load() {
    setLoading(true)
    Promise.all([getModelMetrics(), getMLHealth()])
      .then(([m, h]) => {
        setMetrics(m.data)
        setHealth(h.data)
      })
      .catch(() => setMsg('ML service offline'))
      .finally(() => setLoading(false))
  }

  async function handleReload() {
    setReloading(true)
    setMsg('')
    try {
      const res = await fetch('/api/ml/health')
      const data = await res.json()
      setMsg(`Reloaded: model ${data.version}`)
      load()
    } catch {
      setMsg('Failed to reload — is ML service running?')
    } finally {
      setReloading(false)
    }
  }

  if (loading) return <p style={{ padding: 24 }}>Loading...</p>

  const onlineColor = health?.alive ? '#22c55e' : '#ef4444'
  const onlineText = health?.alive ? 'Online' : 'Offline'

  return (
    <div style={{ maxWidth: 780, margin: '40px auto', padding: '0 16px' }}>
      <h2>Admin — Model Dashboard</h2>

      {/* Status row */}
      <div style={{ display: 'flex', gap: 16, alignItems: 'center', marginBottom: 24, flexWrap: 'wrap' }}>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, padding: '8px 16px',
          background: health?.alive ? '#0f2a1f' : '#2a1414',
          borderRadius: 20, fontSize: 14,
        }}>
          <span style={{ width: 10, height: 10, borderRadius: '50%', background: onlineColor, display: 'inline-block' }} />
          ML Service: <strong>{onlineText}</strong>
          {health?.alive && <span style={{ color: '#94a3b8' }}>— {health.version}</span>}
        </div>
        <button
          onClick={handleReload}
          disabled={reloading}
          style={{ padding: '8px 16px', fontSize: 13 }}
        >
          {reloading ? 'Reloading...' : 'Reload Model'}
        </button>
        {msg && <span style={{ fontSize: 13, color: '#94a3b8' }}>{msg}</span>}
      </div>

      {metrics && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
          {/* Model info */}
          <div style={{ background: '#111c33', border: '1px solid #24324d', borderRadius: 8, padding: 20 }}>
            <h3 style={{ margin: '0 0 16px' }}>Model Info</h3>
            <table style={{ width: '100%', fontSize: 13, borderCollapse: 'collapse' }}>
              <tbody>
                {[
                  ['Version', metrics.version],
                  ['Trained', metrics.training_date ? new Date(metrics.training_date).toLocaleString() : '—'],
                  ['Dataset size', metrics.dataset_size?.toLocaleString()],
                  ['Features', metrics.features_used ?? Object.keys(metrics.feature_importance ?? {}).length],
                  ['CV folds', '5-fold stratified'],
                ].map(([k, v]) => (
                  <tr key={k} style={{ borderBottom: '1px solid #1c2942' }}>
                    <td style={{ padding: '8px 4px', color: '#8aa0bf', width: '45%' }}>{k}</td>
                    <td style={{ padding: '8px 4px', fontWeight: 500 }}>{v ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Performance */}
          <div style={{ background: '#111c33', border: '1px solid #24324d', borderRadius: 8, padding: 20 }}>
            <h3 style={{ margin: '0 0 16px' }}>CV Performance</h3>
            <table style={{ width: '100%', fontSize: 13, borderCollapse: 'collapse' }}>
              <tbody>
                {[
                  ['Accuracy', metrics.accuracy !== undefined ? `${(metrics.accuracy * 100).toFixed(2)}%` : '—'],
                  ['Baseline', metrics.baseline_accuracy !== undefined ? `${(metrics.baseline_accuracy * 100).toFixed(2)}%` : '—'],
                  ['F1 weighted', metrics.f1_weighted?.toFixed(4)],
                  ['Log Loss', metrics.log_loss?.toFixed(4)],
                  ['Brier Score', metrics.brier_score?.toFixed(4)],
                ].map(([k, v]) => (
                  <tr key={k} style={{ borderBottom: '1px solid #1c2942' }}>
                    <td style={{ padding: '8px 4px', color: '#8aa0bf', width: '45%' }}>{k}</td>
                    <td style={{ padding: '8px 4px', fontWeight: 500 }}>{v ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Top features */}
          {metrics.feature_importance && (
            <div style={{ gridColumn: '1 / -1', background: '#111c33', border: '1px solid #24324d', borderRadius: 8, padding: 20 }}>
              <h3 style={{ margin: '0 0 16px' }}>Top 15 Features (XGBoost gain)</h3>
              {Object.entries(metrics.feature_importance)
                .sort((a, b) => b[1] - a[1])
                .slice(0, 15)
                .map(([feat, val], i) => {
                  const max = Object.values(metrics.feature_importance!).reduce((a, b) => Math.max(a, b), 0)
                  return (
                    <div key={feat} style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
                      <span style={{ width: 20, fontSize: 11, color: '#6b7fa0', textAlign: 'right' }}>#{i + 1}</span>
                      <span style={{ width: 220, fontSize: 12, fontFamily: 'monospace', color: '#cbd5e1', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{feat}</span>
                      <div style={{ flex: 1, background: '#1e2b45', borderRadius: 3, height: 12, overflow: 'hidden' }}>
                        <div style={{ height: '100%', width: `${(val / max) * 100}%`, background: '#3b82f6' }} />
                      </div>
                      <span style={{ width: 50, fontSize: 12, color: '#94a3b8', textAlign: 'right' }}>{(val * 100).toFixed(2)}%</span>
                    </div>
                  )
                })}
            </div>
          )}

          {/* Operations */}
          <div style={{ gridColumn: '1 / -1', background: '#2a2410', border: '1px solid #5a4a1a', borderRadius: 8, padding: 16, fontSize: 13 }}>
            <strong>Retraining commands (run on server):</strong>
            <pre style={{ margin: '8px 0 0', background: '#2a2410', padding: 12, borderRadius: 4, fontSize: 12, overflow: 'auto' }}>
{`python ml/scripts/download_statsbomb.py 300  # refresh data
python ml/scripts/feature_engineering.py      # rebuild features
python ml/scripts/train_model.py              # retrain model
python ml/scripts/explain_model.py            # update SHAP report
# then restart ML service to pick up new model`}
            </pre>
          </div>
        </div>
      )}
    </div>
  )
}
