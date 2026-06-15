import { Zap } from 'lucide-react';
import type { Nation, Zone } from '@/types';

interface Props {
  nations: Nation[];
  zones: Zone[];
}

export default function KeyFindings({ nations, zones }: Props) {
  const bestNation = nations.reduce((a, b) => (b.goals_minus_xg > a.goals_minus_xg ? b : a));
  const worstNation = nations.reduce((a, b) => (b.goals_minus_xg < a.goals_minus_xg ? b : a));

  const bestZone = zones.reduce((a, b) => (b.residual > a.residual ? b : a), zones[0]);
  const worstZone = zones.reduce((a, b) => (b.residual < a.residual ? b : a), zones[0]);

  return (
    <div className="bg-gradient-to-r from-[#1e1e2e] to-[#14141f] rounded-lg border border-[#f59e0b]/30 p-4 mb-6">
      <div className="flex items-center gap-2 mb-4">
        <Zap size={18} className="text-[#f59e0b]" />
        <h2 className="text-sm font-bold text-[#f59e0b] uppercase tracking-widest">Key Findings</h2>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* Best Finishing Nation */}
        <div className="bg-[#14141f] rounded p-3 border border-[#22c55e]/20">
          <p className="text-xs text-[#6b7280] uppercase font-semibold mb-1">Best Finishing</p>
          <p className="text-sm font-bold text-[#22c55e]">{bestNation.name}</p>
          <p className="text-xs text-[#94a3b8]">+{bestNation.goals_minus_xg.toFixed(1)} xG</p>
        </div>

        {/* Worst Finishing Nation */}
        <div className="bg-[#14141f] rounded p-3 border border-[#ef4444]/20">
          <p className="text-xs text-[#6b7280] uppercase font-semibold mb-1">Worst Finishing</p>
          <p className="text-sm font-bold text-[#ef4444]">{worstNation.name}</p>
          <p className="text-xs text-[#94a3b8]">{worstNation.goals_minus_xg.toFixed(1)} xG</p>
        </div>

        {/* Best Zone */}
        <div className="bg-[#14141f] rounded p-3 border border-[#3b82f6]/20">
          <p className="text-xs text-[#6b7280] uppercase font-semibold mb-1">Best Zone</p>
          <p className="text-sm font-bold text-[#3b82f6]">Zone {bestZone.col}-{bestZone.row}</p>
          <p className="text-xs text-[#94a3b8]">+{bestZone.residual.toFixed(2)} residual</p>
        </div>

        {/* Worst Zone */}
        <div className="bg-[#14141f] rounded p-3 border border-[#f59e0b]/20">
          <p className="text-xs text-[#6b7280] uppercase font-semibold mb-1">Worst Zone</p>
          <p className="text-sm font-bold text-[#f59e0b]">Zone {worstZone.col}-{worstZone.row}</p>
          <p className="text-xs text-[#94a3b8]">{worstZone.residual.toFixed(2)} residual</p>
        </div>
      </div>
    </div>
  );
}
