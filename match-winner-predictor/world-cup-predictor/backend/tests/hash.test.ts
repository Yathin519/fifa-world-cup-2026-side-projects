import { describe, it, expect } from 'vitest'
import { generatePredictionHash, verifyPredictionHash } from '../src/utils/hash'

const SECRET = 'test-secret'

describe('hash utilities', () => {
  it('generates a non-empty hex string', () => {
    const hash = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, SECRET)
    expect(hash).toMatch(/^[a-f0-9]{64}$/)
  })

  it('same payload + secret always produces same hash', () => {
    const a = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, SECRET)
    const b = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, SECRET)
    expect(a).toBe(b)
  })

  it('different payload produces different hash', () => {
    const a = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, SECRET)
    const b = generatePredictionHash({ homeGoals: 1, awayGoals: 2 }, SECRET)
    expect(a).not.toBe(b)
  })

  it('different secret produces different hash', () => {
    const a = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, SECRET)
    const b = generatePredictionHash({ homeGoals: 2, awayGoals: 1 }, 'other-secret')
    expect(a).not.toBe(b)
  })

  it('verifyPredictionHash returns true for matching hash', () => {
    const payload = { homeGoals: 3, awayGoals: 0 }
    const hash = generatePredictionHash(payload, SECRET)
    expect(verifyPredictionHash(payload, hash, SECRET)).toBe(true)
  })

  it('verifyPredictionHash returns false for tampered payload', () => {
    const payload = { homeGoals: 3, awayGoals: 0 }
    const hash = generatePredictionHash(payload, SECRET)
    expect(verifyPredictionHash({ homeGoals: 0, awayGoals: 0 }, hash, SECRET)).toBe(false)
  })
})
