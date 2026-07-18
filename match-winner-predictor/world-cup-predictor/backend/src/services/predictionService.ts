import { db } from '../db'
import { generatePredictionHash } from '../utils/hash'

const HASH_SECRET = process.env.PREDICTION_HASH_SECRET || 'dev-hash-secret'

const VALID_TRANSITIONS: Record<string, string[]> = {
  DRAFT: ['LOCKED'],
  LOCKED: ['REVEALED'],
  REVEALED: ['SCORED'],
  SCORED: [],
}

export function isValidTransition(from: string, to: string): boolean {
  return VALID_TRANSITIONS[from]?.includes(to) ?? false
}

async function auditLog(predictionId: string, userId: string, action: string, metadata?: object) {
  await db.predictionAuditLog.create({
    data: { predictionId, userId, action: action as any, metadata: metadata ?? {} },
  })
}

export const predictionService = {
  async create(userId: string, matchId: string, homeGoals: number, awayGoals: number) {
    const match = await db.match.findUnique({ where: { id: matchId } })
    if (!match) throw new Error('Match not found')
    if (match.status !== 'SCHEDULED') throw new Error('Can only predict on SCHEDULED matches')
    if (new Date() >= match.kickoffTime) throw new Error('Cannot predict after kickoff')

    const existing = await db.prediction.findUnique({
      where: { userId_matchId: { userId, matchId } },
    })
    if (existing) throw new Error('You already have a prediction for this match')

    const payload = { homeGoals, awayGoals }
    const hash = generatePredictionHash(payload, HASH_SECRET)

    const prediction = await db.prediction.create({
      data: { userId, matchId, prediction_payload: payload, prediction_hash: hash },
    })

    await auditLog(prediction.id, userId, 'CREATE')
    return prediction
  },

  async update(userId: string, predictionId: string, homeGoals: number, awayGoals: number) {
    const prediction = await db.prediction.findUnique({
      where: { id: predictionId },
      include: { match: true },
    })
    if (!prediction) throw new Error('Prediction not found')
    if (prediction.userId !== userId) throw new Error('Unauthorized')

    // Check auto-lock before allowing update
    await predictionService.applyAutoLockIfNeeded(prediction)

    // Re-fetch state after potential lock
    const current = await db.prediction.findUnique({ where: { id: predictionId } })
    if (!current) throw new Error('Prediction not found')
    if (current.state !== 'DRAFT') throw new Error('Prediction is locked')

    const payload = { homeGoals, awayGoals }
    const hash = generatePredictionHash(payload, HASH_SECRET)

    const updated = await db.prediction.update({
      where: { id: predictionId },
      data: { prediction_payload: payload, prediction_hash: hash },
    })

    await auditLog(predictionId, userId, 'UPDATE')
    return updated
  },

  async delete(userId: string, predictionId: string) {
    const prediction = await db.prediction.findUnique({ where: { id: predictionId } })
    if (!prediction) throw new Error('Prediction not found')
    if (prediction.userId !== userId) throw new Error('Unauthorized')
    if (prediction.state !== 'DRAFT') throw new Error('Can only delete DRAFT predictions')
    await db.prediction.delete({ where: { id: predictionId } })
  },

  async get(userId: string, predictionId: string) {
    const prediction = await db.prediction.findUnique({
      where: { id: predictionId },
      include: { match: true },
    })
    if (!prediction) return null
    if (prediction.userId !== userId) throw new Error('Unauthorized')

    await predictionService.applyAutoLockIfNeeded(prediction)
    return db.prediction.findUnique({ where: { id: predictionId }, include: { match: true } })
  },

  async list(userId: string) {
    const predictions = await db.prediction.findMany({
      where: { userId },
      include: { match: true },
      orderBy: { createdAt: 'desc' },
    })

    // Apply auto-lock to all DRAFT predictions past kickoff
    await Promise.all(predictions.map((p: typeof predictions[0]) => predictionService.applyAutoLockIfNeeded(p)))

    return db.prediction.findMany({
      where: { userId },
      include: { match: true },
      orderBy: { createdAt: 'desc' },
    })
  },

  async reveal(userId: string, predictionId: string) {
    const prediction = await db.prediction.findUnique({
      where: { id: predictionId },
      include: { match: true },
    })
    if (!prediction) throw new Error('Prediction not found')
    if (prediction.userId !== userId) throw new Error('Unauthorized')

    if (prediction.state !== 'LOCKED') {
      if (prediction.state === 'REVEALED' || prediction.state === 'SCORED') {
        throw new Error('AlreadyRevealed')
      }
      throw new Error(`Invalid transition: ${prediction.state} → REVEALED`)
    }

    if (!isValidTransition(prediction.state, 'REVEALED')) {
      throw new Error(`Invalid transition: ${prediction.state} → REVEALED`)
    }

    const match = prediction.match
    if (match.status !== 'FINISHED') throw new Error('Match not finished yet')
    if (match.homeScore === null || match.awayScore === null) {
      throw new Error('Match scores not set')
    }

    const revealed = await db.prediction.update({
      where: { id: predictionId },
      data: { state: 'REVEALED', revealedAt: new Date() },
    })
    await auditLog(predictionId, userId, 'REVEAL')
    return revealed
  },

  async getMatchPredictions(matchId: string) {
    const predictions = await db.prediction.findMany({
      where: { matchId },
      include: { user: { select: { username: true } } },
    })

    return predictions.map((p: typeof predictions[0]) => ({
      username: p.user.username,
      state: p.state,
      prediction: p.state === 'REVEALED' || p.state === 'SCORED'
        ? p.prediction_payload
        : 'HIDDEN',
      points: p.state === 'SCORED' ? p.points : null,
    }))
  },

  async applyAutoLockIfNeeded(prediction: { id: string; state: string; userId: string; match: { kickoffTime: Date } }) {
    if (prediction.state === 'DRAFT' && new Date() >= prediction.match.kickoffTime) {
      if (!isValidTransition('DRAFT', 'LOCKED')) return
      await db.prediction.update({
        where: { id: prediction.id },
        data: { state: 'LOCKED', lockedAt: new Date() },
      })
      await auditLog(prediction.id, prediction.userId, 'LOCK', { reason: 'auto-lock at kickoff' })
    }
  },
}
