"""Reset the database and load sample data.

    python -m seeds.run                       # drop + recreate schemas from db/schema.sql (+ db/indexes.sql), then seed all
    python -m seeds.run --only reports,claims # core + just these seed modules
    python -m seeds.run --indexes-only        # apply db/indexes.sql + db/library.sql to an existing database (no reset)
Seeds: seeds/core.py first, then every other seeds/<module>.py in name order, then the clinical library content packs
(backend/library/packs/*.json, published as the first `euphoria` release), then the starter catalogue: every library item
is adopted into the demo hospital (app/library/adopt.py adopt_all; rows the module seeds created under the same key are
kept as they are, so the sample data and tests keep their own units, exercises and templates).
Each seed module defines `seed(db, ctx)`; ctx is a dict of shared ids (org, users, patients, wards...).
All names are sample data (Meghna Hospital, Kolkata is invented).
"""
import importlib
import pathlib
import pkgutil

from sqlalchemy import text

import seeds
from app.db import engine

SCHEMAS = ["core", "reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]
DB_DIR = pathlib.Path(__file__).resolve().parents[2] / "db"
SCHEMA_SQL = DB_DIR / "schema.sql"
INDEXES_SQL = DB_DIR / "indexes.sql"  # extra indexes on top of the schema (hot filters found with EXPLAIN)
LIBRARY_SQL = DB_DIR / "library.sql"  # clinical library schema (additive, idempotent; docs/LIBRARY.md)


def reset() -> None:
    with engine.begin() as db:
        for s in ["library", *reversed(SCHEMAS)]:
            db.execute(text(f"drop schema if exists {s} cascade"))
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute(SCHEMA_SQL.read_text())
        cur.execute(INDEXES_SQL.read_text())
        cur.execute(LIBRARY_SQL.read_text())
        raw.commit()
    finally:
        raw.close()


def apply_indexes() -> None:
    """(Re)apply db/indexes.sql and db/library.sql to an existing database; every statement is idempotent."""
    with engine.begin() as db:
        db.exec_driver_sql(INDEXES_SQL.read_text())
        db.exec_driver_sql(LIBRARY_SQL.read_text())


def load_library() -> None:
    """Content packs on disk -> the first published `euphoria` release (a bad pack is reported and left out)."""
    from app.library.pipeline import load_packs
    with engine.begin() as db:
        out = load_packs(db, publish=True)
    rel = out.get("release") or {}
    counts = rel.get("counts") or {}
    print(f"library packs: {out['status']}" + (f" ({counts.get('items', 0)} items in {len(counts.get('packs') or {})} packs)" if rel else ""))
    for pack, errs in (out.get("skipped_packs") or {}).items():
        print(f"  left out pack {pack}: {errs[0]}" + (f" (+{len(errs) - 1} more)" if len(errs) > 1 else ""))
    from app.library.adopt import adopt_all_orgs
    with engine.begin() as db:
        res = adopt_all_orgs(db)
    for org, kinds in res.items():
        print(f"starter catalogue ({org}): " + ", ".join(f"{k} {v['adopted'] + v['already']}" for k, v in kinds.items())
              + f" items adopted; kept as seeded: {sum(v['kept'] for v in kinds.values())}")


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated seed modules to load after core (default: all)")
    ap.add_argument("--indexes-only", action="store_true", help="only apply db/indexes.sql and db/library.sql (keeps the data)")
    args = ap.parse_args()
    if args.indexes_only:
        apply_indexes()
        print("indexes applied")
        return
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
    load_library()
    print("done")


if __name__ == "__main__":
    main()
