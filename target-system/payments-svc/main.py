"""Payments service — charge / refund."""

from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel
from common.redis_client import get_redis

SERVICE_NAME = os.getenv("SERVICE_NAME", "payments-svc")
PORT = int(os.getenv("PORT", "8004"))
PHASE = 1

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


class ChargeRequest(BaseModel):
    order_id: str
    amount_cents: int = Field(gt=0)
    user_id: str


class RefundRequest(BaseModel):
    payment_id: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE}


@app.get("/ready")
def ready() -> dict[str, Any]:
    """Business-path probe. Chaos middleware applies here; /health is skipped."""
    return {"status": "ready", "service": SERVICE_NAME}


@app.post("/charge")
async def charge(body: ChargeRequest) -> dict[str, Any]:
    payment_id = f"pay_{uuid.uuid4().hex[:12]}"
    record = {
        "payment_id": payment_id,
        "order_id": body.order_id,
        "amount_cents": body.amount_cents,
        "user_id": body.user_id,
        "status": "captured",
    }
    r = get_redis()
    await r.hset(f"payments:{payment_id}", mapping={k: str(v) for k, v in record.items()})
    await r.set(f"payments:by_order:{body.order_id}", payment_id)
    return record


@app.get("/payments/{payment_id}")
async def get_payment(payment_id: str) -> dict[str, Any]:
    r = get_redis()
    data = await r.hgetall(f"payments:{payment_id}")
    if not data:
        raise HTTPException(status_code=404, detail="payment not found")
    return data


@app.post("/refund")
async def refund(body: RefundRequest) -> dict[str, Any]:
    r = get_redis()
    key = f"payments:{body.payment_id}"
    data = await r.hgetall(key)
    if not data:
        raise HTTPException(status_code=404, detail="payment not found")
    await r.hset(key, "status", "refunded")
    data["status"] = "refunded"
    return data
