from fireatlas.analysis.climatology import compare_month, describe, later_fires, quantile
from fireatlas.analysis.maps import difference_grid
from fireatlas.analysis.series import time_series
from fireatlas.areas import Area

INDIA = Area("IND")


def test_running_month_is_compared_with_the_same_days(world):
    db, _, _ = world
    result = compare_month(db, INDIA)
    assert (result["year"], result["month"], result["through_day"], result["complete"]) == (2024, 3, 17, False)
    march = {row["period_start"][:4]: row["harmonized"] for row in
             time_series(db, INDIA, period="month")["series"] if row["period_start"][5:7] == "03"}
    for item in result["history"]:
        assert item["value"] < march[str(item["year"])]  # 17 days, not the whole month
    assert result["baseline"]["n"] == 8


def test_nothing_is_called_usual_with_fewer_than_five_years(world):
    short = compare_month(world[0], INDIA, first_year=2021)
    assert (len(short["history"]), short["baseline"], short["level"]) == (3, None, "unknown")
    assert all("median" not in row for row in short["months"]) and all(row["median"] is None for row in short["running"])


def test_words_match_the_numbers():
    history = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert describe(55, history)["level"] == "normal"
    assert describe(101, history)["level"] == "record_high"
    assert describe(5, history)["level"] == "record_low"
    assert describe(85, history)["level"] == "above"
    assert describe(55, history[:4])["level"] == "unknown"
    assert describe(5, [0] * 6)["difference_percent"] is None
    assert quantile([1, 2, 3, 4], 0.5) == 2.5


def test_a_place_outside_the_imported_countries_has_no_usual_month(world):
    assert compare_month(world[0], Area(bbox=(-60, -10, -55, -5)))["available"] is False


def test_a_past_month_is_compared_with_the_later_years_too(world):
    """Otherwise 2018 could be called the highest on record although 2021 had more."""
    past = compare_month(world[0], INDIA, 2018, 3)
    assert [item["year"] for item in past["history"]] == [2016, 2017, 2019, 2020, 2021, 2022, 2023]
    assert past["years_below"] == sum(item["value"] < past["value"] for item in past["history"])
    narrow = compare_month(world[0], INDIA, 2021, 3, last_year=2020)
    assert [item["year"] for item in narrow["history"]] == [2016, 2017, 2018, 2019, 2020]
    grid = difference_grid(world[0], INDIA, 2017, 3)
    assert 2023 in grid["years"] and 2017 not in grid["years"] and grid["cells"]


def test_modis_far_above_the_scale_is_told_after_2022_only():
    assert later_fires(2026, 5444, 777) == {"modis": 5444, "times": 7.0}
    assert later_fires(2026, 60, 0) == {"modis": 60, "times": None}
    for year, modis, one in ((2022, 5444, 777), (2026, 49, 1), (2026, 5444, 2800), (2026, None, 5), (2026, 60, None)):
        assert later_fires(year, modis, one) is None


def test_the_series_says_how_far_the_scale_can_be_trusted(world):
    whole = time_series(world[0], INDIA, period="year")["scale_error_percent"]
    small = time_series(world[0], Area(bbox=(75, 30, 76, 31)), period="year")["scale_error_percent"]
    assert 0 < whole < small
