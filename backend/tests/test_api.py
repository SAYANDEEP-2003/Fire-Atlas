import psycopg
import pytest
from fastapi.testclient import TestClient

from fireatlas import jobs, kept
from fireatlas.analysis import maps
from fireatlas.main import app


@pytest.fixture
def client(world, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", world[2])
    monkeypatch.setenv("FIRMS_API_KEY", "")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def empty(new_database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", new_database())
    monkeypatch.setenv("FIRMS_API_KEY", "")
    with TestClient(app) as test_client:
        yield test_client


def get(client, path):
    response = client.get("/api/v1" + path)
    assert response.status_code == 200, response.text
    return response


def test_demo_data_is_marked_everywhere(client):
    assert get(client, "/status").json()["synthetic"] is True
    assert get(client, "/series?region=IND").json()["synthetic"] is True
    assert get(client, "/compare?region=IND").json()["synthetic"] is True
    assert get(client, "/harmonization").json()["synthetic"] is True
    assert get(client, "/summary?region=IND").json()["lines"][0].startswith("MADE-UP")
    for path in ("/reports/series.csv", "/reports/climatology.csv", "/reports/hotspots.csv?start=2024-03-10"):
        response = get(client, path)
        assert "DEMO-" in response.headers["content-disposition"]
        lines = response.text.strip().splitlines()
        assert len(lines) > 1 and all("MADE-UP" in line for line in lines[1:])
    pdf = get(client, "/reports/summary.pdf")
    assert pdf.content.startswith(b"%PDF-") and "DEMO-" in pdf.headers["content-disposition"]


def test_records_begin_when_each_satellite_did(client):
    records = {r["satellite"]: r["first"] for r in get(client, "/status").json()["records"]}
    assert records == {"Terra": "2000-11-01", "Aqua": "2002-07-04", "Suomi NPP": "2012-01-20", "NOAA-20": "2018-04-01"}


def test_a_launch_is_not_the_start_of_the_fire_record(client):
    for record in get(client, "/status").json()["records"]:
        assert record["launched"] < (record["first_picture"] or record["first"]) <= record["first"]


def test_the_csv_holds_every_detection(client):
    shown = get(client, "/map/hotspots?region=IND&start=2020-01-01&end=2020-12-31&limit=500").json()
    lines = get(client, "/reports/hotspots.csv?region=IND&start=2020-01-01&end=2020-12-31").text.strip().splitlines()
    assert shown["shown"] < 1000 < shown["shown_of"] == len(lines) - 1


@pytest.mark.parametrize("area", ["region=IND", "west=73&south=28&east=78&north=33", ""])
def test_a_page_hears_whether_the_hot_spots_are_ready_and_how_large_they_are(client, monkeypatch, area):
    from fireatlas.routes import downloads
    address = f"/api/v1/reports/hotspots.csv?{area}&start=2020-01-01&end=2020-12-31"
    monkeypatch.setattr(downloads, "SHORT", 10 ** 6)
    whole = client.get(address)
    short = client.get(f"{address}&check=true")
    assert short.status_code == 200 and short.content == whole.content                       # a short list is sent as it is
    monkeypatch.setattr(downloads, "SHORT", 200)
    long = client.get(f"{address}&check=true")
    assert long.status_code == 204 and not long.content
    assert abs(int(long.headers["X-File-Size"]) / len(whole.content) - 1) < .02


def test_one_area_gives_one_answer(client):
    area = "west=73&south=28&east=78&north=33&start=2020-11-01&end=2020-11-30"
    month = get(client, f"/series?{area}").json()["series"][0]
    cells = get(client, f"/map/grid?{area}").json()["cells"]
    assert sum(cell["viirs"] for cell in cells) == month["viirs"]


@pytest.mark.parametrize("path", ["/series?west=5", "/series?start=2026-02-01&end=2026-01-01", "/series?region=NOPE",
                                  "/compare?year=2020", "/series?polygon=1,2", "/series?period=week", "/map/grid?west=200"])
def test_wrong_requests_are_explained(client, path):
    response = client.get("/api/v1" + path)
    assert response.status_code == 422 and response.json()["detail"]


def test_the_days_the_seasons_and_the_months_of_the_map(client):
    assert get(client, "/days?region=IND").json()["synthetic"] is True
    assert get(client, "/seasons?region=IND").json()["seasons"][0]["peak"]["usual"]
    assert get(client, "/map/months?region=IND&year=2020").json()["cells"]
    assert "share" in get(client, "/map/steady?region=IND").json()


def test_an_empty_store_is_not_an_error(empty):
    assert get(empty, "/days").json()["available"] is False
    assert get(empty, "/seasons").json()["available"] is False
    assert get(empty, "/map/months?year=2020&west=70&south=20&east=80&north=30").json()["cells"] == []
    assert get(empty, "/status").json()["regions"] == []
    assert get(empty, "/series").json()["data_available"] is False
    assert get(empty, "/compare").json()["available"] is False
    assert get(empty, "/map/grid?west=70&south=20&east=80&north=30").json()["cells"] == []
    assert "unknown" in get(empty, "/summary").json()["lines"][-1]
    assert get(empty, "/reports/summary.pdf").content.startswith(b"%PDF-")


def test_a_broken_store_gives_a_clear_answer_and_no_crash(empty, monkeypatch):
    def broken(*_args, **_values):
        raise psycopg.OperationalError("disk I/O error")
    monkeypatch.setattr("fireatlas.routes.analysis.time_series", broken)
    response = empty.get("/api/v1/series")
    assert response.status_code == 503 and "disk" not in response.json()["detail"]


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


def test_the_map_key_is_told_only_when_there_is_one(client, monkeypatch):
    assert get(client, "/status").json()["maptiler_key"] is None
    monkeypatch.setenv("MAPTILER_KEY", " a-key ")
    assert get(client, "/status").json()["maptiler_key"] == "a-key"


def test_the_outlines_are_sent_compressed(client):
    answer = client.get("/reference/countries.geojson")
    assert answer.headers["content-encoding"] == "gzip" and len(answer.json()["features"]) > 200


def test_the_report_of_a_country_has_many_pages_and_the_world_one(client):
    country, world = (get(client, f"/reports/summary.pdf{query}").content for query in ("?region=IND&start=2023-03-18&end=2024-03-17", ""))
    assert country.count(b"/Type /Page\n") >= 8 and world.count(b"/Type /Page ") == 1


def test_maps_that_list_every_cell_are_for_one_place(client):
    wide = "west=-180&south=-90&east=180&north=90"
    for path in ("/map/steady?", "/map/months?year=2020&", "/map/difference?year=2023&month=4&", "/map/grid?"):
        assert client.get("/api/v1" + path + wide).status_code == client.get("/api/v1" + path).status_code == 422
        assert get(client, path + "region=IND")


def test_a_very_large_drawing_gives_an_even_part_and_says_so(client, monkeypatch):
    address = "/map/hotspots?west=60&south=0&east=100&north=40&limit=300"
    whole = get(client, address).json()
    assert whole["exact"] and whole["shown_of"] > 2000
    real = maps.part_of
    monkeypatch.setattr(maps, "part_of", lambda *values: real(*values, enough=whole["shown_of"] // 6))
    kept.forget()
    part = get(client, address + "&sensor=ALL").json()
    assert not part["exact"] and part["every"] > whole["every"] // 2 and 0 < part["shown"] <= 300
    assert .5 < part["shown_of"] / whole["shown_of"] < 2


def test_each_file_says_in_its_name_what_it_holds(client):
    def name(path):
        return get(client, path).headers["content-disposition"].split('"')[1]
    dates = "&start=2020-01-01&end=2020-12-31"
    assert name(f"/reports/series.csv?region=IND{dates}") == "DEMO-fire-atlas-ind-per-month-2020-01-01-2020-12-31.csv"
    assert name(f"/reports/hotspots.csv?region=IND&state=Punjab{dates}") == "DEMO-fire-atlas-ind-punjab-hotspots-2020-01-01-2020-12-31.csv"
    assert name(f"/reports/summary.pdf?west=73&south=28&east=78&north=33{dates}") == "DEMO-fire-atlas-drawn-area-report-2020-01-01-2020-12-31.pdf"
    assert name("/reports/climatology.csv") == "DEMO-fire-atlas-world-usual-months.csv"


def test_the_words_beside_the_tables_name_every_column(client):
    text = get(client, "/reports/about.txt?region=IND&start=2020-01-01&end=2020-12-31").text
    for path in ("/reports/series.csv?region=IND", "/reports/climatology.csv?region=IND", "/reports/hotspots.csv?region=IND&start=2020-01-01&end=2020-01-31"):
        for column in get(client, path).text.split("\r\n", 1)[0].split(","):
            assert column in text or column == "warning"
    assert "MADE-UP" in text and "doi" not in text                    # invented data has no source to name
    assert "by about" in text and "2020-01-01 to 2020-12-31" in text


def test_the_weights_of_the_hot_spots_add_up_to_the_scale(client):
    import csv
    area = "region=IND&start=2020-01-01&end=2020-12-31"
    spots = sum(float(row["modis_equivalent"]) for row in csv.DictReader(get(client, f"/reports/hotspots.csv?{area}").text.splitlines()))
    months = sum(float(row["harmonized"]) for row in csv.DictReader(get(client, f"/reports/series.csv?{area}").text.splitlines()))
    assert spots == pytest.approx(months, rel=.002)


def test_real_data_names_nasa_as_its_source():
    from fireatlas.reports import about_text
    text = about_text("Odisha, India", (None, None), None, None, False)
    assert text.count("10.5067/FIRMS/") == 3 and "MADE-UP" not in text and "{" not in text
