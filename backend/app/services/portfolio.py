"""Portfolio: valuation, trade execution and value snapshots (PLAN.md §7, §8)."""

from __future__ import annotations

import sqlite3

from app.db import DEFAULT_USER, Database, new_id, now_iso
from app.errors import AppError
from app.market import MarketDataSource, PriceCache

from .market import normalize_ticker, sync_tracking

DUST = 1e-6  # positions smaller than this are deleted after a sell
MAX_HISTORY_POINTS = 500


def _portfolio(conn: sqlite3.Connection, cache: PriceCache, user_id: str) -> dict:
    cash = conn.execute(
        "SELECT cash_balance FROM users_profile WHERE id = ?", (user_id,)
    ).fetchone()["cash_balance"]
    rows = conn.execute(
        "SELECT ticker, quantity, avg_cost FROM positions WHERE user_id = ? ORDER BY ticker",
        (user_id,),
    ).fetchall()

    positions = []
    for r in rows:
        # No cached price yet: value at cost so totals stay defined (P&L 0).
        price = cache.get_price(r["ticker"]) or r["avg_cost"]
        cost = r["quantity"] * r["avg_cost"]
        value = r["quantity"] * price
        positions.append(
            {
                "ticker": r["ticker"],
                "quantity": r["quantity"],
                "avg_cost": round(r["avg_cost"], 4),
                "current_price": price,
                "market_value": value,
                "unrealized_pnl": value - cost,
                "unrealized_pnl_percent": (value - cost) / cost * 100 if cost else 0.0,
            }
        )

    positions_value = sum(p["market_value"] for p in positions)
    total = cash + positions_value
    for p in positions:
        p["weight_percent"] = round(p["market_value"] / total * 100, 2) if total else 0.0
        p["market_value"] = round(p["market_value"], 2)
        p["unrealized_pnl"] = round(p["unrealized_pnl"], 2)
        p["unrealized_pnl_percent"] = round(p["unrealized_pnl_percent"], 4)
    return {
        "cash_balance": round(cash, 2),
        "positions_value": round(positions_value, 2),
        "total_value": round(total, 2),
        "unrealized_pnl": round(sum(p["unrealized_pnl"] for p in positions), 2),
        "positions": positions,
    }


def get_portfolio(db: Database, cache: PriceCache, user_id: str = DEFAULT_USER) -> dict:
    with db.connect() as conn:
        return _portfolio(conn, cache, user_id)


def record_snapshot(db: Database, cache: PriceCache, user_id: str = DEFAULT_USER) -> float:
    """Store the current total value for the P&L chart; returns it."""
    with db.connect() as conn:
        total = _portfolio(conn, cache, user_id)["total_value"]
        conn.execute(
            "INSERT INTO portfolio_snapshots (id, user_id, total_value, recorded_at) "
            "VALUES (?, ?, ?, ?)",
            (new_id(), user_id, total, now_iso()),
        )
    return total


def get_history(db: Database, user_id: str = DEFAULT_USER) -> list[dict]:
    """Snapshots oldest first, evenly downsampled to at most 500 (keeps the latest)."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT recorded_at, total_value FROM portfolio_snapshots WHERE user_id = ? "
            "ORDER BY recorded_at, rowid",
            (user_id,),
        ).fetchall()
    n = len(rows)
    if n > MAX_HISTORY_POINTS:
        step = (n - 1) / (MAX_HISTORY_POINTS - 1)
        rows = [rows[round(i * step)] for i in range(MAX_HISTORY_POINTS)]
    return [{"recorded_at": r["recorded_at"], "total_value": r["total_value"]} for r in rows]


def execute_trade(
    db: Database,
    cache: PriceCache,
    raw_ticker: str,
    quantity: float,
    side: str,
    user_id: str = DEFAULT_USER,
) -> dict:
    """Fill a market order at the cached price, atomically. Returns the trade.

    Raises AppError: invalid_ticker, invalid_side, invalid_quantity, no_price,
    insufficient_cash, insufficient_shares. The caller records a snapshot and
    re-syncs tracking afterwards.
    """
    ticker = normalize_ticker(raw_ticker)
    side = (side or "").strip().lower()
    if side not in ("buy", "sell"):
        raise AppError("invalid_side", f"Side must be 'buy' or 'sell', got {side!r}")
    if not isinstance(quantity, (int, float)) or isinstance(quantity, bool) or quantity <= 0:
        raise AppError("invalid_quantity", "Quantity must be greater than 0")
    quantity = round(float(quantity), 4)
    if quantity <= 0:
        raise AppError("invalid_quantity", "Quantity rounds to 0 (4 decimal places)")

    price = cache.get_price(ticker)
    if price is None:
        raise AppError("no_price", f"No price available for {ticker} yet")

    now = now_iso()
    with db.connect() as conn:
        cash = conn.execute(
            "SELECT cash_balance FROM users_profile WHERE id = ?", (user_id,)
        ).fetchone()["cash_balance"]
        pos = conn.execute(
            "SELECT quantity, avg_cost FROM positions WHERE user_id = ? AND ticker = ?",
            (user_id, ticker),
        ).fetchone()
        held = pos["quantity"] if pos else 0.0
        cost = quantity * price

        if side == "buy":
            if cost > cash + 1e-9:
                raise AppError("insufficient_cash", f"Need ${cost:,.2f}, have ${cash:,.2f}")
            new_qty = held + quantity
            avg = ((held * pos["avg_cost"]) if pos else 0.0) + cost
            conn.execute(
                "INSERT INTO positions (id, user_id, ticker, quantity, avg_cost, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, ticker) DO UPDATE SET "
                "quantity = excluded.quantity, avg_cost = excluded.avg_cost, "
                "updated_at = excluded.updated_at",
                (new_id(), user_id, ticker, new_qty, avg / new_qty, now),
            )
            cash -= cost
        else:
            if quantity > held + 1e-9:
                raise AppError(
                    "insufficient_shares", f"Cannot sell {quantity:g} {ticker}, hold {held:g}"
                )
            remaining = held - quantity
            if remaining < DUST:
                conn.execute(
                    "DELETE FROM positions WHERE user_id = ? AND ticker = ?", (user_id, ticker)
                )
            else:
                conn.execute(
                    "UPDATE positions SET quantity = ?, updated_at = ? "
                    "WHERE user_id = ? AND ticker = ?",
                    (remaining, now, user_id, ticker),
                )
            cash += cost

        conn.execute("UPDATE users_profile SET cash_balance = ? WHERE id = ?", (cash, user_id))
        trade = {
            "id": new_id(),
            "ticker": ticker,
            "side": side,
            "quantity": quantity,
            "price": price,
            "executed_at": now,
        }
        conn.execute(
            "INSERT INTO trades (id, user_id, ticker, side, quantity, price, executed_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (trade["id"], user_id, ticker, side, quantity, price, now),
        )
    return trade


async def trade_and_record(
    db: Database,
    cache: PriceCache,
    source: MarketDataSource,
    raw_ticker: str,
    quantity: float,
    side: str,
    user_id: str = DEFAULT_USER,
) -> dict:
    """Execute a trade, then snapshot the portfolio and re-sync tracking
    (a full sell of a ticker that is not watched stops tracking it)."""
    trade = execute_trade(db, cache, raw_ticker, quantity, side, user_id)
    record_snapshot(db, cache, user_id)
    await sync_tracking(db, source, trade["ticker"], user_id)
    return trade
