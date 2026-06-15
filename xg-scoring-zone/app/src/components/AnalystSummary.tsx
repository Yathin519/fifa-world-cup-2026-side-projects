import { Brain } from 'lucide-react';
import type { Insight } from '@/lib/insights';

interface Props {
  insight: Insight;
}

export default function AnalystSummary({ insight }: Props) {
  const strengths = insight.strengths.slice(0, 2).map(s => s.toLowerCase()).join('. ');
  const weaknesses = insight.weaknesses.slice(0, 1).map(w => w.toLowerCase()).join('');

  const profile = `${insight.summary} ${strengths ? `Key strengths: ${strengths}.` : ''} ${weaknesses ? `Primary weakness: ${weaknesses}.` : ''}`;

  return (
    <div className="bg-gradient-to-r from-[#3b82f6]/10 to-[#1e1e2e] rounded-lg border border-[#3b82f6]/30 p-4 mb-6">
      <div className="flex items-start gap-3">
        <div className="pt-1">
          <Brain size={18} className="text-[#3b82f6]" />
        </div>
        <div>
          <h3 className="text-sm font-bold text-[#3b82f6] uppercase tracking-widest mb-2">Analyst Profile</h3>
          <p className="text-sm text-[#e2e8f0] leading-relaxed">{profile}</p>
        </div>
      </div>
    </div>
  );
}
