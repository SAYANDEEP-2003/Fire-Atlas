"""States and provinces: together they must hold exactly what their country holds."""
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient

from fireatlas.analysis.day import day_detail, satellites
from fireatlas.analysis.maps import count_detections, grid
from fireatlas.areas import Area, AreaError, countries
from fireatlas.main import app
from fireatlas.places import country_numbers
from fireatlas.states import layout, outlines

INDIA = Area("IND")
YEAR = (date(2020, 1, 1), date(2020, 12, 31))


def test_every_country_with_states_can_be_laid_out():
    codes = list(countries())
    assert len(outlines("IND")) == 36 and sum(bool(outlines(code)) for code in codes) >= 240
    rng = np.random.default_rng(5)
    lon, lat = rng.uniform(-180, 180, 200_000), rng.uniform(-56, 72, 200_000)
    number = country_numbers(lon, lat)
    for code in ("IND", "USA", "RUS", "BRA", "AUS", "FJI", "COD"):
        here = number == codes.index(code) + 1
        found = layout(code).at(lon[here], lat[here])
        assert (found != 255).all(), code                       # no place of the country is without a state
        assert len(np.unique(layout(code).numbers)) >= len(outlines(code)) * 0.95


def test_known_places_are_in_the_right_state():
    for lon, lat, state in ((75.86, 30.90, "Punjab"), (88.36, 22.57, "West Bengal"), (77.21, 28.61, "Delhi"), (76.78, 30.74, "Chandigarh"), (92.72, 11.67, "Andaman and Nicobar")):
        assert layout("IND").names[int(layout("IND").at(np.array([lon]), np.array([lat]))[0])] == state


def test_the_states_make_up_the_country(world):
    db = world[0]
    whole, parts, cells = count_detections(db, INDIA, *YEAR, "ALL"), 0, []
    for state in outlines("IND"):
        area = Area("IND", state=state)
        parts += count_detections(db, area, *YEAR, "ALL")
        cells += grid(db, area, *YEAR)
    assert parts == whole
    assert sum(cell["harmonized"] for cell in cells) == pytest.approx(sum(cell["harmonized"] for cell in grid(db, INDIA, *YEAR)), rel=1e-4)
    assert len({(cell["west"], cell["south"]) for cell in cells}) == len(cells)


def test_one_day_in_detail(world):
    db, day = world[0], date(2020, 11, 5)
    detail = day_detail(db, INDIA, day)
    assert detail["available"] and detail["places"][0]["name"] in {"Punjab", "Haryana"}
    assert sum(place["share"] for place in detail["places"]) == pytest.approx(100, abs=0.2)
    assert sum(detail["hours"]) == count_detections(db, INDIA, day, day, "ALL") > 0
    assert all(cell["place"] < len(detail["places"]) for cell in detail["cells"])
    only = day_detail(db, Area("IND", state="Punjab"), day)
    assert [place["name"] for place in only["places"]] == ["Punjab"] and sum(only["hours"]) < sum(detail["hours"])
    assert only["strongest"]["frp_mw"] <= detail["strongest"]["frp_mw"]
    assert day_detail(db, Area(), day)["places"] == [{"name": "India", "share": 100.0}]
    assert not day_detail(db, INDIA, date(2026, 1, 1))["available"]


def test_each_satellite_by_itself(world):
    db = world[0]
    result = satellites(db, INDIA)
    assert [s["name"] for s in result["satellites"]] == ["Terra", "Aqua", "Suomi NPP", "NOAA-20"]
    assert sum(n for s in result["satellites"] for _, n in s["months"]) == count_detections(db, INDIA, None, None, "ALL")
    assert result["satellites"][3]["months"][0][0] == "2018-04" and 0.5 < result["aqua_per_terra"] < 2
    everywhere = satellites(db, Area())
    for one, all_of_it in zip(result["satellites"], everywhere["satellites"], strict=True):
        assert sum(n for _, n in all_of_it["months"]) == db.execute("SELECT sum(n) FROM day_count WHERE satellite = %s", (
            {"Terra": "T", "Aqua": "A", "Suomi NPP": "NPP", "NOAA-20": "N20"}[one["name"]],)).fetchone()[0] >= sum(n for _, n in one["months"])
        assert all_of_it["days"] >= one["days"] and [month for month, _ in all_of_it["months"]] == sorted(month for month, _ in all_of_it["months"])


def test_a_state_needs_its_country(world, monkeypatch):
    for values in ((None, None), ("IND", (70, 10, 80, 20))):
        with pytest.raises(AreaError):
            Area.parse(values[0], *(values[1] or (None,) * 4), None, "Punjab")
    with pytest.raises(AreaError, match="Atlantis"):
        Area.parse("IND", *(None,) * 5, "Atlantis")
    monkeypatch.setenv("DATABASE_URL", world[2])
    with TestClient(app) as client:
        assert len(client.get("/api/v1/shapes?region=IND").json()["states"]) == 36
        assert client.get("/api/v1/shapes?region=../..").status_code == 422
        for path in ("/series", "/days", "/seasons", "/compare", "/map/piece/near/12/25", "/map/brightest", "/map/months?year=2020", "/summary", "/day?day=2020-11-05"):
            answer = client.get(f"/api/v1{path}{'&' if '?' in path else '?'}region=IND&state=Punjab")
            assert answer.status_code == 200, (path, answer.text[:200])
        assert "Punjab" in client.get("/api/v1/summary?region=IND&state=Punjab").text
