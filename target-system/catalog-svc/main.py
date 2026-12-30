"""Catalog service — product listing with optional deploy tag."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel

SERVICE_NAME = os.getenv("SERVICE_NAME", "catalog-svc")
PORT = int(os.getenv("PORT", "8002"))
PHASE = 1
DEPLOY_ID = os.getenv("DEPLOY_ID", "catalog-v1")

PRODUCTS = [
    {
        "id": "sku-100",
        "name": "Reflex Tee",
        "price_cents": 2900,
        "category": "apparel",
        "description": "Heavyweight cotton tee with a faint topology print. Ships from catalog-svc.",
    },
    {
        "id": "sku-200",
        "name": "Latency Mug",
        "price_cents": 1800,
        "category": "home",
        "description": "Stoneware mug. Holds 12oz of whatever you drink while waiting on p95.",
    },
    {
        "id": "sku-300",
        "name": "Chaos Stickers",
        "price_cents": 900,
        "category": "merch",
        "description": "Die-cut vinyl pack. Cheapest item in the catalog on purpose.",
    },
    {
        "id": "sku-400",
        "name": "On-Call Hoodie",
        "price_cents": 5900,
        "category": "apparel",
        "description": "Fleece hoodie. Pocket deep enough for a dying pager.",
    },
    {
        "id": "sku-500",
        "name": "Desk Mat",
        "price_cents": 2400,
        "category": "home",
        "description": "Wide cloth mat. Keeps the keyboard from sliding during incidents.",
    },
    {
        "id": "sku-600",
        "name": "Pager Pin",
        "price_cents": 1200,
        "category": "merch",
        "description": "Enamel pin. Decorative only; inventory-svc still tracks stock.",
    },
]


def cheapest_price_cents(products: list[dict[str, Any]]) -> int:
    if not products:
        return 0
    return min(int(p["price_cents"]) for p in products)

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "phase": PHASE,
        "deploy_id": DEPLOY_ID,
    }


@app.get("/products")
def list_products(q: str | None = None, category: str | None = None) -> dict[str, Any]:
    items = list(PRODUCTS)
    if category:
        items = [p for p in items if p.get("category") == category]
    if q:
        needle = q.strip().lower()
        items = [
            p
            for p in items
            if needle in p["name"].lower()
            or needle in str(p.get("description") or "").lower()
            or needle in p["id"].lower()
        ]
    return {
        "products": items,
        "deploy_id": DEPLOY_ID,
        "count": len(items),
        "cheapest_cents": cheapest_price_cents(items),
    }


@app.get("/products/{product_id}")
def get_product(product_id: str) -> dict[str, Any]:
    for product in PRODUCTS:
        if product["id"] == product_id:
            return {**product, "deploy_id": DEPLOY_ID}
    raise HTTPException(status_code=404, detail="product not found")


@app.get("/meta/deploy")
def deploy_meta(x_deploy_probe: str | None = Header(default=None)) -> dict[str, Any]:
    return {"deploy_id": DEPLOY_ID, "probe": x_deploy_probe}
