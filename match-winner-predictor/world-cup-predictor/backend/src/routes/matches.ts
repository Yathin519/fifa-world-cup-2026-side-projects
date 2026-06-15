import { Router, Request, Response } from 'express'
import { matchService } from '../services/matchService'
import { predictionService } from '../services/predictionService'
import { authMiddleware } from '../middleware/auth'
import { adminMiddleware } from '../middleware/admin'

const router = Router()

router.get('/', async (_req: Request, res: Response) => {
  try {
    const matches = await matchService.list()
    res.json(matches)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

router.get('/:id', async (req: Request, res: Response) => {
  try {
    const match = await matchService.get(req.params.id)
    if (!match) { res.status(404).json({ error: 'Match not found' }); return }
    res.json(match)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

router.get('/:id/predictions', async (req: Request, res: Response) => {
  try {
    const predictions = await predictionService.getMatchPredictions(req.params.id)
    res.json(predictions)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

router.post('/', authMiddleware, adminMiddleware, async (req: Request, res: Response) => {
  try {
    const { homeTeam, awayTeam, kickoffTime } = req.body
    if (!homeTeam || !awayTeam || !kickoffTime) {
      res.status(400).json({ error: 'homeTeam, awayTeam, kickoffTime required' })
      return
    }
    const match = await matchService.create({ homeTeam, awayTeam, kickoffTime })
    res.status(201).json(match)
  } catch (err: any) {
    res.status(400).json({ error: err.message })
  }
})

router.patch('/:id', authMiddleware, adminMiddleware, async (req: Request, res: Response) => {
  try {
    const match = await matchService.update(req.params.id, req.body)
    res.json(match)
  } catch (err: any) {
    res.status(400).json({ error: err.message })
  }
})

export default router
