import { db } from '../db'
import { calculatePoints } from '../utils/scoring'
import { isValidTransition } from './predictionService'

export const scoringService = {
  async score(predictionId: string) {
    const prediction = await db.prediction.findUnique({
      where: { id: predictionId },
      include: { match: true },
    })
    if (!prediction) throw new Error('Prediction not found')
    if (!isValidTransition(prediction.state, 'SCORED')) {
      throw new Error(`Invalid transition: ${prediction.state} → SCORED`)
    }
    if (prediction.match.homeScore === null || prediction.match.awayScore === null) {
      throw new Error('Match scores not set')
    }

    const payload = prediction.prediction_payload as { homeGoals: number; awayGoals: number }
    const points = calculatePoints(payload, {
      homeScore: prediction.match.homeScore,
      awayScore: prediction.match.awayScore,
    })

    await db.prediction.update({
      where: { id: predictionId },
      data: { state: 'SCORED', points, scoredAt: new Date() },
    })

    await db.predictionAuditLog.create({
      data: {
        predictionId,
        userId: prediction.userId,
        action: 'SCORE',
        metadata: { points },
      },
    })

    // Update leaderboard
    await db.leaderboardEntry.update({
      where: { userId: prediction.userId },
      data: {
        totalPoints: { increment: points },
        predictionsScored: { increment: 1 },
        ...(points === 10 ? { exactPredictions: { increment: 1 } } : {}),
      },
    })

    return points
  },
}
