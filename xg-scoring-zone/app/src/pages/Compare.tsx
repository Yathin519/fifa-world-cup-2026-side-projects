import { useState } from 'react';
import { getNationByCode, getZonesForNation } from '@/lib/data';
import { generateInsights } from '@/lib/insights';
import { getFlagEmoji } from '@/lib/flags';
import Pitch from '@/components/Pitch';
import ZoneGrid from '@/components/ZoneGrid';

export default function Compare() {
  const [team1Code, setTeam1Code] = useState<string>('ENG');
  const [team2Code, setTeam2Code] = useState<string>('ESP');

  const nation1 = getNationByCode(team1Code);
  const nation2 = getNationByCode(team2Code);

  if (!nation1 || !nation2) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-6 text-center text-[#94a3b8]">
        Invalid nation selection
      </div>
    );
  }

  const zones1 = getZonesForNation(nation1.name);
  const zones2 = getZonesForNation(nation2.name);

  const insight1 = generateInsights(nation1, zones1);
  const insight2 = generateInsights(nation2, zones2);

  const maxResidual1 = zones1.length > 0 ? Math.max(...zones1.map(z => Math.abs(z.residual)), 0.001) : 1;
  const maxResidual2 = zones2.length > 0 ? Math.max(...zones2.map(z => Math.abs(z.residual)), 0.001) : 1;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <h1 className="text-3xl font-bold text-[#f1f5f9] mb-6">Team Comparison</h1>

      {/* Team Selectors */}
      <div className="grid grid-cols-2 gap-4 mb-8">
        <select
          value={team1Code}
          onChange={e => setTeam1Code(e.target.value)}
          className="bg-[#14141f] border border-white/10 rounded-md px-4 py-2 text-[#f1f5f9] focus:outline-none focus:ring-2 focus:ring-[#3b82f6]"
        >
          {['ENG', 'ESP', 'FRA', 'GER', 'ITA', 'NED', 'BRA', 'ARG'].map(code => (
            <option key={code} value={code}>
              {getNationByCode(code)?.name || code}
            </option>
          ))}
        </select>
        <select
          value={team2Code}
          onChange={e => setTeam2Code(e.target.value)}
          className="bg-[#14141f] border border-white/10 rounded-md px-4 py-2 text-[#f1f5f9] focus:outline-none focus:ring-2 focus:ring-[#3b82f6]"
        >
          {['ENG', 'ESP', 'FRA', 'GER', 'ITA', 'NED', 'BRA', 'ARG'].map(code => (
            <option key={code} value={code}>
              {getNationByCode(code)?.name || code}
            </option>
          ))}
        </select>
      </div>

      {/* Heatmaps Side by Side */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
        {/* Team 1 */}
        <div>
          <div className="flex items-center gap-3 mb-4">
            <span className="text-4xl">{getFlagEmoji(nation1.name)}</span>
            <h2 className="text-2xl font-bold text-[#f1f5f9]">{nation1.name}</h2>
          </div>

          <div className="bg-[#14141f] rounded-lg border border-white/10 p-4 mb-4">
            <div className="grid grid-cols-4 gap-2 mb-4">
              <StatCard label="Shots" value={nation1.shots.toString()} />
              <StatCard label="Goals" value={nation1.goals.toString()} color="text-[#22c55e]" />
              <StatCard label="xG" value={nation1.xg.toFixed(1)} color="text-[#3b82f6]" />
              <StatCard
                label="Residual"
                value={`${nation1.goals_minus_xg >= 0 ? '+' : ''}${nation1.goals_minus_xg.toFixed(1)}`}
                color={nation1.goals_minus_xg >= 0 ? 'text-[#22c55e]' : 'text-[#ef4444]'}
              />
            </div>
          </div>

          <Pitch className="w-full rounded-lg overflow-hidden border border-white/10 mb-4">
            <ZoneGrid zones={zones1} maxResidual={maxResidual1} />
          </Pitch>

          <div className="bg-[#14141f] rounded-lg border border-white/10 p-4">
            <h3 className="text-sm font-semibold text-[#f1f5f9] mb-3">Best/Worst Zones</h3>
            <div className="space-y-2 text-xs">
              <p className="text-[#22c55e]">✓ Best: Zone {insight1.bestZone.zone} (+{insight1.bestZone.residual.toFixed(2)})</p>
              <p className="text-[#ef4444]">✗ Worst: Zone {insight1.worstZone.zone} ({insight1.worstZone.residual.toFixed(2)})</p>
            </div>
          </div>
        </div>

        {/* Team 2 */}
        <div>
          <div className="flex items-center gap-3 mb-4">
            <span className="text-4xl">{getFlagEmoji(nation2.name)}</span>
            <h2 className="text-2xl font-bold text-[#f1f5f9]">{nation2.name}</h2>
          </div>

          <div className="bg-[#14141f] rounded-lg border border-white/10 p-4 mb-4">
            <div className="grid grid-cols-4 gap-2 mb-4">
              <StatCard label="Shots" value={nation2.shots.toString()} />
              <StatCard label="Goals" value={nation2.goals.toString()} color="text-[#22c55e]" />
              <StatCard label="xG" value={nation2.xg.toFixed(1)} color="text-[#3b82f6]" />
              <StatCard
                label="Residual"
                value={`${nation2.goals_minus_xg >= 0 ? '+' : ''}${nation2.goals_minus_xg.toFixed(1)}`}
                color={nation2.goals_minus_xg >= 0 ? 'text-[#22c55e]' : 'text-[#ef4444]'}
              />
            </div>
          </div>

          <Pitch className="w-full rounded-lg overflow-hidden border border-white/10 mb-4">
            <ZoneGrid zones={zones2} maxResidual={maxResidual2} />
          </Pitch>

          <div className="bg-[#14141f] rounded-lg border border-white/10 p-4">
            <h3 className="text-sm font-semibold text-[#f1f5f9] mb-3">Best/Worst Zones</h3>
            <div className="space-y-2 text-xs">
              <p className="text-[#22c55e]">✓ Best: Zone {insight2.bestZone.zone} (+{insight2.bestZone.residual.toFixed(2)})</p>
              <p className="text-[#ef4444]">✗ Worst: Zone {insight2.worstZone.zone} ({insight2.worstZone.residual.toFixed(2)})</p>
            </div>
          </div>
        </div>
      </div>

      {/* Head to Head Summary */}
      <div className="bg-gradient-to-r from-[#1e1e2e] to-[#14141f] rounded-lg border border-[#f59e0b]/30 p-6 mb-6">
        <h2 className="text-lg font-bold text-[#f1f5f9] mb-4">Head to Head Analysis</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <p className="text-xs font-semibold text-[#f59e0b] uppercase mb-2">Team 1: {nation1.name}</p>
            <p className="text-xs text-[#6b7280] leading-relaxed">
              {insight1.summary}
            </p>
          </div>
          <div className="border-l border-r border-white/10 px-6">
            <p className="text-xs font-semibold text-[#3b82f6] uppercase mb-3">Comparison</p>
            <div className="space-y-2 text-xs">
              <p>
                <strong className={nation1.goals_minus_xg > nation2.goals_minus_xg ? 'text-[#22c55e]' : 'text-[#ef4444]'}>
                  {nation1.name} gains {(nation1.goals_minus_xg - nation2.goals_minus_xg).toFixed(1)} xG in finishing efficiency
                </strong>
              </p>
              <p>
                <strong>{nation1.shots > nation2.shots ? `${nation1.name} shoots more frequently` : `${nation2.name} shoots more efficiently`}</strong>
              </p>
              <p className="text-[#6b7280]">
                {nation1.goals_minus_xg > nation2.goals_minus_xg
                  ? `${nation1.name}'s superior finishing likely comes from better positioning or conversion skill.`
                  : `${nation2.name} demonstrates better finishing despite lower volume.`}
              </p>
            </div>
          </div>
          <div>
            <p className="text-xs font-semibold text-[#f59e0b] uppercase mb-2">Team 2: {nation2.name}</p>
            <p className="text-xs text-[#6b7280] leading-relaxed">
              {insight2.summary}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  color = 'text-[#f1f5f9]',
}: {
  label: string;
  value: string;
  color?: string;
}) {
  return (
    <div className="text-center">
      <p className="text-xs text-[#6b7280] mb-1">{label}</p>
      <p className={`text-lg font-bold ${color}`}>{value}</p>
    </div>
  );
}
