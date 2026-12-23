"""Reflex API — Phases 3–5: data layer, agents, REST, WebSocket."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import SCOPE_READ, require_scope
from app.db.init import init_db
from app.graph import close_graph_resources, get_graph
from app.memory import ensure_incident_memory_collection
from app.routers import approvals, chaos, data, system
from app.ws import router as ws_router

logger = logging.getLogger(__name__)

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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    ensure_incident_memory_collection()
    if os.getenv("SEED_ON_STARTUP", "true").lower() in {"1", "true", "yes"}:
        from scripts.seed import seed

        try:
            await seed()
        except Exception:  # noqa: BLE001
            logger.exception("startup seed failed; API will continue without demo memory")
    # Warm LangGraph + checkpointer
    await get_graph()
    yield
    await close_graph_resources()


app = FastAPI(title="Reflex API", version="0.5.0-phase5", lifespan=lifespan)

def _cors_origins() -> list[str]:
    raw = os.getenv("REFLEX_CORS_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Reflex-Api-Key"],
)

app.include_router(data.router)
app.include_router(system.router)
app.include_router(approvals.router)
app.include_router(chaos.router)
app.include_router(ws_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "reflex-api", "phase": "5"}


@app.get("/reachability")
async def reachability(_auth=Depends(require_scope(SCOPE_READ))) -> dict[str, Any]:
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
                    results[name] = {"ok": r.status_code == 200, "status_code": r.status_code}
                except Exception as exc:  # noqa: BLE001
                    results[name] = {"ok": False, "error": str(exc)}
                continue
            try:
                r = await client.get(f"{base.rstrip('/')}/health")
                results[name] = {
                    "ok": r.status_code == 200,
                    "status_code": r.status_code,
                    "body": r.json()
                    if r.headers.get("content-type", "").startswith("application/json")
                    else r.text,
                }
            except Exception as exc:  # noqa: BLE001
                results[name] = {"ok": False, "error": str(exc)}

    return {"phase": 5, "all_reachable": all(v.get("ok") for v in results.values()), "services": results}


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
        return {"ok": b"PONG" in data, "raw": data.decode(errors="replace")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
