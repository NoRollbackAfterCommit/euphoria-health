import importlib
import logging
import pkgutil

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import modules
from . import ai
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
    engines = ai.health()
    return {"ok": True, "ai": engines["note_model"], "engines": engines}


# Auto-mount every app/modules/<name>.py that exposes `router`.
# A module that fails to import is reported and skipped, so one broken module never takes the API down.
for info in sorted(pkgutil.iter_modules(modules.__path__), key=lambda m: m.name):
    try:
        mod = importlib.import_module(f"{modules.__name__}.{info.name}")
    except Exception:  # noqa: BLE001
        logging.getLogger("euphoria").exception("Module %s failed to load", info.name)
        continue
    if hasattr(mod, "router"):
        app.include_router(mod.router, prefix="/api")
