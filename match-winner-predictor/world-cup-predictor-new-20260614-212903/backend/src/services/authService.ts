import bcrypt from 'bcrypt'
import { db } from '../db'
import { signJwt } from '../utils/jwt'

export const authService = {
  async signup(email: string, password: string, username: string) {
    const existing = await db.user.findFirst({
      where: { OR: [{ email }, { username }] },
    })
    if (existing) {
      throw new Error(existing.email === email ? 'Email already in use' : 'Username already taken')
    }

    const hashed = await bcrypt.hash(password, 10)
    const user = await db.user.create({
      data: {
        email,
        password: hashed,
        username,
        leaderboardEntry: {
          create: { totalPoints: 0, predictionsScored: 0, exactPredictions: 0 },
        },
      },
    })

    const token = signJwt({ userId: user.id, email: user.email })
    return { token, user: { id: user.id, email: user.email, username: user.username } }
  },

  async login(email: string, password: string) {
    const user = await db.user.findUnique({ where: { email } })
    if (!user) throw new Error('Invalid email or password')

    const match = await bcrypt.compare(password, user.password)
    if (!match) throw new Error('Invalid email or password')

    const token = signJwt({ userId: user.id, email: user.email })
    return { token, user: { id: user.id, email: user.email, username: user.username } }
  },

  async getUser(userId: string) {
    return db.user.findUnique({
      where: { id: userId },
      select: { id: true, email: true, username: true, role: true },
    })
  },
}
