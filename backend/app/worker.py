"""Background worker: scheduled and queued work, in its own process (the API never runs these loops).

    python -m app.worker           # tick every EH_WORKER_INTERVAL_SECONDS until SIGTERM / Ctrl-C
    python -m app.worker --once    # one tick, then exit (cron, tests)

Jobs per tick:
- outbox  queued WhatsApp / SMS / push notifications (app/outbox.py)
- calls   due aftercare check-in calls (app/modules/aftercare_calls.py), when the aftercare module is on and EH_CALL_SCHEDULER=on
- library clinical library source checks (app/library/pipeline.py run_due): checks asked for on the Library screen, and
          with EH_LIBRARY_SYNC=on every source whose update_every_days (or EH_LIBRARY_CHECK_HOURS) has passed
- verify  with EH_LIBRARY_SYNC=on, re-check pack items' official codes (loaded releases, else the publisher's online
          service), oldest-checked first, a batch per tick, so each item is re-verified every EH_LIBRARY_CHECK_HOURS

Every job claims its rows with Postgres `FOR UPDATE SKIP LOCKED` inside short transactions, so any number of workers can
run side by side. AI calls are synchronous in the request (core.ai_job only records them), so there is no AI queue here.
"""
import argparse
import importlib
import logging
import signal
import threading
from collections.abc import Callable

from . import outbox, telephony
from .config import settings

log = logging.getLogger("euphoria.worker")


def _calls() -> int:
    return importlib.import_module("app.modules.aftercare_calls").run_all()


def _library() -> int:
    return importlib.import_module("app.library.pipeline").run_due()


def _verify() -> int:
    return importlib.import_module("app.library.verify").verify_due()


def jobs() -> dict[str, Callable[[], int]]:
    """The jobs this installation runs, by name."""
    out: dict[str, Callable[[], int]] = {"outbox": outbox.send_queued}
    if "aftercare" in settings.enabled_modules and telephony.cfg.call_scheduler.strip().lower() == "on":
        out["calls"] = _calls
    out["library"] = _library
    out["verify"] = _verify
    return out


def tick() -> dict[str, int | None]:
    """Run every job once. A failing job is logged (None) and never stops the others."""
    done: dict[str, int | None] = {}
    for name, job in jobs().items():
        try:
            done[name] = job()
        except Exception:
            log.exception("worker job %s failed", name)
            done[name] = None
    return done


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m app.worker")
    ap.add_argument("--once", action="store_true", help="run one tick and exit")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    log.info("worker started: jobs %s, every %ss", ", ".join(jobs()), settings.worker_interval_seconds)
    while True:
        out = tick()
        if any(out.values()):
            log.info("tick %s", out)
        if args.once or stop.wait(settings.worker_interval_seconds):
            break
    log.info("worker stopped")


if __name__ == "__main__":
    main()
