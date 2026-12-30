"""Inventory service — stock levels in Redis."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel
from common.redis_client import get_redis

SERVICE_NAME = os.getenv("SERVICE_NAME", "inventory-svc")
PORT = int(os.getenv("PORT", "8005"))
PHASE = 1

INITIAL_STOCK = {
    "sku-100": 50,
    "sku-200": 80,
    "sku-300": 200,
    "sku-400": 25,
    "sku-500": 40,
    "sku-600": 75,
}

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


class ReserveRequest(BaseModel):
    product_id: str
    qty: int = Field(gt=0)
    order_id: str | None = None


class ReleaseRequest(BaseModel):
    product_id: str
    qty: int = Field(gt=0)


async def _ensure_stock() -> None:
    r = get_redis()
    for sku, qty in INITIAL_STOCK.items():
        key = f"inventory:stock:{sku}"
        if await r.get(key) is None:
            await r.set(key, qty)


@app.on_event("startup")
async def startup() -> None:
    await _ensure_stock()


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE}


@app.get("/stock")
async def list_stock() -> dict[str, Any]:
    await _ensure_stock()
    r = get_redis()
    items = {}
    for sku in INITIAL_STOCK:
        items[sku] = int(await r.get(f"inventory:stock:{sku}") or 0)
    return {"stock": items}


@app.get("/stock/{product_id}")
async def get_stock(product_id: str) -> dict[str, Any]:
    await _ensure_stock()
    r = get_redis()
    raw = await r.get(f"inventory:stock:{product_id}")
    if raw is None:
        raise HTTPException(status_code=404, detail="unknown product")
    return {"product_id": product_id, "available": int(raw)}


@app.post("/reserve")
async def reserve(body: ReserveRequest) -> dict[str, Any]:
    await _ensure_stock()
    r = get_redis()
    key = f"inventory:stock:{body.product_id}"
    available = await r.get(key)
    if available is None:
        raise HTTPException(status_code=404, detail="unknown product")
    available_i = int(available)
    if available_i < body.qty:
        raise HTTPException(status_code=409, detail="insufficient stock")
    remaining = await r.decrby(key, body.qty)
    if remaining < 0:
        await r.incrby(key, body.qty)
        raise HTTPException(status_code=409, detail="insufficient stock")
    return {
        "reserved": body.qty,
        "product_id": body.product_id,
        "remaining": remaining,
        "order_id": body.order_id,
    }


@app.post("/release")
async def release(body: ReleaseRequest) -> dict[str, Any]:
    await _ensure_stock()
    r = get_redis()
    key = f"inventory:stock:{body.product_id}"
    if await r.get(key) is None:
        raise HTTPException(status_code=404, detail="unknown product")
    remaining = await r.incrby(key, body.qty)
    return {"released": body.qty, "product_id": body.product_id, "remaining": remaining}
