import { describe, expect, it } from "vitest";

import { HISTORY_CAP, PriceStore } from "./priceStore";

const tick = (ticker: string, price: number, timestamp: number, direction = "up") => ({
  ticker,
  price,
  previous_price: price - 1,
  timestamp,
  change: 1,
  change_percent: 0.5,
  direction,
  session_open: 100,
  session_change_percent: (price / 100 - 1) * 100,
});

const event = (...ticks: ReturnType<typeof tick>[]) =>
  JSON.stringify(Object.fromEntries(ticks.map((t) => [t.ticker, t])));

describe("PriceStore", () => {
  it("replaces the price map with each event instead of merging", () => {
    const store = new PriceStore();
    store.applyEvent(event(tick("AAPL", 190, 1), tick("MSFT", 410, 1)));
    store.applyEvent(event(tick("AAPL", 191, 2)));
    expect(Object.keys(store.getSnapshot().prices)).toEqual(["AAPL"]);
    store.applyEvent("{}");
    expect(store.getSnapshot().prices).toEqual({});
  });

  it("keeps one history point per second, updating the last one", () => {
    const store = new PriceStore();
    store.applyEvent(event(tick("AAPL", 190, 10.1)));
    store.applyEvent(event(tick("AAPL", 190.5, 10.6)));
    store.applyEvent(event(tick("AAPL", 191, 11.2)));
    expect(store.historyFor("AAPL")).toEqual([
      { time: 10, value: 190.5 },
      { time: 11, value: 191 },
    ]);
  });

  it("caps the history buffer", () => {
    const store = new PriceStore();
    for (let i = 0; i < HISTORY_CAP + 5; i++) store.applyEvent(event(tick("AAPL", 100 + i, i)));
    const history = store.historyFor("AAPL");
    expect(history).toHaveLength(HISTORY_CAP);
    expect(history[0].time).toBe(5);
  });

  it("ignores malformed events and notifies subscribers on valid ones", () => {
    const store = new PriceStore();
    let calls = 0;
    store.subscribe(() => calls++);
    store.applyEvent("not json");
    store.applyEvent('{"AAPL": {"price": "x"}}');
    expect(calls).toBe(0);
    store.applyEvent(event(tick("AAPL", 190, 1)));
    expect(calls).toBe(1);
    expect(store.getSnapshot().version).toBe(1);
  });

  it("only notifies on a real status change", () => {
    const store = new PriceStore();
    let calls = 0;
    store.subscribe(() => calls++);
    store.setStatus("reconnecting"); // initial value
    store.setStatus("connected");
    expect(calls).toBe(1);
    expect(store.getSnapshot().status).toBe("connected");
  });
});
