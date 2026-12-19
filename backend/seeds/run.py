"""Reset the database and load sample data.

    python -m seeds.run                       # drop + recreate schemas from db/schema.sql, then seed all
    python -m seeds.run --only reports,claims # core + just these seed modules
Seeds: seeds/core.py first, then every other seeds/<module>.py in name order.
Each seed module defines `seed(db, ctx)`; ctx is a dict of shared ids (org, users, patients, wards...).
All names are sample data (Meghna Hospital, Kolkata is invented).
"""
import importlib
import pathlib
import pkgutil

from sqlalchemy import text

from app.db import engine

import seeds

SCHEMAS = ["core", "reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]
SCHEMA_SQL = pathlib.Path(__file__).resolve().parents[2] / "db" / "schema.sql"


def reset() -> None:
    with engine.begin() as db:
        for s in reversed(SCHEMAS):
            db.execute(text(f"drop schema if exists {s} cascade"))
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute(SCHEMA_SQL.read_text())
        raw.commit()
    finally:
        raw.close()


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated seed modules to load after core (default: all)")
    args = ap.parse_args()
    reset()
    ctx: dict = {}
    names = [m.name for m in pkgutil.iter_modules(seeds.__path__) if m.name not in ("run", "core")]
    if args.only:
        names = [n for n in names if n in args.only.split(",")]
    with engine.begin() as db:
        importlib.import_module("seeds.core").seed(db, ctx)
        for name in sorted(names):
            mod = importlib.import_module(f"seeds.{name}")
            if hasattr(mod, "seed"):
                mod.seed(db, ctx)
                print(f"seeded {name}")
    print("done")


if __name__ == "__main__":
    main()
