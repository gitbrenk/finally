// P&L % -> tile color: neutral slate at 0, full green/red at ±SATURATE_AT percent.
const SATURATE_AT = 5;
const NEUTRAL = [36, 48, 66];
const UP = [31, 138, 100];
const DOWN = [184, 58, 52];

export function heatColor(pnlPercent: number): string {
  const t = Math.min(Math.abs(pnlPercent) / SATURATE_AT, 1);
  const target = pnlPercent >= 0 ? UP : DOWN;
  const mix = NEUTRAL.map((n, i) => Math.round(n + (target[i] - n) * t));
  return `rgb(${mix.join(", ")})`;
}
