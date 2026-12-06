"""Factory for creating market data sources."""

from __future__ import annotations

import logging
from typing import Literal

from .cache import PriceCache
from .interface import MarketDataSource
from .massive_client import MassiveDataSource
from .massive_eod import MassiveEodDataSource
from .simulator import SimulatorDataSource

logger = logging.getLogger(__name__)

MarketDataMode = Literal["simulator", "massive", "massive_eod"]


def market_data_mode(api_key: str = "", plan: str = "free") -> MarketDataMode:
    """Which source the given config selects (also reported by /api/health).

    - No key → "simulator" (GBM simulation)
    - Key with plan "paid" → "massive" (live snapshots)
    - Key otherwise (free plan, the default) → "massive_eod"
      (real end-of-day closes moved by the simulator)
    """
    if not api_key.strip():
        return "simulator"
    return "massive" if plan.strip().lower() == "paid" else "massive_eod"


def create_market_data_source(
    price_cache: PriceCache,
    api_key: str = "",
    plan: str = "free",
    poll_interval: float = 15.0,
) -> MarketDataSource:
    """Create the market data source for the given config.

    Config is passed in by the caller (read from the settings module), never
    read from os.environ here. Returns an unstarted source: the caller must
    await source.start(tickers, initial_prices).
    """
    mode = market_data_mode(api_key, plan)
    if mode == "massive":
        logger.info("Market data source: Massive API (live snapshots)")
        return MassiveDataSource(
            api_key=api_key.strip(), price_cache=price_cache, poll_interval=poll_interval
        )
    if mode == "massive_eod":
        if plan.strip().lower() != "free":
            logger.warning("Unknown MASSIVE_PLAN %r; using the free plan", plan)
        logger.info("Market data source: Massive end-of-day closes + simulator")
        return MassiveEodDataSource(api_key=api_key.strip(), price_cache=price_cache)
    logger.info("Market data source: GBM Simulator")
    return SimulatorDataSource(price_cache=price_cache)
