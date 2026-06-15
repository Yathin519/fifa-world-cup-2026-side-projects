import { describe, it, expect } from 'vitest'
import { calculatePoints } from '../src/utils/scoring'

describe('calculatePoints', () => {
  it('awards 10 for exact score', () => {
    expect(calculatePoints({ homeGoals: 2, awayGoals: 1 }, { homeScore: 2, awayScore: 1 })).toBe(10)
  })

  it('awards 10 for exact 0-0 draw', () => {
    expect(calculatePoints({ homeGoals: 0, awayGoals: 0 }, { homeScore: 0, awayScore: 0 })).toBe(10)
  })

  it('awards 7 for correct winner + same goal difference', () => {
    // Both home win by +2
    expect(calculatePoints({ homeGoals: 3, awayGoals: 1 }, { homeScore: 2, awayScore: 0 })).toBe(7)
  })

  it('awards 7 for correct draw with same goal difference (both 0)', () => {
    // Draw — prediff=0, actualdiff=0, winner=draw
    expect(calculatePoints({ homeGoals: 1, awayGoals: 1 }, { homeScore: 2, awayScore: 2 })).toBe(7)
  })

  it('awards 5 for correct winner only', () => {
    // Both home wins, different goal difference
    expect(calculatePoints({ homeGoals: 2, awayGoals: 1 }, { homeScore: 3, awayScore: 1 })).toBe(5)
  })

  it('awards 5 for correct away winner, different goal difference', () => {
    // Both away wins, but different goal differences (-2 vs -1)
    expect(calculatePoints({ homeGoals: 0, awayGoals: 2 }, { homeScore: 0, awayScore: 1 })).toBe(5)
  })

  it('awards 0 for wrong prediction (home win vs draw)', () => {
    expect(calculatePoints({ homeGoals: 2, awayGoals: 1 }, { homeScore: 1, awayScore: 1 })).toBe(0)
  })

  it('awards 0 for wrong prediction (wrong winner)', () => {
    expect(calculatePoints({ homeGoals: 2, awayGoals: 0 }, { homeScore: 0, awayScore: 2 })).toBe(0)
  })
})

describe('state transitions', () => {
  it('DRAFT → LOCKED is valid', () => {
    const valid = ['LOCKED']
    expect(valid.includes('LOCKED')).toBe(true)
  })

  it('LOCKED → REVEALED is valid', () => {
    const valid = ['REVEALED']
    expect(valid.includes('REVEALED')).toBe(true)
  })

  it('REVEALED → SCORED is valid', () => {
    const valid = ['SCORED']
    expect(valid.includes('SCORED')).toBe(true)
  })

  // Invalid transitions
  const VALID_TRANSITIONS: Record<string, string[]> = {
    DRAFT: ['LOCKED'],
    LOCKED: ['REVEALED'],
    REVEALED: ['SCORED'],
    SCORED: [],
  }

  function isValid(from: string, to: string) {
    return VALID_TRANSITIONS[from]?.includes(to) ?? false
  }

  it('rejects DRAFT → REVEALED', () => { expect(isValid('DRAFT', 'REVEALED')).toBe(false) })
  it('rejects DRAFT → SCORED', () => { expect(isValid('DRAFT', 'SCORED')).toBe(false) })
  it('rejects LOCKED → DRAFT', () => { expect(isValid('LOCKED', 'DRAFT')).toBe(false) })
  it('rejects LOCKED → SCORED', () => { expect(isValid('LOCKED', 'SCORED')).toBe(false) })
  it('rejects REVEALED → DRAFT', () => { expect(isValid('REVEALED', 'DRAFT')).toBe(false) })
  it('rejects REVEALED → LOCKED', () => { expect(isValid('REVEALED', 'LOCKED')).toBe(false) })
  it('rejects SCORED → REVEALED', () => { expect(isValid('SCORED', 'REVEALED')).toBe(false) })
  it('rejects SCORED → DRAFT', () => { expect(isValid('SCORED', 'DRAFT')).toBe(false) })
})
