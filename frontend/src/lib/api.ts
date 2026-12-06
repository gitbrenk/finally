// Same-origin REST client for the FastAPI backend (PLAN.md §8).
import { z } from "zod";

import {
  ChatResponseSchema,
  ErrorSchema,
  HealthSchema,
  HistorySchema,
  PortfolioSchema,
  TradeResponseSchema,
  WatchlistEntrySchema,
  WatchlistSchema,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: init?.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new ApiError("network_error", "Can't reach the server. Check that it's running.", 0);
  }
  const body: unknown = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const parsed = ErrorSchema.safeParse(body);
    if (parsed.success) {
      throw new ApiError(parsed.data.error.code, parsed.data.error.message, res.status);
    }
    throw new ApiError("http_error", `Request failed (${res.status})`, res.status);
  }
  return schema.parse(body);
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  portfolio: () => request("/api/portfolio", PortfolioSchema),
  history: () => request("/api/portfolio/history", HistorySchema),
  trade: (ticker: string, quantity: number, side: "buy" | "sell") =>
    request("/api/portfolio/trade", TradeResponseSchema, post({ ticker, quantity, side })),
  watchlist: () => request("/api/watchlist", WatchlistSchema),
  addTicker: (ticker: string) => request("/api/watchlist", WatchlistEntrySchema, post({ ticker })),
  removeTicker: async (ticker: string) => {
    await request(`/api/watchlist/${encodeURIComponent(ticker)}`, z.null(), {
      method: "DELETE",
    });
  },
  chat: (message: string) => request("/api/chat", ChatResponseSchema, post({ message })),
  health: () => request("/api/health", HealthSchema),
};
