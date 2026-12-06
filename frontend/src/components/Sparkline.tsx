import type { PricePoint } from "@/lib/priceStore";

export const SPARKLINE_POINTS = 120;

/** Inline SVG line of the most recent points, colored by direction since the first. */
export function Sparkline({
  points,
  width = 72,
  height = 22,
}: {
  points: readonly PricePoint[];
  width?: number;
  height?: number;
}) {
  const recent = points.slice(-SPARKLINE_POINTS);
  if (recent.length < 2) {
    return <svg width={width} height={height} aria-hidden />;
  }
  const values = recent.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = width / (recent.length - 1);
  const d = values
    .map(
      (v, i) =>
        `${i ? "L" : "M"}${(i * step).toFixed(1)},${(height - 1 - ((v - min) / span) * (height - 2)).toFixed(1)}`,
    )
    .join("");
  const rising = values.at(-1)! >= values[0];
  return (
    <svg width={width} height={height} aria-hidden className="overflow-visible">
      <path
        d={d}
        fill="none"
        strokeWidth={1.25}
        className={rising ? "stroke-up" : "stroke-down"}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
