import {
  formatPercent,
  formatPrice,
  formatQuantity,
  formatSignedUsd,
  trendClass,
} from "@/lib/format";
import type { Position } from "@/lib/types";

export function PositionsTable({
  positions,
  onSelect,
}: {
  positions: Position[];
  onSelect: (ticker: string) => void;
}) {
  if (positions.length === 0) {
    return (
      <p className="text-dim px-3 py-4 text-sm">
        You have no open positions. Use the trade bar to buy shares.
      </p>
    );
  }
  return (
    <div className="h-full overflow-auto px-3 pb-2">
      <table className="w-full text-sm">
        <thead className="bg-ground text-dim sticky top-0 text-xs">
          <tr className="border-line border-b">
            <th className="py-1 text-left font-normal">Ticker</th>
            <th className="py-1 text-right font-normal">Shares</th>
            <th className="py-1 text-right font-normal">Avg cost</th>
            <th className="py-1 text-right font-normal">Price</th>
            <th className="py-1 text-right font-normal">Market value</th>
            <th className="py-1 text-right font-normal">Unrealized P&amp;L</th>
            <th className="py-1 text-right font-normal">Change</th>
            <th className="py-1 text-right font-normal">Weight</th>
          </tr>
        </thead>
        <tbody className="font-mono">
          {positions.map((p) => (
            <tr
              key={p.ticker}
              data-testid={`position-row-${p.ticker}`}
              className="border-line/50 hover:bg-raised border-b"
            >
              <td className="py-1 font-sans font-medium">
                <button
                  type="button"
                  onClick={() => onSelect(p.ticker)}
                  className="hover:text-accent"
                >
                  {p.ticker}
                </button>
              </td>
              <td className="py-1 text-right">{formatQuantity(p.quantity)}</td>
              <td className="py-1 text-right">{formatPrice(p.avg_cost)}</td>
              <td className="py-1 text-right">{formatPrice(p.current_price)}</td>
              <td className="py-1 text-right">{formatPrice(p.market_value)}</td>
              <td className={`py-1 text-right ${trendClass(p.unrealized_pnl)}`}>
                {formatSignedUsd(p.unrealized_pnl)}
              </td>
              <td className={`py-1 text-right ${trendClass(p.unrealized_pnl_percent)}`}>
                {formatPercent(p.unrealized_pnl_percent)}
              </td>
              <td className="text-dim py-1 text-right">{p.weight_percent.toFixed(1)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
