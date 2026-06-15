export interface PredictionPayload {
  homeGoals: number
  awayGoals: number
}

export interface MatchResult {
  homeScore: number
  awayScore: number
}

export function calculatePoints(pred: PredictionPayload, actual: MatchResult): number {
  // Exact score
  if (pred.homeGoals === actual.homeScore && pred.awayGoals === actual.awayScore) {
    return 10
  }

  const predDiff = pred.homeGoals - pred.awayGoals
  const actualDiff = actual.homeScore - actual.awayScore
  const predWinner = Math.sign(predDiff)
  const actualWinner = Math.sign(actualDiff)

  // Correct winner + goal difference
  if (predWinner === actualWinner && predDiff === actualDiff) {
    return 7
  }

  // Correct winner only
  if (predWinner === actualWinner) {
    return 5
  }

  return 0
}
