"""Tests for the SSE stream router factory."""

from fastapi import FastAPI

from app.market.cache import PriceCache
from app.market.stream import create_stream_router


def _prices_routes(router) -> list:
    return [r for r in router.routes if getattr(r, "path", "") == "/api/stream/prices"]


def test_factory_returns_independent_routers():
    first = create_stream_router(PriceCache())
    second = create_stream_router(PriceCache())
    assert first is not second
    assert len(_prices_routes(first)) == 1
    assert len(_prices_routes(second)) == 1


def test_app_registers_route_once():
    app = FastAPI()
    app.include_router(create_stream_router(PriceCache()))
    create_stream_router(PriceCache())  # a second call must not leak into the first app
    assert len(_prices_routes(app.router)) == 1
