"""Trade execution, valuation, snapshots and history."""

import pytest

from app.db import new_id
from app.errors import AppError
from app.market import PriceCache
from app.services import portfolio as svc


@pytest.fixture
def cache():
    c = PriceCache()
    c.update("AAPL", 100.0)
    c.update("TSLA", 200.0)
    return c


def _code(fn, *args) -> str:
    with pytest.raises(AppError) as exc:
        fn(*args)
    return exc.value.code


def test_buy_updates_cash_position_and_log(db, cache):
    trade = svc.execute_trade(db, cache, "aapl", 10, "buy")
    assert trade["ticker"] == "AAPL" and trade["price"] == 100.0 and trade["quantity"] == 10
    p = svc.get_portfolio(db, cache)
    assert p["cash_balance"] == 9000.0
    assert p["positions"][0]["quantity"] == 10
    assert p["positions"][0]["avg_cost"] == 100.0
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 1


def test_buy_averages_cost(db, cache):
    svc.execute_trade(db, cache, "AAPL", 10, "buy")
    cache.update("AAPL", 130.0)
    svc.execute_trade(db, cache, "AAPL", 5, "buy")
    pos = svc.get_portfolio(db, cache)["positions"][0]
    assert pos["quantity"] == 15
    assert pos["avg_cost"] == pytest.approx(110.0)


def test_sell_keeps_avg_cost_and_adds_cash(db, cache):
    svc.execute_trade(db, cache, "AAPL", 10, "buy")
    cache.update("AAPL", 90.0)  # selling at a loss
    svc.execute_trade(db, cache, "AAPL", 4, "sell")
    p = svc.get_portfolio(db, cache)
    assert p["positions"][0]["quantity"] == 6
    assert p["positions"][0]["avg_cost"] == 100.0
    assert p["cash_balance"] == 9000.0 + 360.0
    assert p["unrealized_pnl"] == -60.0


def test_full_sell_deletes_position(db, cache):
    svc.execute_trade(db, cache, "AAPL", 0.3, "buy")
    svc.execute_trade(db, cache, "AAPL", 0.3, "sell")
    assert svc.get_portfolio(db, cache)["positions"] == []


def test_quantity_rounded_to_4dp(db, cache):
    trade = svc.execute_trade(db, cache, "AAPL", 1.234567, "buy")
    assert trade["quantity"] == 1.2346


@pytest.mark.parametrize("qty", [0, -1, 0.00001])
def test_invalid_quantity(db, cache, qty):
    assert _code(svc.execute_trade, db, cache, "AAPL", qty, "buy") == "invalid_quantity"


def test_invalid_side_and_ticker(db, cache):
    assert _code(svc.execute_trade, db, cache, "AAPL", 1, "hold") == "invalid_side"
    assert _code(svc.execute_trade, db, cache, "1BAD", 1, "buy") == "invalid_ticker"


def test_no_price(db, cache):
    assert _code(svc.execute_trade, db, cache, "PYPL", 1, "buy") == "no_price"


def test_insufficient_cash_changes_nothing(db, cache):
    with pytest.raises(AppError) as exc:
        svc.execute_trade(db, cache, "TSLA", 51, "buy")
    assert exc.value.code == "insufficient_cash"
    assert exc.value.message == "Need $10,200.00, have $10,000.00"
    assert svc.get_portfolio(db, cache)["cash_balance"] == 10000.0


def test_insufficient_shares(db, cache):
    svc.execute_trade(db, cache, "AAPL", 1, "buy")
    assert _code(svc.execute_trade, db, cache, "AAPL", 2, "sell") == "insufficient_shares"
    assert _code(svc.execute_trade, db, cache, "TSLA", 1, "sell") == "insufficient_shares"


def test_valuation_shape_and_weights(db, cache):
    svc.execute_trade(db, cache, "AAPL", 10, "buy")
    cache.update("AAPL", 110.0)
    p = svc.get_portfolio(db, cache)
    pos = p["positions"][0]
    assert p["positions_value"] == 1100.0
    assert p["total_value"] == 10100.0
    assert pos["unrealized_pnl"] == 100.0
    assert pos["unrealized_pnl_percent"] == 10.0  # percent, not fraction
    assert pos["weight_percent"] == pytest.approx(10.89, abs=0.01)


def test_position_without_price_valued_at_cost(db, cache):
    svc.execute_trade(db, cache, "AAPL", 10, "buy")
    cache.remove("AAPL")
    pos = svc.get_portfolio(db, cache)["positions"][0]
    assert pos["current_price"] == 100.0 and pos["unrealized_pnl"] == 0.0


def test_snapshot_and_history(db, cache):
    assert svc.record_snapshot(db, cache) == 10000.0
    history = svc.get_history(db)
    assert len(history) == 1 and history[0]["total_value"] == 10000.0


def test_history_downsampled_to_500(db):
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO portfolio_snapshots (id, total_value, recorded_at) VALUES (?, ?, ?)",
            [
                (new_id(), float(i), f"2026-12-05T00:{i // 60:02d}:{i % 60:02d}.000Z")
                for i in range(1200)
            ],
        )
    history = svc.get_history(db)
    assert len(history) == 500
    assert history[0]["total_value"] == 0.0 and history[-1]["total_value"] == 1199.0
