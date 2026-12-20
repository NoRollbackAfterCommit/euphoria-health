"""Local AI engines (docs/AI.md): note model (gateway), document reader, speech to text, text to speech.

Every engine follows one pattern (engine.Engine): a stub plus optional real backends chosen by EH_* settings,
with automatic fallback to the stub and job tracking in core.ai_job.
"""
from . import documents, gateway, speech  # noqa: F401  (importing registers the engines)
from .engine import Ctx, health, mode  # noqa: F401
