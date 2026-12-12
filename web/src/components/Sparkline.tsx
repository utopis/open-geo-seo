import React from 'react';

interface SparklineProps {
  points: Array<{ date: string; position: number | null }>;
  width?: number;
  height?: number;
}

/**
 * Compact inline SVG sparkline for SERP positions (inverted Y: rank #1 is at the top).
 */
export const Sparkline: React.FC<SparklineProps> = ({ points, width = 104, height = 28 }) => {
  const valid = points.filter((p): p is { date: string; position: number } => p.position !== null);
  if (valid.length < 2) {
    return <span className="text-xs text-[var(--text-muted)]">—</span>;
  }

  const values = valid.map((p) => p.position);
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const span = Math.max(maxVal - minVal, 2);

  const padX = 2;
  const padY = 4;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const coords = valid.map((p, idx) => {
    const x = padX + (idx / (valid.length - 1)) * innerW;
    // Lower rank number = higher up on the chart
    const y = padY + ((p.position - minVal) / span) * innerH;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  const first = values[0];
  const last = values[values.length - 1];
  const improved = last < first;
  const declined = last > first;
  const stroke = improved ? '#10b981' : declined ? '#f43f5e' : '#6366f1';

  const lastCoord = coords[coords.length - 1].split(',');

  return (
    <svg width={width} height={height} className="overflow-visible">
      <polyline
        fill="none"
        stroke={stroke}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={coords.join(' ')}
      />
      <circle cx={Number(lastCoord[0])} cy={Number(lastCoord[1])} r="2.4" fill={stroke} />
    </svg>
  );
};
