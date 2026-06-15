import type { ReactNode } from 'react';

interface PitchProps {
  children?: ReactNode;
  className?: string;
}

// Pitch dimensions: attacking third view
// x: 0 to 35m (distance from goal line)
// y: -34m to +34m (half-width of pitch)
const GOAL_WIDTH = 7.32;
const SIX_YARD_DEPTH = 5.5;
const SIX_YARD_HALF_WIDTH = 9.16;
const PENALTY_AREA_DEPTH = 16.5;
const PENALTY_AREA_HALF_WIDTH = 20.12;
const PENALTY_SPOT_X = 11;
const PENALTY_ARC_RADIUS = 9.15;

// SVG viewBox: x from 0 to 35, y from -34 to 34
// We flip x so goal is at left (x=0) and play goes to right
const VIEWBOX_X_MIN = 0;
const VIEWBOX_X_MAX = 35;
const VIEWBOX_Y_MIN = -34;
const VIEWBOX_Y_MAX = 34;

export default function Pitch({ children, className = '' }: PitchProps) {
  const vbWidth = VIEWBOX_X_MAX - VIEWBOX_X_MIN;
  const vbHeight = VIEWBOX_Y_MAX - VIEWBOX_Y_MIN;

  // Grid lines: 5 columns (x: 0,7,14,21,28,35) and 4 rows (y: -34,-17,0,17,34)
  const colXs = [0, 7, 14, 21, 28, 35];
  const rowYs = [-34, -17, 0, 17, 34];

  return (
    <div className={`relative ${className}`}>
      <svg
        viewBox={`${VIEWBOX_X_MIN} ${VIEWBOX_Y_MIN} ${vbWidth} ${vbHeight}`}
        className="w-full h-full"
        preserveAspectRatio="xMidYMid meet"
        style={{ background: '#2d5a27' }}
      >
        {/* Pitch background */}
        <rect
          x={VIEWBOX_X_MIN}
          y={VIEWBOX_Y_MIN}
          width={vbWidth}
          height={vbHeight}
          fill="#2d5a27"
        />

        {/* Grid overlay: 5 cols x 4 rows */}
        {colXs.map((x, i) => (
          <line
            key={`col-${i}`}
            x1={x}
            y1={VIEWBOX_Y_MIN}
            x2={x}
            y2={VIEWBOX_Y_MAX}
            stroke="white"
            strokeOpacity={0.15}
            strokeWidth={0.3}
          />
        ))}
        {rowYs.map((y, i) => (
          <line
            key={`row-${i}`}
            x1={VIEWBOX_X_MIN}
            y1={y}
            x2={VIEWBOX_X_MAX}
            y2={y}
            stroke="white"
            strokeOpacity={0.15}
            strokeWidth={0.3}
          />
        ))}

        {/* Goal line (at x=0) - red */}
        <line
          x1={0}
          y1={-GOAL_WIDTH / 2}
          x2={0}
          y2={GOAL_WIDTH / 2}
          stroke="#ef4444"
          strokeWidth={0.4}
        />

        {/* 6-yard box */}
        <rect
          x={0}
          y={-SIX_YARD_HALF_WIDTH}
          width={SIX_YARD_DEPTH}
          height={SIX_YARD_HALF_WIDTH * 2}
          fill="none"
          stroke="white"
          strokeWidth={0.4}
        />

        {/* Penalty area */}
        <rect
          x={0}
          y={-PENALTY_AREA_HALF_WIDTH}
          width={PENALTY_AREA_DEPTH}
          height={PENALTY_AREA_HALF_WIDTH * 2}
          fill="none"
          stroke="white"
          strokeWidth={0.4}
        />

        {/* Penalty spot */}
        <circle
          cx={PENALTY_SPOT_X}
          cy={0}
          r={0.4}
          fill="white"
        />

        {/* Penalty arc (D) - only the part outside the penalty area */}
        <path
          d={`M ${PENALTY_SPOT_X + Math.sin(Math.acos(Math.min(1, PENALTY_AREA_DEPTH / PENALTY_ARC_RADIUS))) * PENALTY_ARC_RADIUS} ${Math.cos(Math.acos(Math.min(1, PENALTY_AREA_DEPTH / PENALTY_ARC_RADIUS))) * PENALTY_ARC_RADIUS} A ${PENALTY_ARC_RADIUS} ${PENALTY_ARC_RADIUS} 0 0 1 ${PENALTY_SPOT_X + Math.sin(Math.acos(Math.min(1, PENALTY_AREA_DEPTH / PENALTY_ARC_RADIUS))) * PENALTY_ARC_RADIUS} ${-Math.cos(Math.acos(Math.min(1, PENALTY_AREA_DEPTH / PENALTY_ARC_RADIUS))) * PENALTY_ARC_RADIUS}`}
          fill="none"
          stroke="white"
          strokeWidth={0.4}
        />

        {/* Goal posts */}
        <circle cx={0} cy={-GOAL_WIDTH / 2} r={0.3} fill="white" />
        <circle cx={0} cy={GOAL_WIDTH / 2} r={0.3} fill="white" />

        {/* Corner arcs */}
        <path
          d={`M 0 ${VIEWBOX_Y_MIN} A 1 1 0 0 1 1 ${VIEWBOX_Y_MIN}`}
          fill="none"
          stroke="white"
          strokeWidth={0.3}
        />
        <path
          d={`M 0 ${VIEWBOX_Y_MAX} A 1 1 0 0 0 1 ${VIEWBOX_Y_MAX}`}
          fill="none"
          stroke="white"
          strokeWidth={0.3}
        />

        {/* Children overlay */}
        {children}
      </svg>
    </div>
  );
}
