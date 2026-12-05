"""Factory for creating market data sources."""

from __future__ import annotations

import logging
import os

from .cache import PriceCache
from .interface import MarketDataSource
from .massive_client import MassiveDataSource
from .massive_eod import MassiveEodDataSource
from .simulator import SimulatorDataSource

logger = logging.getLogger(__name__)


def create_market_data_source(price_cache: PriceCache) -> MarketDataSource:
    """Create the appropriate market data source based on environment variables.

    - MASSIVE_API_KEY set, MASSIVE_PLAN=paid → MassiveDataSource (live snapshots)
    - MASSIVE_API_KEY set, otherwise (free plan, the default) → MassiveEodDataSource
      (real end-of-day closes moved by the simulator)
    - No key → SimulatorDataSource (GBM simulation)

    Returns an unstarted source. Caller must await source.start(tickers).
    """
    api_key = os.environ.get("MASSIVE_API_KEY", "").strip()
    plan = os.environ.get("MASSIVE_PLAN", "free").strip().lower()

    if api_key and plan == "paid":
        logger.info("Market data source: Massive API (live snapshots)")
        return MassiveDataSource(api_key=api_key, price_cache=price_cache)
    if api_key:
        if plan != "free":
            logger.warning("Unknown MASSIVE_PLAN %r; using the free plan", plan)
        logger.info("Market data source: Massive end-of-day closes + simulator")
        return MassiveEodDataSource(api_key=api_key, price_cache=price_cache)
    else:
        logger.info("Market data source: GBM Simulator")
        return SimulatorDataSource(price_cache=price_cache)
