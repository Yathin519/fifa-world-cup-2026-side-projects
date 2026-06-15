import { useParams, Navigate } from 'react-router';
import { getNationByCode, getZonesForNation, getMaxResidual, getShotsForNation, getTopPlayersByShots, nations, matches } from '@/lib/data';
import { generateInsights } from '@/lib/insights';
import { calculateTrends } from '@/lib/trends';
import { getFlagEmoji } from '@/lib/flags';
import NationPicker from '@/components/NationPicker';
import Pitch from '@/components/Pitch';
import ZoneGrid from '@/components/ZoneGrid';
import ShotMap from '@/components/ShotMap';
import KeyFindings from '@/components/KeyFindings';
import AnalystSummary from '@/components/AnalystSummary';
import InsightsPanel from '@/components/InsightsPanel';
import TrendChart from '@/components/TrendChart';
import { Target, Trophy, BarChart3, TrendingUp, Download } from 'lucide-react';
import { downloadScoutReport } from '@/lib/scoutReport';

export default function Dashboard() {
  const { nationCode } = useParams<{ nationCode?: string }>();

  const nation = nationCode ? getNationByCode(nationCode) : undefined;

  if (!nation) {
    return <Navigate to="/" replace />;
  }

  const zones = getZonesForNation(nation.name);
  const maxResidual = getMaxResidual(nation.name);
  const shots = getShotsForNation(nation.name);
  const topPlayers = getTopPlayersByShots(nation.name, 4);

  const insight = generateInsights(nation, zones);
  const trend = calculateTrends(matches, nation.name);

  return (
    <div className="flex">
      <NationPicker />

      <div className="flex-1 min-w-0">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          {/* Nation Header */}
          <div className="mb-6">
            <div className="flex items-center justify-between gap-4 mb-4">
              <div className="flex items-center gap-3">
                <span className="text-4xl">{getFlagEmoji(nation.name)}</span>
                <h1 className="text-2xl sm:text-3xl font-bold text-[#f1f5f9]">{nation.name}</h1>
              </div>
              <button
                onClick={() => downloadScoutReport(nation, insight)}
                className="flex items-center gap-2 px-4 py-2 bg-[#3b82f6] hover:bg-[#2563eb] text-white text-sm font-medium rounded-lg transition-colors"
                title="Download detailed scout report"
              >
                <Download size={16} />
                <span className="hidden sm:inline">Scout Report</span>
              </button>
            </div>

            {/* Stats grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <StatCard
                icon={<Target size={18} />}
                label="Shots"
                value={nation.shots.toString()}
              />
              <StatCard
                icon={<Trophy size={18} />}
                label="Goals"
                value={nation.goals.toString()}
                valueColor="text-[#22c55e]"
              />
              <StatCard
                icon={<BarChart3 size={18} />}
                label="xG"
                value={nation.xg.toFixed(1)}
                valueColor="text-[#3b82f6]"
              />
              <StatCard
                icon={<TrendingUp size={18} />}
                label="Residual"
                value={`${nation.goals_minus_xg >= 0 ? '+' : ''}${nation.goals_minus_xg.toFixed(1)}`}
                valueColor={nation.goals_minus_xg >= 0 ? 'text-[#22c55e]' : 'text-[#ef4444]'}
              />
            </div>
          </div>

          {/* Key Findings */}
          <KeyFindings nations={nations} zones={zones} />

          {/* Analyst Summary */}
          <AnalystSummary insight={insight} />

          {/* Main content */}
          {shots.length < 5 ? (
            <div className="bg-[#14141f] rounded-lg border border-white/10 p-8 text-center">
              <p className="text-[#94a3b8] text-lg">Insufficient data</p>
              <p className="text-[#6b7280] text-sm mt-1">This nation has fewer than 5 shots recorded.</p>
            </div>
          ) : (
            <>
              {/* Trend Chart */}
              <TrendChart trend={trend} />

              {/* Zone heatmap */}
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-[#f1f5f9] mb-3">Scoring Zone Heatmap</h2>
                <div className="w-full" style={{ maxWidth: '600px' }}>
                  <Pitch className="w-full rounded-lg overflow-hidden border border-white/10">
                    <ZoneGrid zones={zones} maxResidual={maxResidual} />
                  </Pitch>
                </div>
                <div className="flex items-center gap-4 mt-2 text-xs text-[#94a3b8]">
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 rounded-sm bg-[#22c55e]" />
                    <span>Over-performing</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 rounded-sm bg-[#6b7280]" />
                    <span>Neutral</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 rounded-sm bg-[#ef4444]" />
                    <span>Under-performing</span>
                  </div>
                </div>
              </div>

              {/* Auto Insights */}
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-[#f1f5f9] mb-3">Detailed Analysis</h2>
                <InsightsPanel insight={insight} />
              </div>

              {/* Shot maps for top players */}
              {topPlayers.length > 0 && (
                <div>
                  <h2 className="text-lg font-semibold text-[#f1f5f9] mb-3">
                    Top Players by Shot Volume
                  </h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {topPlayers.map(({ player, shots: playerShots }) => (
                      <ShotMap
                        key={player}
                        player={player}
                        shots={playerShots}
                      />
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  valueColor = 'text-[#f1f5f9]',
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  valueColor?: string;
}) {
  return (
    <div className="bg-[#14141f] rounded-lg border border-white/10 p-3">
      <div className="flex items-center gap-1.5 text-[#94a3b8] mb-1">
        {icon}
        <span className="text-xs font-medium">{label}</span>
      </div>
      <div className={`text-xl font-mono font-bold ${valueColor}`}>{value}</div>
    </div>
  );
}
