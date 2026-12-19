"""Local model gateway (note model): the only place a text model is called. No cloud AI at run time.

EH_AI_BACKEND=stub    deterministic placeholder output, so the suite runs without a model (default).
EH_AI_BACKEND=ollama  a local Ollama server (EH_OLLAMA_URL, EH_OLLAMA_MODEL). If it cannot be reached or answers
                      badly, the stub output is used and /api/health reports the engine as degraded.

generate()       free text ("[Local AI draft] ..." from the stub)
draft()          free text, with the caller's own deterministic text as the stub (e.g. a filled template)
generate_json()  Ollama `format: json`, validated against a pydantic model; the caller's fallback otherwise
"""
import base64
from typing import TypeVar

from pydantic import BaseModel

from ..config import settings
from .engine import Backend, Ctx, Engine, Result, http

M = TypeVar("M", bound=BaseModel)


def ollama(prompt: str, *, system: str | None = None, max_tokens: int = 512, model: str | None = None,
           json_schema: dict | None = None, images: list[bytes] | None = None) -> str:
    body = {"model": model or settings.ollama_model, "prompt": prompt, "system": system or "", "stream": False,
            "options": {"num_predict": max_tokens, **({"temperature": 0} if json_schema else {})}}
    if json_schema:
        body["format"] = json_schema  # Ollama structured output: a JSON schema (or "json")
    if images:
        body["images"] = [base64.b64encode(i).decode() for i in images]
    return http("POST", f"{settings.ollama_url}/api/generate", json=body).json()["response"]


note_model = Engine("note_model", "ai_backend", {
    "ollama": Backend(ollama, url=lambda: f"{settings.ollama_url}/api/tags", model=lambda: settings.ollama_model)})


def _stub(prompt: str) -> str:
    return f"[Local AI draft] {prompt[:160]}"


def generate(prompt: str, *, system: str | None = None, max_tokens: int = 512, ctx: Ctx | None = None) -> str:
    return note_model.run(prompt, system=system, max_tokens=max_tokens, stub=lambda: _stub(prompt), ctx=ctx).value


def draft(prompt: str, fallback: str, *, system: str | None = None, max_tokens: int = 512, ctx: Ctx | None = None) -> str:
    return note_model.run(prompt, system=system, max_tokens=max_tokens, stub=lambda: fallback,
                          then=lambda s: s.strip() or fallback, ctx=ctx).value


def generate_json(prompt: str, schema: type[M], fallback, *, system: str | None = None, max_tokens: int = 1024,
                  ctx: Ctx | None = None) -> Result[M]:
    """Structured output validated against `schema`. `fallback` returns a `schema` instance (the stub)."""
    return note_model.run(prompt, system=system, max_tokens=max_tokens, json_schema=schema.model_json_schema(),
                          stub=fallback, then=schema.model_validate_json, ctx=ctx)


def status() -> dict:
    return note_model.status()
