from fireatlas.analysis.climatology import compare_month, describe, quantile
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
