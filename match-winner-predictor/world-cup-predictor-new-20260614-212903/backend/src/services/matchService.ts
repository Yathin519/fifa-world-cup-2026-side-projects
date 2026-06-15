import { db } from '../db'

export const matchService = {
  async list() {
    return db.match.findMany({ orderBy: { kickoffTime: 'asc' } })
  },

  async get(id: string) {
    return db.match.findUnique({ where: { id } })
  },

  async create(data: { homeTeam: string; awayTeam: string; kickoffTime: string }) {
    return db.match.create({
      data: {
        homeTeam: data.homeTeam,
        awayTeam: data.awayTeam,
        kickoffTime: new Date(data.kickoffTime),
        status: 'SCHEDULED',
      },
    })
  },

  async update(
    id: string,
    data: { status?: string; homeScore?: number | null; awayScore?: number | null }
  ) {
    const updateData: any = { ...data }
    if (data.status === 'FINISHED') {
      updateData.finishedAt = new Date()
    }
    return db.match.update({ where: { id }, data: updateData })
  },
}
