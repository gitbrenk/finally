"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "@/lib/api";
import { connectPriceStream, PriceStore } from "@/lib/priceStore";
import type { MarketDataMode, Portfolio, Snapshot, WatchlistEntry } from "@/lib/types";
import { PriceStoreContext, usePrices } from "@/lib/usePrices";
import { valuePortfolio } from "@/lib/valuation";

import { ChatPanel } from "./ChatPanel";
import { Header } from "./Header";
import { Heatmap } from "./Heatmap";
import { Panel } from "./Panel";
import { PnlChart } from "./PnlChart";
import { PositionsTable } from "./PositionsTable";
import { PriceChart } from "./PriceChart";
import { TradeBar } from "./TradeBar";
import { Watchlist } from "./Watchlist";

const HISTORY_REFRESH_MS = 30_000;

export function Workstation() {
  const [store] = useState(() => new PriceStore());
  useEffect(() => connectPriceStream(store), [store]);
  return (
    <PriceStoreContext value={store}>
      <Terminal />
    </PriceStoreContext>
  );
}

function Terminal() {
  const { prices, status } = usePrices();
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [watchlist, setWatchlist] = useState<WatchlistEntry[]>([]);
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [mode, setMode] = useState<MarketDataMode | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshPortfolio = useCallback(async () => {
    const [p, h] = await Promise.all([api.portfolio(), api.history()]);
    setPortfolio(p);
    setSnapshots(h.snapshots);
  }, []);

  const refreshWatchlist = useCallback(async () => {
    setWatchlist((await api.watchlist()).tickers);
  }, []);

  // Load everything on mount, then every 30 s (new snapshots; also recovers
  // if the backend was down at first load).
  useEffect(() => {
    let cancelled = false;
    const load = () =>
      Promise.all([api.portfolio(), api.history(), api.watchlist(), api.health()])
        .then(([p, h, w, health]) => {
          if (cancelled) return;
          setPortfolio(p);
          setSnapshots(h.snapshots);
          setWatchlist(w.tickers);
          setMode(health.market_data);
          setLoadError(null);
        })
        .catch((e: unknown) => {
          if (!cancelled) setLoadError(e instanceof Error ? e.message : String(e));
        });
    void load();
    const timer = setInterval(load, HISTORY_REFRESH_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  // Default the chart to the first watched ticker until the user picks one.
  const activeTicker = selected ?? watchlist[0]?.ticker ?? null;

  const valuation = useMemo(
    () => (portfolio ? valuePortfolio(portfolio, prices) : null),
    [portfolio, prices],
  );

  const afterChat = useCallback(
    async (changedTrades: boolean, changedWatchlist: boolean) => {
      await Promise.all([
        changedTrades ? refreshPortfolio() : null,
        changedWatchlist ? refreshWatchlist() : null,
      ]);
    },
    [refreshPortfolio, refreshWatchlist],
  );

  return (
    <div className="flex h-screen min-h-0 flex-col">
      <Header mode={mode} valuation={valuation} status={status} />
      {loadError && (
        <p
          role="alert"
          className="border-down/40 bg-down/10 text-down border-b px-4 py-1.5 text-sm"
        >
          {loadError}
        </p>
      )}
      <div className="flex min-h-0 flex-1">
        <Watchlist
          entries={watchlist}
          prices={prices}
          selected={activeTicker}
          onSelect={setSelected}
          onChanged={refreshWatchlist}
        />
        <main className="bg-line grid min-h-0 min-w-0 flex-1 grid-rows-[minmax(300px,1.15fr)_minmax(220px,1fr)_minmax(160px,0.8fr)] gap-px overflow-y-auto">
          <section className="bg-ground flex min-h-0 flex-col">
            <PriceChart
              ticker={activeTicker}
              price={activeTicker ? prices[activeTicker] : undefined}
            />
            <TradeBar
              key={activeTicker ?? "none"}
              ticker={activeTicker}
              onTraded={refreshPortfolio}
            />
          </section>
          <div className="grid min-h-0 grid-cols-1 gap-px md:grid-cols-2">
            <Panel title="Holdings by weight" hint="Size is weight, color is P&L">
              <Heatmap positions={valuation?.positions ?? []} onSelect={setSelected} />
            </Panel>
            <Panel title="Portfolio value" hint="Since first launch">
              <PnlChart snapshots={snapshots} liveTotal={valuation?.total ?? null} />
            </Panel>
          </div>
          <Panel title="Positions">
            <PositionsTable positions={valuation?.positions ?? []} onSelect={setSelected} />
          </Panel>
        </main>
        <ChatPanel onActions={afterChat} />
      </div>
    </div>
  );
}
