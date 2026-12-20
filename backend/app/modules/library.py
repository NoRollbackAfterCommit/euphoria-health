"""Clinical library API (docs/LIBRARY.md): sources and releases, search, adopt into the hospital catalogue, updates,
and the public pack feed. A platform feature, always mounted. Platform permissions: view to read, edit to adopt and
accept updates, approve to publish, reject and upload releases. /feed is public (hospital servers pull it).
"""
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, require
from ..common import or_404
from ..db import get_db, q, q1, run, scalar
from ..library import adopt as adoption
from ..library import packs as packfiles
from ..library import pipeline
from ..library.adapters import NeedsUpload, get_adapter

router = APIRouter(prefix="/library", tags=["library"])
VIEW, EDIT, APPROVE = require("platform", "view"), require("platform", "edit"), require("platform", "approve")


# ================================================================== sources and releases


def _sources(db: Connection, key: str | None = None) -> list[dict]:
    rows = q(db, """select s.*, r.version, r.published_at,
                           (select count(*) from library.concept c where c.source_key = s.key and c.status = 'active') as items,
                           (select count(*) from library.release x where x.source_key = s.key and x.status = 'staged') as staged
                    from library.source s left join library.release r on r.id = s.last_release_id
                    where (cast(:k as text) is null or s.key = :k) order by s.kind desc, s.name""", k=key)
    for s in rows:
        a = get_adapter(s)
        s.update(items=int(s["items"]), staged=int(s["staged"]), configured=a.configured(), can_check=a.can_check, can_upload=a.can_upload,
                 online_verify=a.online_verify)
        s.pop("state", None)
    return rows


@router.get("/sources")
def sources(user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    return {"items": _sources(db)}


@router.post("/sources/{key}/check")
def check_source(key: str, run_now: bool = False, user: CurrentUser = Depends(EDIT), db: Connection = Depends(get_db)):
    """Queue an update check for the worker (or run it now with ?run_now=true)."""
    or_404(scalar(db, "select 1 from library.source where key = :k", k=key), "Source not found")
    if run_now:
        result = pipeline.sync_source(key)
        audit(db, user, "platform", "library.check", "library.source", None, after={"source": key, **{k: str(v) for k, v in result.items()}})
        return result
    run(db, "update library.source set check_requested_at = now(), updated_at = now() where key = :k", k=key)
    audit(db, user, "platform", "library.check", "library.source", None, after={"source": key, "queued": True})
    return {"source": key, "status": "queued"}


@router.post("/sources/{key}/upload")
def upload(key: str, file: UploadFile = File(...), version: str | None = Form(None), publish: bool | None = Form(None),
           user: CurrentUser = Depends(APPROVE), db: Connection = Depends(get_db)):
    """A release file for a source (LOINC zip, SNOMED RF2 zip, MeSH xml, AWaRe / EML / NLEM csv, ICD tabulation)."""
    src = or_404(q1(db, "select * from library.source where key = :k", k=key), "Source not found")
    adapter = get_adapter(src)
    if not adapter.can_upload:
        raise HTTPException(422, f"{src['name']} does not take file uploads")
    try:
        batch = adapter.parse_upload(file.file, file.filename or "", version)
    except NeedsUpload as e:
        raise HTTPException(422, str(e)) from None
    except (ValueError, KeyError) as e:
        raise HTTPException(422, f"Could not read {file.filename}: {e}") from None
    if not batch.items:
        raise HTTPException(422, f"No items found in {file.filename}")
    out = pipeline.stage(db, key, batch, publish=publish, user_id=user.id)
    rel = out["release"]
    audit(db, user, "platform", "library.upload", "library.release", rel["id"],
          after={"source": key, "file": file.filename, "version": rel["version"], "status": rel["status"], "counts": rel["counts"]})
    return {"release": rel, "errors": out["errors"][:100], "warnings": out["warnings"][:100], "unchanged": out["skipped"]}


def _release_row(db: Connection, rid) -> dict | None:
    return q1(db, """select r.*, u.full_name as approved_by, s.name as source_name, s.kind as source_kind
                     from library.release r join library.source s on s.key = r.source_key
                     left join core.app_user u on u.id = r.approved_by_user_id where r.id = :id""", id=rid)


@router.get("/releases")
def releases(source: str | None = None, status: str | None = None, limit: int = Query(50, le=200),
             user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    rows = q(db, """select r.id, r.source_key, s.name as source_name, r.version, r.released_on, r.fetched_at, r.status, r.counts, r.notes,
                           r.approved_at, r.published_at, u.full_name as approved_by
                    from library.release r join library.source s on s.key = r.source_key left join core.app_user u on u.id = r.approved_by_user_id
                    where (cast(:s as text) is null or r.source_key = :s) and (cast(:st as text) is null or r.status = :st)
                    order by r.fetched_at desc limit :n""", s=source, st=status, n=limit)
    return {"items": rows}


@router.get("/releases/{release_id}")
def release(release_id: UUID, change: Literal["added", "changed", "retired"] | None = None, limit: int = Query(500, le=5000),
            user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    rel = or_404(_release_row(db, release_id), "Release not found")
    changes = q(db, """select kind, code, change, before, after from library.change where release_id = :r and (cast(:c as text) is null or change = :c)
                       order by id limit :n""", r=release_id, c=change, n=limit)
    return {**rel, "changes": changes}


class DecisionIn(BaseModel):
    reason: str | None = None


@router.post("/releases/{release_id}/publish")
def publish(release_id: UUID, user: CurrentUser = Depends(APPROVE), db: Connection = Depends(get_db)):
    try:
        rel = pipeline.publish_release(db, release_id, user.id)
    except LookupError:
        raise HTTPException(404, "Release not found") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    audit(db, user, "platform", "library.publish", "library.release", release_id, after={"version": rel["version"], "counts": rel["counts"]})
    return _release_row(db, release_id)


@router.post("/releases/{release_id}/reject")
def reject(release_id: UUID, body: DecisionIn | None = None, user: CurrentUser = Depends(APPROVE), db: Connection = Depends(get_db)):
    try:
        pipeline.reject_release(db, release_id, user.id, body.reason if body else None)
    except LookupError:
        raise HTTPException(404, "Release not found") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    audit(db, user, "platform", "library.reject", "library.release", release_id, after={"reason": body.reason if body else None})
    return _release_row(db, release_id)


# ================================================================== search and items


def _like(s: str) -> str:
    return "%" + re.sub(r"([\\%_])", r"\\\1", s) + "%"


@router.get("/search")
def search(q_: str = Query("", alias="q"), kind: str | None = None, source: str | None = None, status: Literal["active", "retired", "all"] = "active",
           verification: str | None = None, limit: int = Query(25, ge=1, le=200), user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    """Dictionary and catalogue search: full text over display, code, synonyms and labels (prefix match), plus a plain
    ILIKE over the English, Bengali and Hindi names so Indic text matches even where the text parser splits words."""
    text_q = q_.strip()
    words = re.findall(r"[a-z0-9]+", text_q.lower())
    tsq = " & ".join(f"{w}:*" for w in words)
    where = ["(cast(:kind as text) is null or c.kind = any(string_to_array(:kind, ',')))", "(cast(:src as text) is null or c.source_key = :src)",
             "(:status = 'all' or c.status = :status)", "(cast(:ver as text) is null or c.verification = :ver)"]
    if text_q:
        match = ["c.display ilike :like", "c.code ilike :raw", "c.labels->>'bn' ilike :like", "c.labels->>'hi' ilike :like",
                 "library.join_words(c.synonyms) ilike :like"]
        if tsq:
            match.insert(0, "c.search @@ to_tsquery('simple', :tsq)")
            match.insert(1, "c.search @@ plainto_tsquery('english', :raw)")
        where.append("(" + " or ".join(match) + ")")
    rank = "ts_rank(c.search, to_tsquery('simple', :tsq))" if tsq else "0::real"
    rows = q(db, f"""select c.id, c.source_key, c.pack, c.kind, c.code, c.display, c.labels, c.definition, c.synonyms, c.properties, c.refs,
                            c.status, c.verification, c.version
                     from library.concept c where {' and '.join(where)}
                     order by (lower(c.code) = lower(:raw)) desc, (lower(c.display) = lower(:raw)) desc, (c.display ilike :prefix) desc,
                              {rank} desc, (c.source_key = 'euphoria') desc, c.display
                     limit :n""",
             kind=kind, src=source, status=status, ver=verification, like=_like(text_q), raw=text_q, tsq=tsq,
             prefix=_like(text_q)[1:], n=limit)
    adopted = {str(r["concept_id"]) for r in q(db, "select concept_id from library.adoption where org_id = :o and concept_id = any(cast(:ids as uuid[]))",
                                               o=user.org_id, ids=[str(r["id"]) for r in rows])}
    for r in rows:
        r["adopted"] = str(r["id"]) in adopted
        r["adoptable"] = r["kind"] in adoption.TARGETS
    return {"q": text_q, "items": rows}


@router.get("/concepts/{concept_id}")
def concept(concept_id: UUID, user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    c = or_404(q1(db, "select * from library.concept where id = :id", id=concept_id), "Item not found")
    c.pop("search", None)
    refs = []
    for r in c["refs"] or []:
        off = q1(db, "select id, display, status from library.concept where source_key = :s and code = :c order by status, kind limit 1", s=r.get("system"), c=r.get("code"))
        refs.append({**r, "concept_id": off["id"] if off else None, "official_display": off["display"] if off else None,
                     "official_status": off["status"] if off else None})
    c["refs"] = refs
    c["source"] = q1(db, "select key, name, publisher, url, licence from library.source where key = :k", k=c["source_key"])
    c["history"] = q(db, """select r.id as release_id, r.version, r.published_at, r.status, ch.change from library.change ch
                            join library.release r on r.id = ch.release_id where r.source_key = :s and ch.code = :c
                            and (ch.kind = :k or ch.kind is null) order by ch.id desc limit 20""", s=c["source_key"], c=c["code"], k=c["kind"])
    c["adoption"] = q1(db, "select * from library.adoption where org_id = :o and concept_id = :c", o=user.org_id, c=concept_id)
    c["adoptable"] = c["kind"] in adoption.TARGETS
    return c


@router.get("/kinds")
def kinds(user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    """Item counts by kind and source (for the library home)."""
    return {"items": q(db, """select kind, source_key, count(*) filter (where status = 'active')::int as active,
                                     count(*) filter (where verification = 'verified')::int as verified,
                                     count(*) filter (where verification in ('mismatch','retired'))::int as to_review
                              from library.concept group by kind, source_key order by source_key, kind""")}


# ================================================================== adopt and updates


class AdoptIn(BaseModel):
    concept_ids: list[UUID] = Field(min_length=1, max_length=500)


@router.post("/adopt")
def adopt(body: AdoptIn, user: CurrentUser = Depends(EDIT), db: Connection = Depends(get_db)):
    results = adoption.adopt(db, user.org_id, body.concept_ids, user.id)
    done = [r for r in results if r["status"] == "adopted"]
    if done:
        audit(db, user, "platform", "library.adopt", "library.adoption", None,
              after={"items": [{"code": r["code"], "kind": r["kind"], "target_table": r["target_table"], "version": r["version"]} for r in done]})
    return {"adopted": len(done), "items": results}


class AdoptAllIn(BaseModel):
    kinds: list[str] | None = Field(default=None, max_length=10)


@router.post("/adopt-all")
def adopt_all(body: AdoptAllIn | None = None, user: CurrentUser = Depends(EDIT), db: Connection = Depends(get_db)):
    """Starter catalogue: adopt every library item not yet in this hospital's catalogue (idempotent; existing rows kept)."""
    kinds = (body.kinds if body else None) or None
    bad = [k for k in kinds or [] if k not in adoption.ADOPTABLE]
    if bad:
        raise HTTPException(422, f"Not adoptable: {', '.join(bad)}")
    out = adoption.adopt_all(db, user.org_id, kinds, user.id)
    total = sum(v["adopted"] + v["linked"] for v in out.values())
    if total:
        audit(db, user, "platform", "library.adopt_all", "library.adoption", None, after={"kinds": out})
    return {"adopted": sum(v["adopted"] for v in out.values()), "linked": sum(v["linked"] for v in out.values()), "kinds": out}


@router.get("/updates")
def updates(user: CurrentUser = Depends(VIEW), db: Connection = Depends(get_db)):
    items = adoption.updates(db, user.org_id)
    return {"count": len(items), "items": items}


@router.post("/updates/{adoption_id}/accept")
def accept(adoption_id: UUID, user: CurrentUser = Depends(EDIT), db: Connection = Depends(get_db)):
    before = q1(db, "select snapshot, adopted_version from library.adoption where id = :id and org_id = :o", id=adoption_id, o=user.org_id)
    try:
        out = adoption.accept(db, user.org_id, adoption_id, user.id)
    except LookupError:
        raise HTTPException(404, "Adopted item not found") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    audit(db, user, "platform", "library.accept_update", out["target_table"], out["target_id"],
          before={"version": before["adopted_version"]} if before else None, after={"version": out["version"], "concept_status": out["concept_status"]})
    return out


# ================================================================== public feed (hospital servers pull this)


@router.get("/feed")
def feed():
    return packfiles.manifest()


@router.get("/feed/{pack}.json")
def feed_pack(pack: str):
    path = packfiles.pack_files().get(pack) if packfiles.PACK_NAME.match(pack) else None
    if not path:
        raise HTTPException(404, "Pack not found")
    data = path.read_bytes()
    return Response(content=data, media_type="application/json", headers={"X-Content-SHA256": packfiles.sha256(data)})

