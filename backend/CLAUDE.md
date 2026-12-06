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

- **`create_market_data_source(cache, api_key, plan, poll_interval)`** — Factory; config is passed in from settings, never read from `os.environ`. No key → `SimulatorDataSource`; key with plan `paid` → `MassiveDataSource`; key otherwise (free plan, the default) → `MassiveEodDataSource`. `market_data_mode(api_key, plan)` gives the matching `/api/health` label.

## App Layout

- `app/config.py` — `get_settings()` (pydantic-settings): the only config reader; `.env` resolved from the project root.
- `app/db/` — `schema.sql` and `Database` (stdlib sqlite3; each `connect()` block is one transaction). `initialize()` creates tables, seeds a fresh DB and prunes snapshots older than 7 days.
- `app/services/` — business logic: `portfolio` (trades, valuation, snapshots, history), `watchlist`, `market` (ticker validation, tracked-ticker union, `sync_tracking`, `last_prices`), `chat` (structured-output LLM call via LiteLLM → OpenRouter/Cerebras, `LLM_MOCK` rules, auto-execution: watchlist changes first, then each trade independently). The model ID is `settings.llm_model`.
- `app/errors.py` — `AppError(code, message)`; handlers return `{"error": {"code", "message"}}` (validation errors → `400 invalid_request`).
- `app/api/` — thin routers; shared state via `get_state(request)`.
- `app/main.py` — `create_app(settings)` with the §7 lifespan order; serves `backend/static/` (the frontend export) if present.

Run locally: `uv run uvicorn app.main:app --reload` (port 8000).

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
