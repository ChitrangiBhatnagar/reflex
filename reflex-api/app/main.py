"""Reflex API — Phase 0 hello-world with mesh reachability checks."""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Reflex API", version="0.0.0-phase0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MESH_TARGETS: dict[str, str] = {
    "gateway": os.getenv("GATEWAY_URL", "http://gateway:8000"),
    "auth-svc": os.getenv("AUTH_SVC_URL", "http://auth-svc:8001"),
    "catalog-svc": os.getenv("CATALOG_SVC_URL", "http://catalog-svc:8002"),
    "orders-svc": os.getenv("ORDERS_SVC_URL", "http://orders-svc:8003"),
    "payments-svc": os.getenv("PAYMENTS_SVC_URL", "http://payments-svc:8004"),
    "inventory-svc": os.getenv("INVENTORY_SVC_URL", "http://inventory-svc:8005"),
    "chaos-engine": os.getenv("CHAOS_ENGINE_URL", "http://chaos-engine:8100"),
    "postgres": os.getenv("POSTGRES_HOST", "postgres:5432"),
    "redis": os.getenv("REDIS_URL", "redis://redis:6379/0"),
    "qdrant": os.getenv("QDRANT_URL", "http://qdrant:6333"),
}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "reflex-api", "phase": "0"}


@app.get("/reachability")
async def reachability() -> dict[str, Any]:
    """Probe every Phase 0 dependency so we can prove the mesh is wired."""
    results: dict[str, Any] = {}

    async with httpx.AsyncClient(timeout=3.0) as client:
        for name, base in MESH_TARGETS.items():
            if name == "postgres":
                results[name] = await _check_tcp("postgres", 5432)
                continue
            if name == "redis":
                results[name] = await _check_redis()
                continue
            if name == "qdrant":
                try:
                    r = await client.get(f"{base.rstrip('/')}/readyz")
                    results[name] = {
                        "ok": r.status_code == 200,
                        "status_code": r.status_code,
                    }
                except Exception as exc:  # noqa: BLE001
                    results[name] = {"ok": False, "error": str(exc)}
                continue

            try:
                r = await client.get(f"{base.rstrip('/')}/health")
                results[name] = {
                    "ok": r.status_code == 200,
                    "status_code": r.status_code,
                    "body": r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text,
                }
            except Exception as exc:  # noqa: BLE001
                results[name] = {"ok": False, "error": str(exc)}

    all_ok = all(v.get("ok") for v in results.values())
    return {"phase": 0, "all_reachable": all_ok, "services": results}


async def _check_tcp(host: str, port: int) -> dict[str, Any]:
    import asyncio

    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=3.0)
        writer.close()
        await writer.wait_closed()
        return {"ok": True}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


async def _check_redis() -> dict[str, Any]:
    import asyncio
    from urllib.parse import urlparse

    url = os.getenv("REDIS_URL", "redis://redis:6379/0")
    parsed = urlparse(url)
    host = parsed.hostname or "redis"
    port = parsed.port or 6379
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=3.0)
        writer.write(b"PING\r\n")
        await writer.drain()
        data = await asyncio.wait_for(reader.read(32), timeout=3.0)
        writer.close()
        await writer.wait_closed()
        ok = b"PONG" in data
        return {"ok": ok, "raw": data.decode(errors="replace")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
