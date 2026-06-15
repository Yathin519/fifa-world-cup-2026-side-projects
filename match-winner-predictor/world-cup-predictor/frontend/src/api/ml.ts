import client from './client'

export interface MLPrediction {
  homeWin: number
  draw: number
  awayWin: number
  prediction: string
  confidence: number
  topFactors: Array<{ feature: string; label: string; importance: number }>
  modelVersion: string
}

export interface ModelMetrics {
  version?: string
  training_date?: string
  dataset_size?: number
  features_used?: number
  accuracy?: number
  baseline_accuracy?: number
  precision_weighted?: number
  recall_weighted?: number
  f1_weighted?: number
  log_loss?: number
  brier_score?: number
  feature_importance?: Record<string, number>
}

export function predictMatch(homeTeam: string, awayTeam: string) {
  return client.post<MLPrediction>('/ml/predict', { homeTeam, awayTeam })
}

export function getModelMetrics() {
  return client.get<ModelMetrics>('/ml/metrics')
}

export function getMLHealth() {
  return client.get<{ alive: boolean; version: string }>('/ml/health')
}
