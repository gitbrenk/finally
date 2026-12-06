"""Tests for market data source factory."""

import pytest

from app.market.cache import PriceCache
from app.market.factory import create_market_data_source, market_data_mode
from app.market.massive_client import MassiveDataSource
from app.market.massive_eod import MassiveEodDataSource
from app.market.simulator import SimulatorDataSource


class TestFactory:
    """Tests for create_market_data_source factory."""

    @pytest.mark.parametrize("key", ["", "   "])
    def test_creates_simulator_without_key(self, key):
        source = create_market_data_source(PriceCache(), api_key=key, plan="paid")
        assert isinstance(source, SimulatorDataSource)

    def test_defaults_to_simulator(self):
        assert isinstance(create_market_data_source(PriceCache()), SimulatorDataSource)

    def test_creates_massive_on_paid_plan(self):
        source = create_market_data_source(PriceCache(), api_key="test-key", plan="paid")
        assert isinstance(source, MassiveDataSource)

    def test_free_plan_is_default(self):
        """Without a plan, a key selects the free-plan end-of-day source."""
        source = create_market_data_source(PriceCache(), api_key="test-key")
        assert isinstance(source, MassiveEodDataSource)

    def test_unknown_plan_falls_back_to_free(self):
        source = create_market_data_source(PriceCache(), api_key="test-key", plan="gold")
        assert isinstance(source, MassiveEodDataSource)

    def test_massive_receives_key_and_interval(self):
        source = create_market_data_source(
            PriceCache(), api_key=" test-key-123 ", plan="PAID", poll_interval=5.0
        )
        assert isinstance(source, MassiveDataSource)
        assert source._api_key == "test-key-123"
        assert source._interval == 5.0

    def test_sources_receive_cache(self):
        cache = PriceCache()
        assert create_market_data_source(cache)._cache is cache
        assert create_market_data_source(cache, api_key="k", plan="paid")._cache is cache
        assert create_market_data_source(cache, api_key="k")._cache is cache


@pytest.mark.parametrize(
    ("key", "plan", "mode"),
    [
        ("", "paid", "simulator"),
        ("k", "paid", "massive"),
        ("k", " Paid ", "massive"),
        ("k", "free", "massive_eod"),
        ("k", "other", "massive_eod"),
    ],
)
def test_market_data_mode(key, plan, mode):
    assert market_data_mode(key, plan) == mode
