import { describe, expect, it } from "vitest";

import { formatPercent, formatSignedUsd } from "./format";
import { heatColor } from "./heatColor";
import type { Portfolio, PriceUpdate } from "./types";
import { valuePortfolio } from "./valuation";

const portfolio: Portfolio = {
  cash_balance: 1000,
  positions_value: 2000,
  total_value: 3000,
  unrealized_pnl: 0,
  positions: [
    {
      ticker: "AAPL",
      quantity: 10,
      avg_cost: 100,
      current_price: 100,
      market_value: 1000,
      unrealized_pnl: 0,
      unrealized_pnl_percent: 0,
      weight_percent: 33.3,
    },
    {
      ticker: "TSLA",
      quantity: 5,
      avg_cost: 200,
      current_price: 200,
      market_value: 1000,
      unrealized_pnl: 0,
      unrealized_pnl_percent: 0,
      weight_percent: 33.3,
    },
  ],
};

const live = (price: number) => ({ price }) as PriceUpdate;

describe("valuePortfolio", () => {
  it("values positions at live SSE prices", () => {
    const v = valuePortfolio(portfolio, { AAPL: live(110) });
    const [aapl, tsla] = v.positions;
    expect(aapl.market_value).toBe(1100);
    expect(aapl.unrealized_pnl).toBe(100);
    expect(aapl.unrealized_pnl_percent).toBeCloseTo(10);
    expect(tsla.current_price).toBe(200); // no live price: falls back to the REST price
    expect(v.total).toBe(1000 + 1100 + 1000);
    expect(v.unrealizedPnl).toBe(100);
    expect(aapl.weight_percent).toBeCloseTo((1100 / 3100) * 100);
  });

  it("is just cash with no positions", () => {
    const v = valuePortfolio({ ...portfolio, positions: [] }, {});
    expect(v.total).toBe(1000);
    expect(v.positions).toEqual([]);
  });
});

describe("formatting", () => {
  it("signs percentages and money", () => {
    expect(formatPercent(1.5)).toBe("+1.50%");
    expect(formatPercent(-0.25)).toBe("−0.25%");
    expect(formatPercent(null)).toBe("—");
    expect(formatSignedUsd(-4)).toBe("−$4.00");
  });

  it("colors heatmap tiles by P&L", () => {
    expect(heatColor(0)).toBe("rgb(36, 48, 66)");
    expect(heatColor(10)).toBe("rgb(31, 138, 100)");
    expect(heatColor(-5)).toBe("rgb(184, 58, 52)");
  });
});
