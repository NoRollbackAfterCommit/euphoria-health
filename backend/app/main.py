"""The API process: every app/modules/<name>.py router, filtered by EH_MODULES. Background work runs in app.worker."""
import importlib
import logging
import pkgutil

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import ai, modules
from .config import MODULES, settings


def module_of(file: str) -> str:
    """app/modules/<module>[_<part>].py belongs to <module> (aftercare_calls -> aftercare, platform_admin -> platform)."""
    return file.split("_")[0]


def enabled_files() -> list[str]:
    """Module files to load: platform and auth always, product modules only when EH_MODULES switches them on."""
    on = settings.enabled_modules
    return [i.name for i in sorted(pkgutil.iter_modules(modules.__path__), key=lambda m: m.name)
            if module_of(i.name) not in MODULES or module_of(i.name) in on]


def create_app() -> FastAPI:
    api = FastAPI(title="Euphoria Health API", version="0.1.0")
    api.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                       allow_methods=["*"], allow_headers=["*"])

    @api.get("/api/health")
    def health(probe: bool = True) -> dict:
        """Public. `deployment` (hospital | cloud) and `ai_mode` (local | partial | stub) let the sign-in page word its
        claims honestly; `probe=false` skips contacting the engines, for pages that only need those two."""
        out = {"ok": True, "deployment": settings.deployment_kind, "ai_mode": ai.mode(), "modules": settings.enabled_modules}
        if probe:
            engines = ai.health()
            out.update(ai=engines["note_model"], engines=engines)
        return out

    # A module that fails to import is reported and skipped, so one broken module never takes the API down.
    for name in enabled_files():
        try:
            mod = importlib.import_module(f"{modules.__name__}.{name}")
        except Exception:
            logging.getLogger("euphoria").exception("Module %s failed to load", name)
            continue
        if hasattr(mod, "router"):
            api.include_router(mod.router, prefix="/api")
    return api


app = create_app()
