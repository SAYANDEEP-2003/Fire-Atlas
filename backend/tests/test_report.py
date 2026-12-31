"""The region report: its numbers are the numbers of the website, and it fits every kind of area."""
from datetime import date

import pytest

from fireatlas.analysis.series import time_series
from fireatlas.areas import Area
from fireatlas.report import Facts, NothingToTell, region_report
from fireatlas.report.facts import shifted


def test_the_same_day_of_another_year():
    assert shifted(date(2024, 2, 29), 1) == date(2023, 2, 28)
    assert shifted(date(2023, 2, 28), -1) == date(2024, 2, 29)     # the end of a month stays the end of the month
    assert shifted(date(2024, 11, 5), 3) == date(2021, 11, 5)


SPAN = date(2023, 3, 18), date(2024, 3, 17)


@pytest.fixture(scope="module")
def india(world):
    return Facts(world[0], Area("IND"), "India", *SPAN, True)


def test_the_report_says_the_same_as_the_website(world, india):
    series = time_series(world[0], Area("IND"), *SPAN, "month")["series"]
    assert india.modis == sum(row["modis"] for row in series) and india.viirs == sum(row["viirs"] for row in series)
    assert india.one == pytest.approx(sum(row["harmonized"] for row in series), abs=.1)
    assert sum(amount for _, amount in india.parts) == pytest.approx(india.one, rel=1e-3)
    assert sum(india.satellites.values()) == sum(india.night.values()) == india.modis + india.viirs
    assert india.strongest == sorted(india.strongest, reverse=True) and len(india.strongest) == 10


def test_a_whole_country_and_a_drawing_around_it_agree(world, india):
    """The country is read from sums by day, and the drawing hot spot by hot spot."""
    around = Facts(world[0], Area("IND", None, ((60., 0.), (100., 0.), (100., 40.), (60., 40.))), "Drawn area", *SPAN, True)
    assert around.satellites == india.satellites and around.night == {key: n for key, n in india.night.items() if n}
    assert around.heat_months == pytest.approx(india.heat_months)
    assert [row[0] for row in around.strongest] == [row[0] for row in india.strongest]


def test_a_report_never_covers_more_than_a_year(world):
    long = Facts(world[0], Area("IND"), "India", date(2016, 1, 1), date(2024, 3, 17), True)
    assert (long.start, long.end) == (date(2023, 3, 18), date(2024, 3, 17))
    assert Facts(world[0], Area("IND"), "India", None, None, True).start == long.start


def test_every_kind_of_area_becomes_a_pdf(world, india):
    state = india.parts[0][0]
    for facts in (india, Facts(world[0], Area("IND", state=state), f"{state}, India", *SPAN, True),
                  Facts(world[0], Area("IND", (72., 18., 86., 32.)), "Selected rectangle", date(2024, 1, 1), date(2024, 1, 31), True)):
        pdf = region_report(facts)
        assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF") and pdf.count(b"/Type /Page\n") >= 8


def test_a_place_without_fire_has_nothing_to_tell(world):
    with pytest.raises(NothingToTell):
        Facts(world[0], Area("IND", (60., 0., 61., 1.)), "Selected rectangle", *SPAN, True)


def test_the_report_warns_where_fires_may_have_burned_after_viirs_had_passed(world):
    from fireatlas.analysis.summary import summary_lines
    facts = Facts(world[0], Area("IND"), "India", *SPAN, True)
    plain = region_report(facts)
    facts.modis = 9 * int(facts.one)
    assert len(region_report(facts)) > len(plain)
    month = {"period_start": "2026-11-01", "modis": 5444, "viirs": 2600, "harmonized": 777.0, "frp_sum_mw": 0, "frp_observation_count": 0}
    compared = {"available": True, "difference_percent": -86.0, "month": 11, "year": 2026, "complete": True, "baseline": {"n": 25}, "level": "record_low", "label": "Lowest on record"}
    said = [" ".join(summary_lines("Punjab", None, None, [month], {**compared, "later_fires": late}, None, False)) for late in (None, {"modis": 5444, "times": 7.0})]
    near = " ".join(summary_lines("Punjab", None, None, [month], {**compared, "difference_percent": -25.0, "level": "normal", "label": "Near normal"}, None, False))
    assert "The last month of these dates, November 2026" in near and "middle half" in near
    assert "5,444 hot spots in November 2026" not in said[0] and "5,444 hot spots in November 2026" in said[1]
