import { AlertCircle, TrendingUp, Zap } from 'lucide-react';
import type { Insight } from '@/lib/insights';

interface Props {
  insight: Insight;
}

export default function InsightsPanel({ insight }: Props) {
  return (
    <div className="space-y-4 mb-6">
      {/* Summary */}
      <div className="bg-[#1e1e2e] rounded-lg border border-[#3b82f6]/30 p-4">
        <p className="text-sm text-[#f1f5f9] leading-relaxed">{insight.summary}</p>
      </div>

      {/* Two-column layout */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Strengths */}
        <div className="bg-[#14141f] rounded-lg border border-[#22c55e]/20 p-4">
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp size={16} className="text-[#22c55e]" />
            <h3 className="text-sm font-semibold text-[#22c55e] uppercase tracking-widest">Strengths</h3>
          </div>
          <ul className="space-y-2">
            {insight.strengths.map((s, i) => (
              <li key={i} className="text-xs text-[#e2e8f0] leading-relaxed">
                • {s}
              </li>
            ))}
          </ul>
        </div>

        {/* Weaknesses */}
        <div className="bg-[#14141f] rounded-lg border border-[#ef4444]/20 p-4">
          <div className="flex items-center gap-2 mb-3">
            <AlertCircle size={16} className="text-[#ef4444]" />
            <h3 className="text-sm font-semibold text-[#ef4444] uppercase tracking-widest">Weaknesses</h3>
          </div>
          <ul className="space-y-2">
            {insight.weaknesses.map((w, i) => (
              <li key={i} className="text-xs text-[#e2e8f0] leading-relaxed">
                • {w}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Recommendations */}
      <div className="bg-[#14141f] rounded-lg border border-[#f59e0b]/20 p-4">
        <div className="flex items-center gap-2 mb-3">
          <Zap size={16} className="text-[#f59e0b]" />
          <h3 className="text-sm font-semibold text-[#f59e0b] uppercase tracking-widest">Tactical Recommendations</h3>
        </div>
        <ul className="space-y-2">
          {insight.recommendations.map((r, i) => (
            <li key={i} className="text-xs text-[#e2e8f0] leading-relaxed">
              • {r}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
