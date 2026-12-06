"use client";

import {
  BaselineSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import { chartOptions } from "@/lib/chartTheme";
import type { Snapshot } from "@/lib/types";

/** Total portfolio value over time from portfolio_snapshots, plus the live total as the last point. */
export function PnlChart({
  snapshots,
  liveTotal,
}: {
  snapshots: Snapshot[];
  liveTotal: number | null;
}) {
  const container = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Baseline"> | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const chart = createChart(container.current, {
      ...chartOptions(),
      timeScale: { borderColor: "#243042", timeVisible: true, secondsVisible: false },
    });
    chartRef.current = chart;
    series.current = chart.addSeries(BaselineSeries, {
      lineWidth: 2,
      topLineColor: "#3fb68b",
      topFillColor1: "rgba(63, 182, 139, 0.25)",
      topFillColor2: "rgba(63, 182, 139, 0)",
      bottomLineColor: "#e5534b",
      bottomFillColor1: "rgba(229, 83, 75, 0)",
      bottomFillColor2: "rgba(229, 83, 75, 0.25)",
    });
    return () => {
      chart.remove();
      series.current = null;
    };
  }, []);

  useEffect(() => {
    const s = series.current;
    if (!s) return;
    const byTime = new Map<number, number>();
    for (const snap of snapshots) {
      byTime.set(Math.floor(Date.parse(snap.recorded_at) / 1000), snap.total_value);
    }
    if (liveTotal !== null && byTime.size > 0) {
      const now = Math.floor(Date.now() / 1000);
      if (now > Math.max(...byTime.keys())) byTime.set(now, liveTotal);
    }
    const data = [...byTime.entries()]
      .sort(([a], [b]) => a - b)
      .map(([time, value]) => ({ time: time as UTCTimestamp, value }));
    // Green above the first recorded value, red below it.
    s.applyOptions({ baseValue: { type: "price", price: data[0]?.value ?? 0 } });
    s.setData(data);
    chartRef.current?.timeScale().fitContent();
  }, [snapshots, liveTotal]);

  return (
    <div className="relative h-full min-h-32 px-1 pb-2">
      <div
        ref={container}
        className="h-full"
        role="img"
        aria-label="Portfolio value over time"
        data-testid="pnl-chart"
      />
      {snapshots.length === 0 && (
        <p className="text-dim absolute inset-0 grid place-items-center text-sm">
          Recording portfolio value…
        </p>
      )}
    </div>
  );
}
