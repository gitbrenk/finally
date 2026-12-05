"""Tests for MassiveEodDataSource (free plan: real closes + simulator)."""

from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from massive.rest.models import GroupedDailyAgg

from app.market.cache import PriceCache
from app.market.massive_eod import MassiveEodDataSource, fetch_latest_closes


def _agg(ticker: str, close: float) -> GroupedDailyAgg:
    """Real SDK model built from raw API JSON."""
    return GroupedDailyAgg.from_dict({"T": ticker, "c": close, "o": close, "t": 0})


class TestFetchLatestCloses:
    def test_returns_closes_from_first_day_with_data(self):
        client = MagicMock()
        # today and yesterday empty (e.g. weekend), the day before has data
        client.get_grouped_daily_aggs.side_effect = [[], [], [_agg("AAPL", 190.0)]]
        closes = fetch_latest_closes(client, today=date(2026, 12, 7))
        assert closes == {"AAPL": 190.0}
        dates = [c.args[0] for c in client.get_grouped_daily_aggs.call_args_list]
        assert dates == ["2026-12-07", "2026-12-06", "2026-12-05"]

    def test_gives_up_after_max_days(self):
        client = MagicMock()
        client.get_grouped_daily_aggs.return_value = []
        assert fetch_latest_closes(client, today=date(2026, 12, 7), max_days=5) == {}
        assert client.get_grouped_daily_aggs.call_count == 5

    def test_skips_bars_without_a_valid_close(self):
        client = MagicMock()
        client.get_grouped_daily_aggs.return_value = [
            _agg("AAPL", 190.0),
            GroupedDailyAgg.from_dict({"T": "BAD"}),
            _agg("ZERO", 0.0),
        ]
        assert fetch_latest_closes(client, today=date(2026, 12, 7)) == {"AAPL": 190.0}


@pytest.mark.asyncio
class TestMassiveEodDataSource:
    async def _start(self, closes: dict[str, float] | Exception, tickers, initial=None):
        cache = PriceCache()
        source = MassiveEodDataSource(api_key="k", price_cache=cache, update_interval=60.0)
        fetch = patch(
            "app.market.massive_eod.fetch_latest_closes",
            side_effect=closes if isinstance(closes, Exception) else None,
            return_value=None if isinstance(closes, Exception) else closes,
        )
        with patch("app.market.massive_eod.RESTClient"), fetch:
            await source.start(tickers, initial_prices=initial)
        return cache, source

    async def test_starts_from_real_close(self):
        cache, source = await self._start({"AAPL": 190.0, "PYPL": 80.0}, ["AAPL"])
        try:
            update = cache.get("AAPL")
            assert update.price == 190.0
            assert update.session_open == 190.0
        finally:
            await source.stop()

    async def test_carried_price_wins_but_session_open_is_real_close(self):
        cache, source = await self._start({"AAPL": 190.0}, ["AAPL"], initial={"AAPL": 199.5})
        try:
            update = cache.get("AAPL")
            assert update.price == 199.5
            assert update.session_open == 190.0
        finally:
            await source.stop()

    async def test_added_ticker_anchored_to_real_close(self):
        cache, source = await self._start({"AAPL": 190.0, "PYPL": 80.0}, ["AAPL"])
        try:
            await source.add_ticker("pypl")
            assert cache.get_price("PYPL") == 80.0
            assert "PYPL" in source.get_tickers()
            await source.remove_ticker("PYPL")
            assert cache.get("PYPL") is None
        finally:
            await source.stop()

    async def test_falls_back_to_simulator_when_fetch_fails(self):
        cache, source = await self._start(RuntimeError("NOT_AUTHORIZED"), ["AAPL"])
        try:
            assert cache.get_price("AAPL") is not None  # seed price
        finally:
            await source.stop()
