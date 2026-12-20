"""Starter catalogue: adopt_all copies every library item into an organisation's module catalogues, fast and idempotent,
and never changes rows the organisation already has (docs/LIBRARY.md "Starter catalogue")."""
import time

from app.db import engine, q1, run, scalar
from app.library import adopt

from .conftest import login

SOMA = "9000000005"  # insurance desk: no platform permission
COUNTS = {"lab_test": "select count(*) from reports.lab_test where org_id = :o",
          "exercise": "select count(*) from physio.exercise where org_id = :o",
          "note_template": "select count(*) from scribe.note_template where org_id = :o",
          "drug": "select count(*) from scribe.formulary_item where org_id = :o",
          "organism": "select count(*) from infection.organism where org_id = :o",
          "antibiotic": "select count(*) from infection.antibiotic where org_id = :o",
          "message_template": "select count(*) from core.template where org_id = :o"}


def _library_counts(db) -> dict:
    return {k: scalar(db, "select count(*) from library.concept where source_key = 'euphoria' and status = 'active' and kind = :k", k=k)
            for k in adopt.ADOPTABLE}


def _catalogue(db, org) -> dict:
    return {k: scalar(db, sql, o=org) for k, sql in COUNTS.items()}


def test_new_organisation_gets_whole_library_fast_and_idempotent():
    with engine.connect() as db:
        tx = db.begin()
        try:
            org = scalar(db, "insert into core.organisation (name, kind) values ('Adopt test hospital', 'hospital') returning id")
            # an existing row under a library key with another unit: kept as it is and not linked
            run(db, "insert into reports.lab_test (org_id, code, name, unit) values (:o, 'HB', 'Hb (own)', 'g/L')", o=org)
            lib = _library_counts(db)
            assert lib["exercise"] >= 200 and lib["lab_test"] >= 400 and lib["drug"] >= 500

            t0 = time.monotonic()
            out = adopt.adopt_all(db, org)
            assert time.monotonic() - t0 < 10

            assert out["lab_test"]["kept"] == 1 and out["lab_test"]["linked"] == 0
            for k in adopt.ADOPTABLE:
                s = out[k]
                assert s["adopted"] + s["linked"] + s["kept"] + s["skipped"] == lib[k], k
            cat = _catalogue(db, org)
            assert cat["exercise"] == lib["exercise"] and cat["lab_test"] == lib["lab_test"] and cat["organism"] == lib["organism"]
            assert q1(db, "select name, unit from reports.lab_test where org_id = :o and code = 'HB'", o=org) == {"name": "Hb (own)", "unit": "g/L"}
            assert not scalar(db, """select count(*) from library.adoption a join library.concept c on c.id = a.concept_id
                                     where a.org_id = :o and c.kind = 'lab_test' and c.code = 'HB'""", o=org)

            # details came along: ranges, exercise settings and cues, template sections, aliases, template text
            with_ranges = scalar(db, """select count(*) from library.concept where source_key = 'euphoria' and kind = 'lab_test' and code <> 'HB'
                                        and status = 'active' and jsonb_array_length(coalesce(properties->'ranges', '[]')) > 0""")
            assert scalar(db, """select count(distinct r.lab_test_id) from reports.reference_range r join reports.lab_test t on t.id = r.lab_test_id
                                 where t.org_id = :o""", o=org) == with_ranges > 200
            assert scalar(db, """select count(*) from physio.exercise_setting s join physio.exercise e on e.id = s.exercise_id
                                 where e.org_id = :o""", o=org) == lib["exercise"]
            assert scalar(db, "select count(*) from physio.exercise_cue c join physio.exercise e on e.id = c.exercise_id where e.org_id = :o", o=org) > lib["exercise"]
            assert scalar(db, "select count(*) from physio.exercise where org_id = :o and not is_active", o=org) == 0
            assert scalar(db, "select count(*) from scribe.note_template where org_id = :o and status <> 'draft'", o=org) == 0
            assert scalar(db, """select count(*) from scribe.note_template t where t.org_id = :o and not exists
                                 (select 1 from scribe.note_template_section s where s.note_template_id = t.id)""", o=org) == 0
            assert scalar(db, "select count(*) from core.template where org_id = :o and status <> 'in_review'", o=org) == 0
            assert scalar(db, """select count(*) from core.template_version v join core.template t on t.id = v.template_id
                                 where t.org_id = :o and v.approved_at is null""", o=org) >= lib["message_template"]
            adopted = scalar(db, "select count(*) from library.adoption where org_id = :o", o=org)
            assert adopted == sum(lib.values()) - 1

            again = adopt.adopt_all(db, org)
            assert all(v["adopted"] == 0 and v["linked"] == 0 for v in again.values())
            assert _catalogue(db, org) == cat
            assert scalar(db, "select count(*) from library.adoption where org_id = :o", o=org) == adopted
        finally:
            tx.rollback()


def test_seeded_hospital_keeps_its_own_rows():
    """Seeding ran adopt_all into the demo hospital: its own catalogue (other units, its templates) is untouched."""
    with engine.begin() as db:
        org = scalar(db, "select id from core.organisation order by created_at limit 1")
        lib = _library_counts(db)
        assert scalar(db, "select count(*) from physio.exercise where org_id = :o", o=org) == lib["exercise"]
        # same unit: linked so later library versions arrive for review; other unit: kept unlinked
        assert q1(db, "select unit from reports.lab_test where org_id = :o and code = 'WBC'", o=org)["unit"] == "/µL"
        assert q1(db, "select unit from reports.lab_test where org_id = :o and code = 'PLT'", o=org)["unit"] == "lakh/µL"
        linked = {r: scalar(db, """select count(*) from library.adoption a join library.concept c on c.id = a.concept_id
                                   where a.org_id = :o and c.kind = 'lab_test' and c.code = :c""", o=org, c=r) for r in ("HB", "WBC")}
        assert linked == {"HB": 1, "WBC": 0}
        # the hospital's own General medicine template is still the only one for that specialty
        assert scalar(db, "select count(*) from scribe.note_template where org_id = :o and specialty = 'general_medicine'", o=org) == 1
        assert scalar(db, "select count(*) from scribe.formulary_item where org_id = :o and generic_name = 'Paracetamol'", o=org) == 2


def test_adopt_all_api_is_idempotent_and_needs_edit(client, admin):
    r = client.post("/api/library/adopt-all", json={"kinds": ["exercise", "organism"]}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["adopted"] == 0 and r.json()["linked"] == 0 and set(r.json()["kinds"]) == {"exercise", "organism"}
    assert client.post("/api/library/adopt-all", json={"kinds": ["term"]}, headers=admin).status_code == 422
    assert client.post("/api/library/adopt-all", json={}, headers=login(client, SOMA)).status_code == 403


def test_cli_adopt_all_respects_auto_adopt_switch(monkeypatch, capsys):
    from app.config import settings
    from app.library.__main__ import main
    monkeypatch.setattr(settings, "library_auto_adopt", "off")
    assert main(["adopt-all", "--all", "--if-auto"]) == 0
    assert "off" in capsys.readouterr().out
    monkeypatch.setattr(settings, "library_auto_adopt", "on")
    assert main(["adopt-all", "--all", "--kinds", "organism"]) == 0
    assert "+0 new" in capsys.readouterr().out
    assert main(["adopt-all", "--kinds", "term"]) == 2


def test_catalogue_lists_page_and_search(client, admin):
    """Module lists hold the whole library now: they page and search server-side."""
    ex = client.get("/api/physio/exercises", headers=admin).json()
    assert ex["total"] == len(ex["items"]) >= 200
    page = client.get("/api/physio/exercises?limit=20&offset=20", headers=admin).json()
    assert page["total"] == ex["total"] and [e["id"] for e in page["items"]] == [e["id"] for e in ex["items"][20:40]]
    assert client.get("/api/physio/exercises?search=heel", headers=admin).json()["total"] >= 1
    tests = client.get("/api/reports/catalogue/tests", headers=admin).json()
    assert len(tests) >= 400
    hb = client.get("/api/reports/catalogue/tests?search=HB", headers=admin).json()
    assert any(t["code"] == "HB" for t in hb) and len(hb) < len(tests)
    assert len(client.get("/api/reports/catalogue/tests?limit=10", headers=admin).json()) == 10
    rules = client.get("/api/platform/rules", headers=admin).json()
    found = client.get("/api/platform/rules?search=aftercare", headers=admin).json()
    assert 0 < len(found["items"]) < len(rules["items"])
    ab = client.get("/api/infection/antibiogram", headers=admin).json()
    assert 0 < len(ab["organisms"]) < 30 and 0 < len(ab["antibiotics"]) < 40  # only what was isolated / tested


def test_publishing_packs_adopts_new_items_only_when_auto_adopt_is_on(monkeypatch):
    from app.config import settings
    from app.library.pipeline import load_packs

    def republish(db) -> int:
        sp = db.begin_nested()
        run(db, "delete from library.adoption")
        run(db, "delete from library.change where release_id in (select id from library.release where source_key = 'euphoria')")
        run(db, "update library.source set last_release_id = null, state = '{}' where key = 'euphoria'")
        run(db, "delete from library.concept where source_key = 'euphoria'")
        run(db, "delete from library.release where source_key = 'euphoria'")
        assert load_packs(db, publish=True)["status"] == "published"
        n = scalar(db, "select count(*) from library.adoption")
        sp.rollback()
        return n

    with engine.connect() as db:
        tx = db.begin()
        try:
            monkeypatch.setattr(settings, "library_auto_adopt", "off")
            assert republish(db) == 0
            monkeypatch.setattr(settings, "library_auto_adopt", "on")
            assert republish(db) > 1500
        finally:
            tx.rollback()
