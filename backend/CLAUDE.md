# Backend — Developer Guide

## Project Setup

```bash
cd backend
uv sync --extra dev   # Install all dependencies including test/lint tools
```

## Market Data API

The market data subsystem lives in `app/market/`. Use these imports:

```python
from app.market import PriceCache, PriceUpdate, MarketDataSource, create_market_data_source
```

### Core Types

- **`PriceUpdate`** — Immutable dataclass: `ticker`, `price`, `previous_price`, `timestamp`, `session_open`, plus properties `change`, `change_percent`, `direction` ("up"/"down"/"flat"), `session_change_percent` (vs session open — the "daily change %"), and `to_dict()` for JSON serialization.

- **`PriceCache`** — Thread-safe in-memory store. `update(..., session_open=None)` defaults the session open to the first price seen for the ticker; the `version` counter drives SSE change detection.

- **`MarketDataSource`** — Abstract interface implemented by `SimulatorDataSource`, `MassiveDataSource` (paid plan, live snapshots) and `MassiveEodDataSource` (free plan: real end-of-day closes moved by the simulator). Lifecycle: `start(tickers, initial_prices=None)` -> `add_ticker()` / `remove_ticker()` -> `stop()`. Pass the last persisted prices as `initial_prices` so simulated prices carry on after a restart; the paid Massive source ignores them.

- **`create_market_data_source(cache)`** — Factory. No `MASSIVE_API_KEY` → `SimulatorDataSource`; key with `MASSIVE_PLAN=paid` → `MassiveDataSource`; key otherwise (free plan, the default) → `MassiveEodDataSource`.

## Running Tests

```bash
uv run --extra dev pytest -v              # All tests
uv run --extra dev pytest --cov=app       # With coverage
uv run --extra dev ruff check app/ tests/ # Lint
```

## Demo

```bash
uv run market_data_demo.py   # Live terminal dashboard with simulated prices
```
