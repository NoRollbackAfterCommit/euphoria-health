import importlib
import pkgutil

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import modules
from .ai import gateway
from .config import settings

app = FastAPI(title="Euphoria Health API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "ai": gateway.status()}


# Auto-mount every app/modules/<name>.py that exposes `router`.
for info in sorted(pkgutil.iter_modules(modules.__path__), key=lambda m: m.name):
    mod = importlib.import_module(f"{modules.__name__}.{info.name}")
    if hasattr(mod, "router"):
        app.include_router(mod.router, prefix="/api")
