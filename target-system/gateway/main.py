"""API gateway — routes to auth, catalog, orders."""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel

SERVICE_NAME = os.getenv("SERVICE_NAME", "gateway")
PORT = int(os.getenv("PORT", "8000"))
PHASE = 1
AUTH_URL = os.getenv("AUTH_SVC_URL", "http://auth-svc:8001")
CATALOG_URL = os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002")
ORDERS_URL = os.getenv("ORDERS_SVC_URL", "http://orders-svc:8003")
INVENTORY_URL = os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005")

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


class LoginBody(BaseModel):
    username: str
    password: str


class OrderBody(BaseModel):
    product_id: str
    qty: int = Field(gt=0, default=1)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE}


@app.get("/api/mesh")
async def mesh_status() -> dict[str, Any]:
    targets = {
        "auth-svc": f"{AUTH_URL.rstrip('/')}/health",
        "catalog-svc": f"{CATALOG_URL.rstrip('/')}/health",
        "orders-svc": f"{ORDERS_URL.rstrip('/')}/health",
    }
    results: dict[str, Any] = {}
    async with httpx.AsyncClient(timeout=3.0) as client:
        for name, url in targets.items():
            try:
                r = await client.get(url)
                results[name] = {"ok": r.status_code == 200, "body": r.json()}
            except Exception as exc:  # noqa: BLE001
                results[name] = {"ok": False, "error": str(exc)}
    return {"gateway": SERVICE_NAME, "upstream": results}


@app.post("/api/login")
async def login(body: LoginBody) -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.post(f"{AUTH_URL.rstrip('/')}/login", json=body.model_dump())
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.get("/api/products")
async def products(request: Request) -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(
            f"{CATALOG_URL.rstrip('/')}/products",
            params=dict(request.query_params),
        )
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.get("/api/products/{product_id}")
async def product(product_id: str) -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{CATALOG_URL.rstrip('/')}/products/{product_id}")
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.get("/api/stock")
async def stock() -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{INVENTORY_URL.rstrip('/')}/stock")
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.get("/api/stock/{product_id}")
async def stock_one(product_id: str) -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{INVENTORY_URL.rstrip('/')}/stock/{product_id}")
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.get("/api/orders")
async def list_orders(authorization: str | None = Header(default=None)) -> Any:
    headers = {"Authorization": authorization} if authorization else {}
    async with httpx.AsyncClient(timeout=8.0) as client:
        r = await client.get(f"{ORDERS_URL.rstrip('/')}/orders", headers=headers)
        return JSONResponse(status_code=r.status_code, content=r.json())


@app.post("/api/orders")
async def create_order(body: OrderBody, authorization: str | None = Header(default=None)) -> Any:
    headers = {"Authorization": authorization} if authorization else {}
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.post(
                f"{ORDERS_URL.rstrip('/')}/orders",
                json=body.model_dump(),
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=504, detail=f"orders unreachable: {exc}") from exc
        try:
            content = r.json()
        except Exception:  # noqa: BLE001
            content = {"raw": r.text}
        return JSONResponse(status_code=r.status_code, content=content)


@app.get("/api/orders/{order_id}")
async def get_order(order_id: str) -> Any:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{ORDERS_URL.rstrip('/')}/orders/{order_id}")
        return JSONResponse(status_code=r.status_code, content=r.json())
