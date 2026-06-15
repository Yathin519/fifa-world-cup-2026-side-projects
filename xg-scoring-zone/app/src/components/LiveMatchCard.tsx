import type { LiveMatch } from '@/lib/api';

interface Props { match: LiveMatch; }

const STATUS_COLORS = {
  in:   'bg-[#22c55e]/10 border-[#22c55e]/30 text-[#22c55e]',
  pre:  'bg-[#3b82f6]/10 border-[#3b82f6]/30 text-[#3b82f6]',
  post: 'bg-white/5 border-white/10 text-[#6b7280]',
};

export default function LiveMatchCard({ match }: Props) {
  const colorClass = STATUS_COLORS[match.status] ?? STATUS_COLORS.post;

  return (
    <div className="bg-[#14141f] rounded-lg border border-white/10 p-4 flex flex-col gap-3">
      {/* Competition + status badge */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-[#6b7280] truncate">{match.competition}</span>
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${colorClass}`}>
          {match.status === 'in' ? match.status_detail || 'LIVE' : match.status === 'post' ? 'FT' : 'PRE'}
        </span>
      </div>

      {/* Teams + score */}
      <div className="flex items-center gap-3">
        <TeamBlock logo={match.home_logo} name={match.home_team} score={match.home_score} isLive={match.status === 'in'} />
        <span className="text-[#6b7280] text-sm font-bold shrink-0">vs</span>
        <TeamBlock logo={match.away_logo} name={match.away_team} score={match.away_score} isLive={match.status === 'in'} right />
      </div>

      {/* Venue */}
      {match.venue && (
        <p className="text-xs text-[#6b7280] truncate">{match.venue}</p>
      )}
    </div>
  );
}

function TeamBlock({
  logo, name, score, isLive, right,
}: {
  logo: string | null; name: string; score: number; isLive: boolean; right?: boolean;
}) {
  return (
    <div className={`flex-1 flex flex-col ${right ? 'items-end text-right' : 'items-start text-left'} gap-1`}>
      {logo && <img src={logo} alt={name} className="w-6 h-6 object-contain" />}
      <span className="text-xs text-[#94a3b8] leading-tight truncate max-w-[80px]">{name}</span>
      <span className={`text-2xl font-mono font-bold ${isLive ? 'text-[#f1f5f9]' : 'text-[#94a3b8]'}`}>{score}</span>
    </div>
  );
}
