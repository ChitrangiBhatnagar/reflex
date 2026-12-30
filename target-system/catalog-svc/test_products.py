"""Catalog listing must return products and a cheapest-price summary."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent))

from main import PRODUCTS, app, cheapest_price_cents  # noqa: E402


def test_cheapest_price_uses_price_cents() -> None:
    assert cheapest_price_cents(PRODUCTS) == min(p["price_cents"] for p in PRODUCTS)
    assert cheapest_price_cents([]) == 0


def test_list_products_ok() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/products")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == len(PRODUCTS)
    assert body["cheapest_cents"] == cheapest_price_cents(PRODUCTS)
    assert {row["id"] for row in body["products"]} == {row["id"] for row in PRODUCTS}


def test_health_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "catalog-svc"
