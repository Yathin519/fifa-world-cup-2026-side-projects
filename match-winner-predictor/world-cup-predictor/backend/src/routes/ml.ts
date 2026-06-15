import { Router, Request, Response } from 'express'
import { mlPredictionService, MatchFeatures } from '../services/mlPredictionService'

const router = Router()

router.post('/predict', async (req: Request, res: Response) => {
  try {
    const body = req.body as MatchFeatures
    if (!body.homeTeam || !body.awayTeam) {
      res.status(400).json({ error: 'homeTeam and awayTeam are required' })
      return
    }
    const result = await mlPredictionService.predictMatch(body)
    res.json(result)
  } catch (err: any) {
    if (err.message?.includes('timeout') || err.message?.includes('ECONNREFUSED')) {
      res.status(503).json({ error: 'ML service unavailable' })
    } else {
      res.status(500).json({ error: err.message })
    }
  }
})

router.get('/metrics', async (_req: Request, res: Response) => {
  try {
    const metrics = await mlPredictionService.getMetrics()
    res.json(metrics)
  } catch (err: any) {
    res.status(503).json({ error: 'ML service unavailable' })
  }
})

router.get('/health', async (_req: Request, res: Response) => {
  const status = await mlPredictionService.healthCheck()
  res.json(status)
})

export default router
