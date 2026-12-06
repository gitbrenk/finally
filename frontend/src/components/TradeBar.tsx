"use client";

import { type FormEvent, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { formatQuantity, formatUsd } from "@/lib/format";

type Side = "buy" | "sell";
type Feedback = { ok: boolean; text: string };

/** Market orders: instant fill at the current price, no confirmation (PLAN.md §2). */
export function TradeBar({
  ticker: initialTicker,
  onTraded,
}: {
  ticker: string | null;
  onTraded: () => Promise<void>;
}) {
  const [ticker, setTicker] = useState(initialTicker ?? "");
  const [quantity, setQuantity] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  async function trade(side: Side) {
    const symbol = ticker.trim().toUpperCase();
    const qty = Number(quantity);
    if (!symbol || !Number.isFinite(qty) || qty <= 0) {
      setFeedback({ ok: false, text: "Enter a ticker and a quantity above 0." });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      const { trade: t } = await api.trade(symbol, qty, side);
      setFeedback({
        ok: true,
        text: `${side === "buy" ? "Bought" : "Sold"} ${formatQuantity(t.quantity)} ${t.ticker} at ${formatUsd(t.price)}`,
      });
      setQuantity("");
      await onTraded();
    } catch (e) {
      setFeedback({
        ok: false,
        text: e instanceof ApiError ? e.message : "Trade failed. Try again.",
      });
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const submitter = (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    void trade(submitter?.value === "sell" ? "sell" : "buy");
  }

  return (
    <form
      onSubmit={submit}
      aria-label="Trade"
      className="border-line bg-panel flex flex-wrap items-center gap-2 border-t px-4 py-2"
    >
      <label className="text-dim flex items-center gap-1.5 text-xs">
        Ticker
        <input
          data-testid="trade-ticker"
          value={ticker}
          onChange={(e) => setTicker(e.target.value)}
          autoComplete="off"
          spellCheck={false}
          className="border-line bg-ground text-ink w-24 rounded border px-2 py-1 font-mono text-sm uppercase"
        />
      </label>
      <label className="text-dim flex items-center gap-1.5 text-xs">
        Shares
        <input
          data-testid="trade-quantity"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          inputMode="decimal"
          type="number"
          min="0"
          step="any"
          placeholder="0"
          className="border-line bg-ground text-ink w-24 rounded border px-2 py-1 font-mono text-sm"
        />
      </label>
      <button
        type="submit"
        value="buy"
        disabled={busy}
        data-testid="trade-buy"
        className="bg-purple rounded px-4 py-1 text-sm font-medium text-white hover:brightness-125 disabled:opacity-50"
      >
        Buy
      </button>
      <button
        type="submit"
        value="sell"
        disabled={busy}
        data-testid="trade-sell"
        className="border-purple text-ink hover:bg-purple/25 rounded border px-4 py-1 text-sm font-medium disabled:opacity-50"
      >
        Sell
      </button>
      {feedback && (
        <p
          role="status"
          data-testid="trade-feedback"
          className={`text-sm ${feedback.ok ? "text-up" : "text-down"}`}
        >
          {feedback.text}
        </p>
      )}
    </form>
  );
}
