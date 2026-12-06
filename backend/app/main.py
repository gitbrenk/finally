"""FastAPI application: lifespan, routers and static frontend (PLAN.md §3, §7, §11)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import chat, health, portfolio, watchlist
from app.api.deps import AppState
from app.config import Settings, get_settings
from app.db import Database
from app.errors import install_error_handlers
from app.market import PriceCache, create_market_data_source, create_stream_router
from app.market.factory import market_data_mode
from app.services.market import load_last_prices, save_last_prices, tracked_tickers
from app.services.portfolio import record_snapshot

logger = logging.getLogger(__name__)

SNAPSHOT_INTERVAL = 30.0  # seconds
# backend/app/main.py → backend/static (the Docker image copies the Next.js export there)
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


async def _snapshot_loop(state: AppState, interval: float) -> None:
    """Every `interval` seconds: record portfolio value and persist last prices."""
    while True:
        await asyncio.sleep(interval)
        try:
            record_snapshot(state.db, state.cache)
            save_last_prices(state.db, state.cache)
        except Exception:
            logger.exception("Snapshot task failed")


def create_app(
    settings: Settings | None = None,
    static_dir: Path | None = STATIC_DIR,
    snapshot_interval: float = SNAPSHOT_INTERVAL,
) -> FastAPI:
    settings = settings or get_settings()
    cache = PriceCache()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # 1. Database: create tables, seed, prune old snapshots.
        db = Database(settings.database_file)
        db.initialize()

        # 2. Start market data with the tracked tickers and carried-on prices.
        source = create_market_data_source(
            cache,
            api_key=settings.massive_api_key,
            plan=settings.massive_plan,
            poll_interval=settings.massive_poll_interval,
        )
        await source.start(tracked_tickers(db), initial_prices=load_last_prices(db))
        state = AppState(
            settings=settings,
            db=db,
            cache=cache,
            source=source,
            market_mode=market_data_mode(settings.massive_api_key, settings.massive_plan),
        )
        app.state.finally_state = state

        # 3. Startup snapshot (after prices exist), 4. periodic snapshots.
        record_snapshot(db, cache)
        task = asyncio.create_task(_snapshot_loop(state, snapshot_interval), name="snapshots")
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            save_last_prices(db, cache)
            await source.stop()

    app = FastAPI(title="FinAlly", lifespan=lifespan)
    install_error_handlers(app)
    # API routers first so /api/* is never shadowed by the static mount.
    app.include_router(health.router)
    app.include_router(portfolio.router)
    app.include_router(watchlist.router)
    app.include_router(chat.router)
    app.include_router(create_stream_router(cache))
    if static_dir and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
    return app


app = create_app()
