import { useSpoiler } from '@/contexts/SpoilerContext';
import type { Match } from '@/types';
import { getFlagEmoji } from '@/lib/flags';

interface MatchCardProps {
  match: Match;
}

export default function MatchCard({ match }: MatchCardProps) {
  const { spoilerFree, revealMatch, hideMatch, isRevealed } = useSpoiler();
  const revealed = isRevealed(match.match_id);
  const isHidden = spoilerFree || !revealed;

  const handleReveal = () => {
    revealMatch(match.match_id);
  };

  const handleHide = () => {
    hideMatch(match.match_id);
  };

  return (
    <div className="bg-[#14141f] rounded-lg border border-white/10 p-4 hover:border-white/20 transition-colors">
      {/* Teams */}
      <div className="flex items-center justify-between mb-3">
        {/* Home team */}
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <span className="text-lg shrink-0">{getFlagEmoji(match.home_team)}</span>
          <span className="text-sm font-medium text-[#f1f5f9] truncate">{match.home_team}</span>
        </div>

        {/* Score */}
        <div className="flex flex-col items-center px-3">
          {isHidden ? (
            <div className="flex items-center gap-2">
              <span className="text-2xl font-mono font-bold text-[#94a3b8]">
                &middot; &ndash; &middot;
              </span>
            </div>
          ) : (
            <div className="animate-fade-scale-in flex items-center gap-1">
              <span className="text-2xl font-mono font-bold text-[#f1f5f9]">
                {match.home_goals}
              </span>
              <span className="text-lg font-mono text-[#94a3b8]">–</span>
              <span className="text-2xl font-mono font-bold text-[#f1f5f9]">
                {match.away_goals}
              </span>
            </div>
          )}

          {/* Reveal/Hide button */}
          {spoilerFree ? (
            <button
              onClick={revealed ? handleHide : handleReveal}
              className="mt-1 text-xs text-[#3b82f6] hover:text-[#3b82f6]/80 transition-colors font-medium"
            >
              {revealed ? 'Hide Again' : 'Reveal'}
            </button>
          ) : (
            <button
              onClick={revealed ? handleHide : handleReveal}
              className="mt-1 text-xs text-[#3b82f6] hover:text-[#3b82f6]/80 transition-colors font-medium"
            >
              {revealed ? 'Hide' : 'Reveal'}
            </button>
          )}
        </div>

        {/* Away team */}
        <div className="flex items-center gap-2 flex-1 min-w-0 justify-end">
          <span className="text-sm font-medium text-[#f1f5f9] truncate">{match.away_team}</span>
          <span className="text-lg shrink-0">{getFlagEmoji(match.away_team)}</span>
        </div>
      </div>

      {/* xG - always visible */}
      <div className="flex items-center justify-center gap-3 pt-2 border-t border-white/5">
        <div className="text-center">
          <div className="text-xs text-[#94a3b8]">Home xG</div>
          <div className="text-sm font-mono font-semibold text-[#3b82f6]">
            {match.home_xg.toFixed(2)}
          </div>
        </div>
        <div className="text-xs text-[#6b7280]">vs</div>
        <div className="text-center">
          <div className="text-xs text-[#94a3b8]">Away xG</div>
          <div className="text-sm font-mono font-semibold text-[#3b82f6]">
            {match.away_xg.toFixed(2)}
          </div>
        </div>
      </div>

      {/* Competition */}
      <div className="mt-2 text-center text-xs text-[#6b7280]">
        {match.competition}
      </div>
    </div>
  );
}
