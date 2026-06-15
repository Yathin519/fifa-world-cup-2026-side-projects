import client from './client'

export interface Match {
  id: string
  homeTeam: string
  awayTeam: string
  kickoffTime: string
  status: 'SCHEDULED' | 'LIVE' | 'FINISHED'
  homeScore: number | null
  awayScore: number | null
}

export const listMatches = () =>
  client.get<Match[]>('/matches')

export const getMatch = (id: string) =>
  client.get<Match>(`/matches/${id}`)
