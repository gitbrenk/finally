"""Tests for the SSE stream router factory and event generator."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from app.market.cache import PriceCache
from app.market.stream import _generate_events, create_stream_router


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


# --- SSE generator loop -------------------------------------------------------


class FakeRequest:
    """Stands in for a Starlette Request; disconnects after N checks."""

    def __init__(self, disconnect_after: int | None = None, host: str | None = "127.0.0.1"):
        self.client = SimpleNamespace(host=host) if host else None
        self._disconnect_after = disconnect_after
        self.checks = 0

    async def is_disconnected(self) -> bool:
        self.checks += 1
        return self._disconnect_after is not None and self.checks > self._disconnect_after


def _parse(event: str) -> dict:
    assert event.startswith("data: ") and event.endswith("\n\n")
    return json.loads(event[len("data: ") : -2])


async def _collect(cache: PriceCache, request: FakeRequest) -> list[str]:
    return [e async for e in _generate_events(cache, request, interval=0)]


@pytest.mark.asyncio
class TestGenerateEvents:
    async def test_first_event_is_retry_directive(self):
        events = await _collect(PriceCache(), FakeRequest(disconnect_after=0))
        assert events == ["retry: 1000\n\n"]

    async def test_sends_all_prices_in_one_event(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        cache.update("MSFT", 410.0)
        events = await _collect(cache, FakeRequest(disconnect_after=1))
        assert len(events) == 2
        payload = _parse(events[1])
        assert set(payload) == {"AAPL", "MSFT"}
        assert payload["AAPL"] == cache.get("AAPL").to_dict()

    async def test_payload_includes_session_fields(self):
        cache = PriceCache()
        cache.update("AAPL", 100.0)
        cache.update("AAPL", 102.0)
        events = await _collect(cache, FakeRequest(disconnect_after=1))
        aapl = _parse(events[1])["AAPL"]
        assert aapl["session_open"] == 100.0
        assert aapl["session_change_percent"] == 2.0
        assert aapl["direction"] == "up"

    async def test_empty_cache_sends_empty_object_once(self):
        events = await _collect(PriceCache(), FakeRequest(disconnect_after=5))
        assert events == ["retry: 1000\n\n", "data: {}\n\n"]

    async def test_removal_sends_event_without_ticker(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        gen = _generate_events(cache, FakeRequest(), interval=0)
        await anext(gen)  # retry
        assert "AAPL" in _parse(await anext(gen))
        cache.remove("AAPL")
        assert _parse(await asyncio.wait_for(anext(gen), timeout=1)) == {}
        await gen.aclose()

    async def test_unchanged_cache_is_not_resent(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        events = await _collect(cache, FakeRequest(disconnect_after=5))
        assert len(events) == 2  # retry + one data event despite 5 loop iterations

    async def test_new_event_after_cache_update(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        gen = _generate_events(cache, FakeRequest(), interval=0)
        assert await anext(gen) == "retry: 1000\n\n"
        assert _parse(await anext(gen))["AAPL"]["price"] == 190.0

        cache.update("AAPL", 191.0)
        second = _parse(await anext(gen))
        assert second["AAPL"]["price"] == 191.0
        assert second["AAPL"]["previous_price"] == 190.0
        await gen.aclose()

    async def test_first_price_arriving_later_is_sent(self):
        cache = PriceCache()
        gen = _generate_events(cache, FakeRequest(), interval=0)
        await anext(gen)  # retry
        assert _parse(await anext(gen)) == {}  # nothing tracked yet
        pending = asyncio.ensure_future(anext(gen))
        await asyncio.sleep(0.01)
        assert not pending.done()  # unchanged: nothing resent
        cache.update("AAPL", 190.0)
        event = await asyncio.wait_for(pending, timeout=1)
        assert "AAPL" in _parse(event)
        await gen.aclose()

    async def test_stops_on_disconnect(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        request = FakeRequest(disconnect_after=3)
        await _collect(cache, request)  # returns instead of looping forever
        assert request.checks == 4

    async def test_handles_request_without_client(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        events = await _collect(cache, FakeRequest(disconnect_after=1, host=None))
        assert len(events) == 2

    async def test_cancellation_propagates(self, caplog):
        """Cancelling the consumer must cancel it, not end the stream normally."""
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        received: list[str] = []

        async def consume() -> None:
            async for event in _generate_events(cache, FakeRequest(), interval=0.01):
                received.append(event)

        task = asyncio.create_task(consume())
        await asyncio.sleep(0.05)
        with caplog.at_level("INFO", logger="app.market.stream"):
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert task.cancelled()
        assert received[0] == "retry: 1000\n\n"
        assert "SSE stream cancelled" in caplog.text


@pytest.mark.asyncio
async def test_endpoint_returns_event_stream():
    cache = PriceCache()
    cache.update("AAPL", 190.0)
    router = create_stream_router(cache)
    endpoint = _prices_routes(router)[0].endpoint

    response = await endpoint(FakeRequest(disconnect_after=1))

    assert isinstance(response, StreamingResponse)
    assert response.media_type == "text/event-stream"
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    chunks = [chunk async for chunk in response.body_iterator]
    assert chunks[0] == "retry: 1000\n\n"
    assert "AAPL" in _parse(chunks[1])
