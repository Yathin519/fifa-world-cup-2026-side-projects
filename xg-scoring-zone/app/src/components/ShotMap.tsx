import type { Shot } from '@/types';

interface ShotMapProps {
  player: string;
  shots: Shot[];
}

export default function ShotMap({ player, shots }: ShotMapProps) {
  const goals = shots.filter(s => s.is_goal === 1);
  const totalXg = shots.reduce((sum, s) => sum + s.model_xg, 0);
  const residual = goals.length - totalXg;

  return (
    <div className="bg-[#14141f] rounded-lg border border-white/10 overflow-hidden">
      {/* Title bar */}
      <div className="px-3 py-2 border-b border-white/10">
        <div className="text-sm font-semibold text-[#f1f5f9] truncate">{player}</div>
        <div className="flex items-center gap-2 text-xs text-[#94a3b8]">
          <span>
            {shots.length} shot{shots.length !== 1 ? 's' : ''},
            {' '}<span className="text-[#22c55e]">{goals.length} goal{goals.length !== 1 ? 's' : ''}</span>
          </span>
          <span>vs</span>
          <span className="font-mono text-[#3b82f6]">{totalXg.toFixed(1)}xG</span>
          <span
            className={`font-mono font-semibold ${
              residual >= 0 ? 'text-[#22c55e]' : 'text-[#ef4444]'
            }`}
          >
            ({residual >= 0 ? '+' : ''}{residual.toFixed(1)})
          </span>
        </div>
      </div>

      {/* Mini pitch with shots */}
      <div className="relative aspect-[35/68] w-full" style={{ maxHeight: '320px' }}>
        <svg
          viewBox="0 -34 35 68"
          className="w-full h-full"
          preserveAspectRatio="xMidYMid meet"
        >
          {/* Pitch background */}
          <rect x={0} y={-34} width={35} height={68} fill="#2d5a27" />

          {/* Grid lines */}
          {[0, 7, 14, 21, 28, 35].map((x, i) => (
            <line key={`c-${i}`} x1={x} y1={-34} x2={x} y2={34} stroke="white" strokeOpacity={0.1} strokeWidth={0.2} />
          ))}
          {[-34, -17, 0, 17, 34].map((y, i) => (
            <line key={`r-${i}`} x1={0} y1={y} x2={35} y2={y} stroke="white" strokeOpacity={0.1} strokeWidth={0.2} />
          ))}

          {/* Goal line */}
          <line x1={0} y1={-3.66} x2={0} y2={3.66} stroke="#ef4444" strokeWidth={0.3} />

          {/* 6-yard box */}
          <rect x={0} y={-9.16} width={5.5} height={18.32} fill="none" stroke="white" strokeWidth={0.3} />

          {/* Penalty area */}
          <rect x={0} y={-20.12} width={16.5} height={40.24} fill="none" stroke="white" strokeWidth={0.3} />

          {/* Penalty spot */}
          <circle cx={11} cy={0} r={0.3} fill="white" />

          {/* Shots */}
          {shots.map((shot, i) => {
            const r = shot.model_xg * 15 + 2;
            const isGoal = shot.is_goal === 1;

            return (
              <circle
                key={i}
                cx={shot.x_m}
                cy={shot.y_m}
                r={r}
                fill={isGoal ? '#ef4444' : 'none'}
                stroke="white"
                strokeWidth={0.4}
                opacity={0.9}
              />
            );
          })}
        </svg>
      </div>
    </div>
  );
}
