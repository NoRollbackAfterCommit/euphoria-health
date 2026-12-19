"""Local model gateway: the only place a model is called (design principle: local AI, no cloud at run time).

backend "stub" returns deterministic placeholder output so the whole suite runs without a model.
backend "ollama" calls a local Ollama server. Swap models without touching modules.
"""
import json
import urllib.request

from ..config import settings


def generate(prompt: str, *, system: str | None = None, max_tokens: int = 512) -> str:
    if settings.ai_backend == "ollama":
        body = {"model": settings.ollama_model, "prompt": prompt, "system": system or "", "stream": False,
                "options": {"num_predict": max_tokens}}
        req = urllib.request.Request(f"{settings.ollama_url}/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())["response"]
    return f"[Local AI draft] {prompt[:160]}"


def status() -> dict:
    return {"backend": settings.ai_backend, "model": settings.ollama_model if settings.ai_backend == "ollama" else "stub",
            "running": True}
