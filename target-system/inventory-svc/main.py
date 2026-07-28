import os
from fastapi import FastAPI

SERVICE_NAME = os.getenv("SERVICE_NAME", "inventory-svc")
PORT = int(os.getenv("PORT", "8005"))

app = FastAPI(title=f"Reflex target: {SERVICE_NAME}")


@app.get("/health")
def health():
    return {"status": "ok", "service": SERVICE_NAME, "phase": 0}


@app.get("/")
def root():
    return {"service": SERVICE_NAME, "message": "hello from Phase 0"}
