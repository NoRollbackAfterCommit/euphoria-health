"""Adopt library items into a hospital's own catalogue tables, and take newer versions only when a reviewer accepts them.

    lab_test         -> reports.lab_test (+ reports.reference_range, replaced from the item's ranges)
    exercise         -> physio.exercise (+ exercise_setting, exercise_cue)
    note_template    -> scribe.note_template (+ note_template_section)
    drug             -> scribe.formulary_item (+ formulary_alias)
    organism         -> infection.organism
    antibiotic       -> infection.antibiotic
    message_template -> core.template (+ a new template_version per language; status in_review for the org's approval)
`term`, `investigation`, `exam` (and official codes) are used straight from the library.

Adopting an item whose code the hospital already has links and updates that row. Each adoption is a library.adoption row
with the version taken; when a newer published version arrives the adoption is flagged and the organisation gets one
"Library update" task; `accept` applies it.
"""
import json
from typing import Any

from sqlalchemy.engine import Connection

from ..common import add_task
from ..db import q, q1, run, scalar

TARGETS = {"lab_test": "reports.lab_test", "exercise": "physio.exercise", "note_template": "scribe.note_template",
           "drug": "scribe.formulary_item", "organism": "infection.organism", "antibiotic": "infection.antibiotic",
           "message_template": "core.template"}
SNAPSHOT = ("code", "kind", "display", "labels", "definition", "synonyms", "refs", "properties", "status", "version")


class NotAdoptable(ValueError):
    pass


def _ref(c: dict, system: str) -> str | None:
    return next((r.get("code") for r in c.get("refs") or [] if isinstance(r, dict) and r.get("system") == system), None)


def _exists(db: Connection, table: str, target_id: Any) -> bool:
    return bool(target_id) and bool(scalar(db, f"select 1 from {table} where id = :id", id=target_id))


# ----------------------------------------------------------------------------- one function per kind: (concept, target) -> id


def _lab_test(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    vals = {"n": c["display"], "l": _ref(c, "loinc"), "u": p.get("unit"), "s": p.get("specimen"), "a": c["status"] == "active"}
    tid = target_id if _exists(db, "reports.lab_test", target_id) else scalar(db, "select id from reports.lab_test where org_id = :o and code = :c",
                                                                              o=org, c=c["code"])
    if tid:
        run(db, """update reports.lab_test set name = :n, loinc_code = coalesce(:l, loinc_code), unit = :u, specimen = coalesce(:s, specimen),
                   is_active = :a, updated_at = now() where id = :id""", id=tid, **vals)
    else:
        tid = scalar(db, """insert into reports.lab_test (org_id, code, name, loinc_code, unit, specimen, is_active)
                            values (:o, :c, :n, :l, :u, :s, :a) returning id""", o=org, c=c["code"], **vals)
    crit = p.get("critical") or {}
    ranges = p.get("ranges") or []
    if ranges or crit:
        run(db, "delete from reports.reference_range where lab_test_id = :t", t=tid)
        for r in ranges or [{}]:
            run(db, """insert into reports.reference_range (lab_test_id, sex, age_min_years, age_max_years, low, high, critical_low, critical_high, unit)
                       values (:t, :sex, :amin, :amax, :lo, :hi, :cl, :ch, :u)""", t=tid, sex=r.get("sex"), amin=r.get("age_min"),
                amax=r.get("age_max"), lo=r.get("low"), hi=r.get("high"), cl=crit.get("low"), ch=crit.get("high"), u=p.get("unit"))
    return tid


def _exercise(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    key = c["code"].lower()
    vals = {"n": c["display"], "bn": (c["labels"] or {}).get("bn"), "r": p.get("body_region"), "j": list(p.get("joints_measured") or []),
            "d": p.get("drawing_key"), "a": c["status"] == "active"}
    eid = target_id if _exists(db, "physio.exercise", target_id) else scalar(db, "select id from physio.exercise where org_id = :o and key = :k",
                                                                             o=org, k=key)
    if eid:
        run(db, """update physio.exercise set name = :n, name_bn = coalesce(:bn, name_bn), body_region = :r, joints_measured = :j,
                   drawing_key = coalesce(:d, drawing_key), is_active = :a, updated_at = now() where id = :id""", id=eid, **vals)
    else:
        eid = scalar(db, """insert into physio.exercise (org_id, key, name, name_bn, body_region, joints_measured, drawing_key, is_active)
                            values (:o, :k, :n, :bn, :r, :j, :d, :a) returning id""", o=org, k=key, **vals)
    lim = p.get("limits") or {}
    s = {"mn": lim.get("angle_min"), "mx": lim.get("angle_max"), "t": lim.get("target"), "h": lim.get("hold"), "cam": p.get("camera_position")}
    sid = scalar(db, "select id from physio.exercise_setting where exercise_id = :e order by created_at limit 1", e=eid)
    if sid:
        run(db, """update physio.exercise_setting set angle_min = :mn, angle_max = :mx, default_target_angle = :t, default_hold_seconds = :h,
                   camera_position = coalesce(:cam, camera_position), updated_at = now() where id = :id""", id=sid, **s)
    else:
        run(db, """insert into physio.exercise_setting (exercise_id, angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position)
                   values (:e, :mn, :mx, :t, :h, :cam)""", e=eid, **s)
    for cue in p.get("cues") or []:
        run(db, """insert into physio.exercise_cue (exercise_id, cue_key, text_en, text_bn, text_hi) values (:e, :k, :en, :bn, :hi)
                   on conflict (exercise_id, cue_key) do update set text_en = excluded.text_en, text_bn = excluded.text_bn, text_hi = excluded.text_hi""",
            e=eid, k=cue["key"], en=cue["en"], bn=cue.get("bn"), hi=cue.get("hi"))
    return eid


def _note_template(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    status = "approved" if c["status"] == "active" else "retired"
    if _exists(db, "scribe.note_template", target_id):
        tid = target_id
        run(db, "update scribe.note_template set specialty = :s, name = :n, status = :st, updated_at = now() where id = :id",
            id=tid, s=p.get("specialty"), n=c["display"], st=status)
    else:
        tid = scalar(db, "insert into scribe.note_template (org_id, specialty, name, status) values (:o, :s, :n, :st) returning id",
                     o=org, s=p.get("specialty"), n=c["display"], st=status)
    keys = []
    for pos, s in enumerate(p.get("sections") or [], start=1):
        keys.append(s["key"])
        run(db, """insert into scribe.note_template_section (note_template_id, position, key, title, guidance) values (:t, :p, :k, :ti, :g)
                   on conflict (note_template_id, key) do update set position = excluded.position, title = excluded.title, guidance = excluded.guidance""",
            t=tid, p=pos, k=s["key"], ti=s["title"], g=("[required] " if s.get("required") else "") + (s.get("guidance") or "") or None)
    run(db, "delete from scribe.note_template_section where note_template_id = :t and not (key = any(:k))", t=tid, k=keys)
    return tid


def _drug(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    forms = [f for f in p.get("forms") or [] if isinstance(f, dict)]
    form = " / ".join(dict.fromkeys(f.get("form") for f in forms if f.get("form"))) or None
    strengths = list(dict.fromkeys(str(s) for f in forms for s in f.get("strengths") or []))
    vals = {"g": p.get("generic_name") or c["display"], "f": form, "s": strengths, "a": c["status"] == "active"}
    if _exists(db, "scribe.formulary_item", target_id):
        fid = target_id
        run(db, "update scribe.formulary_item set generic_name = :g, form = :f, strengths = :s, is_active = :a, updated_at = now() where id = :id",
            id=fid, **vals)
    else:
        fid = scalar(db, "insert into scribe.formulary_item (org_id, generic_name, form, strengths, is_active) values (:o, :g, :f, :s, :a) returning id",
                     o=org, **vals)
    run(db, "delete from scribe.formulary_alias where formulary_item_id = :f", f=fid)
    for alias in dict.fromkeys([*(p.get("aliases") or []), *(c.get("synonyms") or [])]):
        if alias and alias.lower() != vals["g"].lower():
            run(db, "insert into scribe.formulary_alias (formulary_item_id, alias) values (:f, :a)", f=fid, a=alias)
    return fid


def _organism(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    return scalar(db, """insert into infection.organism (org_id, code, name, gram, is_watchlisted) values (:o, :c, :n, :g, :w)
                         on conflict (org_id, code) do update set name = excluded.name, gram = excluded.gram, is_watchlisted = excluded.is_watchlisted,
                         updated_at = now() returning id""",
                  o=org, c=c["code"], n=c["display"], g=p.get("gram") if p.get("gram") in ("positive", "negative", "other") else None,
                  w=bool(p.get("watchlist")))


def _antibiotic(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    return scalar(db, """insert into infection.antibiotic (org_id, code, name, drug_class, ddd_grams) values (:o, :c, :n, :k, :d)
                         on conflict (org_id, code) do update set name = excluded.name, drug_class = excluded.drug_class, ddd_grams = excluded.ddd_grams,
                         updated_at = now() returning id""", o=org, c=c["code"], n=c["display"], k=p.get("drug_class"),
                  d=p.get("ddd_grams") if str(p.get("ddd_unit") or "g").lower() in ("g", "gram", "grams") else None)  # e.g. colistin in MU


def _message_template(db: Connection, org: Any, c: dict, target_id: Any) -> Any:
    p = c["properties"]
    module = p.get("module") or (c["code"].split(".", 1)[0] if "." in c["code"] else "platform")
    key = p.get("key") or c["code"].rsplit(".", 1)[-1].lower()
    status = "in_review" if c["status"] == "active" else "retired"
    tid = target_id if _exists(db, "core.template", target_id) else scalar(
        db, "select id from core.template where org_id = :o and module = :m and key = :k", o=org, m=module, k=key)
    if tid:
        run(db, "update core.template set name = :n, status = :s, updated_at = now() where id = :id", id=tid, n=c["display"], s=status)
    else:
        tid = scalar(db, "insert into core.template (org_id, module, key, name, status) values (:o, :m, :k, :n, :s) returning id",
                     o=org, m=module, k=key, n=c["display"], s=status)
    if c["status"] == "active":
        v = (scalar(db, "select max(version_no) from core.template_version where template_id = :t", t=tid) or 0) + 1
        for lang, body in (p.get("body") or {}).items():
            if lang in ("en", "bn", "hi") and body:
                run(db, "insert into core.template_version (template_id, version_no, language, body) values (:t, :v, :l, :b)", t=tid, v=v, l=lang, b=body)
    return tid


APPLY = {"lab_test": _lab_test, "exercise": _exercise, "note_template": _note_template, "drug": _drug, "organism": _organism,
         "antibiotic": _antibiotic, "message_template": _message_template}


def apply(db: Connection, org: Any, concept: dict, target_id: Any = None) -> tuple[str, Any]:
    fn = APPLY.get(concept["kind"])
    if not fn:
        raise NotAdoptable(f"{concept['display']}: {concept['kind']} items are used straight from the library")
    return TARGETS[concept["kind"]], fn(db, org, concept, target_id)


def _snapshot(c: dict) -> str:
    return json.dumps({k: c.get(k) for k in SNAPSHOT}, ensure_ascii=False, default=str)


# ----------------------------------------------------------------------------- adopt, updates, accept


def adopt(db: Connection, org: Any, concept_ids: list, user_id: Any = None) -> list[dict]:
    out = []
    concepts = {str(c["id"]): c for c in q(db, "select * from library.concept where id = any(cast(:ids as uuid[]))", ids=[str(i) for i in concept_ids])}
    for cid in concept_ids:
        c = concepts.get(str(cid))
        if not c:
            out.append({"concept_id": cid, "status": "not_found"})
            continue
        base = {"concept_id": c["id"], "code": c["code"], "kind": c["kind"], "display": c["display"]}
        existing = q1(db, "select * from library.adoption where org_id = :o and concept_id = :c", o=org, c=c["id"])
        if existing:
            out.append({**base, "status": "already", "adoption_id": existing["id"], "target_table": existing["target_table"],
                        "target_id": existing["target_id"]})
            continue
        if c["status"] != "active":
            out.append({**base, "status": "retired", "message": "This item is retired in the library"})
            continue
        try:
            table, tid = apply(db, org, c)
        except NotAdoptable as e:
            out.append({**base, "status": "not_adoptable", "message": str(e)})
            continue
        aid = scalar(db, """insert into library.adoption (org_id, concept_id, target_table, target_id, adopted_version, snapshot, adopted_by_user_id)
                            values (:o, :c, :t, :tid, :v, cast(:s as jsonb), :u) returning id""",
                     o=org, c=c["id"], t=table, tid=tid, v=c["version"], s=_snapshot(c), u=user_id)
        out.append({**base, "status": "adopted", "adoption_id": aid, "target_table": table, "target_id": tid, "version": c["version"]})
    return out


def flag_updates(db: Connection, concept_ids: list, version: str) -> list:
    """After a publish: adopted items whose concept changed get pending_version; each affected organisation gets a task."""
    if not concept_ids:
        return []
    orgs = [r["org_id"] for r in q(db, """update library.adoption a set pending_version = :v,
                                              status = case when c.status = 'retired' then 'retired' else 'update_available' end, updated_at = now()
                                          from library.concept c where c.id = a.concept_id and a.concept_id = any(cast(:ids as uuid[]))
                                          and a.adopted_version is distinct from :v returning a.org_id""",
                                    v=version, ids=[str(i) for i in concept_ids])]
    for org in set(orgs):
        refresh_task(db, org)
    return list(set(orgs))


def refresh_task(db: Connection, org: Any, user_id: Any = None) -> int:
    """One open "Library update" task per organisation while any adopted item has a newer version waiting."""
    n = scalar(db, "select count(*) from library.adoption where org_id = :o and status <> 'current'", o=org)
    open_id = scalar(db, "select id from core.task where org_id = :o and kind = 'library_update' and status in ('open','in_progress') limit 1", o=org)
    title = f"Library update: {n} adopted item{'s' if n != 1 else ''} changed"
    if n and open_id:
        run(db, "update core.task set title = :t, updated_at = now() where id = :id", t=title, id=open_id)
    elif n:
        add_task(db, org, "platform", "library_update", title, role="operations_lead", subject_table="library.adoption",
                 detail="Newer library versions of items your hospital uses. Review each change and accept it (Library > Updates).")
    elif open_id:
        run(db, """update core.task set status = 'done', outcome = 'All library updates reviewed', closed_at = now(),
                   closed_by_user_id = :u, updated_at = now() where id = :id""", id=open_id, u=user_id)
    return n


def updates(db: Connection, org: Any) -> list[dict]:
    rows = q(db, """select a.id, a.concept_id, a.target_table, a.target_id, a.adopted_version, a.pending_version, a.status, a.snapshot,
                           a.updated_at, c.code, c.kind, c.display, c.labels, c.definition, c.synonyms, c.refs, c.properties,
                           c.status as concept_status, c.version
                    from library.adoption a join library.concept c on c.id = a.concept_id
                    where a.org_id = :o and a.status <> 'current' order by a.updated_at desc, c.display""", o=org)
    out = []
    for r in rows:
        after = {k: r.get(k) for k in SNAPSHOT if k in r}
        after["status"] = r["concept_status"]
        before = r["snapshot"] or {}
        out.append({"id": r["id"], "concept_id": r["concept_id"], "code": r["code"], "kind": r["kind"], "display": r["display"],
                    "target_table": r["target_table"], "target_id": r["target_id"], "status": r["status"],
                    "adopted_version": r["adopted_version"], "pending_version": r["pending_version"],
                    "changed_fields": sorted(k for k in SNAPSHOT if k != "version" and before.get(k) != after.get(k)),
                    "before": before, "after": after})
    return out


def accept(db: Connection, org: Any, adoption_id: Any, user_id: Any = None) -> dict:
    a = q1(db, "select * from library.adoption where id = :id and org_id = :o for update", id=adoption_id, o=org)
    if not a:
        raise LookupError("Adopted item not found")
    if a["status"] == "current":
        raise ValueError("There is no update waiting for this item")
    c = q1(db, "select * from library.concept where id = :c", c=a["concept_id"])
    table, tid = apply(db, org, c, a["target_id"])
    # a retired item's target row is now inactive; either way nothing waits for review any more
    run(db, """update library.adoption set target_id = :t, adopted_version = :v, pending_version = null, status = 'current',
               snapshot = cast(:snap as jsonb), updated_at = now() where id = :id""", t=tid, v=c["version"], snap=_snapshot(c), id=adoption_id)
    refresh_task(db, org, user_id)
    return {"id": adoption_id, "concept_id": c["id"], "target_table": table, "target_id": tid, "version": c["version"], "concept_status": c["status"]}


# ----------------------------------------------------------------------------- starter catalogue: adopt everything at once
#
# adopt_all copies every active `euphoria` item of the adoptable kinds into an organisation's catalogue in a few set-based
# statements (about 1,700 items in well under a second). It is idempotent: items the organisation already adopted are
# skipped. With skip_existing (the default) a row the organisation already has under the same key is never changed:
#
#   kind              "same key"                          linked (library.adoption recorded) only when
#   lab_test          code                                the units match (else the hospital's test stays independent)
#   exercise          key (= lower(code))                 always
#   note_template     specialty                           the name matches too (case-insensitive)
#   drug              generic name (case-insensitive)     exactly one formulary row has that name
#   organism          code                                always
#   antibiotic        code                                always
#   message_template  module + key                        always
#
# A linked row keeps its own content; later library versions reach it only through Library > Updates (a reviewer
# accepts per item). Rows left unlinked never change; an admin can still adopt the item explicitly (that overwrites).
# New rows: lab tests, exercises, medicines active (the library's review status stays visible on the Library pages);
# note templates 'draft' (doctors approve them in Scribe); message templates 'in_review' (approved per organisation).

ADOPTABLE = tuple(TARGETS)


def _unit_key(u: Any) -> str:
    return str(u or "").strip().lower().replace("µ", "u").replace("μ", "u").replace(" ", "")


def _rows(db: Connection, sql: str, rows: list[dict], **params: Any) -> list[dict]:
    """Run a statement that reads `rows` through jsonb_to_recordset(cast(:rows as jsonb))."""
    if not rows:
        return []
    return q(db, sql, rows=json.dumps(rows, ensure_ascii=False, default=str), **params)


def _new_lab_tests(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"code": c["code"], "name": c["display"], "loinc": _ref(c, "loinc"), "unit": c["properties"].get("unit"),
             "specimen": c["properties"].get("specimen")} for c in items]
    ids = {r["code"]: r["id"] for r in _rows(db, """
        insert into reports.lab_test (org_id, code, name, loinc_code, unit, specimen, is_active)
        select :o, code, name, loinc, unit, specimen, true from jsonb_to_recordset(cast(:rows as jsonb))
               as x(code text, name text, loinc text, unit text, specimen text)
        on conflict (org_id, code) do nothing returning id, code""", rows, o=org)}
    ranges = []
    for c in items:
        p = c["properties"]
        crit = p.get("critical") or {}
        if c["code"] in ids and (p.get("ranges") or crit):
            for r in p.get("ranges") or [{}]:
                ranges.append({"t": str(ids[c["code"]]), "sex": r.get("sex"), "amin": r.get("age_min"), "amax": r.get("age_max"),
                               "lo": r.get("low"), "hi": r.get("high"), "cl": crit.get("low"), "ch": crit.get("high"), "u": p.get("unit")})
    if ranges:
        run(db, """insert into reports.reference_range (lab_test_id, sex, age_min_years, age_max_years, low, high, critical_low, critical_high, unit)
                   select t, sex, amin, amax, lo, hi, cl, ch, u from jsonb_to_recordset(cast(:rows as jsonb))
                   as x(t uuid, sex text, amin numeric, amax numeric, lo numeric, hi numeric, cl numeric, ch numeric, u text)""",
            rows=json.dumps(ranges, default=str))
    return {c["id"]: ids[c["code"]] for c in items if c["code"] in ids}


def _new_exercises(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"key": c["code"].lower(), "name": c["display"], "bn": (c["labels"] or {}).get("bn"), "region": c["properties"].get("body_region"),
             "joints": list(c["properties"].get("joints_measured") or []), "drawing": c["properties"].get("drawing_key")} for c in items]
    ids = {r["key"]: r["id"] for r in _rows(db, """
        insert into physio.exercise (org_id, key, name, name_bn, body_region, joints_measured, drawing_key, is_active)
        select :o, key, name, bn, region, joints, drawing, true from jsonb_to_recordset(cast(:rows as jsonb))
               as x(key text, name text, bn text, region text, joints text[], drawing text)
        on conflict (org_id, key) do nothing returning id, key""", rows, o=org)}
    settings_rows, cues = [], []
    for c in items:
        eid = ids.get(c["code"].lower())
        if not eid:
            continue
        p = c["properties"]
        lim = p.get("limits") or {}
        settings_rows.append({"e": str(eid), "mn": lim.get("angle_min"), "mx": lim.get("angle_max"), "t": lim.get("target"),
                              "h": lim.get("hold"), "cam": p.get("camera_position")})
        seen = set()
        for cue in p.get("cues") or []:
            if cue.get("key") and cue.get("en") and cue["key"] not in seen:
                seen.add(cue["key"])
                cues.append({"e": str(eid), "k": cue["key"], "en": cue["en"], "bn": cue.get("bn"), "hi": cue.get("hi")})
    if settings_rows:
        run(db, """insert into physio.exercise_setting (exercise_id, angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position)
                   select e, mn, mx, t, round(h)::int, cam from jsonb_to_recordset(cast(:rows as jsonb))
                   as x(e uuid, mn numeric, mx numeric, t numeric, h numeric, cam text)""", rows=json.dumps(settings_rows, default=str))
    if cues:
        run(db, """insert into physio.exercise_cue (exercise_id, cue_key, text_en, text_bn, text_hi)
                   select e, k, en, bn, hi from jsonb_to_recordset(cast(:rows as jsonb)) as x(e uuid, k text, en text, bn text, hi text)
                   on conflict (exercise_id, cue_key) do nothing""", rows=json.dumps(cues, ensure_ascii=False))
    return {c["id"]: ids[c["code"].lower()] for c in items if c["code"].lower() in ids}


def _new_note_templates(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"i": n, "specialty": c["properties"].get("specialty") or c["code"].lower(), "name": c["display"]} for n, c in enumerate(items)]
    # (specialty, name) is unique within the batch (_dedupe), so returned rows are matched back by it
    out = _rows(db, """
        with x as (select * from jsonb_to_recordset(cast(:rows as jsonb)) as x(i int, specialty text, name text)),
             ins as (insert into scribe.note_template (org_id, specialty, name, status)
                     select :o, specialty, name, 'draft' from x order by i returning id, specialty, name)
        select id, specialty, name from ins""", rows, o=org)
    ids = {(r["specialty"], r["name"]): r["id"] for r in out}
    sections = []
    for c, r in zip(items, rows, strict=True):
        tid = ids.get((r["specialty"], r["name"]))
        seen = set()
        for pos, s in enumerate(c["properties"].get("sections") or [], start=1):
            if s.get("key") and s.get("title") and s["key"] not in seen:
                seen.add(s["key"])
                sections.append({"t": str(tid), "p": pos, "k": s["key"], "ti": s["title"],
                                 "g": ("[required] " if s.get("required") else "") + (s.get("guidance") or "") or None})
    if sections:
        run(db, """insert into scribe.note_template_section (note_template_id, position, key, title, guidance)
                   select t, p, k, ti, g from jsonb_to_recordset(cast(:rows as jsonb)) as x(t uuid, p int, k text, ti text, g text)""",
            rows=json.dumps(sections, ensure_ascii=False))
    return {c["id"]: ids[(r["specialty"], r["name"])] for c, r in zip(items, rows, strict=True)}


def _new_drugs(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = []
    for c in items:
        p = c["properties"]
        forms = [f for f in p.get("forms") or [] if isinstance(f, dict)]
        rows.append({"g": p.get("generic_name") or c["display"],
                     "f": " / ".join(dict.fromkeys(f.get("form") for f in forms if f.get("form"))) or None,
                     "s": list(dict.fromkeys(str(s) for f in forms for s in f.get("strengths") or []))})
    ids = {r["generic_name"].lower(): r["id"] for r in _rows(db, """
        insert into scribe.formulary_item (org_id, generic_name, form, strengths, is_active)
        select :o, g, f, s, true from jsonb_to_recordset(cast(:rows as jsonb)) as x(g text, f text, s text[]) returning id, generic_name""", rows, o=org)}
    aliases = []
    for c, r in zip(items, rows, strict=True):
        fid = ids[r["g"].lower()]
        for alias in dict.fromkeys([*(c["properties"].get("aliases") or []), *(c.get("synonyms") or [])]):
            if alias and alias.lower() != r["g"].lower():
                aliases.append({"f": str(fid), "a": alias})
    if aliases:
        run(db, """insert into scribe.formulary_alias (formulary_item_id, alias)
                   select f, a from jsonb_to_recordset(cast(:rows as jsonb)) as x(f uuid, a text)""", rows=json.dumps(aliases, ensure_ascii=False))
    return {c["id"]: ids[r["g"].lower()] for c, r in zip(items, rows, strict=True)}


def _new_organisms(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"c": c["code"], "n": c["display"], "g": c["properties"].get("gram") if c["properties"].get("gram") in ("positive", "negative", "other") else None,
             "w": bool(c["properties"].get("watchlist"))} for c in items]
    ids = {r["code"]: r["id"] for r in _rows(db, """
        insert into infection.organism (org_id, code, name, gram, is_watchlisted)
        select :o, c, n, g, w from jsonb_to_recordset(cast(:rows as jsonb)) as x(c text, n text, g text, w boolean)
        on conflict (org_id, code) do nothing returning id, code""", rows, o=org)}
    return {c["id"]: ids[c["code"]] for c in items if c["code"] in ids}


def _new_antibiotics(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"c": c["code"], "n": c["display"], "k": c["properties"].get("drug_class"),
             "d": c["properties"].get("ddd_grams") if str(c["properties"].get("ddd_unit") or "g").lower() in ("g", "gram", "grams") else None}
            for c in items]
    ids = {r["code"]: r["id"] for r in _rows(db, """
        insert into infection.antibiotic (org_id, code, name, drug_class, ddd_grams)
        select :o, c, n, k, d from jsonb_to_recordset(cast(:rows as jsonb)) as x(c text, n text, k text, d numeric)
        on conflict (org_id, code) do nothing returning id, code""", rows, o=org)}
    return {c["id"]: ids[c["code"]] for c in items if c["code"] in ids}


def _template_key(c: dict) -> tuple[str, str]:
    p = c["properties"]
    return (p.get("module") or (c["code"].split(".", 1)[0] if "." in c["code"] else "platform"),
            p.get("key") or c["code"].rsplit(".", 1)[-1].lower())


def _new_message_templates(db: Connection, org: Any, items: list[dict]) -> dict:
    rows = [{"m": _template_key(c)[0], "k": _template_key(c)[1], "n": c["display"]} for c in items]
    ids = {(r["module"], r["key"]): r["id"] for r in _rows(db, """
        insert into core.template (org_id, module, key, name, status)
        select :o, m, k, n, 'in_review' from jsonb_to_recordset(cast(:rows as jsonb)) as x(m text, k text, n text)
        on conflict (org_id, module, key) do nothing returning id, module, key""", rows, o=org)}
    versions = [{"t": str(ids[_template_key(c)]), "l": lang, "b": body} for c in items if _template_key(c) in ids
                for lang, body in (c["properties"].get("body") or {}).items() if lang in ("en", "bn", "hi") and body]
    if versions:
        run(db, """insert into core.template_version (template_id, version_no, language, body)
                   select t, 1, l, b from jsonb_to_recordset(cast(:rows as jsonb)) as x(t uuid, l text, b text)
                   on conflict (template_id, version_no, language) do nothing""", rows=json.dumps(versions, ensure_ascii=False))
    return {c["id"]: ids[_template_key(c)] for c in items if _template_key(c) in ids}


def _existing(db: Connection, org: Any, kind: str, items: list[dict]) -> tuple[dict, set]:
    """(concept id -> existing row id to link, concept ids whose key exists but which stay unlinked)."""
    link: dict = {}
    keep: set = set()
    if kind == "lab_test":
        have = {r["code"]: r for r in q(db, "select id, code, unit from reports.lab_test where org_id = :o", o=org)}
        for c in items:
            r = have.get(c["code"])
            if r:
                (link.__setitem__(c["id"], r["id"]) if _unit_key(r["unit"]) == _unit_key(c["properties"].get("unit")) else keep.add(c["id"]))
    elif kind == "exercise":
        have = {r["key"]: r["id"] for r in q(db, "select id, key from physio.exercise where org_id = :o", o=org)}
        link = {c["id"]: have[c["code"].lower()] for c in items if c["code"].lower() in have}
    elif kind == "note_template":
        have: dict = {}
        for r in q(db, "select id, specialty, name from scribe.note_template where org_id = :o order by created_at", o=org):
            have.setdefault(r["specialty"].lower(), []).append(r)
        for c in items:
            rows = have.get((c["properties"].get("specialty") or c["code"]).lower())
            if rows:
                same = [r for r in rows if r["name"].strip().lower() == c["display"].strip().lower()]
                (link.__setitem__(c["id"], same[0]["id"]) if len(same) == 1 else keep.add(c["id"]))
    elif kind == "drug":
        have = {}
        for r in q(db, "select id, generic_name from scribe.formulary_item where org_id = :o", o=org):
            have.setdefault(r["generic_name"].strip().lower(), []).append(r["id"])
        for c in items:
            ids = have.get((c["properties"].get("generic_name") or c["display"]).strip().lower())
            if ids:
                (link.__setitem__(c["id"], ids[0]) if len(ids) == 1 else keep.add(c["id"]))
    elif kind in ("organism", "antibiotic"):
        have = {r["code"]: r["id"] for r in q(db, f"select id, code from {TARGETS[kind]} where org_id = :o", o=org)}
        link = {c["id"]: have[c["code"]] for c in items if c["code"] in have}
    elif kind == "message_template":
        have = {(r["module"], r["key"]): r["id"] for r in q(db, "select id, module, key from core.template where org_id = :o", o=org)}
        link = {c["id"]: have[_template_key(c)] for c in items if _template_key(c) in have}
    return link, keep


def _dedupe(kind: str, items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Items whose target key repeats an earlier item in the same batch are left out (they would collide)."""
    key = {"lab_test": lambda c: c["code"], "exercise": lambda c: c["code"].lower(), "organism": lambda c: c["code"],
           "antibiotic": lambda c: c["code"], "message_template": _template_key,
           "drug": lambda c: (c["properties"].get("generic_name") or c["display"]).strip().lower(),
           "note_template": lambda c: ((c["properties"].get("specialty") or c["code"]).lower(), c["display"])}[kind]
    seen, keep, dup = set(), [], []
    for c in items:
        k = key(c)
        (dup if k in seen else keep).append(c)
        seen.add(k)
    return keep, dup


NEW = {"lab_test": _new_lab_tests, "exercise": _new_exercises, "note_template": _new_note_templates, "drug": _new_drugs,
       "organism": _new_organisms, "antibiotic": _new_antibiotics, "message_template": _new_message_templates}


def adopt_all(db: Connection, org_id: Any, kinds: list[str] | None = None, user_id: Any = None, skip_existing: bool = True) -> dict:
    """Adopt every active published `euphoria` item of `kinds` (default: all adoptable kinds) into one organisation.

    Returns {kind: {"adopted": new rows, "linked": existing rows linked, "kept": existing rows left unlinked,
    "already": adopted before, "skipped": duplicates within the library}}. With skip_existing=False an item whose key
    the organisation already has is adopted through `adopt` (one by one), which updates that row.
    """
    kinds = [k for k in (kinds or ADOPTABLE) if k in ADOPTABLE]
    run(db, "select pg_advisory_xact_lock(hashtext('library.adopt_all'), hashtext(cast(:o as text)))", o=str(org_id))
    out: dict = {}
    for kind in kinds:
        concepts = q(db, """select c.* from library.concept c
                            where c.source_key = 'euphoria' and c.kind = :k and c.status = 'active'
                              and not exists (select 1 from library.adoption a where a.org_id = :o and a.concept_id = c.id)
                            order by c.code""", k=kind, o=org_id)
        already = scalar(db, """select count(*) from library.adoption a join library.concept c on c.id = a.concept_id
                                where a.org_id = :o and c.kind = :k and c.source_key = 'euphoria'""", o=org_id, k=kind) or 0
        stats = {"adopted": 0, "linked": 0, "kept": 0, "already": int(already), "skipped": 0}
        out[kind] = stats
        if not concepts:
            continue
        link, keep = _existing(db, org_id, kind, concepts)
        if not skip_existing:
            redo = [c["id"] for c in concepts if c["id"] in link or c["id"] in keep]
            res = adopt(db, org_id, redo, user_id) if redo else []
            stats["linked"] = sum(1 for r in res if r.get("status") == "adopted")
            link, keep = {}, set()
            concepts = [c for c in concepts if str(c["id"]) not in {str(i) for i in redo}]
        fresh, dup = _dedupe(kind, [c for c in concepts if c["id"] not in link and c["id"] not in keep])
        targets = NEW[kind](db, org_id, fresh) if fresh else {}
        targets_all = {**link, **targets}
        adoptions = [{"c": str(c["id"]), "t": str(targets_all[c["id"]]), "v": c["version"], "s": json.loads(_snapshot(c))}
                     for c in concepts if c["id"] in targets_all]
        if adoptions:
            run(db, """insert into library.adoption (org_id, concept_id, target_table, target_id, adopted_version, snapshot, adopted_by_user_id)
                       select :o, c, :tt, t, v, s, :u from jsonb_to_recordset(cast(:rows as jsonb)) as x(c uuid, t uuid, v text, s jsonb)
                       on conflict (org_id, concept_id) do nothing""",
                o=org_id, tt=TARGETS[kind], u=user_id, rows=json.dumps(adoptions, ensure_ascii=False, default=str))
        stats["adopted"] = len(targets)
        stats["linked"] += len(link)
        stats["kept"] = len(keep)
        stats["skipped"] = len(dup) + len([c for c in fresh if c["id"] not in targets])
    return out


def adopt_all_orgs(db: Connection, kinds: list[str] | None = None) -> dict:
    """adopt_all for every organisation (deployments, `python -m app.library adopt-all --all`)."""
    return {str(o["id"]): adopt_all(db, o["id"], kinds) for o in q(db, "select id from core.organisation order by created_at")}
