"use client";

import { type FormEvent, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { formatPercent, formatPrice, trendClass } from "@/lib/format";
import type { PriceMap, PriceUpdate, WatchlistEntry } from "@/lib/types";
import { usePriceStore } from "@/lib/usePrices";

import { Sparkline } from "./Sparkline";

export function Watchlist({
  entries,
  prices,
  selected,
  onSelect,
  onChanged,
}: {
  entries: WatchlistEntry[];
  prices: PriceMap;
  selected: string | null;
  onSelect: (ticker: string) => void;
  onChanged: () => Promise<void>;
}) {
  const store = usePriceStore();
  const [error, setError] = useState<string | null>(null);

  async function remove(ticker: string) {
    setError(null);
    try {
      await api.removeTicker(ticker);
      await onChanged();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : `Couldn't remove ${ticker}`);
    }
  }

  return (
    <aside className="border-line bg-panel flex w-80 shrink-0 flex-col border-r">
      <header className="flex items-baseline justify-between px-3 pt-2 pb-1.5">
        <h2 className="text-sm font-medium">Watchlist</h2>
        <span className="text-dim text-xs">Change since open</span>
      </header>
      <ul className="min-h-0 flex-1 overflow-x-hidden overflow-y-auto">
        {entries.map((entry) => (
          <WatchlistRow
            key={entry.ticker}
            entry={entry}
            live={prices[entry.ticker]}
            points={store.historyFor(entry.ticker)}
            selected={entry.ticker === selected}
            onSelect={onSelect}
            onRemove={remove}
          />
        ))}
        {entries.length === 0 && (
          <li className="text-dim px-3 py-6 text-sm">Add a ticker below to start watching it.</li>
        )}
      </ul>
      <AddTicker onAdded={onChanged} onError={setError} />
      {error && (
        <p role="alert" className="text-down px-3 pb-2 text-xs">
          {error}
        </p>
      )}
    </aside>
  );
}

function WatchlistRow({
  entry,
  live,
  points,
  selected,
  onSelect,
  onRemove,
}: {
  entry: WatchlistEntry;
  live: PriceUpdate | undefined;
  points: Parameters<typeof Sparkline>[0]["points"];
  selected: boolean;
  onSelect: (ticker: string) => void;
  onRemove: (ticker: string) => void;
}) {
  const price = live?.price ?? entry.price;
  const change = live?.session_change_percent ?? entry.session_change_percent;
  const flash = live && live.direction !== "flat" ? `flash-${live.direction}` : "";
  return (
    <li
      data-testid={`watchlist-row-${entry.ticker}`}
      className={`group relative flex items-center border-l-2 ${
        selected ? "border-accent bg-raised" : "hover:bg-raised/60 border-transparent"
      }`}
    >
      <button
        type="button"
        onClick={() => onSelect(entry.ticker)}
        aria-pressed={selected}
        className="grid flex-1 grid-cols-[3.5rem_1fr_4rem] items-center gap-2 py-1.5 pr-1 pl-2.5 text-left"
      >
        <span className="font-medium">{entry.ticker}</span>
        <span className="flex items-center justify-between gap-2">
          <Sparkline points={points} width={64} />
          <span className="relative rounded-sm px-1 font-mono text-sm">
            {/* Remounts on every tick so the fade restarts. */}
            {flash && (
              <span
                key={live!.timestamp}
                data-flash={live!.direction}
                className={`absolute inset-0 rounded-sm ${flash}`}
              />
            )}
            <span className="relative" data-testid={`price-${entry.ticker}`}>
              {formatPrice(price)}
            </span>
          </span>
        </span>
        <span className={`text-right font-mono text-xs ${trendClass(change)}`}>
          {formatPercent(change)}
        </span>
      </button>
      <button
        type="button"
        onClick={() => onRemove(entry.ticker)}
        aria-label={`Remove ${entry.ticker} from watchlist`}
        className="text-dim hover:text-down mr-1 rounded px-1.5 opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
      >
        ×
      </button>
    </li>
  );
}

function AddTicker({
  onAdded,
  onError,
}: {
  onAdded: () => Promise<void>;
  onError: (message: string | null) => void;
}) {
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const ticker = value.trim().toUpperCase();
    if (!ticker) return;
    setBusy(true);
    onError(null);
    try {
      await api.addTicker(ticker);
      setValue("");
      await onAdded();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : `Couldn't add ${ticker}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="border-line flex gap-1.5 border-t p-2">
      <label htmlFor="add-ticker" className="sr-only">
        Ticker to watch
      </label>
      <input
        id="add-ticker"
        data-testid="watchlist-input"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Add ticker, e.g. PYPL"
        autoComplete="off"
        spellCheck={false}
        className="border-line bg-ground placeholder:text-dim min-w-0 flex-1 rounded border px-2 py-1 font-mono text-sm uppercase placeholder:font-sans placeholder:normal-case"
      />
      <button
        type="submit"
        disabled={busy || !value.trim()}
        className="border-line hover:border-blue hover:text-blue rounded border px-2.5 text-sm disabled:opacity-40"
      >
        Add
      </button>
    </form>
  );
}
