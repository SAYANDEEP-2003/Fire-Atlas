"""The map asks for pieces of the globe. Together they must hold everything once."""
from datetime import date

import h3
import pytest

from fireatlas.analysis import view
from fireatlas.analysis.maps import count_detections, grid
from fireatlas.areas import Area, AreaError
from fireatlas.database import to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections

WHOLE, INDIA = Area(), Area("IND")
YEAR = (date(2020, 1, 1), date(2020, 12, 31))


def around(level, places):
    """The pieces that hold some places, and their neighbours."""
    size = view.DEGREES[level]
    middle = {(min(179.9, lat + 90) // size, min(359.9, lon + 180) // size) for lon, lat in places}
    return sorted({(int(row + a), int(column + b) % (360 // size)) for row, column in middle for a in (-1, 0, 1) for b in (-1, 0, 1)
                   if 0 <= row + a < 180 // size} | {(row, column) for row in {row for row, _ in middle} & {0, 180 // size - 1}
                                                      for column in range(360 // size) if level == "near"})


def all_rows(db, level, dates=YEAR, places=((70, 10), (80, 20), (80, 30), (90, 10), (95, 25)), area=WHOLE):
    rows = []
    for row, column in around(level, places):
        rows += view.LEVELS[level](db, area, *dates, row, column)["rows"]
    return rows


@pytest.fixture(scope="module")
def scattered(new_database):
    """A few fires on lines between pieces, near the poles and beside the 180 degree line."""
    from fireatlas.database import connect
    db = connect(new_database())
    region = ensure_region(db, "RUS", "Russia", (-180, -90, 180, 90))
    places = [(0, 0), (30, 30), (29.99999, 29.99999), (-180, 65.1), (179.99999, 65.1), (180, 65.1), (100.0, -30.0), (12.3, 89.9), (45.6, -89.9),
              (-179.8, 70), (10, 10), (10, 9.99999), (2.0, 48.0), (1.99999, 48.0)]
    day = to_day(date(2020, 5, 4))
    store_detections(db, region, "MODIS", "standard", day - 3, day + 27,
                     [Detection(day, "T", 600, lat, lon, "80", 1.0, "D") for lon, lat in places], "x", "0")
    build(db)
    yield db, places
    db.close()


@pytest.mark.parametrize("level", ["far", "near", "spots"])
def test_every_fire_is_in_exactly_one_piece(scattered, level):
    db, places = scattered
    count = len(places)
    rows = all_rows(db, level, (date(2020, 5, 1), date(2020, 5, 31)), places)
    assert len(rows) == count if level == "spots" else sum(row[2 if level == "far" else 1] for row in rows) == pytest.approx(count)


def test_the_pieces_add_up_to_the_grid(world):
    db = world[0]
    cells = grid(db, INDIA, *YEAR)
    for level, first in (("far", 2), ("near", 1)):
        rows = all_rows(db, level)
        for index, name in enumerate(("modis", "viirs", "harmonized"), first):
            assert sum(row[index] for row in rows) == pytest.approx(sum(cell[name] for cell in cells), rel=0.002)


def test_a_piece_holds_only_its_own_ground(world):
    west, south, east, north = view.piece("near", 11, 25)
    rows = view.near(world[0], INDIA, *YEAR, 11, 25)["rows"]
    assert rows and len({row[0] for row in rows}) == len(rows)
    assert all(west <= lon < east and south <= lat < north and h3.get_resolution(row[0]) == 4
               for row in rows for lat, lon in [h3.cell_to_latlng(row[0])])
    assert view.near(world[0], INDIA, *YEAR, 5, 2)["rows"] == []


def test_a_full_piece_is_thinned_and_says_so(world, monkeypatch):
    monkeypatch.setattr(view, "MOST_SPOTS", 100)
    answer = view.spots(world[0], INDIA, *YEAR, 60, 127)            # the busiest part of the invented world
    assert 20 < len(answer["rows"]) <= 200 < answer["shown_of"]
    assert answer["shown_of"] == count_detections(world[0], Area(None, (74, 30, 75.999995, 31.999995)), *YEAR, "ALL")


def test_all_pieces_share_one_set_of_colours(world):
    top = view.brightest(world[0], INDIA, *YEAR)
    values = sorted(row[4] for row in all_rows(world[0], "far"))
    assert values[-1] >= top["harmonized"]["far"] > values[len(values) // 2]
    assert top["viirs"]["far"] > top["modis"]["far"] > top["modis"]["near"] > 0


def test_there_are_no_pieces_outside_the_world(world):
    for level, row, column in (("far", 6, 0), ("near", 0, 36), ("spots", 90, 0)):
        with pytest.raises(AreaError):
            view.piece(level, row, column)



def test_a_period_is_split_without_gaps():
    """Years, months and days together must cover each day of a period once."""
    from fireatlas.analysis.maps import _split
    from fireatlas.database import from_day
    for first, last in ((date(2019, 12, 31), date(2023, 1, 1)), (date(2020, 1, 1), date(2020, 12, 31)), (date(2020, 2, 1), date(2022, 11, 30)),
                        (date(2020, 3, 5), date(2020, 3, 9)), (date(2020, 1, 31), date(2020, 3, 1)), (date(2018, 12, 1), date(2020, 1, 31))):
        years, months, days = _split(first, last)
        covered = [day for a, b in days for day in range(a, b + 1)]
        every = range(to_day(first), to_day(last) + 1)
        for day in every:
            moment = from_day(day)
            covered += [day] * (bool(years) and years[0] <= moment.year <= years[1])
            covered += [day] * sum(a <= moment.year * 12 + moment.month - 1 <= b for a, b in months)
        assert sorted(covered) == list(every), (first, last)
