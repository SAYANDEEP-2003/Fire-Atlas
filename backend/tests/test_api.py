
import pytest
from fastapi.testclient import TestClient

from fireatlas import jobs
from fireatlas.main import app


@pytest.fixture
def client(world, monkeypatch):
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(world[2]))
    monkeypatch.setenv("FIRMS_API_KEY", "")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def empty(tmp_path, monkeypatch):
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FIRMS_API_KEY", "")
    with TestClient(app) as test_client:
        yield test_client


def get(client, path):
    response = client.get("/api/v1" + path)
    assert response.status_code == 200, response.text
    return response


def test_records_begin_when_each_satellite_did(client):
    records = {r["satellite"]: r["first"] for r in get(client, "/status").json()["records"]}
    assert records == {"Terra": "2000-11-01", "Aqua": "2002-07-04", "Suomi NPP": "2012-01-20", "NOAA-20": "2018-04-01"}


def test_other_sites_cannot_use_the_app(empty):
    assert empty.post("/api/v1/demo", headers={"Origin": "https://example.org"}).status_code == 403
    assert empty.get("/api/v1/status", headers={"Host": "example.org"}).status_code == 400


def test_imports_are_checked_before_they_start(empty, client):
    assert empty.post("/api/v1/import", json={"country": "Atlantis"}).status_code == 422
    answer = empty.post("/api/v1/import", json={"country": "India", "recent": True})
    assert answer.status_code == 409 and "FIRMS_API_KEY" in answer.json()["detail"]
    jobs._state["running"] = True
    try:
        assert empty.post("/api/v1/import", json={"country": "India"}).status_code == 409
    finally:
        jobs._state["running"] = False


def test_an_import_reports_its_error(empty, monkeypatch):
    def fail(*_args, **_values):
        raise jobs.FirmsError("NASA FIRMS could not be reached.")
    monkeypatch.setattr(jobs, "import_history", fail)
    jobs._state.update(running=True, error=None)
    jobs._work("India", 2003, 2003, True, False, False)
    assert jobs.state()["running"] is False and "could not be reached" in jobs.state()["error"]
