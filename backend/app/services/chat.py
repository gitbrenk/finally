"""AI chat: LLM call (or mock), auto-execution of actions, history (PLAN.md §9)."""

from __future__ import annotations

import json
import logging
import re
from typing import Literal

import litellm
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.db import DEFAULT_USER, Database, new_id, now_iso
from app.errors import AppError
from app.market import MarketDataSource, PriceCache

from . import portfolio, watchlist

logger = logging.getLogger(__name__)

EXTRA_BODY = {"provider": {"order": ["cerebras"]}}
LLM_TIMEOUT = 30  # seconds
HISTORY_LIMIT = 20

SYSTEM_PROMPT = """You are FinAlly, an AI trading assistant inside a simulated trading \
workstation (virtual money, market orders only, instant fills at the current price).

You can:
- Analyze the user's portfolio composition, risk concentration and P&L
- Suggest trades with brief reasoning
- Execute trades when the user asks or agrees, via "trades"
- Manage the watchlist proactively, via "watchlist_changes"

Be concise and data-driven, and base every number on the portfolio data below. \
Only include trades the user asked for or agreed to. Watchlist changes are applied \
before trades, so you can add a ticker and buy it in one reply. Always respond with \
JSON matching the required schema. "trades" and "watchlist_changes" must be empty \
arrays [] unless you are making a real change: never add placeholder entries."""


# --- Structured output schema --------------------------------------------------
# Every property is required (no defaults) because strict structured-output modes
# require it. quantity > 0 is enforced at execution time (invalid_quantity) so one
# bad trade fails on its own instead of failing the whole response.


class TradeAction(BaseModel):
    ticker: str
    side: Literal["buy", "sell"]
    quantity: float


class WatchlistAction(BaseModel):
    ticker: str
    action: Literal["add", "remove"]


class LLMResponse(BaseModel):
    message: str
    trades: list[TradeAction]
    watchlist_changes: list[WatchlistAction]


# --- Mock mode -------------------------------------------------------------------

_NUM = r"(\d+(?:\.\d+)?)"
_TICKER = r"([A-Za-z][A-Za-z0-9.]*)"
_MOCK_RULES = [
    (re.compile(rf"^\s*(buy|sell)\s+{_NUM}\s+{_TICKER}\s*$", re.I), "trade"),
    (re.compile(rf"^\s*(?:add|watch)\s+{_TICKER}\s*$", re.I), "add"),
    (re.compile(rf"^\s*remove\s+{_TICKER}\s*$", re.I), "remove"),
]


def mock_response(message: str) -> LLMResponse:
    """Deterministic responses for LLM_MOCK=true (PLAN.md §9 table)."""
    if message.strip().lower() == "fail":
        raise AppError("llm_error", "Mock LLM failure")
    for pattern, kind in _MOCK_RULES:
        m = pattern.match(message)
        if not m:
            continue
        if kind == "trade":
            side, qty, ticker = m.group(1).lower(), m.group(2), m.group(3).upper()
            verb = "Buying" if side == "buy" else "Selling"
            return LLMResponse(
                message=f"{verb} {qty} {ticker}.",
                trades=[TradeAction(ticker=ticker, side=side, quantity=float(qty))],
                watchlist_changes=[],
            )
        ticker = m.group(1).upper()
        text = (
            f"Adding {ticker} to your watchlist."
            if kind == "add"
            else f"Removing {ticker} from your watchlist."
        )
        return LLMResponse(
            message=text,
            trades=[],
            watchlist_changes=[WatchlistAction(ticker=ticker, action=kind)],
        )
    return LLMResponse(
        message="Mock response: I received your message.", trades=[], watchlist_changes=[]
    )


# --- Real LLM --------------------------------------------------------------------


async def call_llm(messages: list[dict], settings: Settings) -> LLMResponse:
    """Structured-output call via LiteLLM → OpenRouter (Cerebras).

    Retries once if the output fails schema validation; any provider error,
    timeout or second invalid output raises `llm_error`.
    """
    if not settings.openrouter_api_key.strip():
        raise AppError("llm_error", "OPENROUTER_API_KEY not set")
    for attempt in (1, 2):
        try:
            response = await litellm.acompletion(
                model=settings.llm_model,
                messages=messages,
                response_format=LLMResponse,
                reasoning_effort="low",
                extra_body=EXTRA_BODY,
                api_key=settings.openrouter_api_key,
                timeout=LLM_TIMEOUT,
            )
        except Exception as e:
            logger.error("LLM call failed: %s", e)
            raise AppError("llm_error", "The AI assistant is unavailable, please retry") from e
        content = response.choices[0].message.content or ""
        try:
            return LLMResponse.model_validate_json(content)
        except ValidationError as e:
            logger.warning("LLM output failed validation (attempt %d): %s", attempt, e)
    raise AppError("llm_error", "The AI assistant returned an invalid response, please retry")


# --- Chat flow -------------------------------------------------------------------


def _context(db: Database, cache: PriceCache, user_id: str) -> str:
    data = {
        "portfolio": portfolio.get_portfolio(db, cache, user_id),
        "watchlist": [
            {k: v for k, v in e.items() if k != "added_at"}
            for e in watchlist.list_watchlist(db, cache, user_id)
        ],
    }
    return "Current portfolio and watchlist (prices in USD, *_percent are percentages):\n" + (
        json.dumps(data)
    )


def _history(db: Database, user_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM chat_messages WHERE user_id = ? "
            "ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (user_id, HISTORY_LIMIT),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def _store(
    db: Database, user_id: str, role: str, content: str, actions: dict | None = None
) -> tuple[str, str]:
    msg_id, created = new_id(), now_iso()
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO chat_messages (id, user_id, role, content, actions, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (msg_id, user_id, role, content, json.dumps(actions) if actions else None, created),
        )
    return msg_id, created


async def _execute(
    reply: LLMResponse,
    db: Database,
    cache: PriceCache,
    source: MarketDataSource,
    user_id: str,
) -> tuple[dict, list[str]]:
    """Apply watchlist changes first, then each trade independently."""
    changes, trades, warnings = [], [], []
    for change in reply.watchlist_changes:
        result = {"ticker": change.ticker.strip().upper(), "action": change.action}
        try:
            if change.action == "add":
                await watchlist.add_ticker(db, cache, source, change.ticker, user_id)
            else:
                await watchlist.remove_ticker(db, source, change.ticker, user_id)
            result["status"] = "applied"
        except AppError as e:
            result |= {"status": "failed", "error": e.code}
            warnings.append(f"{result['ticker']} {change.action} failed: {e.message}")
        changes.append(result)

    for t in reply.trades:
        result = {"ticker": t.ticker.strip().upper(), "side": t.side, "quantity": t.quantity}
        try:
            executed = await portfolio.trade_and_record(
                db, cache, source, t.ticker, t.quantity, t.side, user_id
            )
            result |= {"quantity": executed["quantity"], "status": "executed"}
            result["price"] = executed["price"]
        except AppError as e:
            result |= {"status": "failed", "error": e.code}
            warnings.append(f"{result['ticker']} {t.side} failed: {e.message}")
        trades.append(result)
    return {"trades": trades, "watchlist_changes": changes}, warnings


async def handle_chat(
    message: str,
    settings: Settings,
    db: Database,
    cache: PriceCache,
    source: MarketDataSource,
    user_id: str = DEFAULT_USER,
) -> dict:
    """Run one chat turn. Raises AppError("llm_error") if the LLM fails; the
    user message is stored either way, the assistant reply only on success."""
    history = _history(db, user_id)
    _store(db, user_id, "user", message)

    if settings.llm_mock:
        reply = mock_response(message)
    else:
        # One system message: with two, the model ignored the portfolio context
        # in live testing (answered "$0 cash, 0 tickers").
        system = f"{SYSTEM_PROMPT}\n\n{_context(db, cache, user_id)}"
        messages = [
            {"role": "system", "content": system},
            *history,
            {"role": "user", "content": message},
        ]
        reply = await call_llm(messages, settings)

    actions, warnings = await _execute(reply, db, cache, source, user_id)
    # The LLM wrote its message before execution: never let it claim a failed action.
    text = "\n".join([reply.message, *(f"⚠ {w}" for w in warnings)])
    msg_id, created = _store(db, user_id, "assistant", text, actions)
    return {"id": msg_id, "message": text, "actions": actions, "created_at": created}
