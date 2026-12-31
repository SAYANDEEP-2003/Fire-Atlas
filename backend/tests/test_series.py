"""Counts over time, and whether they stay on one scale when the satellites change."""
from datetime import date

import pytest

from fireatlas.analysis.series import daily_counts, time_series
from fireatlas.areas import Area, region_ids
from fireatlas.database import to_day
from fireatlas.demo import true_monthly_rate
from fireatlas.harmonization.model import build
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections

INDIA = Area("IND")


def test_unknown_days_are_left_out_and_quiet_days_are_zero(db):
    region = ensure_region(db, "IND", "India", (68, 6, 98, 38))
    first = to_day(date(2010, 5, 3))
    store_detections(db, region, "MODIS", "standard", first, first + 2,
                     [Detection(first, "T", 300, 20, 78, "80", 1.0, "D")], "x", "0")
    build(db)
    days = time_series(db, INDIA, period="day")["series"]
    assert [(row["period_start"], row["modis"], row["viirs"]) for row in days] == [
        ("2010-05-03", 1, None), ("2010-05-04", 0, None), ("2010-05-05", 0, None)]
    month = time_series(db, INDIA, period="month")["series"][0]
    assert month["covered_days"] == 3 and month["complete"] is False


def test_periods_add_up_the_same(world):
    db, _, _ = world
    totals = [sum(row["harmonized"] for row in time_series(db, INDIA, period=period)["series"])
              for period in ("day", "month", "year")]
    assert max(totals) - min(totals) < 1 + 0.005 * 3000  # daily values are rounded


def test_a_place_outside_the_imported_countries_is_unknown(world):
    assert time_series(world[0], Area(bbox=(-60, -10, -55, -5)))["data_available"] is False


def test_a_new_satellite_does_not_look_like_more_fire(world):
    db, _, _ = world
    years = {row["period_start"][:4]: row for row in time_series(db, INDIA, period="year")["series"]}

    def per_real_fire(year):  # how the record compares with the invented truth
        return years[str(year)]["harmonized"] / sum(true_monthly_rate(year, month, 5000) for month in range(1, 13))
    for year in (2019, 2022, 2023):
        assert per_real_fire(year) == pytest.approx(per_real_fire(2017), rel=0.12)
    assert years["2019"]["total"] > 1.6 * years["2017"]["total"]  # simply added up, NOAA-20 looks like more fire


def test_viirs_alone_is_not_converted_by_guesswork(db):
    region = ensure_region(db, "IND", "India", (68, 6, 98, 38))
    day = to_day(date(2024, 1, 1))
    store_detections(db, region, "NOAA20", "standard", day, day + 9,
                     [Detection(day, "N20", 500, 20, 78, "n", 1.0, "D")], "x", "0")
    assert build(db)["calibrated"] is False
    row = time_series(db, INDIA)["series"][0]
    assert row["viirs"] == 1 and row["harmonized"] is None and row["modis"] is None


def test_the_whole_world_is_all_countries_together(db):
    for code, days in (("AAA", {8000: 2, 8001: 3}), ("BBB", {8001: 5, 8003: 7})):
        ensure_region(db, code, code, (0, 0, 1, 1))
        db.execute("INSERT INTO merged_total SELECT id, d, n, n, n, 0, 0 FROM region, unnest(%s::int[], %s::int[]) AS t(d, n) WHERE code = %s", (list(days), list(days.values()), code))
    everything = daily_counts(db, Area(), region_ids(db, Area()))
    assert {day: row[2] for day, row in everything.items()} == {8000: 2, 8001: 8, 8003: 7}
    one = Area(region="BBB")
    assert {day: row[2] for day, row in daily_counts(db, one, region_ids(db, one)).items()} == {8001: 5, 8003: 7}
    assert set(daily_counts(db, Area(), region_ids(db, Area()), 8001, 8002)) == {8001}
