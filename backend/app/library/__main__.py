"""Library command line.

    python -m app.library sync [--source KEY]        check sources for new releases now (all enabled, or one)
    python -m app.library load-packs [--if-empty]    load backend/library/packs/*.json (changed packs only)
                                     [--dir DIR] [--publish | --stage]
    python -m app.library verify [--online]          re-verify pack refs against the official sources
    python -m app.library adopt-all [--org ID|--all] adopt every library item into organisations' catalogues (starter
                                    [--kinds a,b]    catalogue; idempotent; rows the organisation already has are kept;
                                    [--if-auto]      --if-auto: only when EH_LIBRARY_AUTO_ADOPT is on)
"""
import argparse
import json
import logging
import sys

from ..db import engine, q
from . import pipeline, verify


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.library")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync", help="check sources for new releases")
    s.add_argument("--source", help="one source key (default: every enabled source that can be checked)")
    lp = sub.add_parser("load-packs", help="load the content packs on disk")
    lp.add_argument("--if-empty", action="store_true", help="only when the library has no Euphoria content yet")
    lp.add_argument("--dir", help="packs directory (default backend/library/packs)")
    mode = lp.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true", help="publish without waiting for approval")
    mode.add_argument("--stage", action="store_true", help="stage for approval even on the first load")
    v = sub.add_parser("verify", help="verify pack refs")
    v.add_argument("--online", action="store_true", help="also ask the publishers' online services (credentials permitting)")
    aa = sub.add_parser("adopt-all", help="adopt every library item into organisation catalogues (idempotent)")
    who = aa.add_mutually_exclusive_group()
    who.add_argument("--org", help="organisation id (default: every organisation)")
    who.add_argument("--all", action="store_true", help="every organisation (the default)")
    aa.add_argument("--if-auto", action="store_true", help="do nothing when EH_LIBRARY_AUTO_ADOPT=off (deployment start scripts)")
    aa.add_argument("--kinds", help="comma list of kinds (lab_test, exercise, note_template, drug, organism, antibiotic, message_template)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    if args.cmd == "sync":
        from .adapters import get_adapter
        if args.source:
            keys = [args.source]
        else:
            with engine.begin() as db:
                keys = [s["key"] for s in q(db, "select * from library.source where enabled order by key") if get_adapter(s).can_check]
        results = [pipeline.sync_source(k) for k in keys]
        print(json.dumps(results, indent=2, default=str))
        return 1 if any(r["status"] == "error" for r in results) else 0

    if args.cmd == "load-packs":
        import pathlib
        publish = True if args.publish else False if args.stage else None
        with engine.begin() as db:
            out = pipeline.load_packs(db, directory=pathlib.Path(args.dir) if args.dir else None, publish=publish, if_empty=args.if_empty)
        rel = out.get("release") or {}
        print(f"library packs: {out['status']}" + (f" (release {rel.get('version')}: {json.dumps(rel.get('counts'), default=str)})" if rel else ""))
        for pack, errs in (out.get("skipped_packs") or {}).items():
            print(f"  left out {pack}: {errs[0]}" + (f" (+{len(errs) - 1} more)" if len(errs) > 1 else ""), file=sys.stderr)
        for e in (out.get("errors") or [])[:20]:
            print(f"  error: {e}", file=sys.stderr)
        return 1 if out["status"] == "failed" else 0

    if args.cmd == "adopt-all":
        from ..config import settings
        from . import adopt
        if args.if_auto and not settings.library_auto_adopt_on:
            print("library auto-adopt is off (EH_LIBRARY_AUTO_ADOPT=off): nothing adopted")
            return 0
        kinds = [k.strip() for k in args.kinds.split(",") if k.strip()] if args.kinds else None
        bad = [k for k in kinds or [] if k not in adopt.ADOPTABLE]
        if bad:
            print(f"not adoptable: {', '.join(bad)} (choose from {', '.join(adopt.ADOPTABLE)})", file=sys.stderr)
            return 2
        with engine.begin() as db:
            res = {args.org: adopt.adopt_all(db, args.org, kinds)} if args.org else adopt.adopt_all_orgs(db, kinds)
        for org, by_kind in res.items():
            print(f"organisation {org}:")
            for k, v in by_kind.items():
                print(f"  {k:<17} +{v['adopted']} new, {v['linked']} linked, {v['kept']} kept unlinked, {v['already']} adopted before")
        return 0

    with engine.begin() as db:
        counts = verify.verify_concepts(db, online=args.online)
    print(f"verified: {json.dumps(counts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
