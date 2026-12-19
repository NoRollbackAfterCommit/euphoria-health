"""Local model gateway: the only place a model is called (design principle: local AI, no cloud at run time).

EH_AI_BACKEND=stub    deterministic placeholder output, so the suite runs without a model (default).
EH_AI_BACKEND=ollama  a local Ollama server (EH_OLLAMA_URL, EH_OLLAMA_MODEL). If it cannot be reached,
                      the gateway falls back to the stub and reports itself as degraded, so screens keep working.
Swap models here without touching modules.
"""
import json
import logging
import urllib.error
import urllib.request

from ..config import settings

log = logging.getLogger("euphoria.ai")
_last_error: str | None = None


def _stub(prompt: str) -> str:
    return f"[Local AI draft] {prompt[:160]}"


def generate(prompt: str, *, system: str | None = None, max_tokens: int = 512) -> str:
    global _last_error
    if settings.ai_backend != "ollama":
        return _stub(prompt)
    body = {"model": settings.ollama_model, "prompt": prompt, "system": system or "", "stream": False,
            "options": {"num_predict": max_tokens}}
    req = urllib.request.Request(f"{settings.ollama_url}/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            _last_error = None
            return json.loads(resp.read())["response"]
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
        _last_error = str(e)
        log.warning("Local model unavailable, using stub: %s", e)
        return _stub(prompt)


def status() -> dict:
    if settings.ai_backend != "ollama":
        return {"backend": "stub", "model": "stub", "running": True}
    try:
        with urllib.request.urlopen(f"{settings.ollama_url}/api/tags", timeout=3) as resp:
            models = [m["name"] for m in json.loads(resp.read()).get("models", [])]
        return {"backend": "ollama", "model": settings.ollama_model, "running": True,
                "model_installed": settings.ollama_model in models, "last_error": _last_error}
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        return {"backend": "ollama", "model": settings.ollama_model, "running": False, "degraded": True, "error": str(e)}
