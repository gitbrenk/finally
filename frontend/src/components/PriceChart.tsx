"use client";

import {
  AreaSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import { chartOptions } from "@/lib/chartTheme";
import { formatPercent, formatPrice, formatSignedUsd, trendClass } from "@/lib/format";
import type { PriceUpdate } from "@/lib/types";
import { usePriceStore } from "@/lib/usePrices";

const toData = (points: readonly { time: number; value: number }[]) =>
  points.map((p) => ({ time: p.time as UTCTimestamp, value: p.value }));

/** Main chart: prices for the selected ticker accumulated from SSE since page load. */
export function PriceChart({
  ticker,
  price,
}: {
  ticker: string | null;
  price: PriceUpdate | undefined;
}) {
  const store = usePriceStore();
  const container = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Area"> | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const chart: IChartApi = createChart(container.current, chartOptions());
    chartRef.current = chart;
    series.current = chart.addSeries(AreaSeries, {
      lineColor: "#209dd7",
      lineWidth: 2,
      topColor: "rgba(32, 157, 215, 0.28)",
      bottomColor: "rgba(32, 157, 215, 0)",
      priceLineColor: "#ecad0a",
    });
    return () => {
      chart.remove();
      chartRef.current = null;
      series.current = null;
    };
  }, []);

  // Load the buffer on ticker change, then follow the store without React renders.
  useEffect(() => {
    const s = series.current;
    const chart = chartRef.current;
    if (!s || !chart) return;
    // Show the whole since-page-load buffer across the full width.
    const fit = () => chart.timeScale().fitContent();
    if (!ticker) {
      s.setData([]);
      return;
    }
    let shown = store.historyFor(ticker);
    s.setData(toData(shown));
    fit();
    return store.subscribe(() => {
      const next = store.historyFor(ticker);
      if (next === shown) return;
      const last = next.at(-1);
      if (last && shown.length > 0 && next.length >= shown.length && next[0] === shown[0]) {
        s.update({ time: last.time as UTCTimestamp, value: last.value });
      } else {
        s.setData(toData(next)); // buffer trimmed or first data
      }
      fit();
      shown = next;
    });
  }, [store, ticker]);

  const changeAbs = price ? price.price - price.session_open : null;
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex items-baseline gap-4 px-4 pt-3">
        <span className="text-accent text-2xl font-semibold">{ticker ?? "No ticker"}</span>
        <span
          className="text-ink font-mono text-4xl leading-none tracking-tight"
          data-testid="chart-price"
        >
          {formatPrice(price?.price)}
        </span>
        {price && changeAbs !== null && (
          <span className={`font-mono text-sm ${trendClass(changeAbs)}`}>
            {formatSignedUsd(changeAbs)} ({formatPercent(price.session_change_percent)}) since open
          </span>
        )}
      </div>
      <div
        ref={container}
        className="min-h-0 flex-1"
        aria-label={ticker ? `${ticker} price chart` : "Price chart"}
        role="img"
      />
      {ticker && !price && (
        <p className="text-dim px-4 pb-2 text-xs">Waiting for the first price…</p>
      )}
    </div>
  );
}
