"""List endpoints run a fixed number of SQL statements, whatever the number of rows (no N+1).
Each count includes about four statements for sign-in and role checks."""
import pytest

LISTS = {
    "/api/reports/queue": 6, "/api/reports/catalogue/tests": 6, "/api/claims/queue": 6, "/api/claims/approvals/list": 6,
    "/api/scribe/today": 8, "/api/scribe/signed": 8, "/api/scribe/formulary/unmatched": 8, "/api/physio/overview": 9,
    "/api/physio/tasks": 8, "/api/platform/roles": 6, "/api/platform/connections": 6, "/api/platform/home": 12,
    "/api/eldercare/homes": 9, "/api/infection/line-list": 8, "/api/aftercare/queue": 8,
}


@pytest.mark.parametrize("path,limit", LISTS.items())
def test_list_endpoints_have_no_n_plus_one(client, admin, count_queries, path, limit):
    with count_queries() as n:
        r = client.get(path, headers=admin)
    assert r.status_code == 200, r.text
    assert n[0] <= limit, f"{path} ran {n[0]} statements"
