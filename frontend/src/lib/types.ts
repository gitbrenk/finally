// Response shapes from PLAN.md §6 and §8, validated at the boundary with zod.
import { z } from "zod";

export const PriceUpdateSchema = z.object({
  ticker: z.string(),
  price: z.number(),
  previous_price: z.number(),
  timestamp: z.number(), // Unix seconds
  change: z.number(),
  change_percent: z.number(),
  direction: z.enum(["up", "down", "flat"]),
  session_open: z.number(),
  session_change_percent: z.number(),
});
export type PriceUpdate = z.infer<typeof PriceUpdateSchema>;

export const PriceEventSchema = z.record(z.string(), PriceUpdateSchema);
export type PriceMap = z.infer<typeof PriceEventSchema>;

export const PositionSchema = z.object({
  ticker: z.string(),
  quantity: z.number(),
  avg_cost: z.number(),
  current_price: z.number(),
  market_value: z.number(),
  unrealized_pnl: z.number(),
  unrealized_pnl_percent: z.number(),
  weight_percent: z.number(),
});
export type Position = z.infer<typeof PositionSchema>;

export const PortfolioSchema = z.object({
  cash_balance: z.number(),
  positions_value: z.number(),
  total_value: z.number(),
  unrealized_pnl: z.number(),
  positions: z.array(PositionSchema),
});
export type Portfolio = z.infer<typeof PortfolioSchema>;

export const TradeResponseSchema = z.object({
  trade: z.object({
    id: z.string(),
    ticker: z.string(),
    side: z.enum(["buy", "sell"]),
    quantity: z.number(),
    price: z.number(),
    executed_at: z.string(),
  }),
  portfolio: PortfolioSchema,
});
export type TradeResponse = z.infer<typeof TradeResponseSchema>;

export const HistorySchema = z.object({
  snapshots: z.array(z.object({ recorded_at: z.string(), total_value: z.number() })),
});
export type Snapshot = z.infer<typeof HistorySchema>["snapshots"][number];

export const WatchlistEntrySchema = z.object({
  ticker: z.string(),
  price: z.number().nullable(),
  session_change_percent: z.number().nullable(),
  added_at: z.string(),
});
export type WatchlistEntry = z.infer<typeof WatchlistEntrySchema>;

export const WatchlistSchema = z.object({ tickers: z.array(WatchlistEntrySchema) });

export const HealthSchema = z.object({
  status: z.string(),
  market_data: z.enum(["simulator", "massive", "massive_eod"]),
});
export type MarketDataMode = z.infer<typeof HealthSchema>["market_data"];

export const TradeResultSchema = z.object({
  ticker: z.string(),
  side: z.enum(["buy", "sell"]),
  quantity: z.number(),
  status: z.enum(["executed", "failed"]),
  price: z.number().optional(),
  error: z.string().optional(),
});
export type TradeResult = z.infer<typeof TradeResultSchema>;

export const WatchlistChangeSchema = z.object({
  ticker: z.string(),
  action: z.enum(["add", "remove"]),
  status: z.enum(["applied", "failed"]),
  error: z.string().optional(),
});
export type WatchlistChange = z.infer<typeof WatchlistChangeSchema>;

export const ChatResponseSchema = z.object({
  id: z.string(),
  message: z.string(),
  actions: z.object({
    trades: z.array(TradeResultSchema),
    watchlist_changes: z.array(WatchlistChangeSchema),
  }),
  created_at: z.string(),
});
export type ChatResponse = z.infer<typeof ChatResponseSchema>;

export const ErrorSchema = z.object({
  error: z.object({ code: z.string(), message: z.string() }),
});
