"""The day-by-day record."""
from datetime import date

from fireatlas.analysis.days import day_record
from fireatlas.analysis.series import time_series
from fireatlas.areas import Area
from fireatlas.database import to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections


def test_has_one_value_and_one_letter_per_day(world):
    result = day_record(world[0], Area("IND"))
    length = to_day(date.fromisoformat(result["last"])) - to_day(date.fromisoformat(result["first"])) + 1
    assert len(result["values"]) == len(result["usual"]) == len(result["seen"]) == length
    assert result["seen"][0] == "B" and set(result["seen"]) <= set("MVB-")
    per_year = time_series(world[0], Area("IND"), period="year")["series"]
    assert abs(sum(result["values"]) / sum(row["harmonized"] for row in per_year) - 1) < 0.001


def test_a_busy_year_stands_above_the_others(db):
    region = ensure_region(db, "IND", "India", (68, 6, 98, 38))
    fires = [Detection(to_day(date(year, 5, day)), "T", 300 + i, 20.1, 78.1, "80", 1.0, "D")
             for year in range(2010, 2017) for day in range(1, 31) for i in range(9 if year == 2013 else 2)]
    first, last = to_day(date(2010, 1, 1)), to_day(date(2016, 12, 31))
    store_detections(db, region, "MODIS", "standard", first, last, fires, "x", "0")
    build(db)
    result = day_record(db, Area("IND"))
    at = lambda year, month, day: result["usual"][to_day(date(year, month, day)) - first]  # noqa: E731
    assert result["measure"] == "modis"  # one sensor alone is not on the common scale
    assert at(2013, 5, 15) == 100 and at(2012, 5, 15) < 50
    assert at(2013, 9, 1) == 50      # nothing burns in September in any year
    assert at(2010, 1, 1) is None    # the days before it are unknown


def test_an_unknown_day_is_not_a_zero(db):
    region = ensure_region(db, "IND", "India", (68, 6, 98, 38))
    for first, last in ((date(2010, 1, 1), date(2010, 1, 10)), (date(2010, 1, 12), date(2010, 1, 20))):
        store_detections(db, region, "MODIS", "standard", to_day(first), to_day(last), [], "x", "0")
    build(db)
    result = day_record(db, Area("IND"))
    assert result["values"][10] is None and result["seen"][10] == "-" and result["values"][9] == 0
