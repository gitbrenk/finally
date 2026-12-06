"""Glue between the database and the market data source (PLAN.md §6, §7).

- Tracked tickers are the union of the watchlist and open positions.
- `last_prices` lets simulated prices carry on after a restart.
"""

from __future__ import annotations

import re

from app.db import DEFAULT_USER, Database, now_iso
from app.errors import AppError
from app.market import MarketDataSource, PriceCache

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.]{0,9}$")


def normalize_ticker(raw: str) -> str:
    """Upper-case and validate a ticker symbol; raises `invalid_ticker`."""
    ticker = (raw or "").strip().upper()
    if not TICKER_RE.match(ticker):
        raise AppError("invalid_ticker", f"Invalid ticker symbol: {raw!r}")
    return ticker


def tracked_tickers(db: Database, user_id: str = DEFAULT_USER) -> list[str]:
    """Watchlist ∪ open positions, watchlist order first."""
    with db.connect() as conn:
        watched = conn.execute(
            "SELECT ticker FROM watchlist WHERE user_id = ? ORDER BY added_at, rowid", (user_id,)
        ).fetchall()
        held = conn.execute(
            "SELECT ticker FROM positions WHERE user_id = ? ORDER BY ticker", (user_id,)
        ).fetchall()
    return list(dict.fromkeys(r["ticker"] for r in [*watched, *held]))


def should_track(db: Database, ticker: str, user_id: str = DEFAULT_USER) -> bool:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT EXISTS(SELECT 1 FROM watchlist WHERE user_id = ? AND ticker = ?) "
            "OR EXISTS(SELECT 1 FROM positions WHERE user_id = ? AND ticker = ?)",
            (user_id, ticker, user_id, ticker),
        ).fetchone()
    return bool(row[0])


async def sync_tracking(
    db: Database, source: MarketDataSource, ticker: str, user_id: str = DEFAULT_USER
) -> None:
    """Add or remove `ticker` from the data source so it matches the union."""
    wanted = should_track(db, ticker, user_id)
    tracked = ticker in source.get_tickers()
    if wanted and not tracked:
        await source.add_ticker(ticker)
    elif tracked and not wanted:
        await source.remove_ticker(ticker)


def load_last_prices(db: Database) -> dict[str, float]:
    with db.connect() as conn:
        rows = conn.execute("SELECT ticker, price FROM last_prices WHERE price > 0").fetchall()
    return {r["ticker"]: r["price"] for r in rows}


def save_last_prices(db: Database, cache: PriceCache) -> None:
    """Upsert the current cached price of every ticker."""
    now = now_iso()
    rows = [(t, u.price, now) for t, u in cache.get_all().items()]
    if not rows:
        return
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO last_prices (ticker, price, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(ticker) DO UPDATE SET price = excluded.price, "
            "updated_at = excluded.updated_at",
            rows,
        )
