"""Portfolio routes (PLAN.md §8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services import portfolio as svc
from app.services.market import sync_tracking

from .deps import AppState, get_state

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])
State = Annotated[AppState, Depends(get_state)]


class TradeRequest(BaseModel):
    ticker: str
    quantity: float
    side: str  # validated by the service so a bad value returns invalid_side


async def run_trade(state: AppState, ticker: str, quantity: float, side: str) -> dict:
    """Execute a trade, snapshot the portfolio, keep tracking in sync."""
    trade = svc.execute_trade(state.db, state.cache, ticker, quantity, side)
    svc.record_snapshot(state.db, state.cache)
    await sync_tracking(state.db, state.source, trade["ticker"])
    return trade


@router.get("")
async def get_portfolio(state: State) -> dict:
    return svc.get_portfolio(state.db, state.cache)


@router.post("/trade")
async def trade(body: TradeRequest, state: State) -> dict:
    executed = await run_trade(state, body.ticker, body.quantity, body.side)
    return {"trade": executed, "portfolio": svc.get_portfolio(state.db, state.cache)}


@router.get("/history")
async def history(state: State) -> dict:
    return {"snapshots": svc.get_history(state.db)}
