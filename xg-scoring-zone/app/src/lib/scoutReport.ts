import type { Nation } from '@/types';
import type { Insight } from './insights';
import { metadata } from './data';

export function generateScoutReport(nation: Nation, insight: Insight): string {
  const timestamp = new Date().toLocaleDateString('en-GB');

  return `
═══════════════════════════════════════════════════════════════════
                        SCOUT REPORT
${nation.name.toUpperCase().padEnd(69)}
═══════════════════════════════════════════════════════════════════

FINISHING PROFILE
─────────────────────────────────────────────────────────────────────
Overall Residual:           ${nation.goals_minus_xg >= 0 ? '+' : ''}${nation.goals_minus_xg.toFixed(1)} xG
Goals Scored:               ${nation.goals}
Expected Goals (xG):        ${nation.xg.toFixed(1)}
Total Shots:                ${nation.shots}
Conversion Rate:            ${((nation.goals / nation.shots) * 100).toFixed(1)}%
xG-per-Shot:                ${(nation.xg / nation.shots).toFixed(3)}

STRENGTHS
─────────────────────────────────────────────────────────────────────
${insight.strengths.map((s, i) => `${i + 1}. ${s}`).join('\n')}

WEAKNESSES
─────────────────────────────────────────────────────────────────────
${insight.weaknesses.map((w, i) => `${i + 1}. ${w}`).join('\n')}

ZONE ANALYSIS
─────────────────────────────────────────────────────────────────────
Best Performing Zone:       Zone ${insight.bestZone.zone} (+${insight.bestZone.residual.toFixed(2)} residual)
Worst Performing Zone:      Zone ${insight.worstZone.zone} (${insight.worstZone.residual.toFixed(2)} residual)

TACTICAL RECOMMENDATIONS
─────────────────────────────────────────────────────────────────────
${insight.recommendations.map((r, i) => `${i + 1}. ${r}`).join('\n')}

SUMMARY
─────────────────────────────────────────────────────────────────────
${insight.summary}

═══════════════════════════════════════════════════════════════════
Generated: ${timestamp}
Data Source: ${metadata.source} — ${metadata.competitions.join(', ')} (${metadata.n_shots} shots, ${metadata.n_matches} matches)
Model: XGBoost xG · AUC ${metadata.metrics.auc_ours.toFixed(3)} · Platt-calibrated
═══════════════════════════════════════════════════════════════════
`;
}

export function downloadScoutReport(nation: Nation, insight: Insight) {
  const report = generateScoutReport(nation, insight);
  const blob = new Blob([report], { type: 'text/plain' });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${nation.name}_Scout_Report.txt`;
  document.body.appendChild(a);
  a.click();
  window.URL.revokeObjectURL(url);
  document.body.removeChild(a);
}
