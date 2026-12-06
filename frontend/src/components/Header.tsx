import { formatSignedUsd, formatUsd, trendClass } from "@/lib/format";
import type { ConnectionStatus } from "@/lib/priceStore";
import type { MarketDataMode } from "@/lib/types";
import type { LiveValuation } from "@/lib/valuation";

const SOURCE_LABEL: Record<MarketDataMode, string> = {
  simulator: "Simulated prices",
  massive: "Live prices",
  massive_eod: "Simulated from last close",
};

const STATUS: Record<ConnectionStatus, { label: string; dot: string }> = {
  connected: { label: "Connected", dot: "bg-up" },
  reconnecting: { label: "Reconnecting", dot: "bg-accent pulse-dot" },
  disconnected: { label: "Disconnected", dot: "bg-down" },
};

export function Header({
  mode,
  valuation,
  status,
}: {
  mode: MarketDataMode | null;
  valuation: LiveValuation | null;
  status: ConnectionStatus;
}) {
  return (
    <header className="border-line bg-panel flex h-12 shrink-0 items-center gap-6 border-b px-4">
      <h1 className="text-lg font-semibold tracking-tight">
        Fin<span className="text-accent">Ally</span>
      </h1>
      <dl className="flex items-baseline gap-6 font-mono text-sm">
        <Figure
          label="Total value"
          testId="total-value"
          value={valuation ? formatUsd(valuation.total) : "—"}
          strong
        />
        <Figure
          label="Cash"
          testId="cash-balance"
          value={valuation ? formatUsd(valuation.cash) : "—"}
        />
        {valuation && (
          <div className="hidden items-baseline gap-2 lg:flex">
            <dt className="text-dim font-sans text-xs">Unrealized P&amp;L</dt>
            <dd className={trendClass(valuation.unrealizedPnl)}>
              {formatSignedUsd(valuation.unrealizedPnl)}
            </dd>
          </div>
        )}
      </dl>
      <div className="text-dim ml-auto flex items-center gap-4 text-xs">
        {mode && <span>{SOURCE_LABEL[mode]}</span>}
        <span className="flex items-center gap-1.5">
          <span
            data-testid="connection-status"
            data-status={status}
            className={`inline-block size-2 rounded-full ${STATUS[status].dot}`}
            aria-hidden
          />
          {STATUS[status].label}
        </span>
      </div>
    </header>
  );
}

function Figure({
  label,
  value,
  testId,
  strong = false,
}: {
  label: string;
  value: string;
  testId: string;
  strong?: boolean;
}) {
  return (
    <div className="flex items-baseline gap-2">
      <dt className="text-dim font-sans text-xs">{label}</dt>
      <dd data-testid={testId} className={strong ? "text-ink text-base" : "text-ink"}>
        {value}
      </dd>
    </div>
  );
}
