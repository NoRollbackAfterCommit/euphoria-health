"""One pattern for every local engine: pick a backend from settings, call it over HTTP, fall back to the stub.

    engine = Engine("speech_to_text", "stt_backend", {"whisper": Backend(fn, url=..., model=...)})
    res = engine.run(audio, stub=lambda: [], ctx=Ctx(db, org, "scribe", "scribe.consultation", cid))
    res.value, res.backend ("stub" after a fallback), res.error, res.job_id

With a `ctx`, every call is recorded in core.ai_job and a real backend's core.ai_engine status is set
(ready, or down after a fallback). The stub never touches core.ai_engine: it is not an installed engine.
"""
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

import httpx
from sqlalchemy.engine import Connection

from ..config import settings
from ..db import q1, run, scalar

log = logging.getLogger("euphoria.ai")
T = TypeVar("T")
FALLBACK_ERRORS = (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError)  # pydantic ValidationError is a ValueError
TRANSPORT: httpx.BaseTransport | None = None  # tests put an httpx.MockTransport here
REGISTRY: dict[str, "Engine"] = {}


def http(method: str, url: str, *, timeout: float | None = None, retries: int | None = None, **kw) -> httpx.Response:
    """The only HTTP call to a model server. Retries connection errors and 5xx; never uses a proxy (local only)."""
    tries = 1 + (settings.ai_retries if retries is None else retries)
    with httpx.Client(transport=TRANSPORT, trust_env=False, timeout=timeout or settings.ai_timeout_seconds) as c:
        for n in range(tries):
            try:
                r = c.request(method, url, **kw)
                if r.status_code < 500 or n == tries - 1:
                    return r.raise_for_status()
            except httpx.TransportError:
                if n == tries - 1:
                    raise
            time.sleep(0.2 * (n + 1))
    raise httpx.TransportError("unreachable")  # pragma: no cover


@dataclass
class Ctx:
    """Where to record a call: the request's connection, the organisation, the module and the item worked on."""
    db: Connection
    org: Any
    module: str
    subject_table: str | None = None
    subject_id: Any = None


@dataclass
class Result(Generic[T]):
    value: T
    backend: str
    error: str | None = None
    job_id: Any = None

    @property
    def stub(self) -> bool:
        return self.backend == "stub"


@dataclass
class Backend:
    call: Callable[..., Any]
    url: Callable[[], str]  # base URL, probed by /api/health
    model: Callable[[], str] = lambda: ""


@dataclass
class Engine:
    key: str  # core.ai_engine.key
    setting: str  # settings attribute naming the backend
    backends: dict[str, Backend]
    last_error: str | None = field(default=None, init=False)

    def __post_init__(self):
        REGISTRY[self.key] = self

    @property
    def backend(self) -> str:
        name = str(getattr(settings, self.setting)).strip().lower()
        return name if name in self.backends else "stub"

    def run(self, *args, stub: Callable[[], T], then: Callable[[Any], T] | None = None, ctx: Ctx | None = None, **kw) -> Result[T]:
        """Call the configured backend (then `then` on its output); on any failure return `stub()` instead."""
        name, t0 = self.backend, time.monotonic()
        job = _start(ctx, self.key) if ctx else None
        res: Result[T]
        if name == "stub":
            res = Result(stub(), "stub")
        else:
            try:
                out = self.backends[name].call(*args, **kw)
                res = Result(then(out) if then else out, name)
            except FALLBACK_ERRORS as e:
                log.warning("%s: %s failed, using stub: %s", self.key, name, e)
                res = Result(stub(), "stub", f"{name}: {e}"[:500])
            self.last_error = res.error
        if job:
            _finish(ctx, job, res, int((time.monotonic() - t0) * 1000), real=name != "stub")
            res.job_id = job["id"]
        return res

    def status(self) -> dict:
        name = self.backend
        if name == "stub":
            return {"backend": "stub", "model": "stub", "running": True}
        b = self.backends[name]
        out = {"backend": name, "model": b.model(), "url": b.url(), "last_error": self.last_error}
        try:
            http("GET", b.url(), timeout=3, retries=0)
            out["running"] = True
        except httpx.HTTPStatusError:
            out["running"] = True  # it answered
        except httpx.HTTPError as e:
            out.update(running=False, error=str(e))
        out["degraded"] = not out["running"] or bool(self.last_error)
        return out


def _start(ctx: Ctx, key: str) -> dict | None:
    eng = q1(ctx.db, """select id from core.ai_engine where org_id = :o and key = :k
                        order by (runs_on = 'server') desc, created_at limit 1""", o=ctx.org, k=key)
    if not eng:
        return None
    jid = scalar(ctx.db, """insert into core.ai_job (org_id, engine_id, module, subject_table, subject_id, status, started_at)
                            values (:o, :e, :m, :t, :s, 'running', now()) returning id""",
                 o=ctx.org, e=eng["id"], m=ctx.module, t=ctx.subject_table, s=ctx.subject_id and str(ctx.subject_id))
    return {"id": jid, "engine_id": eng["id"]}


def _finish(ctx: Ctx, job: dict, res: Result, ms: int, real: bool) -> None:
    run(ctx.db, """update core.ai_job set status = :s, finished_at = now(), duration_ms = :ms, error = :err where id = :id""",
        s="failed" if res.error else "done", ms=ms, err=res.error, id=job["id"])
    if real:
        run(ctx.db, "update core.ai_engine set status = :s, updated_at = now() where id = :e",
            s="down" if res.error else "ready", e=job["engine_id"])


def mode() -> str:
    """From settings alone (no probing): 'stub' when every engine is on its stub, 'local' when all have a real backend,
    'partial' otherwise. A real backend that is down still falls back to the stub; /api/health engines shows that."""
    stub = [e.backend == "stub" for e in REGISTRY.values()]
    return "stub" if all(stub) else "local" if not any(stub) else "partial"


def health() -> dict:
    return {k: e.status() for k, e in REGISTRY.items()}
