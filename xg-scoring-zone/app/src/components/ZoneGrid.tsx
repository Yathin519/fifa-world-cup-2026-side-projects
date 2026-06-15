import { useState } from 'react';
import type { Zone } from '@/types';

interface ZoneGridProps {
  zones: Zone[];
  maxResidual: number;
}

function getZoneColor(residual: number, maxResidual: number): string {
  if (residual === 0 || maxResidual === 0) {
    return '#6b7280';
  }
  const normalized = Math.abs(residual) / maxResidual;
  const clamped = Math.min(normalized, 1);
  
  if (residual > 0) {
    // Green with opacity based on magnitude
    return `rgba(34, 197, 94, ${0.2 + clamped * 0.7})`;
  } else {
    // Red with opacity based on magnitude
    return `rgba(239, 68, 68, ${0.2 + clamped * 0.7})`;
  }
}

function getTextColor(residual: number, maxResidual: number): string {
  const normalized = Math.abs(residual) / maxResidual;
  if (normalized > 0.5) {
    return '#ffffff';
  }
  return '#f1f5f9';
}

export default function ZoneGrid({ zones, maxResidual }: ZoneGridProps) {
  const [hoveredZone, setHoveredZone] = useState<Zone | null>(null);
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 });

  const handleMouseMove = (e: React.MouseEvent) => {
    setMousePos({ x: e.clientX, y: e.clientY });
  };

  return (
    <>
      <g>
        {zones.map((zone) => {
          const x = zone.x_min;
          const y = zone.y_min;
          const width = zone.x_max - zone.x_min;
          const height = zone.y_max - zone.y_min;
          const bgColor = getZoneColor(zone.residual, maxResidual);
          const textColor = getTextColor(zone.residual, maxResidual);

          return (
            <g
              key={`${zone.col}-${zone.row}`}
              onMouseEnter={() => setHoveredZone(zone)}
              onMouseLeave={() => setHoveredZone(null)}
              onMouseMove={handleMouseMove}
              style={{ cursor: 'pointer' }}
            >
              <rect
                x={x}
                y={y}
                width={width}
                height={height}
                fill={bgColor}
                stroke="white"
                strokeOpacity={0.2}
                strokeWidth={0.3}
              />
              {zone.shots > 0 && (
                <text
                  x={x + width / 2}
                  y={y + height / 2}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill={textColor}
                  fontSize={Math.min(width, Math.abs(height)) * 0.35}
                  fontWeight="600"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {zone.shots}
                </text>
              )}
            </g>
          );
        })}
      </g>

      {/* Tooltip */}
      {hoveredZone && (
        <div
          className="fixed z-50 pointer-events-none bg-[#1e1e2e] border border-white/20 rounded-lg px-3 py-2 shadow-xl"
          style={{
            left: mousePos.x + 12,
            top: mousePos.y - 12,
          }}
        >
          <div className="text-xs font-semibold text-[#f1f5f9] mb-1">
            Zone ({hoveredZone.col}, {hoveredZone.row})
          </div>
          <div className="space-y-0.5 text-xs text-[#94a3b8]">
            <div>Shots: <span className="text-[#f1f5f9] font-mono">{hoveredZone.shots}</span></div>
            <div>Goals: <span className="text-[#22c55e] font-mono">{hoveredZone.goals}</span></div>
            <div>xG: <span className="text-[#3b82f6] font-mono">{hoveredZone.xg.toFixed(2)}</span></div>
            <div>
              Residual:{" "}
              <span
                className={`font-mono font-semibold ${
                  hoveredZone.residual > 0
                    ? 'text-[#22c55e]'
                    : hoveredZone.residual < 0
                    ? 'text-[#ef4444]'
                    : 'text-[#6b7280]'
                }`}
              >
                {hoveredZone.residual > 0 ? '+' : ''}{hoveredZone.residual.toFixed(2)}
              </span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
