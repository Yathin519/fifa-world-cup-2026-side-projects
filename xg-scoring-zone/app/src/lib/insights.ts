import type { Nation, Zone } from '@/types';

export interface Insight {
  strengths: string[];
  weaknesses: string[];
  recommendations: string[];
  bestZone: { zone: number; residual: number };
  worstZone: { zone: number; residual: number };
  summary: string;
}

export function generateInsights(nation: Nation, zones: Zone[]): Insight {
  const sortedZones = [...zones].sort((a, b) => b.residual - a.residual);
  const bestZone = sortedZones[0];
  const worstZone = sortedZones[sortedZones.length - 1];

  const strengths: string[] = [];
  const weaknesses: string[] = [];
  const recommendations: string[] = [];

  // Categorize zones
  const centralZones = zones.filter(z => z.col >= 2 && z.col <= 4); // middle columns
  const wingZones = zones.filter(z => z.col < 2 || z.col > 4);
  const boxZones = zones.filter(z => z.row === 2); // top row (near goal)

  const strongZones = zones.filter(z => z.residual > 0.5).length;
  const weakZones = zones.filter(z => z.residual < -0.5).length;

  const centralResidual = centralZones.length > 0
    ? centralZones.reduce((a, b) => a + b.residual, 0) / centralZones.length
    : 0;
  const wingResidual = wingZones.length > 0
    ? wingZones.reduce((a, b) => a + b.residual, 0) / wingZones.length
    : 0;
  const boxResidual = boxZones.length > 0
    ? boxZones.reduce((a, b) => a + b.residual, 0) / boxZones.length
    : 0;

  // Build strengths
  if (nation.goals_minus_xg > 1.5) {
    strengths.push(
      `Elite finishing: scoring ${nation.goals_minus_xg.toFixed(1)} goals above expected value from ${nation.shots} shots`
    );
  } else if (nation.goals_minus_xg > 0.5) {
    strengths.push(
      `Above-average finishing (+${nation.goals_minus_xg.toFixed(1)} xG) suggests quality shot selection and clinical conversion`
    );
  }

  if (centralResidual > 0.3) {
    strengths.push(
      `Central finishing excellence: +${centralResidual.toFixed(2)} residual in middle zones indicates strong central overload and close-range conversion`
    );
  }

  if (boxResidual > 0.2) {
    strengths.push(
      `Inside-box efficiency: +${boxResidual.toFixed(2)} residual near the goal suggests effective penalty area movement and finishing`
    );
  }

  // Build weaknesses
  if (nation.goals_minus_xg < -1.5) {
    weaknesses.push(
      `Significant underperformance: ${nation.shots - nation.goals} wasted shots (${nation.goals_minus_xg.toFixed(1)} xG deficit) indicates conversion issues`
    );
  } else if (nation.goals_minus_xg < -0.5) {
    weaknesses.push(
      `Below-average finishing (${nation.goals_minus_xg.toFixed(1)} xG underperformance) suggests either poor shot placement or inconsistent execution`
    );
  }

  if (wingResidual < -0.2 && Math.abs(wingResidual) > Math.abs(centralResidual)) {
    weaknesses.push(
      `Wide finishing inefficiency: ${wingResidual.toFixed(2)} residual on wings compared to central areas suggests wide attacks lack cutting edge`
    );
  }

  if (worstZone && worstZone.residual < -0.5) {
    weaknesses.push(
      `Zone ${worstZone.col}-${worstZone.row} is a specific weakness (${worstZone.residual.toFixed(2)} residual) — minimize shot volume from this area`
    );
  }

  // Build recommendations
  if (centralResidual > wingResidual + 0.3) {
    recommendations.push(
      `Prioritize central progression: cutback plays and inside-box movement from central areas generate significantly higher finishing efficiency`
    );
  }

  if (nation.shots > 0 && nation.goals > 0) {
    const shotsPerGoal = nation.shots / nation.goals;
    if (shotsPerGoal > 6 && bestZone) {
      recommendations.push(
        `Reduce shot volume, increase quality: too many low-probability attempts. Focus on high-xG situations (Zone ${bestZone.col}-${bestZone.row})`
      );
    }
  }

  if (boxResidual > 0 && wingResidual < -0.1) {
    recommendations.push(
      `Shift attacking philosophy toward penalty-area creation: inside-box finishing is significantly better than wide-area shooting`
    );
  } else if (strongZones > weakZones) {
    recommendations.push(
      `Sustain current patterns: majority of zones are performing above expectation — continue present attacking approach`
    );
  }

  const summary = buildSummary(nation, centralResidual, wingResidual);

  return {
    strengths: strengths.length > 0 ? strengths : ['Neutral finishing profile across all zones.'],
    weaknesses: weaknesses.length > 0 ? weaknesses : ['Performing within expected range.'],
    recommendations: recommendations.length > 0 ? recommendations : ['Maintain current tactical approach.'],
    bestZone: bestZone ? { zone: bestZone.col * 10 + bestZone.row, residual: bestZone.residual } : { zone: 0, residual: 0 },
    worstZone: worstZone ? { zone: worstZone.col * 10 + worstZone.row, residual: worstZone.residual } : { zone: 0, residual: 0 },
    summary,
  };
}

function buildSummary(nation: Nation, centralResidual: number, wingResidual: number): string {
  if (nation.goals_minus_xg > 1.5) {
    return `${nation.name} is an elite finishing team. Their ${nation.goals_minus_xg.toFixed(1)} xG overperformance suggests both superior shot selection and clinical conversion. This level of outperformance is typically unsustainable but indicates strong individual and collective finishing quality.`;
  } else if (centralResidual > wingResidual + 0.3) {
    return `${nation.name} has a clear tactical profile: elite central finishing but inefficient wing play. Their success depends on overloading the middle and creating cutback opportunities from wide positions rather than direct wing shots.`;
  } else if (nation.goals_minus_xg > 0.5) {
    return `${nation.name} exceeds xG expectations, indicating disciplined shot selection and consistent finishing. They're outperforming across multiple zones, suggesting a balanced offensive approach.`;
  } else if (nation.goals_minus_xg > -0.5) {
    return `${nation.name} is performing in line with xG predictions — a balanced finishing profile with no major strengths or weaknesses. Room for improvement through shot quality enhancement.`;
  } else if (nation.goals_minus_xg > -1.5) {
    return `${nation.name} is underperforming relative to shot quality. Their ${nation.goals_minus_xg.toFixed(1)} xG deficit suggests either poor execution in final touch or defensive attention to their high-quality chances.`;
  } else {
    return `${nation.name} shows significant finishing inefficiency (${nation.goals_minus_xg.toFixed(1)} xG underperformance). Immediate focus needed on shot placement, decision-making, and conversion coaching.`;
  }
}

