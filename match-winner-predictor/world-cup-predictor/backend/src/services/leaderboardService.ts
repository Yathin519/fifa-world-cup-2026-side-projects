import { db } from '../db'

export const leaderboardService = {
  async get() {
    const entries = await db.leaderboardEntry.findMany({
      include: { user: { select: { username: true } } },
      orderBy: { totalPoints: 'desc' },
    })
    return entries.map((e: typeof entries[0], i: number) => ({
      rank: i + 1,
      userId: e.userId,
      username: e.user.username,
      totalPoints: e.totalPoints,
      predictionsScored: e.predictionsScored,
      exactPredictions: e.exactPredictions,
    }))
  },
}
