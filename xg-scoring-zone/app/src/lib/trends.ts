import type { Match } from '@/types';

export interface TrendData {
  match: string;
  goals: number;
  xg: number;
  residual: number;
}

export interface FormTrend {
  data: TrendData[];
  form: 'improving' | 'stable' | 'declining';
  formDescription: string;
}

export function calculateTrends(matches: Match[], teamName: string): FormTrend {
  // Filter matches where team played (home or away)
  const teamMatches = matches.filter(
    m => m.home_team === teamName || m.away_team === teamName
  );

  // Get last 5 matches
  const lastFive = teamMatches.slice(-5);

  const data: TrendData[] = lastFive.map(m => {
    const isHome = m.home_team === teamName;
    const goals = isHome ? m.home_goals : m.away_goals;
    const xg = isHome ? m.home_xg : m.away_xg;
    const residual = goals - xg;

    return {
      match: `${isHome ? m.home_team : m.away_team} vs ${isHome ? m.away_team : m.home_team}`,
      goals,
      xg,
      residual,
    };
  });

  // Calculate trend direction
  const form = calculateForm(data);

  return {
    data,
    form,
    formDescription: getFormDescription(form, data.length),
  };
}

function calculateForm(data: TrendData[]): 'improving' | 'stable' | 'declining' {
  if (data.length < 2) return 'stable';

  const firstHalf = data.slice(0, Math.ceil(data.length / 2));
  const secondHalf = data.slice(Math.ceil(data.length / 2));

  const firstAvg = firstHalf.reduce((a, b) => a + b.residual, 0) / firstHalf.length;
  const secondAvg = secondHalf.reduce((a, b) => a + b.residual, 0) / secondHalf.length;

  const diff = secondAvg - firstAvg;

  if (diff > 0.2) return 'improving';
  if (diff < -0.2) return 'declining';
  return 'stable';
}

function getFormDescription(form: string, matchCount: number): string {
  if (matchCount < 2) return 'Insufficient data';

  switch (form) {
    case 'improving':
      return 'Finishing efficiency improving over last 5 matches';
    case 'declining':
      return 'Finishing efficiency declining over last 5 matches';
    default:
      return 'Finishing efficiency stable over last 5 matches';
  }
}
