"""In-process fault injection for target services."""

from __future__ import annotations

import asyncio
import os
import random
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field


class ChaosInjectRequest(BaseModel):
    fault_type: str
    params: dict[str, Any] = Field(default_factory=dict)
    duration_seconds: int = 30


@dataclass
class ActiveFault:
    fault_type: str
    params: dict[str, Any]
    expires_at: float


@dataclass
class ChaosState:
    service_name: str
    faults: list[ActiveFault] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _leak_chunks: list[bytearray] = field(default_factory=list)
    _leak_stop: threading.Event = field(default_factory=threading.Event)
    _leak_thread: threading.Thread | None = None
    _held_conns: list[Any] = field(default_factory=list)

    def purge_expired(self) -> None:
        now = time.time()
        with self._lock:
            self.faults = [f for f in self.faults if f.expires_at > now]

    def active(self) -> list[ActiveFault]:
        self.purge_expired()
        with self._lock:
            return list(self.faults)

    def inject(self, fault_type: str, params: dict[str, Any], duration_seconds: int) -> dict[str, Any]:
        duration_seconds = max(1, int(duration_seconds))
        expires_at = time.time() + duration_seconds
        fault = ActiveFault(fault_type=fault_type, params=params or {}, expires_at=expires_at)

        if fault_type == "crash":
            # Exit after short delay so the HTTP response can flush.
            def _crash() -> None:
                time.sleep(0.2)
                os._exit(1)

            threading.Thread(target=_crash, daemon=True).start()
            return {
                "ok": True,
                "service": self.service_name,
                "fault_type": fault_type,
                "duration_seconds": duration_seconds,
                "note": "process exiting",
            }

        if fault_type == "memory_leak":
            self._start_memory_leak(params, duration_seconds)
        elif fault_type == "db_pool_exhaustion":
            self._start_pool_exhaustion(params, duration_seconds)

        with self._lock:
            self.faults.append(fault)

        return {
            "ok": True,
            "service": self.service_name,
            "fault_type": fault_type,
            "params": params,
            "duration_seconds": duration_seconds,
            "expires_at": expires_at,
        }

    def clear(self) -> dict[str, Any]:
        """Stop active faults and release held resources (remediation helper)."""
        self._leak_stop.set()
        held: list[Any] = []
        with self._lock:
            cleared_faults = len(self.faults)
            self.faults.clear()
            self._leak_chunks.clear()
            held = list(self._held_conns)
            self._held_conns.clear()
        for conn in held:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
        return {
            "ok": True,
            "service": self.service_name,
            "cleared_faults": cleared_faults,
            "released_db_connections": len(held),
        }

    def status(self) -> dict[str, Any]:
        faults = self.active()
        return {
            "service": self.service_name,
            "active_faults": [
                {
                    "fault_type": f.fault_type,
                    "params": f.params,
                    "expires_in_seconds": max(0, int(f.expires_at - time.time())),
                }
                for f in faults
            ],
            "leak_chunks": len(self._leak_chunks),
            "held_db_connections": len(self._held_conns),
        }

    def _start_memory_leak(self, params: dict[str, Any], duration_seconds: int) -> None:
        mb_per_tick = float(params.get("mb_per_tick", 8))
        tick_seconds = float(params.get("tick_seconds", 2))

        self._leak_stop.set()
        if self._leak_thread and self._leak_thread.is_alive():
            self._leak_thread.join(timeout=1)

        self._leak_stop = threading.Event()
        stop = self._leak_stop
        end = time.time() + duration_seconds

        def _run() -> None:
            while not stop.is_set() and time.time() < end:
                self._leak_chunks.append(bytearray(int(mb_per_tick * 1024 * 1024)))
                time.sleep(tick_seconds)
            # Keep leaked memory until process restart / duration end; clear after window.
            time.sleep(max(0, end - time.time()))
            self._leak_chunks.clear()

        self._leak_thread = threading.Thread(target=_run, daemon=True)
        self._leak_thread.start()

    def _start_pool_exhaustion(self, params: dict[str, Any], duration_seconds: int) -> None:
        hold_count = int(params.get("hold_count", 8))
        dsn = os.getenv("DATABASE_URL", "postgresql://reflex:reflex@postgres:5432/reflex")
        # Normalize SQLAlchemy-style URLs if present.
        dsn = dsn.replace("postgresql+asyncpg://", "postgresql://")

        def _run() -> None:
            try:
                import psycopg
            except ImportError:
                return
            conns: list[Any] = []
            try:
                for _ in range(hold_count):
                    conn = psycopg.connect(dsn, connect_timeout=5)
                    conn.execute("SELECT pg_sleep(0.01)")
                    conns.append(conn)
                with self._lock:
                    self._held_conns.extend(conns)
                time.sleep(duration_seconds)
            finally:
                for conn in conns:
                    try:
                        conn.close()
                    except Exception:  # noqa: BLE001
                        pass
                with self._lock:
                    self._held_conns = [c for c in self._held_conns if c not in conns]

        threading.Thread(target=_run, daemon=True).start()


def chaos_router(state: ChaosState) -> APIRouter:
    router = APIRouter(tags=["chaos"])

    @router.post("/__chaos__")
    async def inject(body: ChaosInjectRequest) -> dict[str, Any]:
        allowed = {
            "latency",
            "error_rate",
            "crash",
            "memory_leak",
            "malformed_response",
            "db_pool_exhaustion",
        }
        if body.fault_type not in allowed:
            raise HTTPException(status_code=400, detail=f"unknown fault_type: {body.fault_type}")
        return state.inject(body.fault_type, body.params, body.duration_seconds)

    @router.get("/__chaos__/status")
    async def chaos_status() -> dict[str, Any]:
        return state.status()

    @router.post("/__chaos__/clear")
    async def chaos_clear() -> dict[str, Any]:
        return state.clear()

    return router


def apply_chaos_middleware(app: FastAPI, state: ChaosState) -> None:
    @app.middleware("http")
    async def chaos_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        if path.startswith("/__chaos__") or path in {"/health", "/metrics"}:
            return await call_next(request)

        faults = state.active()
        latency_ms = 0
        error_rate = 0.0
        malformed_rate = 0.0

        for fault in faults:
            if fault.fault_type == "latency":
                latency_ms = max(latency_ms, int(fault.params.get("latency_ms", 1000)))
            elif fault.fault_type == "error_rate":
                error_rate = max(error_rate, float(fault.params.get("rate", 0.5)))
            elif fault.fault_type == "malformed_response":
                malformed_rate = max(malformed_rate, float(fault.params.get("rate", 0.2)))

        if latency_ms > 0:
            await asyncio.sleep(latency_ms / 1000.0)

        if error_rate > 0 and random.random() < error_rate:
            return JSONResponse(
                status_code=500,
                content={
                    "error": "chaos_injected_error",
                    "service": state.service_name,
                    "fault": "error_rate",
                },
            )

        if malformed_rate > 0 and random.random() < malformed_rate:
            return PlainTextResponse("{not: valid json[[[", status_code=200, media_type="application/json")

        response: Response = await call_next(request)
        return response
