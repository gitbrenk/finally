# FinAlly — AI Trading Workstation

A visually stunning AI-powered trading workstation that streams live market data, simulates portfolio trading, and integrates an LLM chat assistant that can analyze positions and execute trades via natural language.

Built entirely by coding agents as a capstone project for an agentic AI coding course.

## Features

- **Live price streaming** via SSE with green/red flash animations
- **Simulated portfolio** — $10k virtual cash, market orders, instant fills
- **Portfolio visualizations** — heatmap (treemap), P&L chart, positions table
- **AI chat assistant** — analyzes holdings, suggests and auto-executes trades
- **Watchlist management** — track tickers manually or via AI
- **Dark terminal aesthetic** — Bloomberg-inspired, data-dense layout

## Architecture

Single Docker container serving everything on port 8000:

- **Frontend**: Next.js (static export) with TypeScript and Tailwind CSS
- **Backend**: FastAPI (Python/uv) with SSE streaming
- **Database**: SQLite with lazy initialization
- **AI**: LiteLLM → OpenRouter (Cerebras inference) with structured outputs
- **Market data**: Built-in GBM simulator (default) or Massive API (optional)

## Quick Start

Requires Docker (Docker Desktop on macOS/Windows).

```bash
cp .env.example .env        # then add your OPENROUTER_API_KEY
```

**Windows (PowerShell):**

```powershell
./scripts/start_windows.ps1          # build if needed, run, open http://localhost:8000
./scripts/stop_windows.ps1           # stop; your portfolio is kept
./scripts/start_windows.ps1 -Build   # rebuild after pulling changes
```

**macOS/Linux:**

```bash
./scripts/start_mac.sh               # build if needed, run, open http://localhost:8000
./scripts/stop_mac.sh                # stop; your portfolio is kept
./scripts/start_mac.sh --build       # rebuild after pulling changes
```

Or with Docker directly: `docker compose up --build`, or

```bash
docker build -t finally .
docker run -v finally-data:/app/db -p 8000:8000 --env-file .env finally
```

Data lives in the `finally-data` Docker volume; `docker volume rm finally-data` resets it.

## Development

```bash
# backend/
uv run uvicorn app.main:app --reload     # API on :8000
uv run --extra dev pytest
# frontend/
npm run dev                              # UI on :3000, proxies /api to :8000
npm test
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key for AI chat |
| `MASSIVE_API_KEY` | No | Massive (Polygon.io) key for real market data; omit to use simulator |
| `MASSIVE_PLAN` | No | `free` (default: real closes, simulated movement) or `paid` (live snapshots) |
| `LLM_MOCK` | No | Set `true` for deterministic mock LLM responses (testing) |
| `DB_PATH` | No | SQLite file; default `db/finally.db` (`/app/db/finally.db` in Docker) |

## Project Structure

```
finally/
├── frontend/    # Next.js static export
├── backend/     # FastAPI uv project
├── planning/    # Project documentation and agent contracts
├── test/        # Playwright E2E tests
├── db/          # SQLite volume mount (runtime)
└── scripts/     # Start/stop helpers
```

## License

See [LICENSE](LICENSE).
