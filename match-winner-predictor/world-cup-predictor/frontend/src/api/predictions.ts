import client from './client'

export interface Prediction {
  id: string
  userId: string
  matchId: string
  prediction_payload: { homeGoals: number; awayGoals: number }
  prediction_hash: string
  state: 'DRAFT' | 'LOCKED' | 'REVEALED' | 'SCORED'
  points: number | null
  match?: {
    homeTeam: string
    awayTeam: string
    status: string
    homeScore: number | null
    awayScore: number | null
  }
}

export const createPrediction = (matchId: string, homeGoals: number, awayGoals: number) =>
  client.post<Prediction>('/predictions', { matchId, prediction: { homeGoals, awayGoals } })

export const updatePrediction = (id: string, homeGoals: number, awayGoals: number) =>
  client.patch<Prediction>(`/predictions/${id}`, { prediction: { homeGoals, awayGoals } })

export const listMyPredictions = () =>
  client.get<Prediction[]>('/predictions')

export const getPrediction = (id: string) =>
  client.get<Prediction>(`/predictions/${id}`)

export const revealPrediction = (id: string) =>
  client.post<Prediction & { points: number }>(`/predictions/${id}/reveal`)
