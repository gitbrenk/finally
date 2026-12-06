// Live prices from SSE (PLAN.md §6) plus per-ticker history accumulated since
// page load. React reads it through useSyncExternalStore (see usePrices.ts).
import { PriceEventSchema, type PriceMap } from "./types";

export type ConnectionStatus = "connected" | "reconnecting" | "disconnected";
export type PricePoint = { time: number; value: number }; // time: Unix seconds (integer)

export const HISTORY_CAP = 1000;

type Snapshot = {
  prices: PriceMap;
  status: ConnectionStatus;
  version: number; // bumps on every price event; history is read alongside it
};

export class PriceStore {
  private snapshot: Snapshot = { prices: {}, status: "reconnecting", version: 0 };
  private history = new Map<string, PricePoint[]>();
  private listeners = new Set<() => void>();

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): Snapshot => this.snapshot;

  historyFor(ticker: string): readonly PricePoint[] {
    return this.history.get(ticker) ?? [];
  }

  setStatus(status: ConnectionStatus): void {
    if (status === this.snapshot.status) return;
    this.snapshot = { ...this.snapshot, status };
    this.emit();
  }

  /** Apply one SSE event. Each event is the complete state: replace, don't merge. */
  applyEvent(raw: string): void {
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch {
      return;
    }
    const result = PriceEventSchema.safeParse(parsed);
    if (!result.success) return;
    const prices = result.data;
    for (const [ticker, update] of Object.entries(prices)) {
      this.record(ticker, Math.floor(update.timestamp), update.price);
    }
    this.snapshot = { ...this.snapshot, prices, version: this.snapshot.version + 1 };
    this.emit();
  }

  // One point per second: charts need strictly increasing times.
  private record(ticker: string, time: number, value: number): void {
    const points = this.history.get(ticker) ?? [];
    const last = points.at(-1);
    if (last && time <= last.time) {
      if (last.value === value) return;
      points[points.length - 1] = { time: last.time, value };
    } else {
      points.push({ time, value });
      if (points.length > HISTORY_CAP) points.splice(0, points.length - HISTORY_CAP);
    }
    // New array so memoized consumers see a change.
    this.history.set(ticker, [...points]);
  }

  private emit(): void {
    for (const listener of this.listeners) listener();
  }
}

/** Connect a store to the SSE endpoint. Returns a disconnect function. */
export function connectPriceStream(store: PriceStore, url = "/api/stream/prices"): () => void {
  const source = new EventSource(url);
  const sync = () =>
    store.setStatus(
      source.readyState === EventSource.OPEN
        ? "connected"
        : source.readyState === EventSource.CONNECTING
          ? "reconnecting"
          : "disconnected",
    );
  source.onopen = sync;
  source.onerror = sync;
  source.onmessage = (event: MessageEvent<string>) => {
    store.applyEvent(event.data);
    sync();
  };
  sync();
  return () => source.close();
}
