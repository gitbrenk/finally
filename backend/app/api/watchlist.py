"""Watchlist routes (PLAN.md §8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.services import watchlist as svc

from .deps import AppState, get_state

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])
State = Annotated[AppState, Depends(get_state)]


class AddTickerRequest(BaseModel):
    ticker: str


@router.get("")
async def list_watchlist(state: State) -> dict:
    return {"tickers": svc.list_watchlist(state.db, state.cache)}


@router.post("", status_code=201)
async def add(body: AddTickerRequest, state: State) -> dict:
    return await svc.add_ticker(state.db, state.cache, state.source, body.ticker)


@router.delete("/{ticker}", status_code=204)
async def remove(ticker: str, state: State) -> Response:
    await svc.remove_ticker(state.db, state.source, ticker)
    return Response(status_code=204)
