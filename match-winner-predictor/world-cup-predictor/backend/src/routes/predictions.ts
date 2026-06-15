import { Router, Request, Response } from 'express'
import { predictionService } from '../services/predictionService'
import { scoringService } from '../services/scoringService'
import { authMiddleware } from '../middleware/auth'

const router = Router()

router.post('/', authMiddleware, async (req: Request, res: Response) => {
  try {
    const { matchId, prediction } = req.body
    if (!matchId || prediction?.homeGoals === undefined || prediction?.awayGoals === undefined) {
      res.status(400).json({ error: 'matchId and prediction.homeGoals/awayGoals required' })
      return
    }
    const result = await predictionService.create(
      req.user!.userId,
      matchId,
      Number(prediction.homeGoals),
      Number(prediction.awayGoals)
    )
    res.status(201).json(result)
  } catch (err: any) {
    res.status(400).json({ error: err.message })
  }
})

router.get('/', authMiddleware, async (req: Request, res: Response) => {
  try {
    const predictions = await predictionService.list(req.user!.userId)
    res.json(predictions)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

router.get('/:id', authMiddleware, async (req: Request, res: Response) => {
  try {
    const prediction = await predictionService.get(req.user!.userId, req.params.id)
    if (!prediction) { res.status(404).json({ error: 'Prediction not found' }); return }
    res.json(prediction)
  } catch (err: any) {
    res.status(err.message === 'Unauthorized' ? 403 : 500).json({ error: err.message })
  }
})

router.patch('/:id', authMiddleware, async (req: Request, res: Response) => {
  try {
    const { prediction } = req.body
    if (prediction?.homeGoals === undefined || prediction?.awayGoals === undefined) {
      res.status(400).json({ error: 'prediction.homeGoals and awayGoals required' })
      return
    }
    const result = await predictionService.update(
      req.user!.userId,
      req.params.id,
      Number(prediction.homeGoals),
      Number(prediction.awayGoals)
    )
    res.json(result)
  } catch (err: any) {
    const status = err.message === 'Prediction is locked' ? 409 : 400
    res.status(status).json({ error: err.message })
  }
})

router.delete('/:id', authMiddleware, async (req: Request, res: Response) => {
  try {
    await predictionService.delete(req.user!.userId, req.params.id)
    res.status(204).send()
  } catch (err: any) {
    res.status(400).json({ error: err.message })
  }
})

router.post('/:id/reveal', authMiddleware, async (req: Request, res: Response) => {
  try {
    const revealed = await predictionService.reveal(req.user!.userId, req.params.id)
    const points = await scoringService.score(revealed.id)
    const final = await predictionService.get(req.user!.userId, revealed.id)
    res.json({ ...final, points })
  } catch (err: any) {
    const status = err.message === 'AlreadyRevealed' ? 409 : 400
    res.status(status).json({ error: err.message })
  }
})

export default router
