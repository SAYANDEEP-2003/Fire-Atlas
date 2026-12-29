"""Fire seasons, on simple records and on the invented world, whose peaks are known."""
from datetime import date

from fireatlas.analysis.seasons import YEAR, _one_year, _position, fire_seasons, season_dates
from fireatlas.areas import Area
from fireatlas.database import to_day

PUNJAB = Area(None, (73, 28, 78, 33))


def curve(*runs):
    """A year in which only the given dates burn, evenly."""
    dates = {(first + i) % YEAR for first, length in runs for i in range(length)}
    return [1 / len(dates) if i in dates else 0.0 for i in range(YEAR)]


def test_two_seasons_stay_two_and_a_short_pause_does_not_split_one():
    assert [(s, n) for s, n, _ in season_dates(curve((100, 40), (280, 60)))] == [(280, 60), (100, 40)]
    assert [(s, n) for s, n, _ in season_dates(curve((100, 30), (140, 30)))] == [(100, 70)]


def test_a_season_can_cross_the_new_year():
    (first, length, share), = season_dates(curve((340, 60)))
    assert (first, length) == (340, 60) and abs(share - 1) < 1e-9


def test_even_burning_has_no_season():
    assert season_dates([1 / YEAR] * YEAR) == []


def test_leap_days_count_with_the_28th():
    assert _position(date(2024, 2, 29)) == _position(date(2024, 2, 28)) and _position(date(2024, 3, 1)) == 59


def test_a_year_starts_at_ten_and_ends_at_ninety_percent():
    first = to_day(date(2020, 1, 1))
    found = _one_year({first + i: 1.0 for i in range(20, 120)}, set(range(first, first + 200)), first, first + 150)
    assert found["start"] == first + 29 and found["end"] == first + 109
    assert _one_year({}, set(range(first, first + 200)), first, first + 150) is None
    assert _one_year({first: 100.0}, {first}, first, first + 10) is None  # an unknown day is not a quiet day


def test_finds_the_invented_seasons_of_the_north_west(world):
    result = fire_seasons(world[0], PUNJAB)
    autumn, spring = result["seasons"]
    assert autumn["peak"]["usual"].startswith("11") and spring["peak"]["usual"].startswith("05")
    assert autumn["share"] > spring["share"]
    for season in result["seasons"]:
        assert all(row["start"] < row["peak"] < row["end"] for row in season["years"])
        assert len(season["years"]) >= 7


def test_an_empty_store_has_no_season(db):
    assert fire_seasons(db, Area())["available"] is False
