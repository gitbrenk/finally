"""Shared app state, set up by the lifespan in app.main."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.config import Settings
from app.db import Database
from app.market import MarketDataSource, PriceCache


@dataclass
class AppState:
    settings: Settings
    db: Database
    cache: PriceCache
    source: MarketDataSource
    market_mode: str


def get_state(request: Request) -> AppState:
    return request.app.state.finally_state
