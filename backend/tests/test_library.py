"""Clinical library: packs -> validate -> diff -> release -> publish/approve, search, adopt into hospital tables, updates,
the public feed, and the source adapters (feed, LOINC, MeSH, WHO ICD) with every network call mocked."""
import copy
import gzip
import hashlib
import io
import json
import pathlib
import uuid
import zipfile

import httpx
import pytest

from app import worker
from app.config import settings
from app.db import engine, q, q1, run, scalar
from app.library import packs as packfiles
from app.library import pipeline, verify
from app.library.adapters import FeedError, get_adapter
from app.library.adapters.feed import FeedAdapter
from app.library.adapters.loinc import LoincAdapter
from app.library.adapters.mesh import MeshAdapter, parse_mesh_xml
from app.library.adapters.who_icd import WhoIcdAdapter

from .conftest import login

FIX = pathlib.Path(__file__).parent / "fixtures" / "library"
PACKS = FIX / "packs"
SOMA = "9000000005"  # insurance desk: no platform permission


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    """Everything these tests create uses tst_ source keys and TST_ codes; remove it afterwards so other tests see the seed."""
    with engine.begin() as db:
        started = scalar(db, "select now()")
    yield
    with engine.begin() as db:
        org = scalar(db, "select id from core.organisation order by created_at limit 1")
        run(db, "delete from library.adoption where concept_id in (select id from library.concept where source_key like 'tst\\_%')")
        run(db, "delete from reports.lab_test where org_id = :o and code like 'TST\\_%'", o=org)
        run(db, "delete from physio.exercise where org_id = :o and key like 'tst\\_%'", o=org)
        run(db, "delete from scribe.note_template where org_id = :o and name like 'TST %'", o=org)
        run(db, "delete from core.template where org_id = :o and key like 'tst\\_%'", o=org)
        run(db, "delete from core.task where kind like 'library\\_%' and created_at >= :t", t=started)
        run(db, "delete from library.concept where source_key like 'tst\\_%'")
        run(db, "delete from library.release where source_key like 'tst\\_%'")
        run(db, "delete from library.source where key like 'tst\\_%'")


def new_source(kind: str = "clinical", adapter: str = "feed") -> str:
    key = f"tst_{uuid.uuid4().hex[:8]}"
    with engine.begin() as db:
        run(db, "insert into library.source (key, name, adapter, kind) values (:k, :n, :a, :kind)", k=key, n=f"Test {key}", a=adapter, kind=kind)
    return key


def pack_entries(*names: str, directory: pathlib.Path = PACKS) -> list[tuple[bytes, str]]:
    return [((directory / f"{n}.json").read_bytes(), n) for n in names]


def load(source: str, *names: str, publish=None) -> dict:
    with engine.begin() as db:
        return pipeline.stage(db, source, pipeline.pack_batch(pack_entries(*names)), publish=publish)


def concept(source: str, code: str) -> dict:
    with engine.begin() as db:
        return q1(db, "select * from library.concept where source_key = :s and code = :c", s=source, c=code)


# ----------------------------------------------------------------------------- validation and diff


def test_pack_validation_errors_block_and_bad_pack_is_left_out():
    meta, raw = packfiles.read_pack((FIX / "bad" / "tst_bad.json").read_bytes())
    errors, warnings = pipeline.validate([pipeline.normalise(i) for i in raw])
    text = "\n".join(errors)
    assert "low 10 is above high 2" in text
    assert "TST_NO_NAME: display is missing" in text
    assert any("'mg per dL' is not a UCUM unit" in w for w in warnings)  # units warn, never block
    assert "code is used twice" in text
    assert "lab_test needs properties.specimen" in text
    assert any("10^9/L" in w for w in warnings)  # not UCUM style: a warning, not an error
    for ok in ("10*3/uL", "mg/dL", "{ratio}", "/100{WBCs}", "/[HPF]", "mg/(24.h)", "mL/min/{1.73_m2}", "ug/mL{FEU}", "[GPL'U]/mL",
               "m[IU]/L", "[pH]", "{INR}", "/uL"):
        assert pipeline.unit_problem(ok) is None, ok
    assert pipeline.unit_problem("mg/(dL")[0] == "error"
    with pytest.raises(packfiles.PackError):
        packfiles.read_pack(b"{not json")

    # one bad pack never blocks the good ones: it is left out and reported
    batch = pipeline.pack_batch(pack_entries("tst_lab") + [((FIX / "bad" / "tst_bad.json").read_bytes(), "tst_bad")])
    assert batch.scope == ["tst_lab"] and "tst_bad" in batch.skipped and len(batch.items) == 3

    # given straight to stage, invalid items fail the whole release and say why
    src = new_source()
    with engine.begin() as db:
        out = pipeline.stage(db, src, [{**i, "pack": "tst_bad"} for i in raw], version="1")
        assert out["release"]["status"] == "failed" and out["errors"]
        assert scalar(db, "select count(*) from library.concept where source_key = :s", s=src) == 0
        assert "failed validation" in scalar(db, "select last_error from library.source where key = :s", s=src)


def test_diff_added_changed_retired_and_staging_needs_approval():
    src = new_source()
    first = load(src, "tst_lab", "tst_exercise")
    assert first["published"] and first["release"]["status"] == "published"  # first load publishes (seeding)
    assert first["release"]["counts"]["added"] == 4
    hb = concept(src, "TST_HB")
    assert hb["status"] == "active" and hb["version"] == "2026.12.1" and hb["labels"]["bn"].startswith("হিমোগ্লোবিন")

    # the same packs again: nothing to do
    again = load(src, "tst_lab", "tst_exercise")
    assert again["skipped"]

    doc = json.loads((PACKS / "tst_lab.json").read_text())
    doc["version"] = "2026.12.2"
    doc["items"][1]["display"] = "Fasting plasma glucose"           # changed
    doc["items"] = [i for i in doc["items"] if i["code"] != "TST_PLT"]  # retired
    doc["items"].append({"code": "TST_CREAT", "display": "Creatinine", "properties": {"unit": "mg/dL", "specimen": "serum"}})  # added
    with engine.begin() as db:
        out = pipeline.stage(db, src, pipeline.pack_batch([(json.dumps(doc).encode(), "tst_lab")]))
        rel = out["release"]
        assert rel["status"] == "staged" and not out["published"]  # clinical content waits for approval
        assert (rel["counts"]["added"], rel["counts"]["changed"], rel["counts"]["retired"]) == (1, 1, 1)
        assert rel["scope"] == ["tst_lab"]  # the exercise pack was not in this release, so nothing of it is retired
        changes = {c["code"]: c for c in q(db, "select code, change, before, after from library.change where release_id = :r", r=rel["id"])}
        assert changes["TST_GLU_F"]["change"] == "changed" and changes["TST_GLU_F"]["before"]["display"] == "Fasting blood glucose"
        assert changes["TST_PLT"]["change"] == "retired" and changes["TST_CREAT"]["change"] == "added"
    assert concept(src, "TST_GLU_F")["display"] == "Fasting blood glucose"  # not live until published
    with engine.begin() as db:
        pipeline.publish_release(db, rel["id"])
        assert scalar(db, "select status from library.release where id = :r", r=first["release"]["id"]) == "superseded"
    assert concept(src, "TST_GLU_F")["display"] == "Fasting plasma glucose"
    assert concept(src, "TST_PLT")["status"] == "retired"
    assert concept(src, "TST_HEEL_SLIDE")["status"] == "active"
    assert concept(src, "TST_CREAT")["version"] == "2026.12.2"


def test_publish_and_reject_need_platform_approve(client, admin):
    src = new_source()
    load(src, "tst_lab")
    doc = json.loads((PACKS / "tst_lab.json").read_text())
    doc["items"][0]["display"] = "Haemoglobin (Hb)"
    with engine.begin() as db:
        rid = pipeline.stage(db, src, pipeline.pack_batch([(json.dumps(doc).encode(), "tst_lab")]))["release"]["id"]
        assert scalar(db, "select count(*) from core.task where kind = 'library_release' and subject_id = :r and status = 'open'", r=rid) >= 1
    soma = login(client, SOMA)
    assert client.post(f"/api/library/releases/{rid}/publish", headers=soma).status_code == 403
    assert client.get("/api/library/sources", headers=soma).status_code == 403
    r = client.get(f"/api/library/releases/{rid}", headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "staged" and r.json()["changes"][0]["change"] == "changed"
    r = client.post(f"/api/library/releases/{rid}/publish", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "published" and r.json()["approved_by"] == "Demo Admin"
    assert concept(src, "TST_HB")["display"] == "Haemoglobin (Hb)"
    assert client.post(f"/api/library/releases/{rid}/publish", headers=admin).status_code == 409
    with engine.begin() as db:
        assert scalar(db, "select count(*) from core.task where kind = 'library_release' and subject_id = :r and status = 'open'", r=rid) == 0
        assert scalar(db, "select count(*) from core.audit_log where action = 'library.publish' and subject_id = :r", r=str(rid)) == 1

    doc["items"][0]["display"] = "Hb"
    with engine.begin() as db:
        rid2 = pipeline.stage(db, src, pipeline.pack_batch([(json.dumps(doc).encode(), "tst_lab")]))["release"]["id"]
    r = client.post(f"/api/library/releases/{rid2}/reject", json={"reason": "Keep the full name"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert concept(src, "TST_HB")["display"] == "Haemoglobin (Hb)"
    sources = client.get("/api/library/sources", headers=admin).json()["items"]
    mine = next(s for s in sources if s["key"] == src)
    assert mine["items"] == 3 and mine["staged"] == 0
    assert {"euphoria", "loinc", "icd11", "mesh", "who_aware"} <= {s["key"] for s in sources}


# ----------------------------------------------------------------------------- search


def test_search_english_prefix_and_bengali_labels(client, admin):
    src = new_source()
    load(src, "tst_lab", "tst_notes")
    def find(term, **kw):
        r = client.get("/api/library/search", params={"q": term, "source": src, **kw}, headers=admin)
        assert r.status_code == 200, r.text
        return [i["code"] for i in r.json()["items"]]
    assert find("haemo")[0] == "TST_HB"                # prefix of the English name
    assert "TST_HB" in find("hb")                      # synonym
    assert find("glucose") == ["TST_GLU_F"]
    assert find("হিমোগ্লোবিন") == ["TST_HB"]           # Bengali label
    assert find("রক্তাল্পতা") == ["TST_TERM_ANAEMIA"]   # dictionary term in Bengali
    assert find("खाली पेट") == ["TST_GLU_F"]            # Hindi phrase
    assert find("red blood cells", kind="term") == ["TST_TERM_ANAEMIA"]  # definition text
    assert find("anaemia", kind="lab_test") == []
    assert set(find("")) == {"TST_HB", "TST_GLU_F", "TST_PLT", "TST_SOAP", "TST_TERM_ANAEMIA"}  # empty q lists items
    assert find("", kind="term") == ["TST_TERM_ANAEMIA"]
    assert find("  ") and find("।") == []  # punctuation only: no error, no match
    item = client.get("/api/library/search", params={"q": "TST_HB", "source": src}, headers=admin).json()["items"][0]
    assert item["adoptable"] and not item["adopted"]
    detail = client.get(f"/api/library/concepts/{item['id']}", headers=admin).json()
    assert detail["refs"][0]["system"] == "loinc" and detail["history"][0]["change"] == "added"


# ----------------------------------------------------------------------------- adopt, updates, accept


def _adopt(client, admin, src, *codes):
    ids = [str(concept(src, c)["id"]) for c in codes]
    r = client.post("/api/library/adopt", json={"concept_ids": ids}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def test_adopt_lab_test_exercise_and_note_template(client, admin):
    src = new_source()
    load(src, "tst_lab", "tst_exercise", "tst_notes")
    out = _adopt(client, admin, src, "TST_HB", "TST_HEEL_SLIDE", "TST_SOAP", "TST_TERM_ANAEMIA")
    by = {i["code"]: i for i in out["items"]}
    assert out["adopted"] == 3
    assert by["TST_TERM_ANAEMIA"]["status"] == "not_adoptable"
    with engine.begin() as db:
        lt = q1(db, "select * from reports.lab_test where id = :id", id=by["TST_HB"]["target_id"])
        assert (lt["code"], lt["name"], lt["loinc_code"], lt["unit"]) == ("TST_HB", "Haemoglobin", "718-7", "g/dL")
        ranges = q(db, "select sex, low, high, critical_low, age_min_years from reports.reference_range where lab_test_id = :t order by sex", t=lt["id"])
        assert [(r["sex"], float(r["low"]), float(r["high"]), float(r["critical_low"])) for r in ranges] == \
            [("female", 12.0, 15.5, 7.0), ("male", 13.5, 17.5, 7.0)]
        ex = q1(db, "select * from physio.exercise where id = :id", id=by["TST_HEEL_SLIDE"]["target_id"])
        assert (ex["key"], ex["name_bn"], ex["joints_measured"], ex["drawing_key"]) == ("tst_heel_slide", "গোড়ালি স্লাইড", ["knee"], "heel_slide")
        st = q1(db, "select * from physio.exercise_setting where exercise_id = :e", e=ex["id"])
        assert (float(st["angle_max"]), float(st["default_target_angle"]), st["default_hold_seconds"], st["camera_position"]) == (135, 90, 5, "side")
        assert {c["cue_key"] for c in q(db, "select cue_key from physio.exercise_cue where exercise_id = :e", e=ex["id"])} == {"slow", "breathe"}
        nt = q1(db, "select * from scribe.note_template where id = :id", id=by["TST_SOAP"]["target_id"])
        assert (nt["specialty"], nt["name"], nt["status"]) == ("general_medicine", "TST SOAP note", "approved")
        secs = q(db, "select key, guidance from scribe.note_template_section where note_template_id = :t order by position", t=nt["id"])
        assert [s["key"] for s in secs] == ["subjective", "objective", "assessment", "plan"]
        assert secs[0]["guidance"] == "[required] What the patient tells you" and secs[2]["guidance"] is None  # Scribe's required marker
        assert scalar(db, "select count(*) from library.adoption where concept_id = :c", c=concept(src, "TST_HB")["id"]) == 1
    # a message template (code module.key) becomes an org template waiting for the org's own approval
    msg = {"code": "aftercare.tst_reminder", "kind": "message_template", "display": "TST reminder", "pack": "tst_msg",
           "properties": {"module": "aftercare", "key": "tst_reminder", "channel": "whatsapp", "placeholders": ["name"],
                          "body": {"en": "Hello {name}", "bn": "নমস্কার {name}"}}}
    with engine.begin() as db:
        pipeline.stage(db, src, pipeline.Batch(version="2026.12.1", items=[msg], scope=["tst_msg"]), publish=True)
    tm = _adopt(client, admin, src, "aftercare.tst_reminder")["items"][0]
    with engine.begin() as db:
        t = q1(db, "select module, key, status from core.template where id = :id", id=tm["target_id"])
        assert (t["module"], t["key"], t["status"]) == ("aftercare", "tst_reminder", "in_review")
        assert {r["language"] for r in q(db, "select language from core.template_version where template_id = :t", t=tm["target_id"])} == {"en", "bn"}
    again = _adopt(client, admin, src, "TST_HB")
    assert again["adopted"] == 0 and again["items"][0]["status"] == "already"
    assert client.post("/api/library/adopt", json={"concept_ids": [str(concept(src, "TST_HB")["id"])]}, headers=login(client, SOMA)).status_code == 403


def test_update_listed_and_accept_applies_it(client, admin):
    src = new_source()
    load(src, "tst_lab", "tst_exercise")
    _adopt(client, admin, src, "TST_HB", "TST_HEEL_SLIDE")
    assert not [u for u in client.get("/api/library/updates", headers=admin).json()["items"] if u["code"].startswith("TST_")]

    lab = json.loads((PACKS / "tst_lab.json").read_text())
    lab["version"] = "2026.12.5"
    lab["items"][0]["display"] = "Haemoglobin, total"
    lab["items"][0]["properties"]["ranges"][0]["low"] = 11.5
    ex = json.loads((PACKS / "tst_exercise.json").read_text())
    ex["version"] = "2026.12.5"
    ex["items"][0]["properties"]["limits"]["target"] = 100
    with engine.begin() as db:
        rid = pipeline.stage(db, src, pipeline.pack_batch([(json.dumps(lab).encode(), "tst_lab"), (json.dumps(ex).encode(), "tst_exercise")]))["release"]["id"]
    # nothing changes in the hospital before publishing, nor after: the update waits for a reviewer
    assert client.post(f"/api/library/releases/{rid}/publish", headers=admin).status_code == 200
    with engine.begin() as db:
        assert scalar(db, "select name from reports.lab_test where code = 'TST_HB'") == "Haemoglobin"
        task = q1(db, "select * from core.task where kind = 'library_update' and status = 'open'")
        assert task and "changed" in task["title"]
    ups = [u for u in client.get("/api/library/updates", headers=admin).json()["items"] if u["code"].startswith("TST_")]
    assert {u["code"] for u in ups} == {"TST_HB", "TST_HEEL_SLIDE"}
    hb = next(u for u in ups if u["code"] == "TST_HB")
    assert hb["adopted_version"] == "2026.12.1" and hb["pending_version"] == "2026.12.5"
    assert {"display", "properties"} <= set(hb["changed_fields"]) and hb["before"]["display"] == "Haemoglobin"

    r = client.post(f"/api/library/updates/{hb['id']}/accept", headers=admin)
    assert r.status_code == 200, r.text
    with engine.begin() as db:
        assert scalar(db, "select name from reports.lab_test where code = 'TST_HB'") == "Haemoglobin, total"
        assert float(scalar(db, """select low from reports.reference_range rr join reports.lab_test t on t.id = rr.lab_test_id
                                   where t.code = 'TST_HB' and rr.sex = 'female'""")) == 11.5
        assert "1 adopted item" in scalar(db, "select title from core.task where id = :t", t=task["id"])
    assert client.post(f"/api/library/updates/{hb['id']}/accept", headers=admin).status_code == 409
    slide = next(u for u in ups if u["code"] == "TST_HEEL_SLIDE")
    assert client.post(f"/api/library/updates/{slide['id']}/accept", headers=admin).status_code == 200
    with engine.begin() as db:
        assert scalar(db, """select default_target_angle from physio.exercise_setting s join physio.exercise e on e.id = s.exercise_id
                             where e.key = 'tst_heel_slide'""") == 100
        assert scalar(db, "select status from core.task where id = :t", t=task["id"]) == "done"  # nothing left to review


# ----------------------------------------------------------------------------- feed


def test_feed_manifest_is_public_with_sha256(client, monkeypatch):
    monkeypatch.setattr(settings, "library_packs_dir", str(PACKS))
    r = client.get("/api/library/feed")  # no sign-in: hospital servers pull it
    assert r.status_code == 200
    packs = {p["pack"]: p for p in r.json()["packs"]}
    assert set(packs) == {"tst_lab", "tst_exercise", "tst_notes"}
    lab = packs["tst_lab"]
    assert (lab["kind"], lab["version"], lab["items"]) == ("lab_test", "2026.12.1", 3)
    body = client.get(lab["url"])
    assert body.status_code == 200 and hashlib.sha256(body.content).hexdigest() == lab["sha256"] == body.headers["x-content-sha256"]
    assert client.get("/api/library/feed/nope.json").status_code == 404
    assert client.get("/api/library/feed/..%2Fsecret.json").status_code == 404


def central(directory: pathlib.Path, tamper: str | None = None) -> httpx.Client:
    """A mocked central server publishing `directory`'s packs on its feed."""
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/library/feed":
            return httpx.Response(200, json=packfiles.manifest(directory))
        name = path.rsplit("/", 1)[-1].removesuffix(".json")
        f = directory / f"{name}.json"
        if not f.exists():
            return httpx.Response(404)
        data = f.read_bytes()
        return httpx.Response(200, content=data + (b" " if name == tamper else b""))
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_feed_adapter_pulls_new_packs_from_central_server(tmp_path, monkeypatch):
    for n in ("tst_lab", "tst_notes"):
        (tmp_path / f"{n}.json").write_bytes((PACKS / f"{n}.json").read_bytes())
    src = new_source()
    monkeypatch.setattr(settings, "library_feed_url", "https://central.example/api/library/feed")
    res = pipeline.sync_source(src, client=central(tmp_path))
    assert res["status"] == "published", res  # first load of the source
    assert concept(src, "TST_SOAP")["display"] == "TST SOAP note"
    with engine.begin() as db:
        state = scalar(db, "select state from library.source where key = :k", k=src)
    assert state["packs"]["tst_lab"]["sha256"] == hashlib.sha256((tmp_path / "tst_lab.json").read_bytes()).hexdigest()
    assert pipeline.sync_source(src, client=central(tmp_path))["status"] == "current"  # nothing new

    # central publishes a new version of one pack: only that pack is fetched and staged for approval
    doc = json.loads((tmp_path / "tst_lab.json").read_text())
    doc["version"] = "2026.12.9"
    doc["items"][0]["display"] = "Haemoglobin concentration"
    (tmp_path / "tst_lab.json").write_text(json.dumps(doc, ensure_ascii=False))
    with engine.begin() as db:
        source = q1(db, "select * from library.source where key = :k", k=src)
    adapter = FeedAdapter(source, client=central(tmp_path))
    assert adapter.check_latest() == "2026.12.9" and [p["pack"] for p in adapter._changed] == ["tst_lab"]
    res = pipeline.sync_source(src, client=central(tmp_path))
    assert res["status"] == "staged" and res["version"] == "2026.12.9"
    with engine.begin() as db:
        rel = q1(db, "select * from library.release where id = :r", r=res["release_id"])
    assert rel["scope"] == ["tst_lab"] and rel["counts"]["changed"] == 1 and rel["counts"]["retired"] == 0

    # a download that does not match the manifest's sha256 is refused
    doc["version"] = "2026.12.10"
    (tmp_path / "tst_lab.json").write_text(json.dumps(doc))
    with pytest.raises(FeedError, match="sha256"):
        bad = FeedAdapter(source, client=central(tmp_path, tamper="tst_lab"))
        bad.fetch(bad.check_latest())
    res = pipeline.sync_source(src, client=central(tmp_path, tamper="tst_lab"))
    assert res["status"] == "error"
    with engine.begin() as db:
        assert "sha256" in scalar(db, "select last_error from library.source where key = :k", k=src)


def test_worker_runs_a_requested_check(client, admin, monkeypatch):
    monkeypatch.setattr(settings, "library_packs_dir", str(PACKS))
    monkeypatch.setattr(settings, "library_feed_url", "")  # this server publishes its own packs
    src = new_source()
    r = client.post(f"/api/library/sources/{src}/check", headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    with engine.connect() as other:  # a source another worker has claimed is skipped, not checked twice
        tx = other.begin()
        other.exec_driver_sql("select key from library.source where key = %s for update", (src,))
        worker.tick()
        with engine.begin() as db:
            assert scalar(db, "select count(*) from library.release where source_key = :k", k=src) == 0
        tx.rollback()
    assert worker.tick()["library"] >= 1
    with engine.begin() as db:
        s = q1(db, "select * from library.source where key = :k", k=src)
        assert s["check_requested_at"] is None and s["last_checked_at"] and s["last_release_id"]
        assert scalar(db, "select count(*) from library.concept where source_key = :k", k=src) == 6


# ----------------------------------------------------------------------------- official sources


def _loinc_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Loinc_2.81/LoincTable/Loinc.csv", (FIX / "Loinc.csv").read_bytes())
        z.writestr("Loinc_2.81/Readme.txt", "LOINC")
    return buf.getvalue()


def test_loinc_upload_parses_csv_and_verifies_pack_refs(client, admin):
    loinc = new_source(kind="codes", adapter="loinc")
    r = client.post(f"/api/library/sources/{loinc}/upload", files={"file": ("Loinc_2.81.zip", _loinc_zip(), "application/zip")}, headers=admin)
    assert r.status_code == 200, r.text
    rel = r.json()["release"]
    assert rel["status"] == "published" and rel["version"] == "2.81" and rel["counts"]["added"] == 5  # codes publish after validation
    hb = concept(loinc, "718-7")
    assert hb["display"] == "Hemoglobin [Mass/volume] in Blood" and hb["properties"]["units"] == "g/dL" and hb["synonyms"] == ["Hgb Bld-mCnc"]
    assert concept(loinc, "9999-1")["status"] == "retired"
    assert client.post(f"/api/library/sources/{loinc}/upload", files={"file": ("x.zip", _loinc_zip())}, headers=login(client, SOMA)).status_code == 403

    # pack items pointing at this LOINC release are verified: spelling differences pass, a wrong or retired code does not
    pack = new_source()
    items = [{"code": "TST_HB", "display": "Haemoglobin", "kind": "lab_test", "properties": {"specimen": "blood"}, "refs": [{"system": loinc, "code": "718-7"}]},
             {"code": "TST_GLU_F", "display": "Fasting blood glucose", "kind": "lab_test", "properties": {"specimen": "plasma"},
              "refs": [{"system": loinc, "code": "1558-6"}]},
             {"code": "TST_PLT", "display": "Platelet count", "kind": "lab_test", "properties": {"specimen": "blood"}, "refs": [{"system": loinc, "code": "2345-7"}]},
             {"code": "TST_OLD", "display": "Old deprecated test", "kind": "lab_test", "properties": {"specimen": "blood"},
              "refs": [{"system": loinc, "code": "9999-1"}]},
             {"code": "TST_GONE", "display": "Unknown", "kind": "lab_test", "properties": {"specimen": "blood"}, "refs": [{"system": loinc, "code": "0000-0"}]},
             {"code": "TST_NOREF", "display": "No ref", "kind": "lab_test", "properties": {"specimen": "blood"},
              "refs": [{"system": "tst_not_loaded", "code": "1"}]}]
    with engine.begin() as db:
        pipeline.stage(db, pack, [{**i, "pack": "tst_v"} for i in items], version="1")
    got = {c: concept(pack, c)["verification"] for c in ("TST_HB", "TST_GLU_F", "TST_PLT", "TST_OLD", "TST_GONE", "TST_NOREF")}
    assert got == {"TST_HB": "verified", "TST_GLU_F": "verified", "TST_PLT": "mismatch", "TST_OLD": "retired", "TST_GONE": "mismatch",
                   "TST_NOREF": "unchecked"}
    assert concept(pack, "TST_PLT")["verification_detail"][0]["official_display"] == "Glucose [Mass/volume] in Serum or Plasma"
    with engine.begin() as db:
        assert scalar(db, "select count(*) from core.task where kind = 'library_review' and status = 'open'") >= 1
    r = client.get("/api/library/search", params={"source": pack, "verification": "mismatch"}, headers=admin)
    assert {i["code"] for i in r.json()["items"]} == {"TST_PLT", "TST_GONE"}

    # a new LOINC release re-verifies the packs that cite it
    csv2 = (FIX / "Loinc.csv").read_text().replace('"2345-7","Glucose"', '"2345-7","Platelets"').replace(
        "Glucose [Mass/volume] in Serum or Plasma\"", "Platelets [#/volume] in Blood\"")
    r = client.post(f"/api/library/sources/{loinc}/upload", files={"file": ("Loinc.csv", csv2.encode())}, data={"version": "2.82"}, headers=admin)
    assert r.status_code == 200 and r.json()["release"]["counts"]["changed"] == 1
    assert concept(pack, "TST_PLT")["verification"] == "verified"


def test_loinc_online_lookup_with_basic_auth(monkeypatch):
    monkeypatch.setattr(settings, "loinc_user", "u")
    monkeypatch.setattr(settings, "loinc_password", "p")
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        assert req.headers["authorization"].startswith("Basic ")
        if req.url.path == "/CodeSystem":
            return httpx.Response(200, json={"entry": [{"resource": {"version": "2.80"}}, {"resource": {"version": "2.81"}}]})
        if req.url.params["code"] == "718-7":
            return httpx.Response(200, json={"parameter": [{"name": "display", "valueString": "Hemoglobin [Mass/volume] in Blood"},
                                                           {"name": "property", "part": [{"name": "code", "valueCode": "STATUS"},
                                                                                         {"name": "value", "valueString": "ACTIVE"}]}]})
        return httpx.Response(404, json={"resourceType": "OperationOutcome"})
    a = LoincAdapter({"key": "loinc", "name": "LOINC"}, client=httpx.Client(transport=httpx.MockTransport(handler)), current_version="2.80")
    assert a.check_latest() == "2.81"
    assert a.verify_code("718-7") == {"found": True, "active": True, "display": "Hemoglobin [Mass/volume] in Blood"}
    assert a.verify_code("0000-0")["found"] is False
    assert seen[1].url.params["system"] == "http://loinc.org"


def test_mesh_xml_parse_upload_and_online_verify():
    items = parse_mesh_xml(io.BytesIO((FIX / "desc2027.xml").read_bytes()))
    assert [i["code"] for i in items] == ["D000740", "D005221"]
    anemia, fatigue = items
    assert anemia["display"] == "Anemia" and anemia["synonyms"] == ["Anemias"] and anemia["definition"].startswith("A reduction")
    assert anemia["properties"] == {"category": "condition", "tree_numbers": ["C15.378.071"]}
    assert fatigue["properties"]["category"] == "symptom" and fatigue["synonyms"] == ["Lassitude"]
    mesh = new_source(kind="codes", adapter="mesh")
    with engine.begin() as db:
        src = q1(db, "select * from library.source where key = :k", k=mesh)
    batch = get_adapter(src).parse_upload(io.BytesIO(gzip.compress((FIX / "desc2027.xml").read_bytes())), "desc2027.xml.gz")
    assert batch.version == "2027" and len(batch) == 2

    # online: the public MeSH lookup API answers for a dictionary term whose source is not loaded locally
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "id.nlm.nih.gov"
        return httpx.Response(200, json=["Anemia"] if req.url.params["resource"] == "D000740" else [])
    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert MeshAdapter(src, client=client).verify_code("D000740")["display"] == "Anemia"
    assert MeshAdapter(src, client=client).verify_code("D999999")["found"] is False
    pack = new_source()
    load(pack, "tst_notes")
    term = concept(pack, "TST_TERM_ANAEMIA")
    with engine.begin() as db:
        mesh_loaded = scalar(db, "select last_release_id from library.source where key = 'mesh'")
        if not mesh_loaded:
            verify.verify_concepts(db, ids=[term["id"]], online=True, client=client)
    if not mesh_loaded:
        assert concept(pack, "TST_TERM_ANAEMIA")["verification"] == "verified"  # "Anaemia" matches "Anemia"


def test_who_icd_adapter_token_release_crawl_and_verify(monkeypatch):
    monkeypatch.setattr(settings, "who_icd_client_id", "cid")
    monkeypatch.setattr(settings, "who_icd_client_secret", "secret")
    tokens = []
    tree = {
        "/icd/release/11/mms": {"releaseId": "2026-01", "latestRelease": "http://id.who.int/icd/release/11/2026-01/mms"},
        "/icd/release/11/2026-01/mms": {"title": {"@value": "ICD-11 MMS"}, "child": ["http://id.who.int/icd/release/11/2026-01/mms/1435254666"]},
        "/icd/release/11/2026-01/mms/1435254666": {"code": "01", "title": {"@value": "Certain infectious or parasitic diseases"}, "classKind": "chapter",
                                                   "child": ["http://id.who.int/icd/release/11/2026-01/mms/257068234"]},
        "/icd/release/11/2026-01/mms/257068234": {"code": "1A00", "title": {"@value": "Cholera"}, "classKind": "category",
                                                  "definition": {"@value": "An acute infection of the small intestine."}},
        "/icd/release/11/2026-01/mms/codeinfo/1A00": {"stemId": "http://id.who.int/icd/release/11/2026-01/mms/257068234"},
    }

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "icdaccessmanagement.who.int":
            form = dict(x.split("=") for x in req.content.decode().split("&"))
            assert form == {"client_id": "cid", "client_secret": "secret", "scope": "icdapi_access", "grant_type": "client_credentials"}
            tokens.append(1)
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600, "token_type": "Bearer"})
        assert req.headers["authorization"] == "Bearer tok" and req.headers["api-version"] == "v2"
        body = tree.get(req.url.path)
        return httpx.Response(200, json=body) if body else httpx.Response(404)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    a = WhoIcdAdapter({"key": "icd11", "name": "ICD-11", "adapter": "who_icd"}, client=client, current_version="2025-01")
    assert a.configured() and a.check_latest() == "2026-01"
    batch = a.fetch("2026-01")
    assert [(i["code"], i["display"]) for i in batch] == [("01", "Certain infectious or parasitic diseases"), ("1A00", "Cholera")]
    assert batch.items[1]["definition"].startswith("An acute")
    assert a.verify_code("1A00") == {"found": True, "active": True, "display": "Cholera"}
    assert a.verify_code("ZZ99")["found"] is False
    assert len(tokens) == 1  # the token is reused until it expires
    assert WhoIcdAdapter({"key": "icd11"}, client=client, current_version="2026-01").check_latest() is None

    # the tabulation file upload (SimpleTabulation style, tab separated)
    tab = "Code\tTitle\tClassKind\n1A00\tCholera\tcategory\n\t- Intestinal infectious diseases\tblock\n1A01\t- - Intestinal infection due to other Vibrio\tcategory\n"
    up = a.parse_upload(io.BytesIO(tab.encode()), "SimpleTabulation-ICD-11-MMS-2026-01.txt")
    assert up.version == "2026-01" and [(i["code"], i["display"]) for i in up] == [("1A00", "Cholera"), ("1A01", "Intestinal infection due to other Vibrio")]


def test_csv_upload_for_aware_list(client, admin):
    aware = new_source(kind="codes", adapter="csv")
    with engine.begin() as db:  # use the AWaRe column mapping
        src = copy.deepcopy(q1(db, "select * from library.source where key = :k", k=aware))
    src["key"] = "who_aware"
    csv_text = "Antibiotic,Class,ATC code,Category\nAmoxicillin,Penicillins,J01CA04,Access\nMeropenem,Carbapenems,J01DH02,Watch\n"
    batch = get_adapter(src).parse_upload(io.BytesIO(csv_text.encode()), "AWaRe_2025.csv")
    assert batch.version == "2025"
    assert [(i["code"], i["display"], i["kind"], i["properties"]["aware"], i["properties"]["drug_class"]) for i in batch] == \
        [("J01CA04", "Amoxicillin", "antibiotic", "access", "Penicillins"), ("J01DH02", "Meropenem", "antibiotic", "watch", "Carbapenems")]


def test_same_code_in_different_kinds_is_allowed_but_not_within_a_kind():
    def pack(name, kind, items, version="1.0"):
        return (json.dumps({"pack": name, "kind": kind, "version": version, "items": items}).encode(), name)
    lab = pack("tst_k_lab", "lab_test", [{"code": "TST_ESR", "display": "ESR", "properties": {"specimen": "blood", "unit": "mm/h"}}])
    term = pack("tst_k_term", "term", [{"code": "TST_ESR", "display": "Erythrocyte sedimentation rate", "properties": {"category": "test"}}])
    dup = pack("tst_k_dup", "term", [{"code": "TST_ESR", "display": "Again", "properties": {"category": "test"}}])
    batch = pipeline.pack_batch([lab, term, dup])
    assert batch.scope == ["tst_k_lab", "tst_k_term"] and "term code is also used in pack tst_k_term" in batch.skipped["tst_k_dup"][0]
    src = new_source()
    with engine.begin() as db:
        pipeline.stage(db, src, batch)
        assert {r["kind"] for r in q(db, "select kind from library.concept where source_key = :s and code = 'TST_ESR'", s=src)} == {"lab_test", "term"}
        # the term pack drops the code: only the term is retired, the lab test stays
        rel = pipeline.stage(db, src, pipeline.pack_batch([pack("tst_k_term", "term", [], "1.1")]), publish=True)["release"]
        assert rel["counts"]["retired"] == 1
        assert q1(db, "select kind from library.change where release_id = :r", r=rel["id"])["kind"] == "term"
        got = {r["kind"]: r["status"] for r in q(db, "select kind, status from library.concept where source_key = :s and code = 'TST_ESR'", s=src)}
    assert got == {"lab_test": "active", "term": "retired"}


def test_verify_flags_keep_items_unchecked_and_ddd_only_in_grams(client, admin):
    src = new_source()
    items = [{"code": "TST_COLISTIN", "kind": "antibiotic", "display": "Colistin", "pack": "tst_ab", "refs": [],
              "properties": {"drug_class": "Polymyxins", "aware": "reserve", "ddd_grams": 9, "ddd_unit": "MU"}},
             {"code": "TST_AMOX", "kind": "antibiotic", "display": "Amoxicillin", "pack": "tst_ab", "refs": [],
              "properties": {"drug_class": "Penicillins", "aware": None, "ddd_grams": 1.5, "ddd_unit": "g", "verify": ["AWaRe group"]}}]
    with engine.begin() as db:
        pipeline.stage(db, src, items, version="1")
    amox = concept(src, "TST_AMOX")
    assert amox["verification"] == "unchecked" and "AWaRe group" in amox["verification_detail"][-1]["note"]
    out = _adopt(client, admin, src, "TST_COLISTIN", "TST_AMOX")
    with engine.begin() as db:
        ddd = {r["code"]: r["ddd_grams"] for r in q(db, "select code, ddd_grams from infection.antibiotic where id = any(cast(:i as uuid[]))",
                                                     i=[str(i["target_id"]) for i in out["items"]])}
        run(db, "delete from infection.antibiotic where code like 'TST\\_%'")
    assert ddd["TST_COLISTIN"] is None and float(ddd["TST_AMOX"]) == 1.5


def test_worker_verifies_stale_items_in_batches(monkeypatch):
    monkeypatch.setattr(settings, "library_sync", "off")
    assert verify.verify_due() == 0  # off unless library sync is on
    monkeypatch.setattr(settings, "library_sync", "on")
    with engine.begin() as db:
        run(db, "update library.concept set verified_at = null where source_key = 'euphoria'")
    calls = []
    monkeypatch.setattr(verify, "verify_concepts", lambda db, ids=None, online=None, **_: calls.append((len(ids), online)) or {})
    assert verify.verify_due(batch=7) == 7 and calls == [(7, True)]
    with engine.connect() as other:  # another worker holds the lock: this one skips
        tx = other.begin()
        other.exec_driver_sql("select pg_advisory_xact_lock(%s)", (verify.VERIFY_LOCK,))
        assert verify.verify_due(batch=7) == 0
        tx.rollback()
    assert "verify" in worker.jobs()
