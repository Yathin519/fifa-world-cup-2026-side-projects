import { Router, Request, Response } from 'express'
import { authService } from '../services/authService'
import { authMiddleware } from '../middleware/auth'

const router = Router()

const COOKIE_OPTIONS = {
  httpOnly: true,
  secure: process.env.NODE_ENV === 'production',
  sameSite: 'lax' as const,
  maxAge: 7 * 24 * 60 * 60 * 1000,
}

router.post('/signup', async (req: Request, res: Response) => {
  try {
    const { email, password, username } = req.body
    if (!email || !password || !username) {
      res.status(400).json({ error: 'email, password, and username are required' })
      return
    }
    const result = await authService.signup(email, password, username)
    res.cookie('token', result.token, COOKIE_OPTIONS)
    res.status(201).json(result)
  } catch (err: any) {
    res.status(400).json({ error: err.message })
  }
})

router.post('/login', async (req: Request, res: Response) => {
  try {
    const { email, password } = req.body
    if (!email || !password) {
      res.status(400).json({ error: 'email and password are required' })
      return
    }
    const result = await authService.login(email, password)
    res.cookie('token', result.token, COOKIE_OPTIONS)
    res.json(result)
  } catch (err: any) {
    res.status(401).json({ error: err.message })
  }
})

router.get('/me', authMiddleware, async (req: Request, res: Response) => {
  try {
    const user = await authService.getUser(req.user!.userId)
    if (!user) { res.status(404).json({ error: 'User not found' }); return }
    res.json(user)
  } catch (err: any) {
    res.status(500).json({ error: err.message })
  }
})

router.post('/logout', (_req: Request, res: Response) => {
  res.clearCookie('token')
  res.json({ message: 'Logged out' })
})

export default router
