# FinAlly — AI Trading Workstation

## Project Specification

## 1. Vision

FinAlly (Finance Ally) is a visually stunning AI-powered trading workstation that streams live market data, lets users trade a simulated portfolio, and integrates an LLM chat assistant that can analyze positions and execute trades on the user's behalf. It looks and feels like a modern Bloomberg terminal with an AI copilot.

This is the capstone project for an agentic AI coding course. It is built entirely by Coding Agents demonstrating how orchestrated AI agents can produce a production-quality full-stack application. Agents interact through files in `planning/`.

### Build Status

| Component | Status | Reference |
|---|---|---|
| Market data (simulator, Massive client, price cache, SSE endpoint) | ✅ Complete — 122 tests passing (incl. session open price, price continuity, Massive free plan) | `planning/MARKET_DATA_SUMMARY.md` |
| Massive timestamp fix (client read a non-existent `last_trade.timestamp`, so Massive mode never priced anything) | ✅ Fixed (PR #3) | §6 |
| Price continuity across restarts (`start(tickers, initial_prices)`) and Massive free-plan source (`MassiveEodDataSource`, `MASSIVE_PLAN`) | ✅ Done (PR #6; `last_prices` table and wiring in `feat/backend-core`) | §6, §7 |
| Market data follow-ups: factory reads `MASSIVE_API_KEY`, `MASSIVE_PLAN` and `MASSIVE_POLL_INTERVAL` from settings (not `os.environ`); `PriceCache.remove()` bumps `version`; SSE sends `{}` when nothing is tracked | ✅ Done (`feat/backend-core`) | §5, §6 |
| Tracked-ticker union (watchlist + open positions) | ✅ Done (`feat/backend-core`) | §6 |
| Settings, database, portfolio, watchlist and health APIs, lifespan, static serving | ✅ Done (`feat/backend-core`) — 183 backend tests incl. chat | §5, §7, §8 |
| Chat API (LLM + mock mode) | ✅ Done (`feat/chat`) — live OpenRouter call not yet smoke-tested (no key) | §9 |
| Frontend | ✅ Done (`feat/frontend`) — static export; 21 Vitest tests; checked in a browser against the backend (mock LLM) | §10 |
| Docker, scripts | ✅ Done (`feat/docker`) — image builds and runs healthy; start/stop scripts tested on Windows (PowerShell and Git Bash) | §11 |
| Repo hygiene: `.gitignore` (`lib/` → `/lib/`; add `db/*.db`, `node_modules/`, `.next/`, `out/`), `db/.gitkeep`, `.env.example` | ✅ Done (`feat/backend-core`) | §4, §5 |
| E2E tests | ⏳ To do | §12 |

Sections §6 and §8 are the **contract** between the frontend and backend agents. If an implementation needs to deviate from a documented payload, update this document first.

## 2. User Experience

### First Launch

The user runs a single Docker command (or a provided start script). A browser opens to `http://localhost:8000`. No login, no signup. They immediately see:

- A watchlist of 10 default tickers with live-updating prices in a grid
- $10,000 in virtual cash
- A dark, data-rich trading terminal aesthetic
- An AI chat panel ready to assist

### What the User Can Do

- **Watch prices stream** — prices flash green (uptick) or red (downtick) with subtle CSS animations that fade
- **View sparkline mini-charts** — price action beside each ticker in the watchlist, accumulated on the frontend from the SSE stream since page load (sparklines fill in progressively)
- **Click a ticker** to see a larger detailed chart in the main chart area
- **Buy and sell shares** — market orders only, instant fill at current price, no fees, no confirmation dialog
- **Monitor their portfolio** — a heatmap (treemap) showing positions sized by weight and colored by P&L, plus a P&L chart tracking total portfolio value over time
- **View a positions table** — ticker, quantity, average cost, current price, unrealized P&L, % change
- **Chat with the AI assistant** — ask about their portfolio, get analysis, and have the AI execute trades and manage the watchlist through natural language
- **Manage the watchlist** — add/remove tickers manually or via the AI chat

### Visual Design

- **Dark theme**: backgrounds around `#0d1117` or `#1a1a2e`, muted gray borders, no pure black
- **Price flash animations**: brief green/red background highlight on price change, fading over ~500ms via CSS transitions
- **Connection status indicator**: a small colored dot (green = connected, yellow = reconnecting, red = disconnected) visible in the header
- **Professional, data-dense layout**: inspired by Bloomberg/trading terminals — every pixel earns its place
- **Responsive but desktop-first**: optimized for wide screens, functional on tablet

### Color Scheme
- Accent Yellow: `#ecad0a`
- Blue Primary: `#209dd7`
- Purple Secondary: `#753991` (submit buttons)

## 3. Architecture Overview

### Single Container, Single Port

```
┌─────────────────────────────────────────────────┐
│  Docker Container (port 8000)                   │
│                                                 │
│  FastAPI (Python/uv)                            │
│  ├── /api/*          REST endpoints             │
│  ├── /api/stream/*   SSE streaming              │
│  └── /*              Static file serving         │
│                      (Next.js export)            │
│                                                 │
│  SQLite database (volume-mounted)               │
│  Background task: market data polling/sim        │
└─────────────────────────────────────────────────┘
```

- **Frontend**: Next.js with TypeScript, built as a static export (`output: 'export'`), served by FastAPI as static files
- **Backend**: FastAPI (Python), managed as a `uv` project
- **Database**: SQLite, single file at `db/finally.db`, volume-mounted for persistence
- **Real-time data**: Server-Sent Events (SSE) — simpler than WebSockets, one-way server→client push, works everywhere
- **AI integration**: LiteLLM → OpenRouter (Cerebras for fast inference), with structured outputs for trade execution
- **Market data**: Environment-variable driven — simulator by default, real data via Massive API if key provided

### Why These Choices

| Decision | Rationale |
|---|---|
| SSE over WebSockets | One-way push is all we need; simpler, no bidirectional complexity, universal browser support |
| Static Next.js export | Single origin, no CORS issues, one port, one container, simple deployment |
| SQLite over Postgres | No auth = no multi-user = no need for a database server; self-contained, zero config |
| Single Docker container | Students run one command; no docker-compose for production, no service orchestration |
| uv for Python | Fast, modern Python project management; reproducible lockfile; what students should learn |
| Market orders only | Eliminates order book, limit order logic, partial fills — dramatically simpler portfolio math |

---

### Explain Software Stack Choices

Write a document explaining the software design and architecture choices of this project along with a graphic that shows the entire software stack with its project components. Whenever changes to the software stack are made, update the document and the graphic.

Done: [`planning/ARCHITECTURE.md`](ARCHITECTURE.md) with the diagram [`planning/architecture.svg`](architecture.svg).

## 4. Directory Structure

```
finally/
├── frontend/                 # Next.js TypeScript project (static export)
├── backend/                  # FastAPI uv project (Python)
│   └── app/db/               # Schema definitions, seed data, migration logic
├── planning/                 # Project-wide documentation for agents
│   ├── PLAN.md               # This document
│   └── ...                   # Additional agent reference docs
├── scripts/
│   ├── start_mac.sh          # Launch Docker container (macOS/Linux)
│   ├── stop_mac.sh           # Stop Docker container (macOS/Linux)
│   ├── start_windows.ps1     # Launch Docker container (Windows PowerShell)
│   └── stop_windows.ps1      # Stop Docker container (Windows PowerShell)
├── test/                     # Playwright E2E tests + docker-compose.test.yml
├── db/                       # Volume mount target (SQLite file lives here at runtime)
│   └── .gitkeep              # Directory exists in repo; finally.db is gitignored
├── Dockerfile                # Multi-stage build (Node → Python)
├── docker-compose.yml        # Optional convenience wrapper
├── .env                      # Environment variables (gitignored, .env.example committed)
└── .gitignore
```

### Key Boundaries

- **`frontend/`** is a self-contained Next.js project. It knows nothing about Python. It talks to the backend via `/api/*` endpoints and `/api/stream/*` SSE endpoints. Internal structure is up to the Frontend Engineer agent.
- **`backend/`** is a self-contained uv project with its own `pyproject.toml`. It owns all server logic including database initialization, schema, seed data, API routes, SSE streaming, market data, and LLM integration. Internal structure is up to the Backend/Market Data agents.
- **`backend/app/db/`** contains schema SQL definitions and seed logic. The backend initializes the database at application startup (FastAPI lifespan) — creating tables and seeding default data if the SQLite file doesn't exist or tables are missing.
- **`db/`** at the top level is the runtime volume mount point. The SQLite file (`db/finally.db`) is created here by the backend and persists across container restarts via Docker volume. The path is configurable via `DB_PATH` (see §5) so local `uv run` from `backend/` and the container resolve the same file.
- **`planning/`** contains project-wide documentation, including this plan. All agents reference files here as the shared contract.
- **`test/`** contains Playwright E2E tests and supporting infrastructure (e.g., `docker-compose.test.yml`). Unit tests live within `frontend/` and `backend/` respectively, following each framework's conventions.
- **`scripts/`** contains start/stop scripts that wrap Docker commands.

---

## 5. Environment Variables

```bash
# Required: OpenRouter API key for LLM chat functionality
OPENROUTER_API_KEY=your-openrouter-api-key-here

# Optional: Massive (Polygon.io) API key for real market data
# If not set, the built-in market simulator is used (recommended for most users)
MASSIVE_API_KEY=

# Optional: your Massive plan. "free" (default, Stocks Basic) or "paid" (Starter or above)
MASSIVE_PLAN=free

# Optional: Set to "true" for deterministic mock LLM responses (testing)
LLM_MOCK=false

# Optional: SQLite file location. Default: <project root>/db/finally.db
# (the Dockerfile sets DB_PATH=/app/db/finally.db)
DB_PATH=

# Optional: Massive poll interval in seconds, paid plan only (default 15)
MASSIVE_POLL_INTERVAL=15
```

### Behavior

- If `MASSIVE_API_KEY` is set and `MASSIVE_PLAN=paid` → backend polls Massive's live snapshot endpoint
- If `MASSIVE_API_KEY` is set and `MASSIVE_PLAN` is `free` or unset → backend loads real end-of-day closes from Massive and the simulator moves prices from them (§6)
- If `MASSIVE_API_KEY` is absent or empty → backend uses the built-in market simulator
- If `LLM_MOCK=true` → backend returns deterministic mock LLM responses (for E2E tests)
- The backend reads `.env` from the project root (mounted into the container or read via docker `--env-file`). For local development the settings module resolves `.env` relative to the project root (the parent of `backend/`), not the current working directory, so `uv run` from `backend/` works.
- All configuration is read through a single settings module (pydantic-settings). **The settings object is the only reader of configuration**: nothing reads `os.environ` directly. pydantic-settings does not export `.env` values into `os.environ`, so code that needs a key gets it passed in explicitly — e.g. `create_market_data_source(cache, api_key=settings.massive_api_key)` and `acompletion(..., api_key=settings.openrouter_api_key)`. (Otherwise local `uv run` silently ignores keys in `.env`; Docker's `--env-file` hides the bug.)
- If `OPENROUTER_API_KEY` is missing and `LLM_MOCK` is not `true`, the app still starts normally; `POST /api/chat` returns `502 llm_error` with message `"OPENROUTER_API_KEY not set"`.

---

## 6. Market Data

### Two Implementations, One Interface

The simulator, the Massive paid client and the Massive free-plan source all implement the same abstract interface. The backend selects which to use based on the environment variables. All downstream code (SSE streaming, price cache, frontend) is agnostic to the source.

`start(tickers, initial_prices=None)` takes the last known price per ticker (persisted in `last_prices`, §7). **Simulated prices carry on from the last price after a restart** instead of resetting to seed or random prices, so persisted positions and the P&L chart don't jump. Sources that read live real prices (Massive paid) ignore `initial_prices`.

### Simulator (Default)

- Generates prices using geometric Brownian motion (GBM) with configurable drift and volatility per ticker
- Updates at ~500ms intervals
- Correlated moves across tickers (e.g., tech stocks move together)
- Occasional random "events" — sudden 2-5% moves on a ticker for drama
- Starts each ticker from, in order: its carried-on price (`initial_prices`), else a realistic seed price (e.g., AAPL ~$190, GOOGL ~$175), else a random price in $50–$300
- A ticker that is removed and re-added in the same run continues from its last price
- Runs as an in-process background task — no external dependencies

### Massive API (Optional)

Massive must work on the **free plan**. Massive's free "Stocks Basic" plan does **not** include the snapshot endpoint and has end-of-day data only (5 calls/min); intraday data (15-minute delayed or real-time) starts with the paid Starter plan. So there are two modes, chosen by `MASSIVE_PLAN`:

**Free plan (`MASSIVE_PLAN=free`, default) — real closes, simulated movement**
- At startup, fetch the latest real closes with grouped daily (`GET /v2/aggs/grouped/locale/us/market/stocks/{date}`): one call returns every ticker. Walk back one day at a time (weekends, holidays, today's bar not yet published), at most 5 calls.
- Run the simulator from those closes. Carried-on prices (`initial_prices`) win over the close; tickers added later start at their real close (the grouped response covers the whole market).
- `session_open` is the real close, so "daily change %" is measured against it.
- If the fetch fails (bad key, network, rate limit), log an error and fall back to seed prices — the app still starts.
- The frontend labels prices as simulated from the last close (§8 health `"massive_eod"`, §10 header).

**Paid plan (`MASSIVE_PLAN=paid`) — live snapshots**
- REST API polling (not WebSocket) of the full-market snapshot endpoint for the union of all tracked tickers, every `MASSIVE_POLL_INTERVAL` seconds (default 15; 2–15 depending on tier)
- Parses REST response into the same format as the simulator. The price is `lastTrade.p` (SDK: `last_trade.price`); the trade timestamp is `lastTrade.t` (SDK: `last_trade.sip_timestamp`) in Unix **nanoseconds** — divide by 1e9. A snapshot with no `lastTrade` (e.g. data cleared overnight) leaves the ticker unpriced (`no_price`).

### Shared Price Cache

- A single background task (simulator or Massive poller) writes to an in-memory price cache
- The cache holds the latest price, previous price, and timestamp for each ticker
- SSE streams read from this cache and push updates to connected clients
- This architecture supports future multi-user scenarios without changes to the data layer
- A ticker may be in the data source before its first price arrives (e.g. Massive before the first poll completes). Code that needs a price (trades, valuation) must treat "no price in cache" as an explicit case — see §8.

### Tracked Tickers

The set of tickers the market data source tracks is the **union of the watchlist and every ticker with an open position**. Removing a ticker from the watchlist while holding shares keeps it tracked so the position can still be valued; it stops being tracked when the position is fully sold *and* it is not on the watchlist. On startup the source is started with this union, read from the database.

### Session Open Price ("Daily Change")

The simulator has no real previous close, so "daily change %" is defined against a **session open price**:

- **Simulator**: the first price recorded for the ticker since the data source started (i.e. the seed price, or the random start price for a non-seeded ticker).
- **Massive paid**: the previous day's close from the snapshot (`prevDay.c`) when present, otherwise the first price seen since start.
- **Massive free**: the latest real close from grouped daily.

The price cache stores this per ticker and the SSE payload exposes it (below). Implemented in `PriceCache.update(..., session_open=...)` and `PriceUpdate.session_change_percent`.

### SSE Streaming

- Endpoint: `GET /api/stream/prices`
- Long-lived SSE connection; client uses native `EventSource` API
- The first message is `retry: 1000` (browser reconnects 1s after a drop)
- The server checks the price cache every ~500ms and sends an event **only when the cache has changed** (version counter). With Massive polling every 15s, events arrive at that cadence instead.
- Each event is a single `data:` line holding **a JSON object of all tracked tickers keyed by symbol** (not one event per ticker):

```json
{
  "AAPL": {
    "ticker": "AAPL",
    "price": 190.52,
    "previous_price": 190.41,
    "timestamp": 1764950400.123,
    "change": 0.11,
    "change_percent": 0.0578,
    "direction": "up",
    "session_open": 190.00,
    "session_change_percent": 0.2737
  },
  "MSFT": { "...": "..." }
}
```

- `timestamp` is Unix seconds (float). `change` / `change_percent` / `direction` are relative to the **previous tick** (drive the flash animation); `session_open` / `session_change_percent` drive the "daily change %" column.
- A ticker with no price yet is simply absent from the object.
- **Each event is the complete current state.** The client **replaces** its price map with each event; it does not merge. Removing a ticker bumps the cache version, so an event without it is sent promptly; when nothing is tracked the server sends `data: {}`.
- Client handles reconnection automatically (EventSource has built-in retry)

---

## 7. Database

### SQLite with Lazy Initialization

The backend checks for the SQLite database at application startup. If the file doesn't exist or tables are missing, it creates the schema and seeds default data. This means:

- No separate migration step
- No manual database setup
- Fresh Docker volumes start with a clean, seeded database automatically

### Schema

All tables except `users_profile` include a `user_id` column defaulting to `"default"` (in `users_profile` the user is identified by its primary key `id`). This is hardcoded for now (single-user) but enables future multi-user support without schema migration.

All timestamps are stored as UTC ISO-8601 strings (e.g. `2026-12-05T14:30:00.123Z`). All writes that touch more than one table (e.g. a trade updates `users_profile`, `positions` and `trades`) run in a single SQLite transaction.

**users_profile** — User state (cash balance)
- `id` TEXT PRIMARY KEY (default: `"default"`)
- `cash_balance` REAL (default: `10000.0`)
- `created_at` TEXT (ISO timestamp)

**watchlist** — Tickers the user is watching
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `added_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`

**positions** — Current holdings (one row per ticker per user)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `quantity` REAL (fractional shares supported)
- `avg_cost` REAL
- `updated_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`
- Position math: a buy updates `avg_cost` to the quantity-weighted average; a sell leaves `avg_cost` unchanged. If a sell leaves `quantity < 1e-6`, the row is deleted (avoids floating-point dust). Realized P&L is not stored — it is out of scope; the P&L chart reflects total value.

**trades** — Trade history (append-only log)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `side` TEXT (`"buy"` or `"sell"`)
- `quantity` REAL (fractional shares supported)
- `price` REAL
- `executed_at` TEXT (ISO timestamp)

**portfolio_snapshots** — Portfolio value over time (for P&L chart). Recorded once at startup (so the chart has a first point on a fresh launch), every 30 seconds by a background task, and immediately after each trade execution. At ~2,900 rows/day this grows unbounded: on startup, delete snapshots older than 7 days, and `/api/portfolio/history` downsamples to at most 500 points.
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `total_value` REAL
- `recorded_at` TEXT (ISO timestamp)

**last_prices** — Last known price per ticker, so simulated prices carry on after a restart (§6). Market state, not user state, so it has no `user_id` (an exception to the rule above).
- `ticker` TEXT PRIMARY KEY
- `price` REAL
- `updated_at` TEXT (ISO timestamp)
- Upserted from the price cache for all tracked tickers by the 30-second snapshot task and once on shutdown. Read on startup and passed to `source.start(tickers, initial_prices=...)`.

**chat_messages** — Conversation history with LLM
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `role` TEXT (`"user"` or `"assistant"`)
- `content` TEXT
- `actions` TEXT (JSON — trades executed, watchlist changes made; null for user messages)
- `created_at` TEXT (ISO timestamp)

### Startup and Shutdown Order (FastAPI lifespan)

1. Initialize the database (create tables, seed if needed); delete snapshots older than 7 days.
2. Read the tracked tickers (watchlist ∪ open positions) and `last_prices`, then `await source.start(tickers, initial_prices=last_prices)` — for Massive this includes the first poll (paid) or the closes fetch (free).
3. Record the startup portfolio snapshot (after step 2, so positions are valued at cached prices, not `avg_cost`).
4. Start the 30-second snapshot task.

On shutdown: cancel the snapshot task, write `last_prices` from the price cache, then `await source.stop()`.

### Default Seed Data

- One user profile: `id="default"`, `cash_balance=10000.0`
- Ten watchlist entries: AAPL, GOOGL, MSFT, AMZN, TSLA, NVDA, META, JPM, V, NFLX

---

## 8. API Endpoints

### Market Data
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/stream/prices` | SSE stream of live price updates |

### Portfolio
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/portfolio` | Current positions, cash balance, total value, unrealized P&L |
| POST | `/api/portfolio/trade` | Execute a trade: `{ticker, quantity, side}` |
| GET | `/api/portfolio/history` | Portfolio value snapshots over time (for P&L chart) |

### Watchlist
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/watchlist` | Current watchlist tickers with latest prices |
| POST | `/api/watchlist` | Add a ticker: `{ticker}` |
| DELETE | `/api/watchlist/{ticker}` | Remove a ticker |

### Chat
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/chat` | Send a message, receive complete JSON response (message + executed actions) |

### System
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check (for Docker/deployment) |

### Conventions

- All requests and responses are JSON. Tickers are normalized to upper case and must match `^[A-Z][A-Z0-9.]{0,9}$`.
- Prices and money values are numbers (floats) in USD; timestamps in REST responses are UTC ISO-8601 strings.
- All `*_percent` fields (in SSE and REST) are **percentages, not fractions**: `1.5` means 1.5 %.
- Request validation failures (malformed JSON, missing field, wrong type) return `400 invalid_request` in the error shape below — the backend installs a `RequestValidationError` handler so FastAPI's default `422 {"detail": [...]}` never reaches the client.
- Errors use one shape with an appropriate status code:

```json
{ "error": { "code": "insufficient_cash", "message": "Need $1,905.20, have $1,200.00" } }
```

| Status | `code` values |
|---|---|
| 400 | `invalid_request`, `invalid_ticker`, `invalid_quantity`, `invalid_side`, `insufficient_cash`, `insufficient_shares`, `no_price` |
| 404 | `not_found` (e.g. removing a ticker not on the watchlist) |
| 409 | `already_exists` (adding a ticker already on the watchlist) |
| 502 | `llm_error` (LLM call failed or returned unparseable output) |

### Trade Rules (manual and AI trades)

- `quantity` must be > 0 and is rounded to 4 decimal places; a quantity that rounds to 0 is rejected with `invalid_quantity`. `side` is `"buy"` or `"sell"`.
- The fill price is the current price in the price cache. If the ticker has no cached price (not tracked, or no price received yet), the trade is rejected with `no_price`. Trading a ticker that is tracked only because of an open position is allowed (sells of held positions always work once priced).
- Buys require `cash_balance >= quantity × price`; sells require `quantity <= shares held`.
- A trade is atomic: cash, position and trade log update in one transaction, then a portfolio snapshot is recorded.

### Watchlist Rules

- `POST /api/watchlist` validates the ticker format. In simulator mode any well-formed symbol is accepted (non-seeded tickers start at a random price in $50–$300). In Massive mode the ticker is added, and if the first poll returns no data for it, it stays on the watchlist with no price (shown as "—" in the UI).
- Removing a ticker you still hold keeps it tracked for pricing (§6 Tracked Tickers).

### Response Shapes

**`GET /api/portfolio`**

```json
{
  "cash_balance": 8095.10,
  "positions_value": 1905.20,
  "total_value": 10000.30,
  "unrealized_pnl": 0.30,
  "positions": [
    {
      "ticker": "AAPL",
      "quantity": 10,
      "avg_cost": 190.49,
      "current_price": 190.52,
      "market_value": 1905.20,
      "unrealized_pnl": 0.30,
      "unrealized_pnl_percent": 0.0157,
      "weight_percent": 19.05
    }
  ]
}
```

A position with no cached price uses `avg_cost` as its `current_price` (P&L 0) so totals stay defined.

**`POST /api/portfolio/trade`** — request `{"ticker": "AAPL", "quantity": 10, "side": "buy"}`; response `200`:

```json
{
  "trade": { "id": "uuid", "ticker": "AAPL", "side": "buy", "quantity": 10, "price": 190.52, "executed_at": "2026-12-05T14:30:00.123Z" },
  "portfolio": { "...": "same shape as GET /api/portfolio" }
}
```

**`GET /api/portfolio/history`** — `{"snapshots": [{"recorded_at": "2026-12-05T14:30:00Z", "total_value": 10000.30}, ...]}`, oldest first, at most 500 points.

**`GET /api/watchlist`** — `{"tickers": [{"ticker": "AAPL", "price": 190.52, "session_change_percent": 0.27, "added_at": "..."}, ...]}`. `price` / `session_change_percent` are `null` when no price is cached yet. The frontend uses this for the initial list; live values come from SSE.

**`POST /api/watchlist`** — request `{"ticker": "PYPL"}`; response `201` with the added entry in the same shape as an item above.

**`DELETE /api/watchlist/{ticker}`** — `204` on success.

**`POST /api/chat`** — request `{"message": "Buy 10 AAPL"}`; response `200`:

```json
{
  "id": "uuid",
  "message": "Done — bought 10 AAPL at $190.52.",
  "actions": {
    "trades": [
      { "ticker": "AAPL", "side": "buy", "quantity": 10, "status": "executed", "price": 190.52 },
      { "ticker": "TSLA", "side": "buy", "quantity": 500, "status": "failed", "error": "insufficient_cash" }
    ],
    "watchlist_changes": [
      { "ticker": "PYPL", "action": "add", "status": "applied" },
      { "ticker": "AAPL", "action": "add", "status": "failed", "error": "already_exists" }
    ]
  },
  "created_at": "2026-12-05T14:30:01Z"
}
```

- Trade results carry `price` only when `status` is `"executed"`, and `error` only when it is `"failed"`.
- Watchlist changes mirror the trade shape: `status` is `"applied"` or `"failed"`; on failure `error` is `already_exists` (add of a ticker already watched), `not_found` (remove of a ticker not watched) or `invalid_ticker`.

`GET /api/chat` is not required; the frontend starts with an empty chat panel on page load (history lives in the DB for LLM context only).

**`GET /api/health`** — `{"status": "ok", "market_data": "simulator" | "massive" | "massive_eod"}` (`massive_eod` = Massive free plan: real closes, simulated movement).

---

## 9. LLM Integration

When writing code to make calls to LLMs, use cerebras-inference skill to use LiteLLM via OpenRouter to the `openrouter/openai/gpt-oss-120b` model with Cerebras as the inference provider. Structured Outputs should be used to interpret the results.

There is an OPENROUTER_API_KEY in the .env file in the project root.

### How It Works

When the user sends a chat message, the backend:

1. Loads the user's current portfolio context (cash, positions with P&L, watchlist with live prices, total portfolio value)
2. Loads recent conversation history from the `chat_messages` table (the last 20 messages)
3. Constructs a prompt with a system message, portfolio context, conversation history, and the user's new message
4. Calls the LLM via LiteLLM → OpenRouter, requesting structured output, using the cerebras-inference skill. Use the async `await litellm.acompletion(...)` (same arguments as the skill's `completion`) with `timeout=30` — the synchronous call would block the event loop, stalling the simulator, SSE streams and snapshot task
5. Parses the complete structured JSON response
6. Auto-executes any trades or watchlist changes specified in the response
7. Stores the message and executed actions in `chat_messages`
8. Returns the complete JSON response to the frontend (no token-by-token streaming — Cerebras inference is fast enough that a loading indicator is sufficient)

### Structured Output Schema

The LLM is instructed to respond with JSON matching this schema:

```json
{
  "message": "Your conversational response to the user",
  "trades": [
    {"ticker": "AAPL", "side": "buy", "quantity": 10}
  ],
  "watchlist_changes": [
    {"ticker": "PYPL", "action": "add"}
  ]
}
```

- `message` (required): The conversational text shown to the user
- `trades` (required, may be empty): Array of trades to auto-execute. Each trade goes through the same validation as manual trades (sufficient cash for buys, sufficient shares for sells)
- `watchlist_changes` (required, may be empty): Array of watchlist modifications
- In the Pydantic response model: `side: Literal["buy", "sell"]`, `action: Literal["add", "remove"]`, `quantity > 0`. Every property is required (empty arrays allowed) because strict structured-output modes require it.

### Auto-Execution

Trades specified by the LLM execute automatically — no confirmation dialog. This is a deliberate design choice:
- It's a simulated environment with fake money, so the stakes are zero
- It creates an impressive, fluid demo experience
- It demonstrates agentic AI capabilities — the core theme of the course

If a trade fails validation (e.g., insufficient cash), the error is included in the chat response so the LLM can inform the user.

**Execution order and atomicity:**

1. Watchlist changes are applied first (so "add PYPL and buy 5" works — the new ticker is tracked before the trade).
2. Trades then execute in the order given, **each independently** — a failure does not roll back earlier trades or stop later ones. Each result carries `status: "executed"` or `"failed"` with an error code (§8).
3. A trade for a ticker that was just added but has no price yet fails with `no_price`. (In simulator mode the price is available immediately after the add.)
4. Because the LLM's `message` is written before execution, when any action fails the backend appends a short system-generated line to the message (e.g. "⚠ TSLA buy failed: insufficient cash") so the user is never told a failed trade succeeded.

**Failure handling:**

- LLM call timeout is 30 seconds.
- On a timeout, provider error, or a response that fails schema validation after one retry, `/api/chat` returns `502 llm_error`. The user's message is stored; no assistant message or actions are stored. The frontend shows an inline error with a retry option.

### System Prompt Guidance

The LLM should be prompted as "FinAlly, an AI trading assistant" with instructions to:
- Analyze portfolio composition, risk concentration, and P&L
- Suggest trades with reasoning
- Execute trades when the user asks or agrees
- Manage the watchlist proactively
- Be concise and data-driven in responses
- Always respond with valid structured JSON

### LLM Mock Mode

When `LLM_MOCK=true`, the backend returns deterministic mock responses instead of calling OpenRouter. This enables:
- Fast, free, reproducible E2E tests
- Development without an API key
- CI/CD pipelines

Mock rules (case-insensitive match on the user message; the mock output goes through the same execution path as a real response):

| User message pattern | Mock response |
|---|---|
| `buy <qty> <TICKER>` | `message: "Buying <qty> <TICKER>."`, one buy trade |
| `sell <qty> <TICKER>` | `message: "Selling <qty> <TICKER>."`, one sell trade |
| `add <TICKER>` / `watch <TICKER>` | `message: "Adding <TICKER> to your watchlist."`, one add |
| `remove <TICKER>` | `message: "Removing <TICKER> from your watchlist."`, one remove |
| `fail` | Simulates an LLM failure → `502 llm_error` |
| anything else | `message: "Mock response: I received your message."`, no actions |

---

## 10. Frontend Design

### Layout

The frontend is a single-page application with a dense, terminal-inspired layout. The specific component architecture and layout system is up to the Frontend Engineer, but the UI should include these elements:

- **Watchlist panel** — grid/table of watched tickers with: ticker symbol, current price (flashing green/red on change), daily change % (`session_change_percent` from SSE, §6), and a sparkline mini-chart (accumulated from SSE since page load)
- **Main chart area** — larger chart for the currently selected ticker, with at minimum price over time. Clicking a ticker in the watchlist selects it here. There is no historical price endpoint: like the sparklines, it shows prices accumulated from SSE since page load. The frontend keeps a capped buffer per ticker (e.g. last 1,000 points).
- **Portfolio heatmap** — treemap visualization where each rectangle is a position, sized by portfolio weight, colored by P&L (green = profit, red = loss)
- **P&L chart** — line chart showing total portfolio value over time, using data from `portfolio_snapshots`
- **Positions table** — tabular view of all positions: ticker, quantity, avg cost, current price, unrealized P&L, % change
- **Trade bar** — simple input area: ticker field, quantity field, buy button, sell button. Market orders, instant fill.
- **AI chat panel** — docked/collapsible sidebar. Message input, scrolling conversation history, loading indicator while waiting for LLM response. Trade executions and watchlist changes shown inline as confirmations.
- **Header** — portfolio total value (updating live), connection status indicator, cash balance, and a small data-source label from `GET /api/health` (e.g. "Simulated", "Live", or "Simulated from last close" for `massive_eod`). The live total is computed on the frontend as `cash_balance + Σ(quantity × latest SSE price)` using positions from `GET /api/portfolio`; the frontend re-fetches `/api/portfolio` after every trade or chat response that executed actions.

### Technical Notes

- Use `EventSource` for SSE connection to `/api/stream/prices`
- Charting: TradingView Lightweight Charts (canvas) for the main price chart and P&L chart; sparklines as small inline SVG or canvas. Lightweight Charts has no treemap, so the heatmap uses a squarified layout (e.g. `d3-hierarchy` `treemap()`) rendered as absolutely positioned divs or canvas. (Recharts is SVG-based, not canvas; acceptable for the treemap but not preferred for the high-frequency price charts.)
- Package manager: npm (lockfile `package-lock.json` committed), matching the Dockerfile
- Price flash effect: on receiving a new price, briefly apply a CSS class with background color transition, then remove it
- All API calls go to the same origin (`/api/*`) — no CORS configuration needed
- Tailwind CSS for styling with a custom dark theme

---

## 11. Docker & Deployment

### Multi-Stage Dockerfile

```
Stage 1: Node 22 LTS slim (Node 20 reached end-of-life in April 2026)
  - Copy frontend/
  - npm ci && npm run build (produces static export in out/)

Stage 2: Python 3.12 slim
  - Install uv
  - Copy backend/
  - uv sync --frozen --no-dev (install Python dependencies from lockfile)
  - Copy frontend build output into backend/static/
  - Create a non-root user; create /app/db owned by that user (so a fresh named volume is writable)
  - Run as the non-root user
  - Expose port 8000
  - HEALTHCHECK against /api/health
  - CMD: uvicorn serving FastAPI app
```

A `.dockerignore` excludes `node_modules/`, `.venv/`, `.next/`, `out/`, `db/*.db` and `.env`.

FastAPI serves the static frontend files and all API routes on port 8000. API routers are registered before the static mount so `/api/*` is never shadowed. The app is a single page, so serving `out/index.html` at `/` (via `StaticFiles(directory=..., html=True)`) is sufficient; no client-side routes are needed.

### Docker Volume

The SQLite database persists via a named Docker volume:

```bash
docker run -v finally-data:/app/db -p 8000:8000 --env-file .env finally
```

Image layout mirrors the repo: the backend lives at `/app/backend` and the frontend export at `/app/backend/static` (where the backend serves it from), so the project root is `/app` and the default database path is `/app/db/finally.db` even if `.env` sets an empty `DB_PATH=`. The Dockerfile also sets `ENV DB_PATH=/app/db/finally.db`. The named volume `finally-data` is mounted at `/app/db`, and the backend writes `finally.db` there. (The project's own `db/` directory is used only for local `uv run`, or if you choose a bind mount instead of the named volume.)

### Start/Stop Scripts

**`scripts/start_mac.sh`** (macOS/Linux):
- Builds the Docker image if not already built (or if `--build` flag passed)
- Runs the container with the volume mount, port mapping, and `.env` file
- Prints the URL to access the app
- Optionally opens the browser

**`scripts/stop_mac.sh`** (macOS/Linux):
- Stops and removes the running container
- Does NOT remove the volume (data persists)

**`scripts/start_windows.ps1`** / **`scripts/stop_windows.ps1`**: PowerShell equivalents for Windows.

All scripts should be idempotent — safe to run multiple times.

### Optional Cloud Deployment

The container is designed to deploy to AWS App Runner, Render, or any container platform. A Terraform configuration for App Runner may be provided in a `deploy/` directory as a stretch goal, but is not part of the core build.

> **Warning:** the app has no authentication. A publicly reachable deployment lets anyone place trades and send chat messages that spend your OpenRouter credits. Restrict access (IP allowlist, basic auth at the platform level) or deploy with `LLM_MOCK=true`.

---

## 12. Testing Strategy

### Unit Tests (within `frontend/` and `backend/`)

**Backend (pytest)**:
- Market data: simulator generates valid prices, GBM math is correct, Massive API response parsing works, both implementations conform to the abstract interface
- Portfolio: trade execution logic, P&L calculations, edge cases (selling more than owned, buying with insufficient cash, selling at a loss)
- LLM: structured output parsing handles all valid schemas, graceful handling of malformed responses, trade validation within chat flow
- API routes: correct status codes, response shapes, error handling

**Frontend (React Testing Library or similar)**:
- Component rendering with mock data
- Price flash animation triggers correctly on price changes
- Watchlist CRUD operations
- Portfolio display calculations
- Chat message rendering and loading state

### E2E Tests (in `test/`)

**Infrastructure**: A separate `docker-compose.test.yml` in `test/` that spins up the app container plus a Playwright container. This keeps browser dependencies out of the production image.

**Environment**: Tests run with `LLM_MOCK=true` by default for speed and determinism.

**Key Scenarios**:
- Fresh start: default watchlist appears, $10k balance shown, prices are streaming
- Add and remove a ticker from the watchlist
- Buy shares: cash decreases, position appears, portfolio updates
- Sell shares: cash increases, position updates or disappears
- Portfolio visualization: heatmap renders with correct colors, P&L chart has data points
- AI chat (mocked): send `buy 1 AAPL`, receive a response, trade execution appears inline; send `fail` and see the error state (mock rules in §9)
- SSE resilience: `page.route(...)` only intercepts **new** requests, so it cannot cut a stream that is already open. Install `page.route('**/api/stream/prices', r => r.abort())` first, then force a new connection (e.g. `page.reload()`); verify the status dot is yellow, then `page.unroute(...)` and verify it returns to green and prices resume. Dot states: green = `EventSource.OPEN`, yellow = `CONNECTING` (EventSource is retrying), red = `CLOSED`.

Test selectors: the frontend adds `data-testid` attributes on key elements (watchlist rows `watchlist-row-<TICKER>`, `cash-balance`, `total-value`, `connection-status`, `chat-input`, `chat-message`, `position-row-<TICKER>`) so E2E tests don't depend on layout or styling.
