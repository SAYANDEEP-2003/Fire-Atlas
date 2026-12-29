"""A satellite that was switched off must not count as a satellite that saw no fire."""
from datetime import date

import numpy as np
import pytest

from fireatlas import demo
from fireatlas.database import connect, to_day
from fireatlas.harmonization.model import build
from fireatlas.harmonization.seen import read_seen
from fireatlas.harmonization.silence import silent_days

FIRST, LAST = to_day(date(2021, 3, 1)), to_day(date(2021, 3, 14))
MARCH = "SELECT sum(harmonized) FROM merged_total WHERE day BETWEEN %s AND %s"


@pytest.fixture(scope="module")
def paused(new_database):
    """The invented world, with two busy weeks of one satellite taken away."""
    db = connect(new_database())
    demo.fill(db, first=date(2018, 1, 1), last=date(2022, 12, 31), yearly=6000)
    before = db.execute(MARCH, (FIRST, LAST)).fetchone()[0]
    for table in ("viirs_spots", "day_count"):
        db.execute(f"DELETE FROM {table} WHERE satellite = 'NPP' AND day BETWEEN %s AND %s", (FIRST, LAST))
    yield db, before, build(db)
    db.close()


def test_finds_the_pause_and_nothing_else(paused):
    spans = silent_days(paused[0])
    assert list(spans) == [(1, "NPP")]
    (first, last), = spans[(1, "NPP")]
    assert FIRST <= first <= FIRST + 2 and LAST - 2 <= last <= LAST


def test_the_pause_does_not_lower_the_count(paused):
    db, before, details = paused
    assert details["silent_days"] == {"Suomi NPP": pytest.approx(14, abs=3)}
    assert db.execute(MARCH, (FIRST, LAST)).fetchone()[0] == pytest.approx(before, rel=0.06)


def test_without_other_satellites_nothing_is_claimed(db):
    demo.fill(db, first=date(2005, 1, 1), last=date(2006, 12, 31))
    for table in ("modis_spots", "day_count"):
        db.execute(f"DELETE FROM {table} WHERE day BETWEEN %s AND %s", (to_day(date(2005, 3, 1)), to_day(date(2005, 3, 9))))
    assert silent_days(db) == {}
    assert build(db)["silent_days"] == {}


def test_a_complete_record_has_no_silent_days(world):
    assert world[1]["silent_days"] == {}


def test_the_end_of_suomi_npp_leaves_no_step(db):
    """After 1 November 2026 NOAA-20 leads alone, and the count goes on at the same level."""
    demo.fill(db, first=date(2020, 1, 1), last=date(2026, 11, 30), yearly=12000)
    weeks = [db.execute(MARCH, (to_day(first), to_day(first) + 13)).fetchone()[0] for first in (date(2026, 10, 19), date(2026, 11, 2))]
    truth = [sum(row[0] for row in db.execute("""SELECT sum(n) FROM day_count WHERE satellite IN ('T', 'A') AND day BETWEEN %s AND %s""",
                                              (to_day(first), to_day(first) + 13))) for first in (date(2026, 10, 19), date(2026, 11, 2))]
    assert weeks[1] / weeks[0] == pytest.approx(truth[1] / truth[0], rel=0.12)
    seen = read_seen(db)
    assert seen.first + int(np.flatnonzero((seen.flags & 2).any(axis=0))[-1]) == to_day(date(2026, 11, 1))
