"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { formatQuantity, formatUsd } from "@/lib/format";
import type { ChatResponse, TradeResult, WatchlistChange } from "@/lib/types";

type Message =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; text: string; actions: ChatResponse["actions"] }
  | { id: string; role: "error"; text: string; retry: string };

const ERROR_TEXT: Record<string, string> = {
  insufficient_cash: "not enough cash",
  insufficient_shares: "not enough shares",
  no_price: "no price yet",
  invalid_quantity: "invalid quantity",
  invalid_ticker: "invalid ticker",
  already_exists: "already watched",
  not_found: "not on the watchlist",
};

let nextId = 0;
const localId = () => `local-${++nextId}`;

export function ChatPanel({
  onActions,
}: {
  onActions: (changedTrades: boolean, changedWatchlist: boolean) => Promise<void>;
}) {
  const [open, setOpen] = useState(true);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: "end" });
  }, [messages, pending]);

  async function send(text: string, retrying = false) {
    if (!text.trim() || pending) return;
    setPending(true);
    setMessages((m) => [
      ...(retrying ? m.filter((x) => !(x.role === "error" && x.retry === text)) : m),
      ...(retrying ? [] : [{ id: localId(), role: "user" as const, text }]),
    ]);
    try {
      const reply = await api.chat(text);
      setMessages((m) => [
        ...m,
        { id: reply.id, role: "assistant", text: reply.message, actions: reply.actions },
      ]);
      const traded = reply.actions.trades.some((t) => t.status === "executed");
      const watched = reply.actions.watchlist_changes.some((c) => c.status === "applied");
      if (traded || watched) await onActions(traded, watched);
    } catch (e) {
      const reason = e instanceof ApiError ? e.message : "Something went wrong";
      setMessages((m) => [...m, { id: localId(), role: "error", text: `${reason}.`, retry: text }]);
    } finally {
      setPending(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text) return;
    setDraft("");
    void send(text);
  }

  if (!open) {
    return (
      <aside className="border-line bg-panel flex w-10 shrink-0 flex-col items-center border-l py-3">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open AI chat"
          className="text-dim hover:text-ink rounded px-1 py-2 text-sm [writing-mode:vertical-rl]"
        >
          AI chat
        </button>
      </aside>
    );
  }

  return (
    <aside
      className="border-line bg-panel flex w-[22rem] shrink-0 flex-col border-l"
      aria-label="AI chat"
    >
      <header className="flex items-baseline justify-between px-3 pt-2 pb-1.5">
        <h2 className="text-sm font-medium">FinAlly assistant</h2>
        <button
          type="button"
          onClick={() => setOpen(false)}
          aria-label="Collapse AI chat"
          className="text-dim hover:text-ink rounded px-1"
        >
          ⟩
        </button>
      </header>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-3 py-2" aria-live="polite">
        {messages.length === 0 && (
          <div className="text-dim space-y-2 text-sm">
            <p>Ask about your portfolio, or tell me what to trade.</p>
            <ul className="space-y-1">
              {["How concentrated is my portfolio?", "Buy 5 NVDA", "Add PYPL to my watchlist"].map(
                (q) => (
                  <li key={q}>
                    <button
                      type="button"
                      onClick={() => void send(q)}
                      className="text-blue hover:underline"
                    >
                      {q}
                    </button>
                  </li>
                ),
              )}
            </ul>
          </div>
        )}
        {messages.map((m) => (
          <ChatMessage
            key={m.id}
            message={m}
            onRetry={(t) => void send(t, true)}
            disabled={pending}
          />
        ))}
        {pending && (
          <p className="text-dim flex items-center gap-2 text-sm" data-testid="chat-loading">
            <span className="pulse-dot bg-accent inline-block size-1.5 rounded-full" />
            Thinking…
          </p>
        )}
        <div ref={bottom} />
      </div>
      <form onSubmit={submit} className="border-line flex gap-1.5 border-t p-2">
        <label htmlFor="chat-input" className="sr-only">
          Message the assistant
        </label>
        <textarea
          id="chat-input"
          data-testid="chat-input"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
          rows={2}
          maxLength={4000}
          placeholder="Message FinAlly"
          className="border-line bg-ground placeholder:text-dim min-w-0 flex-1 resize-none rounded border px-2 py-1.5 text-sm"
        />
        <button
          type="submit"
          disabled={pending || !draft.trim()}
          data-testid="chat-send"
          className="bg-purple self-end rounded px-3 py-1.5 text-sm font-medium text-white hover:brightness-125 disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </aside>
  );
}

function ChatMessage({
  message,
  onRetry,
  disabled,
}: {
  message: Message;
  onRetry: (text: string) => void;
  disabled: boolean;
}) {
  if (message.role === "user") {
    return (
      <div
        data-testid="chat-message"
        data-role="user"
        className="bg-raised ml-8 rounded px-2.5 py-1.5 text-sm whitespace-pre-wrap"
      >
        {message.text}
      </div>
    );
  }
  if (message.role === "error") {
    return (
      <div
        data-testid="chat-message"
        data-role="error"
        role="alert"
        className="border-down/40 text-down rounded border px-2.5 py-1.5 text-sm"
      >
        <p>{message.text}</p>
        <button
          type="button"
          disabled={disabled}
          onClick={() => onRetry(message.retry)}
          className="text-ink mt-1 text-xs underline disabled:opacity-50"
        >
          Retry
        </button>
      </div>
    );
  }
  const { trades, watchlist_changes } = message.actions;
  return (
    <div data-testid="chat-message" data-role="assistant" className="mr-4 text-sm">
      <p className="whitespace-pre-wrap">{message.text}</p>
      {(trades.length > 0 || watchlist_changes.length > 0) && (
        <ul
          className="border-line mt-1.5 space-y-0.5 border-l-2 pl-2 font-mono text-xs"
          data-testid="chat-actions"
        >
          {watchlist_changes.map((c, i) => (
            <ActionLine key={`w${i}`} ok={c.status === "applied"} text={describeChange(c)} />
          ))}
          {trades.map((t, i) => (
            <ActionLine key={`t${i}`} ok={t.status === "executed"} text={describeTrade(t)} />
          ))}
        </ul>
      )}
    </div>
  );
}

function ActionLine({ ok, text }: { ok: boolean; text: string }) {
  return (
    <li className={ok ? "text-up" : "text-down"}>
      <span aria-hidden>{ok ? "✓ " : "✕ "}</span>
      {text}
    </li>
  );
}

export function describeTrade(t: TradeResult): string {
  const qty = formatQuantity(t.quantity);
  if (t.status === "executed") {
    return `${t.side === "buy" ? "Bought" : "Sold"} ${qty} ${t.ticker} at ${formatUsd(t.price ?? 0)}`;
  }
  return `${t.side === "buy" ? "Buy" : "Sell"} ${qty} ${t.ticker} failed: ${ERROR_TEXT[t.error ?? ""] ?? t.error}`;
}

export function describeChange(c: WatchlistChange): string {
  const verb = c.action === "add" ? "Added" : "Removed";
  if (c.status === "applied")
    return `${verb} ${c.ticker} ${c.action === "add" ? "to" : "from"} watchlist`;
  return `${c.action === "add" ? "Add" : "Remove"} ${c.ticker} failed: ${ERROR_TEXT[c.error ?? ""] ?? c.error}`;
}
