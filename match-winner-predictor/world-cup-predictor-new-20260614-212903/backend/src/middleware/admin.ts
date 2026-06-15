import { Request, Response, NextFunction } from 'express'
import { db } from '../db'

export async function adminMiddleware(req: Request, res: Response, next: NextFunction): Promise<void> {
  if (!req.user) {
    res.status(401).json({ error: 'Unauthorized' })
    return
  }

  const user = await db.user.findUnique({ where: { id: req.user.userId } })

  if (!user || user.role !== 'ADMIN') {
    res.status(403).json({ error: 'Forbidden: admin access required' })
    return
  }

  next()
}
