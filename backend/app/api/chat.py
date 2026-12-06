"""Chat route (PLAN.md §8, §9)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.services.chat import handle_chat

from .deps import AppState, get_state

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@router.post("/chat")
async def chat(body: ChatRequest, state: Annotated[AppState, Depends(get_state)]) -> dict:
    return await handle_chat(body.message, state.settings, state.db, state.cache, state.source)
