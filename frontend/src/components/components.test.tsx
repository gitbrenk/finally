import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PriceStore } from "@/lib/priceStore";
import type { Position, WatchlistEntry } from "@/lib/types";
import { PriceStoreContext } from "@/lib/usePrices";

import { ChatPanel } from "./ChatPanel";
import { Header } from "./Header";
import { PositionsTable } from "./PositionsTable";
import { TradeBar } from "./TradeBar";
import { Watchlist } from "./Watchlist";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function mockFetch(...responses: Response[]) {
  const fn = vi.fn<typeof fetch>(async () => responses.shift()!);
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

const tick = (ticker: string, price: number, timestamp: number, direction: "up" | "down") => ({
  ticker,
  price,
  previous_price: price,
  timestamp,
  change: 0,
  change_percent: 0,
  direction,
  session_open: 100,
  session_change_percent: price - 100,
});

describe("Watchlist", () => {
  const entries: WatchlistEntry[] = [
    { ticker: "AAPL", price: 100, session_change_percent: 0, added_at: "" },
    { ticker: "NFLX", price: null, session_change_percent: null, added_at: "" },
  ];

  function renderWatchlist(store: PriceStore) {
    const ui = () => (
      <PriceStoreContext value={store}>
        <Watchlist
          entries={entries}
          prices={store.getSnapshot().prices}
          selected="AAPL"
          onSelect={() => {}}
          onChanged={async () => {}}
        />
      </PriceStoreContext>
    );
    const result = render(ui());
    return { ...result, update: () => result.rerender(ui()) };
  }

  it("shows a dash for tickers with no price yet", () => {
    renderWatchlist(new PriceStore());
    expect(screen.getByTestId("price-NFLX").textContent).toBe("—");
    expect(screen.getByTestId("price-AAPL").textContent).toBe("100.00");
  });

  it("flashes green on an uptick and red on a downtick, restarting per tick", () => {
    const store = new PriceStore();
    const { update } = renderWatchlist(store);
    const row = screen.getByTestId("watchlist-row-AAPL");

    store.applyEvent(JSON.stringify({ AAPL: tick("AAPL", 101.5, 1, "up") }));
    update();
    const up = row.querySelector("[data-flash]")!;
    expect(up.className).toContain("flash-up");
    expect(screen.getByTestId("price-AAPL").textContent).toBe("101.50");
    expect(within(row).getByText("+1.50%")).toBeTruthy();

    store.applyEvent(JSON.stringify({ AAPL: tick("AAPL", 99, 2, "down") }));
    update();
    const down = row.querySelector("[data-flash]")!;
    expect(down.className).toContain("flash-down");
    expect(down).not.toBe(up); // remounted, so the CSS animation restarts
  });

  it("adds a ticker through the API", async () => {
    const fetchMock = mockFetch(
      json({ ticker: "PYPL", price: 60, session_change_percent: 0, added_at: "" }, 201),
    );
    const onChanged = vi.fn(async () => {});
    render(
      <PriceStoreContext value={new PriceStore()}>
        <Watchlist
          entries={entries}
          prices={{}}
          selected={null}
          onSelect={() => {}}
          onChanged={onChanged}
        />
      </PriceStoreContext>,
    );
    await userEvent.type(screen.getByTestId("watchlist-input"), "pypl");
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/watchlist",
      expect.objectContaining({ method: "POST", body: '{"ticker":"PYPL"}' }),
    );
    expect(onChanged).toHaveBeenCalled();
  });

  it("shows the server's error when removing fails", async () => {
    mockFetch(json({ error: { code: "not_found", message: "NFLX is not on the watchlist" } }, 404));
    renderWatchlist(new PriceStore());
    await userEvent.click(screen.getByLabelText("Remove NFLX from watchlist"));
    expect((await screen.findByRole("alert")).textContent).toBe("NFLX is not on the watchlist");
  });
});

describe("Header", () => {
  it("shows totals, data source and connection state", () => {
    render(
      <Header
        mode="massive_eod"
        status="reconnecting"
        valuation={{
          cash: 8000,
          positionsValue: 2100,
          total: 10100,
          unrealizedPnl: 100,
          positions: [],
        }}
      />,
    );
    expect(screen.getByTestId("total-value").textContent).toBe("$10,100.00");
    expect(screen.getByTestId("cash-balance").textContent).toBe("$8,000.00");
    expect(screen.getByText("Simulated from last close")).toBeTruthy();
    expect(screen.getByTestId("connection-status").dataset.status).toBe("reconnecting");
  });
});

describe("PositionsTable", () => {
  it("renders one row per position with P&L", () => {
    const position: Position = {
      ticker: "AAPL",
      quantity: 2.5,
      avg_cost: 100,
      current_price: 110,
      market_value: 275,
      unrealized_pnl: 25,
      unrealized_pnl_percent: 10,
      weight_percent: 2.7,
    };
    render(<PositionsTable positions={[position]} onSelect={() => {}} />);
    const row = screen.getByTestId("position-row-AAPL");
    expect(within(row).getByText("2.5")).toBeTruthy();
    expect(within(row).getByText("+$25.00")).toBeTruthy();
    expect(within(row).getByText("+10.00%")).toBeTruthy();
  });

  it("invites a first trade when empty", () => {
    render(<PositionsTable positions={[]} onSelect={() => {}} />);
    expect(screen.getByText(/no open positions/)).toBeTruthy();
  });
});

describe("TradeBar", () => {
  it("sells at market and reports the fill", async () => {
    const fetchMock = mockFetch(
      json({
        trade: {
          id: "t",
          ticker: "AAPL",
          side: "sell",
          quantity: 3,
          price: 190.5,
          executed_at: "",
        },
        portfolio: {
          cash_balance: 0,
          positions_value: 0,
          total_value: 0,
          unrealized_pnl: 0,
          positions: [],
        },
      }),
    );
    const onTraded = vi.fn(async () => {});
    render(<TradeBar ticker="AAPL" onTraded={onTraded} />);
    await userEvent.type(screen.getByTestId("trade-quantity"), "3");
    await userEvent.click(screen.getByTestId("trade-sell"));
    expect(fetchMock.mock.calls[0][1]).toMatchObject({
      body: '{"ticker":"AAPL","quantity":3,"side":"sell"}',
    });
    expect(screen.getByTestId("trade-feedback").textContent).toBe("Sold 3 AAPL at $190.50");
    expect(onTraded).toHaveBeenCalled();
  });

  it("shows insufficient cash from the server", async () => {
    mockFetch(
      json(
        { error: { code: "insufficient_cash", message: "Need $1,905.20, have $1,200.00" } },
        400,
      ),
    );
    render(<TradeBar ticker="AAPL" onTraded={async () => {}} />);
    await userEvent.type(screen.getByTestId("trade-quantity"), "10");
    await userEvent.click(screen.getByTestId("trade-buy"));
    expect(screen.getByTestId("trade-feedback").textContent).toBe("Need $1,905.20, have $1,200.00");
  });

  it("validates the quantity before calling the API", async () => {
    const fetchMock = mockFetch();
    render(<TradeBar ticker="AAPL" onTraded={async () => {}} />);
    await userEvent.click(screen.getByTestId("trade-buy"));
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByTestId("trade-feedback").textContent).toMatch(/quantity above 0/);
  });
});

describe("ChatPanel", () => {
  it("shows a loading state, then the reply with inline actions", async () => {
    let resolve!: (r: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>((r) => (resolve = r))),
    );
    const onActions = vi.fn(async () => {});
    render(<ChatPanel onActions={onActions} />);

    await userEvent.type(screen.getByTestId("chat-input"), "buy 1 AAPL{Enter}");
    expect(screen.getByTestId("chat-loading")).toBeTruthy();

    await act(async () =>
      resolve(
        json({
          id: "m1",
          message: "Buying 1 AAPL.",
          actions: {
            trades: [
              { ticker: "AAPL", side: "buy", quantity: 1, status: "executed", price: 190.5 },
              {
                ticker: "TSLA",
                side: "buy",
                quantity: 500,
                status: "failed",
                error: "insufficient_cash",
              },
            ],
            watchlist_changes: [],
          },
          created_at: "",
        }),
      ),
    );
    const messages = await screen.findAllByTestId("chat-message");
    expect(messages.map((m) => m.dataset.role)).toEqual(["user", "assistant"]);
    expect(within(messages[1]).getByText("Bought 1 AAPL at $190.50")).toBeTruthy();
    expect(within(messages[1]).getByText("Buy 500 TSLA failed: not enough cash")).toBeTruthy();
    expect(screen.queryByTestId("chat-loading")).toBeNull();
    expect(onActions).toHaveBeenCalledWith(true, false);
  });

  it("shows an inline error with retry on llm_error", async () => {
    const fetchMock = mockFetch(
      json({ error: { code: "llm_error", message: "Mock LLM failure" } }, 502),
      json({
        id: "m2",
        message: "Mock response",
        actions: { trades: [], watchlist_changes: [] },
        created_at: "",
      }),
    );
    render(<ChatPanel onActions={async () => {}} />);
    await userEvent.type(screen.getByTestId("chat-input"), "fail{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Mock LLM failure.");

    await userEvent.click(within(alert).getByRole("button", { name: "Retry" }));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    const roles = (await screen.findAllByTestId("chat-message")).map((m) => m.dataset.role);
    expect(roles).toEqual(["user", "assistant"]); // error replaced, user message not duplicated
  });
});
