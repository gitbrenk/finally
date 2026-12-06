# FinAlly frontend

Next.js (App Router) + TypeScript + Tailwind CSS, built as a static export that the
FastAPI backend serves on the same origin (PLAN.md §3, §10).

## Commands

```powershell
npm ci                 # install from package-lock.json
npm run dev            # dev server on :3000, proxies /api/* to the backend
npm run build          # static export to out/
npm test               # Vitest + React Testing Library
npm run lint           # ESLint
npm run typecheck      # tsc --noEmit
npm run format         # Prettier
```

`npm run dev` proxies `/api/*` to `BACKEND_URL` (default `http://127.0.0.1:8000`). If port
8000 is taken, run the backend on another port and point the proxy at it:

```powershell
# backend/
uv run uvicorn app.main:app --reload --port 8001
# frontend/
$env:BACKEND_URL = "http://127.0.0.1:8001"; npm run dev
```

To serve the production build from the backend locally, copy `out/` to `backend/static/`.

## Layout

- `src/lib/` — API client (zod-validated), SSE price store, live valuation, formatting
- `src/components/` — header, watchlist, main chart, trade bar, heatmap, P&L chart,
  positions table, chat panel
