import 'dotenv/config'
import express from 'express'
import cookieParser from 'cookie-parser'
import authRoutes from './routes/auth'
import matchRoutes from './routes/matches'
import predictionRoutes from './routes/predictions'
import leaderboardRoutes from './routes/leaderboard'
import mlRoutes from './routes/ml'
import { lockPredictions } from './jobs/lockPredictions'

const app = express()
const PORT = process.env.PORT || 3001

app.use(express.json())
app.use(cookieParser())

// CORS
const ALLOWED_ORIGIN = process.env.FRONTEND_URL || 'http://localhost:3000'
app.use((req, res, next) => {
  res.header('Access-Control-Allow-Origin', ALLOWED_ORIGIN)
  res.header('Access-Control-Allow-Credentials', 'true')
  res.header('Access-Control-Allow-Methods', 'GET,POST,PATCH,DELETE,OPTIONS')
  res.header('Access-Control-Allow-Headers', 'Content-Type,Authorization')
  if (req.method === 'OPTIONS') { res.sendStatus(200); return }
  next()
})

app.use('/auth', authRoutes)
app.use('/matches', matchRoutes)
app.use('/predictions', predictionRoutes)
app.use('/leaderboard', leaderboardRoutes)
app.use('/ml', mlRoutes)

app.get('/health', (_req, res) => res.json({ status: 'ok' }))

// Auto-lock cron: every minute
setInterval(() => {
  lockPredictions().catch(err => console.error('[lockPredictions]', err))
}, 60_000)

app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`))

export default app
