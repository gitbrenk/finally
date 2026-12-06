"""Tracked-ticker union, tracking sync and last_prices."""

import pytest

from app.market import PriceCache
from app.market.simulator import SimulatorDataSource
from app.services import market as m
from app.services import portfolio, watchlist


def test_normalize_ticker():
    assert m.normalize_ticker(" brk.b ") == "BRK.B"
    for bad in ["", "1ABC", "TOOLONGTICKER", "AA-PL"]:
        with pytest.raises(Exception):
            m.normalize_ticker(bad)


def test_tracked_union_includes_positions(db):
    cache = PriceCache()
    cache.update("PYPL", 50.0)
    portfolio.execute_trade(db, cache, "PYPL", 1, "buy")
    tickers = m.tracked_tickers(db)
    assert tickers[:2] == ["AAPL", "GOOGL"] and tickers[-1] == "PYPL"
    assert len(tickers) == 11


def test_last_prices_roundtrip(db):
    cache = PriceCache()
    cache.update("AAPL", 191.5)
    m.save_last_prices(db, cache)
    cache.update("AAPL", 192.0)
    m.save_last_prices(db, cache)
    assert m.load_last_prices(db) == {"AAPL": 192.0}
    m.save_last_prices(db, PriceCache())  # empty cache is a no-op


@pytest.mark.asyncio
async def test_watchlist_remove_keeps_held_ticker_tracked(db):
    cache = PriceCache()
    source = SimulatorDataSource(cache, update_interval=60)
    await source.start(m.tracked_tickers(db))
    try:
        portfolio.execute_trade(db, cache, "AAPL", 1, "buy")
        await watchlist.remove_ticker(db, source, "AAPL")
        assert "AAPL" in source.get_tickers()

        portfolio.execute_trade(db, cache, "AAPL", 1, "sell")
        await m.sync_tracking(db, source, "AAPL")
        assert "AAPL" not in source.get_tickers()
        assert "AAPL" not in cache

        entry = await watchlist.add_ticker(db, cache, source, "pypl")
        assert entry["ticker"] == "PYPL" and entry["price"] is not None
        assert "PYPL" in source.get_tickers()
    finally:
        await source.stop()
