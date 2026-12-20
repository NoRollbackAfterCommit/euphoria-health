"""Verify clinical pack items' official codes (`refs`) against the official sources.

For each ref: when that source has a published release in library.concept, the code must exist, be active, and its name
must match the item's name (lenient: British/American spelling, word overlap, the official name may say more). When the
source is not loaded locally and `online` is on, the publisher's online service is asked instead (LOINC $lookup, WHO ICD
API, MeSH lookup) when its credentials are configured. Otherwise the ref stays `unchecked`.

concept.verification is the worst result over the item's refs: retired > mismatch > verified > unchecked.
Items found mismatched or retired become one "Library check" task per organisation.
"""
import difflib
import json
import logging
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from ..config import settings
from ..db import q, run, scalar

log = logging.getLogger("euphoria.library")
RANK = {"unchecked": 0, "verified": 1, "mismatch": 2, "retired": 3}
STOP = {"of", "in", "the", "and", "or", "a", "an", "by", "for", "with", "to", "on", "at", "level", "test", "total", "serum", "plasma", "blood"}
SPELLING = [(r"haem", "hem"), (r"aemia", "emia"), (r"oedema", "edema"), (r"oesoph", "esoph"), (r"paed", "ped"), (r"foet", "fet"),
            (r"tre\b", "ter"), (r"isation", "ization"), (r"ise\b", "ize"), (r"our\b", "or"), (r"ae", "e")]
ONLINE_LIMIT = 300


def _norm(s: str | None) -> str:
    s = (s or "").lower()
    for a, b in SPELLING:
        s = re.sub(a, b, s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _tokens(s: str) -> set[str]:
    return {t[:-1] if len(t) > 3 and t.endswith("s") else t for t in _norm(s).split() if t not in STOP}


def similar(names: list[str], official: list[str]) -> bool:
    """Does any of the item's names match any official name?"""
    for a in filter(None, names):
        na, ta = _norm(a), _tokens(a)
        for b in filter(None, official):
            nb, tb = _norm(b), _tokens(b)
            if not na or not nb:
                continue
            if na == nb or f" {na} " in f" {nb} " or f" {nb} " in f" {na} ":
                return True
            if ta and len(ta & tb) / len(ta) >= 0.5:
                return True
            if difflib.SequenceMatcher(None, na, nb).ratio() >= 0.8:
                return True
    return False


def _official_names(c: dict) -> list[str]:
    props = c.get("properties") or {}
    return [c.get("display"), *(c.get("synonyms") or []), props.get("component"), props.get("shortname")]


def check_ref(item: dict, ref: dict, official: dict | None, loaded: bool, online: dict | None = None) -> dict:
    """Result for one ref: {system, code, result, official_display, note}."""
    out: dict[str, Any] = {"system": ref.get("system"), "code": ref.get("code")}
    names = [item.get("display"), *(item.get("synonyms") or [])]
    if official is None and online is not None:
        official = {"display": online.get("display"), "status": "active" if online.get("active") else "retired", "synonyms": [],
                    "properties": {}} if online.get("found") else None
        loaded = True
        out["online"] = True
    if not loaded:
        return {**out, "result": "unchecked", "note": "source not loaded"}
    if official is None:
        return {**out, "result": "mismatch", "note": "code not found in the official release"}
    out["official_display"] = official.get("display")
    if official.get("status") == "retired":
        return {**out, "result": "retired", "note": "code is retired in the official release"}
    if not similar(names, _official_names(official)):
        return {**out, "result": "mismatch", "note": "name differs from the official name"}
    return {**out, "result": "verified"}


def verify_concepts(db: Connection, ids: list | None = None, system: str | None = None, online: bool | None = None, client=None) -> dict:
    """Verify clinical concepts (all, the given ids, or those referring to `system`). Returns counts by result."""
    from .adapters import get_adapter
    online = settings.library_sync_on if online is None else online
    where = ["c.source_key in (select key from library.source where kind = 'clinical')", """(jsonb_array_length(c.refs) > 0 or (jsonb_typeof(c.properties->'verify') = 'array'
                   and jsonb_array_length(c.properties->'verify') > 0))"""]
    if ids is not None:
        if not ids:
            return {}
        where.append("c.id = any(cast(:ids as uuid[]))")
    if system:
        where.append("c.refs @> cast(:sys as jsonb)")
    items = q(db, f"select id, display, synonyms, refs, properties->'verify' as flags from library.concept c where {' and '.join(where)}",
              ids=[str(i) for i in ids or []], sys=json.dumps([{"system": system}]))
    if not items:
        return {}
    loaded = {r["key"] for r in q(db, "select key from library.source where kind = 'codes' and last_release_id is not null")}
    pairs = {(r["system"], r["code"]) for it in items for r in it["refs"] if isinstance(r, dict) and r.get("system") in loaded}
    official: dict[tuple[str, str], dict] = {}
    if pairs:
        sys_list, code_list = zip(*pairs)
        for r in q(db, """select c.source_key, c.code, c.display, c.synonyms, c.status, c.properties from library.concept c
                          join unnest(cast(:s as text[]), cast(:c as text[])) as p(s, c) on c.source_key = p.s and c.code = p.c""",
                   s=list(sys_list), c=list(code_list)):
            official[(r["source_key"], r["code"])] = r
    adapters: dict[str, Any] = {}
    if online:
        for s in q(db, "select * from library.source where enabled and kind = 'codes'"):
            a = get_adapter(s, client=client)
            if a.online_verify and a.configured():
                adapters[s["key"]] = a
    budget = [ONLINE_LIMIT]
    cache: dict[tuple[str, str], dict | None] = {}

    def ask(sys: str, code: str) -> dict | None:
        if sys not in adapters or (sys, code) in cache or budget[0] <= 0:
            return cache.get((sys, code))
        budget[0] -= 1
        try:
            cache[(sys, code)] = adapters[sys].verify_code(code)
        except Exception as e:  # network trouble leaves the ref unchecked
            log.warning("online verification %s %s failed: %s", sys, code, e)
            cache[(sys, code)] = None
        return cache[(sys, code)]

    counts: dict[str, int] = {}
    updates = []
    for it in items:
        details = []
        for ref in it["refs"]:
            if not isinstance(ref, dict):
                continue
            sys, code = ref.get("system"), ref.get("code")
            if sys in loaded:
                details.append(check_ref(it, ref, official.get((sys, code)), True))
            else:
                details.append(check_ref(it, ref, None, False, ask(sys, code)))
        result = max((d["result"] for d in details), key=RANK.get, default="unchecked")
        flags = it["flags"] if isinstance(it["flags"], list) else []
        if flags:  # the pack's authors asked for a human check of these points: never shown as verified until then
            result = "unchecked"
            details.append({"result": "unchecked", "note": "pack asks for review: " + "; ".join(map(str, flags))})
        counts[result] = counts.get(result, 0) + 1
        updates.append({"id": it["id"], "v": result, "d": json.dumps(details, ensure_ascii=False)})
    db.execute(text("""update library.concept set verification = :v, verification_detail = cast(:d as jsonb), verified_at = now()
                       where id = :id"""), updates)
    review_tasks(db)
    return counts


VERIFY_LOCK = 7_418_221  # pg advisory lock: one worker verifies at a time


def verify_due(batch: int = ONLINE_LIMIT // 2) -> int:
    """Worker job (EH_LIBRARY_SYNC=on): re-verify the clinical items checked longest ago (never checked first), a batch per
    tick, so every item is re-checked against the official sources about every EH_LIBRARY_CHECK_HOURS. A batch stays under
    the online call budget, so items not reached keep their last result instead of falling back to unchecked."""
    if not settings.library_sync_on:
        return 0
    from ..db import engine
    with engine.begin() as db:
        if not scalar(db, "select pg_try_advisory_xact_lock(:k)", k=VERIFY_LOCK):
            return 0
        ids = [r["id"] for r in q(db, """
            select id from library.concept c
            where source_key in (select key from library.source where kind = 'clinical') and status = 'active'
              and (jsonb_array_length(refs) > 0 or (jsonb_typeof(properties->'verify') = 'array' and jsonb_array_length(properties->'verify') > 0))
              and (verified_at is null or verified_at < now() - make_interval(hours => :h))
            order by verified_at nulls first limit :n""", h=settings.library_check_hours, n=batch)]
        if ids:
            verify_concepts(db, ids=ids, online=True)
    return len(ids)


def review_tasks(db: Connection) -> int:
    """Keep one open "Library check" task per organisation while clinical items have mismatched or retired codes."""
    n = scalar(db, """select count(*) from library.concept where status = 'active' and verification in ('mismatch','retired')
                      and source_key in (select key from library.source where kind = 'clinical')""")
    for org in q(db, "select id from core.organisation"):
        open_id = scalar(db, """select id from core.task where org_id = :o and kind = 'library_review' and status in ('open','in_progress')
                                limit 1""", o=org["id"])
        title = f"Library check: {n} item{'s' if n != 1 else ''} with an official code to review"
        if n and open_id:
            run(db, "update core.task set title = :t, updated_at = now() where id = :id", t=title, id=open_id)
        elif n:
            from ..common import add_task
            add_task(db, org["id"], "platform", "library_review", title, role="operations_lead",
                     detail="Pack items whose official code is unknown, retired or names something else. Open Library > Verification.")
        elif open_id:
            run(db, """update core.task set status = 'done', outcome = 'All codes verified', closed_at = now(), updated_at = now()
                       where id = :id""", id=open_id)
    return n
