"""Tests for session open price tracking (daily change %)."""

from unittest.mock import MagicMock, patch

import pytest
from massive.rest.models import TickerSnapshot

from app.market.cache import PriceCache
from app.market.massive_client import MassiveDataSource
from app.market.models import PriceUpdate


class TestPriceUpdateSessionOpen:
    def test_session_change_percent(self):
        update = PriceUpdate("AAPL", price=110.0, previous_price=109.0, session_open=100.0)
        assert update.session_change_percent == 10.0

    def test_session_open_defaults_to_none(self):
        update = PriceUpdate("AAPL", price=110.0, previous_price=109.0)
        assert update.session_open is None
        assert update.session_change_percent == 0.0

    def test_zero_session_open(self):
        update = PriceUpdate("AAPL", price=110.0, previous_price=109.0, session_open=0.0)
        assert update.session_change_percent == 0.0

    def test_to_dict_includes_session_fields(self):
        update = PriceUpdate("AAPL", price=105.0, previous_price=104.0, session_open=100.0)
        data = update.to_dict()
        assert data["session_open"] == 100.0
        assert data["session_change_percent"] == 5.0


class TestPriceCacheSessionOpen:
    def test_first_price_becomes_session_open(self):
        cache = PriceCache()
        first = cache.update("AAPL", 100.0)
        assert first.session_open == 100.0
        later = cache.update("AAPL", 102.0)
        assert later.session_open == 100.0
        assert later.session_change_percent == 2.0

    def test_session_open_not_overwritten_by_later_updates(self):
        cache = PriceCache()
        cache.update("AAPL", 100.0)
        for price in (101.0, 99.0, 103.0):
            cache.update("AAPL", price)
        assert cache.get("AAPL").session_open == 100.0

    def test_explicit_session_open_overrides(self):
        cache = PriceCache()
        update = cache.update("AAPL", 102.0, session_open=100.0)
        assert update.session_open == 100.0
        # Explicit value can also replace the first-seen fallback later
        cache2 = PriceCache()
        cache2.update("MSFT", 410.0)
        assert cache2.update("MSFT", 412.0, session_open=400.0).session_open == 400.0

    def test_session_open_is_rounded(self):
        cache = PriceCache()
        assert cache.update("AAPL", 100.0, session_open=99.12345).session_open == 99.12

    def test_remove_resets_session_open(self):
        cache = PriceCache()
        cache.update("AAPL", 100.0)
        cache.remove("AAPL")
        assert cache.update("AAPL", 150.0).session_open == 150.0


def _snapshot(ticker: str, price: float, prev_close: float | None) -> TickerSnapshot:
    raw: dict = {"ticker": ticker, "lastTrade": {"p": price, "t": 1707580800_000_000_000}}
    if prev_close is not None:
        raw["prevDay"] = {"c": prev_close}
    return TickerSnapshot.from_dict(raw)


@pytest.mark.asyncio
class TestMassiveSessionOpen:
    async def _poll(self, snapshots: list[TickerSnapshot]) -> PriceCache:
        cache = PriceCache()
        source = MassiveDataSource(api_key="k", price_cache=cache, poll_interval=60.0)
        source._tickers = [s.ticker for s in snapshots]
        source._client = MagicMock()
        with patch.object(source, "_fetch_snapshots", return_value=snapshots):
            await source._poll_once()
        return cache

    async def test_uses_previous_day_close(self):
        cache = await self._poll([_snapshot("AAPL", 190.0, prev_close=180.0)])
        assert cache.get("AAPL").session_open == 180.0

    async def test_falls_back_to_first_price_without_prev_day(self):
        cache = await self._poll([_snapshot("AAPL", 190.0, prev_close=None)])
        assert cache.get("AAPL").session_open == 190.0

    async def test_ignores_non_positive_prev_close(self):
        cache = await self._poll([_snapshot("AAPL", 190.0, prev_close=0.0)])
        assert cache.get("AAPL").session_open == 190.0
