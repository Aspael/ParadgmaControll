"""Aba Neurix: custo de tokens, otimizador de prompt e hardware do PC."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.security import CurrentDevice
from app.services import neurix_service

router = APIRouter(prefix="/neurix", tags=["neurix"])


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class CostIn(TextIn):
    outputTokens: int = Field(300, ge=0, le=100_000)
    calls: int = Field(1, ge=1, le=1_000_000)


def _run(fn: Callable[..., Any], *args: Any) -> Any:
    try:
        return fn(*args)
    except neurix_service.NeurixError as err:
        raise HTTPException(err.status, str(err)) from None


@router.get("")
def status(_: CurrentDevice) -> dict:
    return neurix_service.status()


@router.post("/cost")
def cost(body: CostIn, _: CurrentDevice) -> list[dict]:
    return _run(neurix_service.cost, body.text, body.outputTokens, body.calls)


@router.post("/optimize")
def optimize(body: TextIn, _: CurrentDevice) -> dict:
    return _run(neurix_service.optimize, body.text)


@router.get("/hardware")
def hardware(_: CurrentDevice) -> dict:
    return _run(neurix_service.hardware)
