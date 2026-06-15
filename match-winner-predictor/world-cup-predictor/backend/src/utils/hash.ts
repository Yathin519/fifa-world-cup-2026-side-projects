import crypto from 'crypto'

export function generatePredictionHash(
  payload: { homeGoals: number; awayGoals: number },
  secret: string
): string {
  return crypto
    .createHash('sha256')
    .update(JSON.stringify(payload) + secret)
    .digest('hex')
}

export function verifyPredictionHash(
  payload: { homeGoals: number; awayGoals: number },
  storedHash: string,
  secret: string
): boolean {
  return generatePredictionHash(payload, secret) === storedHash
}
