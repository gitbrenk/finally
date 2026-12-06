// Live valuation: positions from GET /api/portfolio, prices from SSE (PLAN.md §10).
import type { Portfolio, Position, PriceMap } from "./types";

export type LiveValuation = {
  cash: number;
  positionsValue: number;
  total: number;
  unrealizedPnl: number;
  positions: Position[];
};

export function valuePortfolio(portfolio: Portfolio, prices: PriceMap): LiveValuation {
  const priced = portfolio.positions.map((p) => {
    const current = prices[p.ticker]?.price ?? p.current_price;
    const marketValue = p.quantity * current;
    const cost = p.quantity * p.avg_cost;
    return {
      ...p,
      current_price: current,
      market_value: marketValue,
      unrealized_pnl: marketValue - cost,
      unrealized_pnl_percent: cost > 0 ? ((marketValue - cost) / cost) * 100 : 0,
    };
  });
  const positionsValue = priced.reduce((sum, p) => sum + p.market_value, 0);
  const total = portfolio.cash_balance + positionsValue;
  return {
    cash: portfolio.cash_balance,
    positionsValue,
    total,
    unrealizedPnl: priced.reduce((sum, p) => sum + p.unrealized_pnl, 0),
    positions: priced.map((p) => ({
      ...p,
      weight_percent: total > 0 ? (p.market_value / total) * 100 : 0,
    })),
  };
}
