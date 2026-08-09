"""Auth service — login + token validation."""

from __future__ import annotations

import os
import secrets
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from common.chaos import ChaosState, apply_chaos_middleware, chaos_router
from common.otel_setup import instrument_app, setup_otel
from common.redis_client import get_redis

SERVICE_NAME = os.getenv("SERVICE_NAME", "auth-svc")
PORT = int(os.getenv("PORT", "8001"))
PHASE = 1

USERS = {
    "demo": {"password": "demo", "user_id": "user-demo"},
    "alice": {"password": "wonderland", "user_id": "user-alice"},
}

setup_otel(SERVICE_NAME)
app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")
chaos = ChaosState(service_name=SERVICE_NAME)
apply_chaos_middleware(app, chaos)
app.include_router(chaos_router(chaos))
instrument_app(app)


class LoginRequest(BaseModel):
    username: str
    password: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE_NAME, "phase": PHASE}


@app.post("/login")
async def login(body: LoginRequest) -> dict[str, Any]:
    user = USERS.get(body.username)
    if not user or user["password"] != body.password:
        raise HTTPException(status_code=401, detail="invalid credentials")
    token = secrets.token_urlsafe(24)
    r = get_redis()
    await r.setex(f"auth:token:{token}", 3600, user["user_id"])
    return {"token": token, "user_id": user["user_id"], "expires_in": 3600}


@app.get("/validate")
async def validate(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    r = get_redis()
    user_id = await r.get(f"auth:token:{token}")
    if not user_id:
        raise HTTPException(status_code=401, detail="invalid token")
    return {"valid": True, "user_id": user_id}


@app.post("/tokens/revoke")
async def revoke(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    r = get_redis()
    await r.delete(f"auth:token:{token}")
    return {"revoked": True}
