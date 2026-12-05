"""Tests for starting prices: carry-on after restart, and re-add after removal."""

import pytest

from app.market.cache import PriceCache
from app.market.seed_prices import SEED_PRICES
from app.market.simulator import GBMSimulator, SimulatorDataSource


class TestGBMSimulatorInitialPrices:
    def test_initial_price_overrides_seed(self):
        sim = GBMSimulator(tickers=["AAPL"], initial_prices={"AAPL": 123.45})
        assert sim.get_price("AAPL") == 123.45

    def test_initial_price_for_non_seeded_ticker(self):
        sim = GBMSimulator(tickers=["PYPL"], initial_prices={"PYPL": 80.0})
        assert sim.get_price("PYPL") == 80.0

    def test_falls_back_to_seed_without_initial_price(self):
        sim = GBMSimulator(tickers=["AAPL"], initial_prices={"MSFT": 1.0})
        assert sim.get_price("AAPL") == SEED_PRICES["AAPL"]

    def test_non_positive_initial_price_ignored(self):
        sim = GBMSimulator(tickers=["AAPL"], initial_prices={"AAPL": 0.0})
        assert sim.get_price("AAPL") == SEED_PRICES["AAPL"]

    def test_initial_price_used_for_later_add(self):
        sim = GBMSimulator(tickers=[], initial_prices={"PYPL": 80.0})
        sim.add_ticker("PYPL")
        assert sim.get_price("PYPL") == 80.0

    def test_readd_continues_from_last_price(self):
        sim = GBMSimulator(tickers=["PYPL"], initial_prices={"PYPL": 80.0})
        for _ in range(10):
            sim.step()
        last = sim.get_price("PYPL")
        sim.remove_ticker("PYPL")
        sim.add_ticker("PYPL")
        assert sim.get_price("PYPL") == last


@pytest.mark.asyncio
class TestSimulatorDataSourceInitialPrices:
    async def test_start_seeds_cache_with_initial_prices(self):
        cache = PriceCache()
        source = SimulatorDataSource(price_cache=cache, update_interval=60.0)
        await source.start(["AAPL", "PYPL"], initial_prices={"AAPL": 201.5, "PYPL": 80.0})
        try:
            assert cache.get_price("AAPL") == 201.5
            assert cache.get_price("PYPL") == 80.0
        finally:
            await source.stop()

    async def test_reference_prices_set_session_open(self):
        cache = PriceCache()
        source = SimulatorDataSource(
            price_cache=cache, update_interval=60.0, reference_prices={"AAPL": 200.0}
        )
        await source.start(["AAPL"], initial_prices={"AAPL": 210.0})
        try:
            update = cache.get("AAPL")
            assert update.session_open == 200.0
            assert update.session_change_percent == 5.0
        finally:
            await source.stop()
