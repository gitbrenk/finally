"""Massive free-plan source: real end-of-day closes, moved by the simulator.

The free "Stocks Basic" plan has no snapshot endpoint and only end-of-day data,
so prices cannot move intraday. This source fetches the latest real closes once
(grouped daily: one call for the whole market) and runs the GBM simulator from
those anchors. The real close is the session open, so "daily change %" is
measured against it.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from datetime import date, datetime, timedelta, timezone

from massive import RESTClient

from .cache import PriceCache
from .interface import MarketDataSource
from .simulator import SimulatorDataSource

logger = logging.getLogger(__name__)


def fetch_latest_closes(
    client: RESTClient, today: date | None = None, max_days: int = 5
) -> dict[str, float]:
    """Closing prices for every ticker on the most recent day with data.

    Walks back one calendar day at a time (weekends, holidays, today's bar not
    yet published). Each attempt is one API call; max_days stays within the
    free plan's 5 calls/minute.
    """
    day = today or datetime.now(timezone.utc).date()
    for _ in range(max_days):
        aggs = client.get_grouped_daily_aggs(day.isoformat(), adjusted=True)
        closes = {
            a.ticker: float(a.close)
            for a in aggs or []
            if a.ticker and isinstance(a.close, (int, float)) and a.close > 0
        }
        if closes:
            logger.info("Massive: loaded %d closes for %s", len(closes), day)
            return closes
        day -= timedelta(days=1)
    return {}


class MassiveEodDataSource(MarketDataSource):
    """MarketDataSource for a free Massive key: simulator anchored to real closes."""

    def __init__(
        self,
        api_key: str,
        price_cache: PriceCache,
        update_interval: float = 0.5,
    ) -> None:
        self._api_key = api_key
        self._cache = price_cache
        self._interval = update_interval
        self._sim: SimulatorDataSource | None = None

    async def start(
        self, tickers: list[str], initial_prices: Mapping[str, float] | None = None
    ) -> None:
        try:
            client = RESTClient(api_key=self._api_key)
            closes = await asyncio.to_thread(fetch_latest_closes, client)
        except Exception as e:
            # Bad key, network error, rate limit: still give the user prices.
            logger.error("Massive close fetch failed, using seed prices: %s", e)
            closes = {}

        self._sim = SimulatorDataSource(
            price_cache=self._cache,
            update_interval=self._interval,
            reference_prices=closes,
        )
        # Carried-on prices (from before a restart) win over the real close.
        await self._sim.start(tickers, initial_prices={**closes, **(initial_prices or {})})

    async def stop(self) -> None:
        if self._sim:
            await self._sim.stop()

    async def add_ticker(self, ticker: str) -> None:
        if self._sim:
            await self._sim.add_ticker(ticker.upper().strip())

    async def remove_ticker(self, ticker: str) -> None:
        ticker = ticker.upper().strip()
        if self._sim:
            await self._sim.remove_ticker(ticker)
        else:
            self._cache.remove(ticker)

    def get_tickers(self) -> list[str]:
        return self._sim.get_tickers() if self._sim else []
