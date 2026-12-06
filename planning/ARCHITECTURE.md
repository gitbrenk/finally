# FinAlly — Software Stack and Architecture

This document explains how FinAlly is built and why. The diagram shows the whole stack;
the sections below describe each layer, the choices behind it and the alternatives we
turned down. The specification itself is [PLAN.md](PLAN.md); this document records how it
was implemented.

**Keep this up to date.** Whenever the software stack changes (a new library, service,
data store, runtime version or deployment step), update this document _and_
[architecture.svg](architecture.svg) in the same pull request. After editing the SVG,
refresh the preview image `architecture-check.png` at the repo root.

![FinAlly software architecture](architecture.svg)

## The stack at a glance

| Layer | Technology | Version | Where |
|---|---|---|---|
| UI framework | Next.js (App Router), static export | 16.5 | `frontend/` |
| UI library | React | 19.3 | `frontend/` |
| Language (frontend) | TypeScript, strict mode | 5.9 | `frontend/` |
| Styling | Tailwind CSS | 4.3 | `frontend/src/app/globals.css` |
| Charts | TradingView Lightweight Charts (canvas) | 5.3 | main price chart, portfolio value chart |
| Treemap layout | d3-hierarchy | 3.1 | holdings heatmap |
| Runtime validation | zod | 4.6 | every API response and SSE event |
| API server | FastAPI on Uvicorn | 0.128 / 0.40 | `backend/app/` |
| Language (backend) | Python | 3.12 | `backend/` |
| Data models and config | Pydantic, pydantic-settings | 2.14 / 2.16 | `backend/app/config.py` |
| Database | SQLite via the standard-library `sqlite3` | — | `backend/app/db/` |
| Price simulation | NumPy (geometric Brownian motion) | 2.4 | `backend/app/market/` |
| Real market data (optional) | Massive (Polygon.io) Python client | 2.2 | `backend/app/market/` |
| LLM access | LiteLLM → OpenRouter → Cerebras, `openai/gpt-oss-120b` | 1.112 | `backend/app/services/chat.py` |
| Python packaging | uv (lockfile `uv.lock`) | latest | `backend/pyproject.toml` |
| JS packaging | npm (lockfile `package-lock.json`) | — | `frontend/package.json` |
| Container | Docker, multi-stage (Node 22 slim → Python 3.12 slim) | — | `Dockerfile` |
| Tests | pytest, Vitest + React Testing Library; Playwright E2E planned | — | `backend/tests/`, `frontend/src/**/*.test.*`, `test/` |

## Shape of the system

One Docker container runs one FastAPI process on port 8000. It serves three things:

1. **REST endpoints** under `/api/*` (portfolio, trades, watchlist, chat, health).
2. **A Server-Sent Events stream** at `/api/stream/prices`.
3. **The frontend**: the Next.js static export, mounted after the API routes so `/api/*`
   is never shadowed.

Inside the process, a background market data task writes to an in-memory price cache;
the SSE stream, trades and portfolio valuation all read from that cache. User state lives
in a single SQLite file on a Docker volume. The only outbound calls are to OpenRouter (AI
chat) and, if a key is set, Massive (market data).

### Why one container and one port

| Choice | Why | Turned down |
|---|---|---|
| Single container | Students run one command; nothing to orchestrate | docker-compose with separate frontend/backend/database services |
| Static Next.js export served by FastAPI | One origin, so no CORS, no second server, one port | Running `next start` as a Node server next to FastAPI |
| SQLite | Single user, no auth: no need for a database server; zero configuration; the file survives restarts on a volume | PostgreSQL |
| SSE for prices | Prices only flow server → browser; SSE is plain HTTP, reconnects by itself and is supported everywhere | WebSockets (two-way, more moving parts) |
| Market orders only | No order book, limit orders or partial fills: the portfolio math stays simple | Limit orders |

## Frontend

**Next.js App Router as a static export.** `next build` produces plain HTML/JS/CSS in
`out/`, which the Docker image copies to `backend/static/`. The page is a single client
component tree; there is no Next.js server at runtime. `next.config.ts` chooses its mode by
build phase: in development (`next dev`) it proxies `/api/*` to the backend at
`BACKEND_URL` (default `http://127.0.0.1:8000`); for builds it sets `output: "export"`.
The two can't be combined, because Next.js rejects rewrites in export mode.

**Live prices.** The browser opens one `EventSource`. Each event is the complete price map,
so the client replaces its map rather than merging. A small external store
(`src/lib/priceStore.ts`) holds the map, the connection status (green/yellow/red dot from
`EventSource.readyState`) and a per-ticker history buffer (one point per second, capped at
1,000) that feeds the sparklines and the main chart. Components read it with
`useSyncExternalStore`. The main chart subscribes to the store directly, so a new tick
updates the canvas without a React render.

**Live valuation.** Positions come from `GET /api/portfolio`; their current value is
computed in the browser from the latest SSE prices, so the header total, heatmap and
positions table move with the market without polling. The portfolio is re-fetched after
every trade or chat action and every 30 seconds.

**Validation at the boundary.** Every REST response and SSE event is parsed with zod
schemas that mirror the contract in PLAN.md §6 and §8. A backend change that breaks the
contract fails loudly instead of rendering wrong numbers.

**Charts.** Lightweight Charts draws to canvas, which keeps the high-frequency price chart
cheap. It has no treemap, so the heatmap uses d3-hierarchy's squarified layout rendered as
absolutely positioned elements. Sparklines are tiny inline SVG paths.

**Styling.** Tailwind CSS with a custom dark theme (tokens in `globals.css`), IBM Plex
Sans Condensed for text and IBM Plex Mono for numbers, loaded with `next/font` at build
time. The price flash is a CSS animation on an element that remounts on every tick.

## Backend

**FastAPI with a lifespan handler** (`backend/app/main.py`). Startup order: initialize the
database (create tables, seed, prune old snapshots) → start the market data source with
the tracked tickers and their last known prices → record a portfolio snapshot → start the
30-second snapshot task. Shutdown cancels the task, saves the last prices and stops the
source.

**Layering.** Routers (`app/api/`) only translate HTTP to function calls; business logic
lives in `app/services/` (portfolio, watchlist, market glue, chat). Errors are raised as
`AppError(code, message)` and rendered in one JSON shape, `{"error": {"code", "message"}}`,
with the status code taken from the error code. Request validation failures return
`400 invalid_request` instead of FastAPI's default 422.

**Configuration.** `app/config.py` (pydantic-settings) is the only reader of configuration.
Nothing reads `os.environ` directly, and keys are passed explicitly to the code that needs
them. `.env` is resolved from the project root, so `uv run` from `backend/` and the
container behave the same.

**Database.** Plain `sqlite3` with a schema file (`app/db/schema.sql`) and no ORM: seven
small tables, no migrations needed, lazy creation on startup. Every user-owned row carries
`user_id = "default"` so multi-user support would not need a schema change. Multi-table
writes (a trade touches cash, positions and the trade log) run in one transaction.

**Market data.** Three sources implement one `MarketDataSource` interface, and a factory
picks one from the settings:

- `SimulatorDataSource` (default, no key): geometric Brownian motion with correlated moves
  and occasional 2–5% events, ticking about every 500 ms.
- `MassiveEodDataSource` (Massive free plan): fetches the latest real closes once, then
  simulates movement from them.
- `MassiveDataSource` (Massive paid plan): polls live snapshots every 15 seconds.

All of them write to `PriceCache`, which keeps a version counter; the SSE router sends an
event only when the version changes. The tracked tickers are the union of the watchlist
and open positions, so a holding stays priced after it leaves the watchlist. Last prices
are saved to SQLite so simulated prices carry on after a restart instead of jumping.

**AI chat.** `services/chat.py` builds one system message (instructions plus the current
portfolio and watchlist as JSON), appends the last 20 messages and the new one, and calls
`litellm.acompletion` against OpenRouter with Cerebras as the provider. The call is async so
it never blocks the simulator or the SSE streams. The reply is a Pydantic structured
output (`message`, `trades`, `watchlist_changes`); invalid output is retried once. Actions
run automatically: watchlist changes first, then each trade independently through the same
validation as manual trades, and any failure is appended to the reply so the assistant
never claims a failed trade succeeded. `LLM_MOCK=true` swaps in deterministic responses for
tests.

Why LiteLLM through OpenRouter: one client API across providers, and Cerebras inference
is fast enough that the chat returns complete JSON without token streaming.

## Packaging and deployment

**Python with uv.** Dependencies are locked in `uv.lock`; the image installs them with
`uv sync --frozen --no-dev` in a cached layer before copying the app code.

**Multi-stage Dockerfile.** Stage 1 (Node 22 slim) runs `npm ci && npm run build`. Stage 2
(Python 3.12 slim) installs the backend and copies in the frontend export. The image mirrors
the repo layout (`/app/backend`, `/app/db`), so the backend's defaults resolve the same way
as in local development. It runs as a non-root user, exposes port 8000 and has a
`HEALTHCHECK` on `/api/health`.

**Data.** The SQLite file lives on the named volume `finally-data` at `/app/db`, so a
container can be stopped, rebuilt and restarted without losing the portfolio.

**Start/stop scripts.** `scripts/start_windows.ps1` and `scripts/start_mac.sh` build the
image if needed, run the container with the volume and `.env`, wait for the health check
and open the browser; the stop scripts remove the container and keep the volume. All are
safe to run repeatedly. `docker-compose.yml` is an optional alternative.

## Testing

| Level | Tool | What it covers |
|---|---|---|
| Backend unit and API | pytest, FastAPI `TestClient` | market data (GBM math, Massive parsing, cache, SSE), trades and P&L, chat parsing and execution, every endpoint's status codes and shapes |
| Frontend unit | Vitest, React Testing Library, jsdom | price store, live valuation, price flash, watchlist add/remove, trade bar, chat loading/actions/errors |
| End to end | Playwright against the Docker image with `LLM_MOCK=true` | planned (PLAN.md §12); the UI already carries the `data-testid` hooks |

## Choices worth revisiting

- **Image size (about 920 MB).** Mostly LiteLLM and NumPy and their dependencies. Calling
  OpenRouter's HTTP API directly would shrink it, at the cost of the provider abstraction.
- **Runtime versions.** Node 22 and Python 3.12 follow the plan; both have newer releases.
- **No authentication.** Fine for local use; a public deployment needs access control at
  the platform level or `LLM_MOCK=true` (PLAN.md §11).
