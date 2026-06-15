import { Router, Request, Response } from 'express'
import { leaderboardService } from '../services/leaderboardService'

const router = Router()

router.get('/', async (_req: Request, res: Response) => {
  try {
    const leaderboard = await leaderboardService.get()
    res.json(leaderboard)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

export default router
