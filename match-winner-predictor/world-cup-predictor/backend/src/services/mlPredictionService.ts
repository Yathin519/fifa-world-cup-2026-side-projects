import http from 'http'

const ML_SERVICE_URL = process.env.ML_SERVICE_URL || 'http://localhost:3002'

export interface MLPrediction {
  homeWin: number
  draw: number
  awayWin: number
  prediction: string
  confidence: number
  topFactors: Array<{ feature: string; label: string; importance: number }>
  modelVersion: string
}

export interface MatchFeatures {
  homeTeam: string
  awayTeam: string
  home_avg_goals_for?: number
  home_avg_goals_against?: number
  home_avg_xg?: number
  home_avg_xga?: number
  home_avg_shots?: number
  home_avg_sot?: number
  home_avg_wins?: number
  home_avg_draws?: number
  home_avg_losses?: number
  home_goal_diff?: number
  home_form_score?: number
  away_avg_goals_for?: number
  away_avg_goals_against?: number
  away_avg_xg?: number
  away_avg_xga?: number
  away_avg_shots?: number
  away_avg_sot?: number
  away_avg_wins?: number
  away_avg_draws?: number
  away_avg_losses?: number
  away_goal_diff?: number
  away_form_score?: number
  xg_diff?: number
  goal_diff_diff?: number
  form_diff?: number
  shots_diff?: number
  defense_diff?: number
}

function postJSON(url: string, body: object): Promise<object> {
  return new Promise((resolve, reject) => {
    const data = JSON.stringify(body)
    const urlObj = new URL(url)
    const options = {
      hostname: urlObj.hostname,
      port: urlObj.port || 80,
      path: urlObj.pathname,
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(data),
      },
    }
    const req = http.request(options, (res) => {
      let raw = ''
      res.on('data', (chunk) => { raw += chunk })
      res.on('end', () => {
        try {
          const parsed = JSON.parse(raw)
          if (res.statusCode && res.statusCode >= 400) {
            reject(new Error(parsed.detail || parsed.error || `HTTP ${res.statusCode}`))
          } else {
            resolve(parsed)
          }
        } catch {
          reject(new Error(`Invalid JSON response: ${raw.slice(0, 100)}`))
        }
      })
    })
    req.on('error', reject)
    req.setTimeout(5000, () => { req.destroy(); reject(new Error('ML service timeout')) })
    req.write(data)
    req.end()
  })
}

function getJSON(url: string): Promise<object> {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(url)
    const options = {
      hostname: urlObj.hostname,
      port: urlObj.port || 80,
      path: urlObj.pathname,
      method: 'GET',
    }
    const req = http.request(options, (res) => {
      let raw = ''
      res.on('data', (chunk) => { raw += chunk })
      res.on('end', () => {
        try { resolve(JSON.parse(raw)) }
        catch { reject(new Error(`Invalid JSON: ${raw.slice(0, 100)}`)) }
      })
    })
    req.on('error', reject)
    req.setTimeout(5000, () => { req.destroy(); reject(new Error('ML service timeout')) })
    req.end()
  })
}

export const mlPredictionService = {
  async predictMatch(features: MatchFeatures): Promise<MLPrediction> {
    const result = await postJSON(`${ML_SERVICE_URL}/predict`, features)
    return result as MLPrediction
  },

  async getMetrics(): Promise<object> {
    return getJSON(`${ML_SERVICE_URL}/metrics`)
  },

  async healthCheck(): Promise<{ alive: boolean; version: string }> {
    try {
      const res = await getJSON(`${ML_SERVICE_URL}/health`) as Record<string, unknown>
      return { alive: true, version: String(res.model_version ?? 'unknown') }
    } catch {
      return { alive: false, version: 'unavailable' }
    }
  },
}
