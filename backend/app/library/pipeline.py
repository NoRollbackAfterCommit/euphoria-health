"""The library process, the same for official terminologies and Euphoria packs:

    items -> normalise -> validate -> diff against the source's current concepts -> release + change rows -> publish

Codes sources (`library.source.kind = 'codes'`) publish right after validation. Clinical content (`euphoria`) stays
`staged` until a user with platform approve permission publishes it, except on the first load of a source (seeding).
Publishing applies the change rows, supersedes the previous release, flags hospitals' adopted items that changed
(a "Library update" task) and re-verifies pack refs.
"""
import hashlib
import json
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from ..config import settings
from ..db import engine, q, q1, run, scalar
from . import packs as packfiles

log = logging.getLogger("euphoria.library")

# ----------------------------------------------------------------------------- what an item must carry

PACK_KINDS = ("lab_test", "investigation", "exam", "note_template", "message_template", "exercise", "term", "drug", "organism", "antibiotic")
REQUIRED: dict[str, tuple[str, ...]] = {
    "lab_test": ("specimen",),
    "investigation": ("modality",),
    "exam": ("system", "steps"),
    "note_template": ("specialty", "sections"),
    "message_template": ("module", "body"),
    "exercise": ("body_region", "category"),
    "term": ("category",),
    "drug": ("generic_name",),
    "organism": ("gram",),
    "antibiotic": ("drug_class",),
}
ENUMS: dict[tuple[str, str], tuple[str, ...]] = {
    ("investigation", "modality"): ("xray", "ultrasound", "ct", "mri", "nuclear", "ecg", "echo", "endoscopy", "function", "pathology", "other"),
    ("exercise", "category"): ("rom", "strength", "stretch", "balance", "breathing", "functional", "neuro"),
    ("exercise", "position"): ("supine", "prone", "side_lying", "sitting", "standing"),
    ("term", "category"): ("anatomy", "condition", "symptom", "test", "procedure", "drug_class", "general"),
    ("organism", "gram"): ("positive", "negative", "other"),
    ("antibiotic", "aware"): ("access", "watch", "reserve"),
}
CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-:/]{0,79}$")
UNIT_CHARS = re.compile(r"^[A-Za-z0-9%{}\[\]/.*^()'\-+_µ]+$")
LANGS = ("en", "bn", "hi")


def unit_problem(unit: Any) -> tuple[str, str] | None:
    """('error'|'warning', message) when a unit is not UCUM-like, else None. UCUM: no spaces, 10*9/L not 10^9/L, umol not µmol."""
    if unit is None or unit == "":
        return None
    if not isinstance(unit, str):
        return "error", "unit must be text"
    if not UNIT_CHARS.match(unit):
        return "error", f"unit {unit!r} is not a UCUM unit (no spaces or symbols outside UCUM)"
    depth = 0
    for ch in unit:
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(ch, 0)
        if depth < 0:
            return "error", f"unit {unit!r} has unbalanced brackets"
    if depth:
        return "error", f"unit {unit!r} has unbalanced brackets"
    if unit[0] in ".*" or unit[-1] in "/.*^":  # UCUM allows a leading "/" (per uL)
        return "error", f"unit {unit!r} starts or ends with an operator"
    if "^" in unit or "µ" in unit:
        return "warning", f"unit {unit!r}: UCUM writes powers as 10*9 and micro as u"
    return None


def _num(v: Any) -> bool:
    return v is None or (isinstance(v, int | float) and not isinstance(v, bool))


def normalise(raw: dict, *, kind: str | None = None, pack: str | None = None) -> dict:
    """The stored shape of an item; also what the diff compares."""
    syn = raw.get("synonyms") or []
    return {
        "kind": raw.get("kind") or kind,
        "pack": raw.get("pack") or pack,
        "code": str(raw.get("code") or "").strip(),
        "display": str(raw.get("display") or "").strip(),
        "labels": raw.get("labels") or {},
        "definition": raw.get("definition") or None,
        "synonyms": [str(s) for s in syn] if isinstance(syn, list) else [str(syn)],
        "refs": raw.get("refs") or [],
        "properties": raw.get("properties") or {},
        "status": raw.get("status") or "active",
    }


def validate(items: list[dict], *, clinical: bool = True) -> tuple[list[str], list[str]]:
    """(errors, warnings). Errors block the release; warnings are recorded on it. Codes sources only need code + display."""
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[tuple, str] = {}  # (kind, code): codes are unique per kind
    for i, it in enumerate(items):
        where = f"{it.get('pack') or '?'}/{it.get('code') or f'#{i + 1}'}"

        def err(msg: str, where: str = where) -> None:
            errors.append(f"{where}: {msg}")

        code = it.get("code")
        if not code:
            err("code is missing")
        elif not CODE.match(code):
            err("code may use only letters, digits and _ . - : / (max 80)")
        elif (it.get("kind"), code) in seen:
            err(f"code is used twice for kind {it.get('kind')} (also in {seen[(it.get('kind'), code)]})")
        else:
            seen[(it.get("kind"), code)] = it.get("pack") or "?"
        if not it.get("display"):
            err("display is missing")
        if it.get("status") not in ("active", "retired"):
            err("status must be active or retired")
        if not isinstance(it.get("labels"), dict) or not all(isinstance(v, str) for v in it["labels"].values()):
            err("labels must be an object of language -> text")
        if not isinstance(it.get("refs"), list) or not all(isinstance(r, dict) and r.get("system") and r.get("code") for r in it["refs"]):
            err("refs must be a list of {system, code}")
        props = it.get("properties")
        if not isinstance(props, dict):
            err("properties must be an object")
            continue
        if not clinical:
            continue
        kind = it.get("kind")
        if kind not in PACK_KINDS:
            err(f"unknown kind {kind!r}")
            continue
        for f in REQUIRED.get(kind, ()):
            if props.get(f) in (None, "", [], {}):
                err(f"{kind} needs properties.{f}")
        for (k, f), allowed in ENUMS.items():
            if k == kind and props.get(f) not in (None, "") and props.get(f) not in allowed:
                warnings.append(f"{where}: {f} {props.get(f)!r} is not one of {', '.join(allowed)}")
        problem = unit_problem(props.get("unit"))
        if problem:  # units are only a sanity check: recorded as warnings on the release, never blocking it
            warnings.append(f"{where}: {problem[1]}")
        _check_ranges(kind, props, err)
        if kind == "note_template" and isinstance(props.get("sections"), list):
            if not all(isinstance(s, dict) and s.get("key") and s.get("title") for s in props["sections"]):
                err("every section needs key and title")
            keys = [s.get("key") for s in props["sections"] if isinstance(s, dict)]
            if len(keys) != len(set(keys)):
                err("section keys must be unique")
        if kind == "message_template" and isinstance(props.get("body"), dict) and not props["body"].get("en"):
            err("message body needs English (en)")
        if kind == "exercise" and isinstance(props.get("cues"), list):
            if not all(isinstance(c, dict) and c.get("key") and c.get("en") for c in props["cues"]):
                err("every cue needs key and en")
    return errors, warnings


def _check_ranges(kind: str, props: dict, err) -> None:
    ranges = props.get("ranges")
    if ranges is not None:
        if not isinstance(ranges, list):
            err("ranges must be a list")
            return
        for r in ranges:
            if not isinstance(r, dict):
                err("each range is an object")
                continue
            if r.get("sex") not in (None, "female", "male"):
                err(f"range sex {r.get('sex')!r} must be null, female or male")
            if not all(_num(r.get(k)) for k in ("low", "high", "age_min", "age_max")):
                err("range low/high/age must be numbers")
                continue
            if r.get("low") is not None and r.get("high") is not None and r["low"] > r["high"]:
                err(f"range low {r['low']} is above high {r['high']}")
            if r.get("age_min") is not None and r.get("age_max") is not None and r["age_min"] > r["age_max"]:
                err("range age_min is above age_max")
    crit = props.get("critical")
    if isinstance(crit, dict):
        if not all(_num(crit.get(k)) for k in ("low", "high")):
            err("critical low/high must be numbers")
        elif crit.get("low") is not None and crit.get("high") is not None and crit["low"] > crit["high"]:
            err("critical low is above critical high")
    limits = props.get("limits")
    if kind == "exercise" and isinstance(limits, dict):
        if not all(_num(limits.get(k)) for k in ("angle_min", "angle_max", "target", "hold")):
            err("limits must be numbers")
        elif limits.get("angle_min") is not None and limits.get("angle_max") is not None and limits["angle_min"] > limits["angle_max"]:
            err("limits angle_min is above angle_max")


# ----------------------------------------------------------------------------- batches, stage, diff

@dataclass
class Batch:
    """What an adapter hands to the pipeline. Iterating it yields the items."""
    version: str
    items: list[dict]
    released_on: date | None = None
    checksum: str | None = None
    scope: list[str] = field(default_factory=list)  # packs the release covers (retirement is limited to them)
    packs: dict[str, dict] = field(default_factory=dict)  # pack -> {version, sha256, title, review}
    notes: str | None = None
    skipped: dict[str, list[str]] = field(default_factory=dict)  # pack -> errors (left out of the release)

    def __iter__(self):
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


COMPARE = ("kind", "pack", "display", "labels", "definition", "synonyms", "refs", "properties", "status")


def _key(d: dict) -> str:
    return json.dumps({k: d.get(k) for k in COMPARE}, sort_keys=True, default=str, ensure_ascii=False)


def items_checksum(items: list[dict]) -> str:
    h = hashlib.sha256()
    for it in sorted(items, key=lambda i: (str(i["kind"]), i["code"])):
        h.update(f"{it['kind']}|{it['code']}".encode())
        h.update(_key(it).encode())
    return h.hexdigest()


def _release(db: Connection, rid: Any) -> dict:
    return q1(db, "select * from library.release where id = :id", id=rid)


def stage(db: Connection, source_key: str, batch: Batch | Iterable[dict], *, version: str | None = None,
          publish: bool | None = None, user_id: Any = None) -> dict:
    """Validate and diff a batch, record a release with its change list, and publish it when the source allows.

    Returns {"release": row, "errors": [...], "warnings": [...], "skipped": bool, "published": bool}."""
    if not isinstance(batch, Batch):
        batch = Batch(version=version or date.today().isoformat(), items=list(batch))
    src = q1(db, "select * from library.source where key = :k", k=source_key)
    if not src:
        raise ValueError(f"Unknown library source {source_key}")
    clinical = src["kind"] == "clinical"
    items = [normalise(i, pack=i.get("pack") or source_key) for i in batch.items]
    checksum = batch.checksum or items_checksum(items)
    scope = batch.scope or sorted({i["pack"] for i in items}) or [source_key]
    dup = q1(db, """select * from library.release where source_key = :s and checksum = :c and status in ('staged','published','rejected','superseded')
                    order by fetched_at desc limit 1""", s=source_key, c=checksum)
    if dup:
        return {"release": dup, "errors": [], "warnings": [], "skipped": True, "published": dup["status"] == "published"}
    errors, warnings = validate(items, clinical=clinical)
    for pack, errs in batch.skipped.items():
        warnings.extend(f"{pack} left out: {e}" for e in errs)
    base = {"source_key": source_key, "version": str(batch.version), "released_on": batch.released_on, "checksum": checksum,
            "notes": batch.notes, "scope": scope}
    if errors:
        rid = scalar(db, """insert into library.release (source_key, version, released_on, checksum, status, counts, notes, errors, scope)
                            values (:source_key, :version, :released_on, :checksum, 'failed', cast(:counts as jsonb), :notes,
                                    cast(:errors as jsonb), :scope) returning id""",
                     **base, counts=json.dumps({"items": len(items), "errors": len(errors), "warnings": len(warnings)}),
                     errors=json.dumps((errors + warnings)[:500], ensure_ascii=False))
        run(db, "update library.source set last_error = :e, updated_at = now() where key = :k",
            k=source_key, e=f"Release {batch.version} failed validation: {errors[0]}" + (f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""))
        return {"release": _release(db, rid), "errors": errors, "warnings": warnings, "skipped": False, "published": False}

    current = {(r["kind"], r["code"]): r for r in q(db, """select code, kind, pack, display, labels, definition, synonyms, refs, properties, status
                                              from library.concept where source_key = :s""", s=source_key)}
    changes: list[dict] = []
    new_keys = set()
    for it in items:
        key = (it["kind"], it["code"])
        new_keys.add(key)
        old = current.get(key)
        if old is None:
            changes.append({"kind": it["kind"], "code": it["code"], "change": "added", "before": None, "after": it})
        elif _key(old) != _key(it):
            changes.append({"kind": it["kind"], "code": it["code"], "change": "changed", "before": {k: old[k] for k in COMPARE}, "after": it})
    for (kind, code), old in current.items():
        if (kind, code) not in new_keys and old["status"] == "active" and old["pack"] in scope:
            changes.append({"kind": kind, "code": code, "change": "retired", "before": {k: old[k] for k in COMPARE}, "after": None})
    counts = {"items": len(items), "added": sum(c["change"] == "added" for c in changes), "changed": sum(c["change"] == "changed" for c in changes),
              "retired": sum(c["change"] == "retired" for c in changes), "warnings": len(warnings)}
    counts["unchanged"] = len(items) - counts["added"] - counts["changed"]
    if batch.packs:
        counts["packs"] = batch.packs
    rid = scalar(db, """insert into library.release (source_key, version, released_on, checksum, status, counts, notes, errors, scope)
                        values (:source_key, :version, :released_on, :checksum, 'staged', cast(:counts as jsonb), :notes,
                                cast(:errors as jsonb), :scope) returning id""",
                 **base, counts=json.dumps(counts, ensure_ascii=False), errors=json.dumps(warnings[:500], ensure_ascii=False))
    if changes:
        db.execute(text("""insert into library.change (release_id, kind, code, change, before, after)
                            values (:r, :kind, :code, :change, cast(:before as jsonb), cast(:after as jsonb))"""),
                   [{"r": rid, "kind": c["kind"], "code": c["code"], "change": c["change"],
                     "before": json.dumps(c["before"], ensure_ascii=False, default=str) if c["before"] is not None else None,
                     "after": json.dumps(c["after"], ensure_ascii=False, default=str) if c["after"] is not None else None} for c in changes])
    if publish is None:
        publish = not clinical or src["last_release_id"] is None
    if publish:
        publish_release(db, rid, user_id)
    elif clinical:
        _review_task(db, source_key, rid, counts)
    run(db, "update library.source set last_error = null, updated_at = now() where key = :k", k=source_key)
    return {"release": _release(db, rid), "errors": [], "warnings": warnings, "skipped": False, "published": bool(publish)}


def publish_release(db: Connection, release_id: Any, user_id: Any = None) -> dict:
    """Apply a staged release's change rows to library.concept and make it the source's current release."""
    from . import adopt, verify
    rel = q1(db, "select * from library.release where id = :id for update", id=release_id)
    if not rel:
        raise LookupError("Release not found")
    if rel["status"] != "staged":
        raise ValueError(f"Only a staged release can be published (this one is {rel['status']})")
    rows = q(db, "select kind, code, change, after from library.change where release_id = :r order by id", r=release_id)
    upserts = [c["after"] for c in rows if c["change"] in ("added", "changed")]
    if upserts:
        db.execute(text("""
            insert into library.concept (source_key, pack, kind, code, display, labels, definition, properties, refs, synonyms, status,
                                         version, first_release_id, last_release_id)
            values (:s, :pack, :kind, :code, :display, cast(:labels as jsonb), :definition, cast(:properties as jsonb), cast(:refs as jsonb),
                    :synonyms, :status, :v, :r, :r)
            on conflict (source_key, kind, code) do update set pack = excluded.pack, display = excluded.display,
              labels = excluded.labels, definition = excluded.definition, properties = excluded.properties, refs = excluded.refs,
              synonyms = excluded.synonyms, status = excluded.status, version = excluded.version, last_release_id = excluded.last_release_id,
              verification = 'unchecked', verification_detail = '[]', updated_at = now()"""),
            [{"s": rel["source_key"], "pack": a.get("pack"), "kind": a["kind"], "code": a["code"], "display": a["display"],
              "labels": json.dumps(a.get("labels") or {}, ensure_ascii=False), "definition": a.get("definition"),
              "properties": json.dumps(a.get("properties") or {}, ensure_ascii=False), "refs": json.dumps(a.get("refs") or []),
              "synonyms": a.get("synonyms") or [], "status": a.get("status") or "active", "v": rel["version"], "r": release_id} for a in upserts])
    retired = [c for c in rows if c["change"] == "retired"]
    if retired:
        run(db, """update library.concept set status = 'retired', version = :v, last_release_id = :r, updated_at = now()
                   where source_key = :s and (kind, code) in (select * from unnest(cast(:kinds as text[]), cast(:codes as text[])))""",
            v=rel["version"], r=release_id, s=rel["source_key"], kinds=[c["kind"] for c in retired], codes=[c["code"] for c in retired])
    run(db, """update library.release set status = 'superseded' where source_key = :s and status = 'published' and id <> :r""",
        s=rel["source_key"], r=release_id)
    run(db, """update library.release set status = 'published', published_at = now(), approved_by_user_id = cast(:u as uuid),
               approved_at = case when cast(:u as uuid) is null then null else now() end where id = :r""",
        r=release_id, u=None if user_id is None else str(user_id))
    packs_state = (rel["counts"] or {}).get("packs") or {}
    run(db, """update library.source set last_release_id = :r, last_error = null, updated_at = now(),
               state = jsonb_set(state, '{packs}', coalesce(state->'packs', '{}'::jsonb) || cast(:p as jsonb)) where key = :s""",
        r=release_id, s=rel["source_key"], p=json.dumps({k: {"version": v.get("version"), "sha256": v.get("sha256")} for k, v in packs_state.items()}))
    run(db, """update core.task set status = 'done', outcome = 'Published', closed_at = now(), updated_at = now()
               where kind = 'library_release' and subject_id = :r and status in ('open','in_progress')""", r=release_id)
    touched = [r["id"] for r in q(db, "select id from library.concept where last_release_id = :r", r=release_id)]
    adopt.flag_updates(db, touched, rel["version"])
    if rel["source_key"] == "euphoria" and settings.library_auto_adopt_on:
        # starter catalogue: items new in this release join every organisation's catalogue (existing rows are never touched)
        try:
            with db.begin_nested():
                adopt.adopt_all_orgs(db)
        except Exception:  # adoption must never block a publish; `python -m app.library adopt-all --all` retries
            log.exception("library auto-adopt after publish failed")
    src_kind = scalar(db, "select kind from library.source where key = :s", s=rel["source_key"])
    if src_kind == "clinical":
        verify.verify_concepts(db, ids=touched, online=False)
    else:
        verify.verify_concepts(db, system=rel["source_key"], online=False)
    return _release(db, release_id)


def reject_release(db: Connection, release_id: Any, user_id: Any = None, reason: str | None = None) -> dict:
    rel = q1(db, "select * from library.release where id = :id for update", id=release_id)
    if not rel:
        raise LookupError("Release not found")
    if rel["status"] != "staged":
        raise ValueError(f"Only a staged release can be rejected (this one is {rel['status']})")
    run(db, """update library.release set status = 'rejected', notes = coalesce(:n, notes), approved_by_user_id = :u, approved_at = now()
               where id = :r""", r=release_id, n=reason, u=user_id)
    run(db, """update core.task set status = 'dismissed', outcome = 'Rejected', closed_at = now(), updated_at = now()
               where kind = 'library_release' and subject_id = :r and status in ('open','in_progress')""", r=release_id)
    return _release(db, release_id)


def _review_task(db: Connection, source_key: str, release_id: Any, counts: dict) -> None:
    """A staged clinical release waits for approval: one task per organisation."""
    from ..common import add_task
    title = f"Library content to approve: {counts['added']} new, {counts['changed']} changed, {counts['retired']} retired"
    for org in q(db, "select id from core.organisation"):
        add_task(db, org["id"], "platform", "library_release", title, detail=f"Source {source_key}. Review the change list and publish or reject.",
                 subject_table="library.release", subject_id=release_id, role="operations_lead")


# ----------------------------------------------------------------------------- packs


def pack_batch(entries: list[tuple[bytes, str]], *, state: dict | None = None, only_changed: bool = False) -> Batch:
    """Build one release from pack files [(bytes, name)]. A pack that cannot be read or fails validation is left out
    (listed in batch.skipped) so one bad pack never blocks the others. With `only_changed`, packs whose sha256 matches
    `state["packs"]` are skipped."""
    known = (state or {}).get("packs") or {}
    items: list[dict] = []
    packs: dict[str, dict] = {}
    skipped: dict[str, list[str]] = {}
    codes: dict[tuple, str] = {}  # (kind, code) -> pack: the same code may be reused by another kind
    for data, name in entries:
        digest = packfiles.sha256(data)
        if only_changed and known.get(name, {}).get("sha256") == digest:
            continue
        try:
            meta, raw = packfiles.read_pack(data, name)
        except packfiles.PackError as e:
            skipped[name] = [str(e)]
            continue
        norm = [normalise(i) for i in raw]
        errs, _ = validate(norm, clinical=True)
        clash = [f"{i['code']}: {i['kind']} code is also used in pack {codes[(i['kind'], i['code'])]}" for i in norm if (i["kind"], i["code"]) in codes]
        if errs or clash:
            skipped[meta["pack"]] = errs + clash
            continue
        for i in norm:
            codes[(i["kind"], i["code"])] = meta["pack"]
        items.extend(norm)
        packs[meta["pack"]] = {"version": meta["version"], "sha256": digest, "title": meta.get("title"), "items": len(norm),
                               "review": meta.get("review"), "sources": meta.get("sources")}
    versions = sorted((p["version"] for p in packs.values()), key=_version_key)
    checksum = hashlib.sha256("\n".join(f"{k}:{v['sha256']}" for k, v in sorted(packs.items())).encode()).hexdigest() if packs else None
    return Batch(version=versions[-1] if versions else date.today().isoformat(), items=items, checksum=checksum,
                 scope=sorted(packs), packs=packs, skipped=skipped,
                 notes=", ".join(f"{k} {v['version']}" for k, v in sorted(packs.items())) or None)


def _version_key(v: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.\-]", v))


def load_packs(db: Connection, *, source: str = "euphoria", directory=None, publish: bool | None = None, if_empty: bool = False,
               only_changed: bool = True, user_id: Any = None) -> dict:
    """Load backend/library/packs/*.json (or `directory`) into the library as one release."""
    if if_empty and scalar(db, "select count(*) from library.concept where source_key = :s", s=source):
        return {"status": "not_empty"}
    files = packfiles.pack_files(directory)
    if not files:
        return {"status": "no_packs"}
    state = scalar(db, "select state from library.source where key = :s", s=source) or {}
    batch = pack_batch([(p.read_bytes(), name) for name, p in files.items()], state=state, only_changed=only_changed)
    if not batch.items:
        return {"status": "current" if not batch.skipped else "failed", "skipped_packs": batch.skipped}
    out = stage(db, source, batch, publish=publish, user_id=user_id)
    out["skipped_packs"] = batch.skipped
    out["status"] = "failed" if out["errors"] else "unchanged" if out["skipped"] else "published" if out["published"] else "staged"
    return out


# ----------------------------------------------------------------------------- checking sources (worker, CLI, API)


def sync_source(key: str, *, client=None) -> dict:
    """Ask a source's adapter for a newer release; fetch, stage (and publish when allowed). Network work happens outside
    any database transaction. Errors are stored on library.source.last_error and never raised."""
    from .adapters import NeedsUpload, get_adapter
    with engine.begin() as db:
        src = q1(db, "select * from library.source where key = :k", k=key)
        if not src:
            raise ValueError(f"Unknown library source {key}")
        run(db, "update library.source set last_checked_at = now(), check_requested_at = null, updated_at = now() where key = :k", k=key)
        current = scalar(db, "select version from library.release where id = :r", r=src["last_release_id"]) if src["last_release_id"] else None
    adapter = get_adapter(src, client=client, current_version=current)
    try:
        if not adapter.configured():
            raise NeedsUpload(adapter.not_configured_message())
        version = adapter.check_latest()
        if version is None:
            with engine.begin() as db:
                run(db, "update library.source set last_error = null where key = :k", k=key)
            return {"source": key, "status": "current", "version": current}
        batch = adapter.fetch(version)
        if not isinstance(batch, Batch):
            batch = Batch(version=str(version), items=list(batch))
        with engine.begin() as db:
            out = stage(db, key, batch)
        result = {"source": key, "status": "failed" if out["errors"] else "unchanged" if out["skipped"] else
                  "published" if out["published"] else "staged", "version": out["release"]["version"], "release_id": out["release"]["id"],
                  "errors": out["errors"][:20]}
        if src["kind"] == "clinical" and out["published"]:
            from . import verify
            with engine.begin() as db:
                verify.verify_concepts(db, online=None, client=client)
        return result
    except NeedsUpload as e:
        with engine.begin() as db:
            run(db, "update library.source set last_error = :e where key = :k", k=key, e=str(e))
        return {"source": key, "status": "needs_upload", "message": str(e)}
    except Exception as e:  # network, parse, sha mismatch...
        log.exception("library sync %s failed", key)
        with engine.begin() as db:
            run(db, "update library.source set last_error = :e where key = :k", k=key, e=f"{type(e).__name__}: {e}"[:500])
        return {"source": key, "status": "error", "message": str(e)}


def run_due(limit: int = 5) -> int:
    """Worker job: claim due source checks one at a time (FOR UPDATE SKIP LOCKED in a short transaction; the claim sets
    last_checked_at so another worker skips it) and run them. Due = asked for (POST /sources/{key}/check), or, when
    EH_LIBRARY_SYNC=on, not checked for update_every_days (EH_LIBRARY_CHECK_HOURS when the source has none)."""
    from ..config import settings
    from .adapters import get_adapter
    with engine.begin() as db:
        sources = q(db, "select * from library.source where enabled")
    auto = [s["key"] for s in sources if settings.library_sync_on and get_adapter(s).can_check and get_adapter(s).configured()]
    done = 0
    for _ in range(limit):
        with engine.begin() as db:
            key = scalar(db, """
                update library.source set last_checked_at = now(), check_requested_at = null, updated_at = now()
                where key = (select key from library.source
                             where enabled and (check_requested_at is not null
                                   or (key = any(:auto) and (last_checked_at is null or last_checked_at <
                                       now() - make_interval(hours => coalesce(update_every_days * 24, :hours)))))
                             order by check_requested_at nulls last, last_checked_at nulls first limit 1 for update skip locked)
                returning key""", auto=auto, hours=settings.library_check_hours)
        if not key:
            break
        sync_source(key)
        done += 1
    return done
