import client from './client'

export interface LeaderboardEntry {
  userId: string
  username: string
  totalPoints: number
  predictionsScored: number
  exactPredictions: number
}

export const getLeaderboard = () =>
  client.get<LeaderboardEntry[]>('/leaderboard')
