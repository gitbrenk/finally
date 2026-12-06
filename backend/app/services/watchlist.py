"""Watchlist operations (PLAN.md §8 Watchlist)."""

from __future__ import annotations

import sqlite3

from app.db import DEFAULT_USER, Database, new_id, now_iso
from app.errors import AppError
from app.market import MarketDataSource, PriceCache

from .market import normalize_ticker, sync_tracking


def _entry(ticker: str, added_at: str, cache: PriceCache) -> dict:
    update = cache.get(ticker)
    return {
        "ticker": ticker,
        "price": update.price if update else None,
        "session_change_percent": update.session_change_percent if update else None,
        "added_at": added_at,
    }


def list_watchlist(db: Database, cache: PriceCache, user_id: str = DEFAULT_USER) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT ticker, added_at FROM watchlist WHERE user_id = ? ORDER BY added_at, rowid",
            (user_id,),
        ).fetchall()
    return [_entry(r["ticker"], r["added_at"], cache) for r in rows]


async def add_ticker(
    db: Database,
    cache: PriceCache,
    source: MarketDataSource,
    raw_ticker: str,
    user_id: str = DEFAULT_USER,
) -> dict:
    """Add to the watchlist and start tracking. Raises invalid_ticker / already_exists."""
    ticker = normalize_ticker(raw_ticker)
    added_at = now_iso()
    try:
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO watchlist (id, user_id, ticker, added_at) VALUES (?, ?, ?, ?)",
                (new_id(), user_id, ticker, added_at),
            )
    except sqlite3.IntegrityError:
        raise AppError("already_exists", f"{ticker} is already on the watchlist") from None
    await sync_tracking(db, source, ticker, user_id)
    return _entry(ticker, added_at, cache)


async def remove_ticker(
    db: Database, source: MarketDataSource, raw_ticker: str, user_id: str = DEFAULT_USER
) -> None:
    """Remove from the watchlist; keeps tracking if a position is still held."""
    ticker = normalize_ticker(raw_ticker)
    with db.connect() as conn:
        deleted = conn.execute(
            "DELETE FROM watchlist WHERE user_id = ? AND ticker = ?", (user_id, ticker)
        ).rowcount
    if not deleted:
        raise AppError("not_found", f"{ticker} is not on the watchlist")
    await sync_tracking(db, source, ticker, user_id)
