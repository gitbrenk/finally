"use client";

import { hierarchy, treemap, treemapSquarify } from "d3-hierarchy";
import { useMemo, useRef } from "react";

import { formatPercent } from "@/lib/format";
import { heatColor } from "@/lib/heatColor";
import type { Position } from "@/lib/types";
import { useSize } from "@/lib/useSize";

type Node = { ticker: string; value: number; pnlPercent: number };

/** Squarified treemap: tile area = position weight, color = unrealized P&L %. */
export function Heatmap({
  positions,
  onSelect,
}: {
  positions: Position[];
  onSelect: (ticker: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const { width, height } = useSize(ref);

  const tiles = useMemo(() => {
    if (!width || !height || positions.length === 0) return [];
    const root = hierarchy<{ children?: Node[] } | Node>({
      children: positions
        .filter((p) => p.market_value > 0)
        .map((p) => ({
          ticker: p.ticker,
          value: p.market_value,
          pnlPercent: p.unrealized_pnl_percent,
        })),
    })
      .sum((d) => ("value" in d ? d.value : 0))
      .sort((a, b) => (b.value ?? 0) - (a.value ?? 0));
    return treemap<{ children?: Node[] } | Node>()
      .tile(treemapSquarify)
      .size([width, height])
      .paddingInner(2)
      .round(true)(root)
      .leaves()
      .map((leaf) => ({
        ...(leaf.data as Node),
        x: leaf.x0,
        y: leaf.y0,
        w: leaf.x1 - leaf.x0,
        h: leaf.y1 - leaf.y0,
      }));
  }, [positions, width, height]);

  return (
    <div className="h-full px-3 pb-3">
      <div ref={ref} className="relative h-full min-h-32 overflow-hidden" data-testid="heatmap">
        {positions.length === 0 && (
          <p className="text-dim pt-6 text-center text-sm">
            No positions yet. Buy shares to see them here.
          </p>
        )}
        {tiles.map((t) => (
          <button
            type="button"
            key={t.ticker}
            data-testid={`heatmap-tile-${t.ticker}`}
            data-pnl={t.pnlPercent >= 0 ? "up" : "down"}
            onClick={() => onSelect(t.ticker)}
            style={{
              left: t.x,
              top: t.y,
              width: t.w,
              height: t.h,
              backgroundColor: heatColor(t.pnlPercent),
            }}
            className="absolute flex flex-col items-start justify-start overflow-hidden rounded-sm p-1.5 text-left transition-[background-color] duration-500"
            aria-label={`${t.ticker} ${formatPercent(t.pnlPercent)}`}
          >
            {t.w > 44 && t.h > 30 && (
              <>
                <span className="text-sm font-semibold text-white">{t.ticker}</span>
                <span className="font-mono text-xs text-white/80">
                  {formatPercent(t.pnlPercent)}
                </span>
              </>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
