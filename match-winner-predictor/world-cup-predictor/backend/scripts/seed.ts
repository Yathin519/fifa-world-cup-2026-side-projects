import 'dotenv/config'
import crypto from 'crypto'
import bcrypt from 'bcrypt'
import { db } from '../src/db'

const HASH_SECRET = process.env.PREDICTION_HASH_SECRET || 'dev-hash-secret'

function hashPayload(payload: { homeGoals: number; awayGoals: number }) {
  return crypto.createHash('sha256').update(JSON.stringify(payload) + HASH_SECRET).digest('hex')
}

function calcPoints(pred: { homeGoals: number; awayGoals: number }, actual: { homeScore: number; awayScore: number }) {
  if (pred.homeGoals === actual.homeScore && pred.awayGoals === actual.awayScore) return 10
  const predDiff = pred.homeGoals - pred.awayGoals
  const actualDiff = actual.homeScore - actual.awayScore
  if (Math.sign(predDiff) === Math.sign(actualDiff) && predDiff === actualDiff) return 7
  if (Math.sign(predDiff) === Math.sign(actualDiff)) return 5
  return 0
}

async function seed() {
  console.log('🌱 Seeding database...')

  // Idempotent: wipe existing demo data
  await db.predictionAuditLog.deleteMany()
  await db.prediction.deleteMany()
  await db.leaderboardEntry.deleteMany()
  await db.user.deleteMany()
  await db.match.deleteMany()
  console.log('✓ Cleared existing data')

  // 5 demo users
  const hashedPw = await bcrypt.hash('demo123', 10)
  const users = await Promise.all(
    Array.from({ length: 5 }, (_, i) =>
      db.user.create({
        data: {
          email: `user${i + 1}@demo.com`,
          password: hashedPw,
          username: `user${i + 1}`,
          leaderboardEntry: {
            create: { totalPoints: 0, predictionsScored: 0, exactPredictions: 0 },
          },
        },
      })
    )
  )
  console.log(`✓ Created ${users.length} users`)

  const now = new Date()

  const WORLD_CUP_MATCHES = [
    // 10 FINISHED
    { home: 'Brazil', away: 'Serbia', homeScore: 2, awayScore: 0, daysAgo: 20 },
    { home: 'Cameroon', away: 'Switzerland', homeScore: 0, awayScore: 1, daysAgo: 19 },
    { home: 'Uruguay', away: 'South Korea', homeScore: 0, awayScore: 0, daysAgo: 18 },
    { home: 'Portugal', away: 'Ghana', homeScore: 3, awayScore: 2, daysAgo: 17 },
    { home: 'France', away: 'Australia', homeScore: 4, awayScore: 1, daysAgo: 16 },
    { home: 'Argentina', away: 'Saudi Arabia', homeScore: 1, awayScore: 2, daysAgo: 15 },
    { home: 'Germany', away: 'Japan', homeScore: 1, awayScore: 2, daysAgo: 14 },
    { home: 'Spain', away: 'Costa Rica', homeScore: 7, awayScore: 0, daysAgo: 13 },
    { home: 'Morocco', away: 'Croatia', homeScore: 0, awayScore: 0, daysAgo: 12 },
    { home: 'England', away: 'Iran', homeScore: 6, awayScore: 2, daysAgo: 11 },
    // 7 SCHEDULED
    { home: 'Netherlands', away: 'Qatar', daysFromNow: 5 },
    { home: 'Ecuador', away: 'Senegal', daysFromNow: 6 },
    { home: 'USA', away: 'Wales', daysFromNow: 7 },
    { home: 'Mexico', away: 'Poland', daysFromNow: 8 },
    { home: 'Tunisia', away: 'Australia', daysFromNow: 9 },
    { home: 'Japan', away: 'Spain', daysFromNow: 10 },
    { home: 'Costa Rica', away: 'Germany', daysFromNow: 11 },
    // 3 LIVE
    { home: 'South Korea', away: 'Ghana', live: true },
    { home: 'Serbia', away: 'Cameroon', live: true },
    { home: 'Switzerland', away: 'Brazil', live: true },
  ]

  const matches = []
  for (const m of WORLD_CUP_MATCHES) {
    let kickoffTime: Date
    let status: 'FINISHED' | 'SCHEDULED' | 'LIVE'
    let finishedAt: Date | undefined

    if ('daysAgo' in m) {
      kickoffTime = new Date(now.getTime() - m.daysAgo * 86400000)
      status = 'FINISHED'
      finishedAt = new Date(kickoffTime.getTime() + 7200000)
    } else if ('live' in m) {
      kickoffTime = new Date(now.getTime() - 45 * 60000)
      status = 'LIVE'
    } else {
      kickoffTime = new Date(now.getTime() + (m as any).daysFromNow * 86400000)
      status = 'SCHEDULED'
    }

    const match = await db.match.create({
      data: {
        homeTeam: m.home,
        awayTeam: m.away,
        kickoffTime,
        status,
        homeScore: 'homeScore' in m ? m.homeScore : null,
        awayScore: 'awayScore' in m ? m.awayScore : null,
        finishedAt: finishedAt ?? null,
      },
    })
    matches.push(match)
  }
  console.log(`✓ Created ${matches.length} matches`)

  // 50 predictions spread across users and states
  const finishedMatches = matches.filter(m => m.status === 'FINISHED')
  const scheduledMatches = matches.filter(m => m.status === 'SCHEDULED')
  const liveMatches = matches.filter(m => m.status === 'LIVE')

  let predCount = 0
  const used = new Set<string>()

  function uniqueKey(userId: string, matchId: string) { return `${userId}:${matchId}` }

  // 15 SCORED predictions on finished matches
  for (let i = 0; i < 15; i++) {
    const user = users[i % users.length]
    const match = finishedMatches[i % finishedMatches.length]
    const key = uniqueKey(user.id, match.id)
    if (used.has(key)) continue
    used.add(key)

    const payload = { homeGoals: Math.floor(Math.random() * 4), awayGoals: Math.floor(Math.random() * 4) }
    const points = calcPoints(payload, { homeScore: match.homeScore!, awayScore: match.awayScore! })

    await db.prediction.create({
      data: {
        userId: user.id, matchId: match.id,
        prediction_payload: payload, prediction_hash: hashPayload(payload),
        state: 'SCORED',
        lockedAt: new Date(match.kickoffTime.getTime() + 1000),
        revealedAt: new Date(match.finishedAt!.getTime() + 1000),
        scoredAt: new Date(match.finishedAt!.getTime() + 2000),
        points,
      },
    })

    await db.leaderboardEntry.update({
      where: { userId: user.id },
      data: {
        totalPoints: { increment: points },
        predictionsScored: { increment: 1 },
        ...(points === 10 ? { exactPredictions: { increment: 1 } } : {}),
      },
    })
    predCount++
  }

  // 15 REVEALED on finished matches
  for (let i = 15; i < 30; i++) {
    const user = users[i % users.length]
    const match = finishedMatches[i % finishedMatches.length]
    const key = uniqueKey(user.id, match.id)
    if (used.has(key)) continue
    used.add(key)

    const payload = { homeGoals: Math.floor(Math.random() * 4), awayGoals: Math.floor(Math.random() * 4) }
    await db.prediction.create({
      data: {
        userId: user.id, matchId: match.id,
        prediction_payload: payload, prediction_hash: hashPayload(payload),
        state: 'REVEALED',
        lockedAt: new Date(match.kickoffTime.getTime() + 1000),
        revealedAt: new Date(match.finishedAt!.getTime() + 1000),
      },
    })
    predCount++
  }

  // 10 LOCKED on live matches
  for (let i = 0; i < 10; i++) {
    const user = users[i % users.length]
    const match = liveMatches[i % liveMatches.length]
    const key = uniqueKey(user.id, match.id)
    if (used.has(key)) continue
    used.add(key)

    const payload = { homeGoals: Math.floor(Math.random() * 4), awayGoals: Math.floor(Math.random() * 4) }
    await db.prediction.create({
      data: {
        userId: user.id, matchId: match.id,
        prediction_payload: payload, prediction_hash: hashPayload(payload),
        state: 'LOCKED',
        lockedAt: new Date(match.kickoffTime.getTime() + 1000),
      },
    })
    predCount++
  }

  // 10 DRAFT on scheduled matches
  for (let i = 0; i < 10; i++) {
    const user = users[i % users.length]
    const match = scheduledMatches[i % scheduledMatches.length]
    const key = uniqueKey(user.id, match.id)
    if (used.has(key)) continue
    used.add(key)

    const payload = { homeGoals: Math.floor(Math.random() * 4), awayGoals: Math.floor(Math.random() * 4) }
    await db.prediction.create({
      data: {
        userId: user.id, matchId: match.id,
        prediction_payload: payload, prediction_hash: hashPayload(payload),
        state: 'DRAFT',
      },
    })
    predCount++
  }

  console.log(`✓ Created ${predCount} predictions`)
  console.log('✅ Seed complete')
  await db.$disconnect()
  process.exit(0)
}

seed().catch(err => {
  console.error('❌ Seed failed:', err)
  process.exit(1)
})
