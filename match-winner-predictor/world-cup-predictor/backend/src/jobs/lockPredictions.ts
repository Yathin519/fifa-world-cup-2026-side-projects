import { db } from '../db'

export async function lockPredictions() {
  const now = new Date()

  const draftPredictions = await db.prediction.findMany({
    where: { state: 'DRAFT' },
    include: { match: true },
  })

  const toLock = draftPredictions.filter((p: typeof draftPredictions[0]) => p.match.kickoffTime <= now)

  if (toLock.length === 0) return

  for (const pred of toLock) {
    await db.prediction.update({
      where: { id: pred.id },
      data: { state: 'LOCKED', lockedAt: now },
    })
    await db.predictionAuditLog.create({
      data: {
        predictionId: pred.id,
        userId: pred.userId,
        action: 'LOCK',
        metadata: { reason: 'cron auto-lock' },
      },
    })
  }

  console.log(`[lockPredictions] Locked ${toLock.length} predictions`)
}
