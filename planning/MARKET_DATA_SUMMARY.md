# Market Data Backend — Summary

**Status:** Complete, tested, reviewed, all issues resolved.

## What Was Built

A complete market data subsystem in `backend/app/market/` (9 modules, ~430 statements) providing live price simulation and real market data via a unified interface.

### Architecture

```
MarketDataSource (ABC)
├── SimulatorDataSource   →  GBM simulator (default, no API key needed)
├── MassiveEodDataSource  →  Massive free plan: real closes + simulator (MASSIVE_PLAN=free, default)
└── MassiveDataSource     →  Massive paid plan: live snapshot poller (MASSIVE_PLAN=paid)
        │
        ▼
   PriceCache (thread-safe, in-memory)
        │
        ├──→ SSE stream endpoint (/api/stream/prices)
        ├──→ Portfolio valuation
        └──→ Trade execution
```

### Modules

| File | Purpose |
|------|---------|
| `models.py` | `PriceUpdate` — immutable frozen dataclass (ticker, price, previous_price, timestamp, change, direction, session_open, session_change_percent) |
| `interface.py` | `MarketDataSource` — abstract base class defining `start(tickers, initial_prices=None)/stop/add_ticker/remove_ticker/get_tickers` |
| `cache.py` | `PriceCache` — thread-safe price store with version counter for SSE change detection; tracks a per-ticker session open price |
| `seed_prices.py` | Realistic seed prices, per-ticker GBM params (drift/volatility), correlation groups |
| `simulator.py` | `GBMSimulator` (Geometric Brownian Motion with Cholesky-correlated moves; starts from carried-on prices, keeps a removed ticker's last price) + `SimulatorDataSource` (optional `reference_prices` as session open) |
| `massive_client.py` | `MassiveDataSource` — paid-plan REST snapshot poller via the `massive` package; reads `last_trade.sip_timestamp` (ns); uses previous-day close as session open |
| `massive_eod.py` | `MassiveEodDataSource` — free-plan source: latest real closes from one grouped-daily call (walks back ≤5 days), simulator moves prices from them, close is session open; falls back to seeds on fetch failure |
| `factory.py` | `create_market_data_source()` — no key → simulator; key + `MASSIVE_PLAN=paid` → `MassiveDataSource`; key otherwise → `MassiveEodDataSource` |
| `stream.py` | `create_stream_router()` — FastAPI SSE endpoint factory using version-based change detection (new router per call) |

### Key Design Decisions

- **Strategy pattern** — both data sources implement the same ABC; downstream code is source-agnostic
- **PriceCache as single point of truth** — producers write, consumers read; no direct coupling
- **GBM with correlated moves** — Cholesky decomposition of sector-based correlation matrix; tech stocks correlate at 0.6, finance at 0.5, cross-sector at 0.3
- **Random shock events** — ~0.1% chance per tick per ticker of a 2-5% move for visual drama
- **SSE over WebSockets** — simpler, one-way push, universal browser support

## Test Suite

**116 tests, all passing.** 10 test modules in `backend/tests/market/`.

| Module | Tests | Coverage |
|--------|-------|----------|
| test_models.py | 11 | models.py: 100% |
| test_cache.py | 13 | cache.py: 100% |
| test_simulator.py | 19 | simulator.py: 98% |
| test_simulator_source.py | 10 | (integration tests) |
| test_initial_prices.py | 8 | carried-on prices, re-add continuity, reference prices |
| test_factory.py | 9 | factory.py: 100% |
| test_massive.py | 14 | massive_client.py: 92% |
| test_massive_eod.py | 7 | massive_eod.py: 98% |
| test_session_open.py | 12 | session open across models, cache, Massive |
| test_stream.py | 13 | stream.py: 100% (router factory, SSE generator loop, endpoint) |

Massive tests build fixtures from raw API JSON with the SDK's own models (`TickerSnapshot.from_dict`, `GroupedDailyAgg.from_dict`), not `MagicMock`, so a wrong attribute name fails the tests.

Overall coverage: 98%.

## Code Review & Fixes Applied

A comprehensive code review identified 7 issues. All were resolved:

1. **pyproject.toml build config** — added `[tool.hatch.build.targets.wheel] packages = ["app"]`
2. **Lazy imports removed** — `massive` is a core dependency; imports moved to top level
3. **SSE return type fixed** — `_generate_events` annotated as `AsyncGenerator[str, None]`
4. **Public `get_tickers()`** — added to `GBMSimulator` to avoid private attribute access
5. **Correlation constants cleaned up** — removed unused `DEFAULT_CORR`, consolidated into `CROSS_GROUP_CORR`
6. **Unused test imports removed** — `pytest`, `math`, `asyncio` cleaned from 4 test files
7. **Massive test mocks fixed** — `source._client` set in tests, patches target correct names

### Follow-up: Session Open Price & Router Fix

Added after the PLAN.md contract review (§6 of `PLAN.md`):

- **Session open price** — every `PriceUpdate` carries `session_open` and `session_change_percent`, which drive the "daily change %" column and are included in the SSE payload. The simulator uses the first price seen per ticker; Massive uses the previous-day close (`prev_day.close`) when valid, otherwise the first price seen. `PriceCache.update(..., session_open=...)` lets a source set it explicitly; `remove()` resets it.
- **Duplicate SSE route** — `create_stream_router()` previously added routes to a shared module-level router, so calling it twice registered `/api/stream/prices` twice. It now builds a new `APIRouter` per call.

### Follow-up: PLAN.md Review (December 2026)

- **Massive timestamp bug (PR #3)** — the client read `last_trade.timestamp`, which the SDK's `LastTrade` doesn't have; every snapshot was skipped, so Massive mode never priced anything. It now reads `sip_timestamp / 1e9` (nanoseconds) and skips snapshots with no last trade. The `MagicMock` fixtures had hidden the bug.
- **Price continuity (PR #6)** — `start(tickers, initial_prices)` lets simulated prices carry on after a restart. The backend still has to persist them (`last_prices` table, PLAN.md §7).
- **Massive free plan (PR #6)** — the free Stocks Basic plan has no snapshot endpoint and end-of-day data only, so `MASSIVE_PLAN=free` (default) uses `MassiveEodDataSource`.
- **Still to do** (PLAN.md §1): factory reads config from the settings module instead of `os.environ`; `PriceCache.remove()` bumps `version`; SSE sends `{}` when nothing is tracked.

## Demo

A Rich terminal demo is available at `backend/market_data_demo.py`:

```bash
cd backend
uv run market_data_demo.py
```

Displays a live-updating dashboard with all 10 tickers, sparklines, color-coded direction arrows, and an event log for notable price moves. Runs 60 seconds or until Ctrl+C.

## Usage for Downstream Code

```python
from app.market import PriceCache, create_market_data_source

# Startup
cache = PriceCache()
source = create_market_data_source(cache)  # Reads MASSIVE_API_KEY, MASSIVE_PLAN
await source.start(
    ["AAPL", "GOOGL", "MSFT", ...],
    initial_prices={"AAPL": 191.20},  # last known prices, so simulated prices carry on
)

# Read prices
update = cache.get("AAPL")          # PriceUpdate or None
update.session_change_percent      # % change vs session open ("daily change")
price = cache.get_price("AAPL")     # float or None
all_prices = cache.get_all()        # dict[str, PriceUpdate]

# Dynamic watchlist
await source.add_ticker("TSLA")
await source.remove_ticker("GOOGL")

# Shutdown
await source.stop()
```
