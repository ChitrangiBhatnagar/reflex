"""Orders service — creates orders via inventory + payments."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel
from common.redis_client import get_redis

SERVICE_NAME = os.getenv("SERVICE_NAME", "orders-svc")
PORT = int(os.getenv("PORT", "8003"))
PHASE = 1
INVENTORY_URL = os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005")
PAYMENTS_URL = os.getenv("PAYMENTS_SVC_URL", "http://payments-svc:8004")
CATALOG_URL = os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002")
AUTH_URL = os.getenv("AUTH_SVC_URL", "http://auth-svc:8001")

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


class CreateOrderRequest(BaseModel):
    product_id: str
    qty: int = Field(gt=0, default=1)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE}


@app.get("/ready")
async def ready() -> dict[str, Any]:
    """Business-path probe. Chaos middleware applies here; /health is skipped."""
    r = get_redis()
    await r.ping()
    return {"status": "ready", "service": SERVICE_NAME}


async def _user_id_from_auth(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="authorization required")
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{AUTH_URL.rstrip('/')}/validate", headers={"Authorization": authorization})
        if r.status_code != 200:
            raise HTTPException(status_code=401, detail="invalid token")
        return r.json()["user_id"]


@app.post("/orders")
async def create_order(
    body: CreateOrderRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    user_id = await _user_id_from_auth(authorization)
    order_id = f"ord_{uuid.uuid4().hex[:12]}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        catalog = await client.get(f"{CATALOG_URL.rstrip('/')}/products/{body.product_id}")
        if catalog.status_code != 200:
            raise HTTPException(status_code=404, detail="product not found")
        product = catalog.json()
        amount = int(product["price_cents"]) * body.qty

        reserve = await client.post(
            f"{INVENTORY_URL.rstrip('/')}/reserve",
            json={"product_id": body.product_id, "qty": body.qty, "order_id": order_id},
        )
        if reserve.status_code != 200:
            raise HTTPException(status_code=409, detail=f"reserve failed: {reserve.text}")

        try:
            pay = await client.post(
                f"{PAYMENTS_URL.rstrip('/')}/charge",
                json={"order_id": order_id, "amount_cents": amount, "user_id": user_id},
            )
            if pay.status_code != 200:
                await client.post(
                    f"{INVENTORY_URL.rstrip('/')}/release",
                    json={"product_id": body.product_id, "qty": body.qty},
                )
                raise HTTPException(status_code=502, detail=f"payment failed: {pay.text}")
            payment = pay.json()
        except httpx.HTTPError as exc:
            await client.post(
                f"{INVENTORY_URL.rstrip('/')}/release",
                json={"product_id": body.product_id, "qty": body.qty},
            )
            raise HTTPException(status_code=504, detail=f"payment unreachable: {exc}") from exc

    order = {
        "order_id": order_id,
        "user_id": user_id,
        "product_id": body.product_id,
        "qty": body.qty,
        "amount_cents": amount,
        "payment_id": payment["payment_id"],
        "status": "confirmed",
    }
    r = get_redis()
    await r.set(f"orders:{order_id}", json.dumps(order))
    await r.lpush(f"orders:user:{user_id}", order_id)
    return order


@app.get("/orders")
async def list_orders(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user_id = await _user_id_from_auth(authorization)
    r = get_redis()
    ids = await r.lrange(f"orders:user:{user_id}", 0, 49)
    orders: list[dict[str, Any]] = []
    for order_id in ids:
        raw = await r.get(f"orders:{order_id}")
        if raw:
            orders.append(json.loads(raw))
    return {"orders": orders, "user_id": user_id, "count": len(orders)}


@app.get("/orders/{order_id}")
async def get_order(order_id: str) -> dict[str, Any]:
    r = get_redis()
    raw = await r.get(f"orders:{order_id}")
    if not raw:
        raise HTTPException(status_code=404, detail="order not found")
    return json.loads(raw)
