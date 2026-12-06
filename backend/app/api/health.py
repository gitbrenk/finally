"""Health check (PLAN.md §8 System)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from .deps import AppState, get_state

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health(state: Annotated[AppState, Depends(get_state)]) -> dict:
    return {"status": "ok", "market_data": state.market_mode}
