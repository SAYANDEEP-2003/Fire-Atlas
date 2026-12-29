"""Every day and source is counted once, whatever is imported and in whatever order."""
from datetime import date

import pytest

from fireatlas.database import to_day
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections
from fireatlas.spots import STEPS, read

DAY = to_day(date(2026, 3, 1))


def fire(day=DAY, lat=20.0, satellite="T"):
    return Detection(day, satellite, 300, lat, 78.0, "80", 5.0, "D")


@pytest.fixture
def region(db):
    return ensure_region(db, "IND", "India", (68, 6, 98, 38))


def stored(db):
    """Every stored hot spot as (day, latitude), in order."""
    return sorted((int(day), round(lat / STEPS - 90, 5)) for part in read(db, 0, 10 ** 6)
                  for day, lat in zip(part.day, part.lat, strict=True))


def counts(db):
    """How many hot spots there are, after checking that the counts per day agree."""
    found = len(stored(db))
    assert db.execute("SELECT coalesce(sum(n), 0) FROM day_count").fetchone()[0] == found
    return found


def add(db, region, quality, fires, first=DAY, last=DAY, source="MODIS"):
    return store_detections(db, region, source, quality, first, last, fires, "file.csv", "0")


def test_standard_data_replaces_provisional_data(db, region):
    add(db, region, "near-real-time", [fire(lat=20.0), fire(lat=20.1)])
    add(db, region, "standard", [fire(lat=20.001), fire(lat=20.101)])  # the same fires, moved slightly
    assert counts(db) == 2
    assert db.execute("SELECT DISTINCT quality FROM coverage").fetchall()[0][0] == "standard"


def test_provisional_data_never_covers_standard_data(db, region):
    add(db, region, "standard", [fire()])
    add(db, region, "near-real-time", [fire(lat=21), fire(DAY + 1)], last=DAY + 1)
    assert stored(db) == [(DAY, 20.0), (DAY + 1, 20.0)]


def test_importing_twice_changes_nothing(db, region):
    for _ in range(2):
        add(db, region, "standard", [fire(), fire(lat=21)])
    assert counts(db) == 2


def test_sources_do_not_replace_each_other(db, region):
    add(db, region, "standard", [fire()])
    add(db, region, "standard", [fire(satellite="N20")], source="NOAA20")
    add(db, region, "standard", [fire(satellite="NPP")], source="SNPP")
    assert counts(db) == 3


def test_a_day_without_fires_is_known(db, region):
    add(db, region, "standard", [], last=DAY + 4)
    assert db.execute("SELECT count(*) FROM coverage").fetchone()[0] == 5


def test_a_failed_import_leaves_the_store_as_it_was(db, region):
    add(db, region, "standard", [fire()])

    def broken():
        yield fire(lat=25)
        raise RuntimeError("the connection broke")
    with pytest.raises(RuntimeError):
        add(db, region, "standard", broken())
    assert stored(db) == [(DAY, 20.0)]
    assert counts(db) == 1


def test_made_up_and_real_data_never_mix(db):
    demo = ensure_region(db, "IND", "India", (68, 6, 98, 38), synthetic=True)
    add(db, demo, "standard", [fire()])
    ensure_region(db, "BRA", "Brazil", (-74, -34, -34, 6))
    assert counts(db) == 0
    with pytest.raises(ValueError, match="Real data"):
        ensure_region(db, "IND", "India", (68, 6, 98, 38), synthetic=True)
