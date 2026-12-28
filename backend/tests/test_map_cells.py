from datetime import date

import pytest

from fireatlas.analysis.maps import count_detections, detections, difference_grid, grid
from fireatlas.analysis.series import time_series
from fireatlas.areas import Area

INDIA = Area("IND")


def test_map_cells_hold_every_detection(world):
    db, _, _ = world
    for first, last in ((date(2020, 1, 1), date(2020, 12, 31)), (date(2020, 3, 5), date(2020, 4, 9))):
        cells = grid(db, INDIA, first, last)
        assert sum(c["modis"] + c["viirs"] for c in cells) == count_detections(db, INDIA, first, last, "ALL")


def test_a_place_outside_the_imported_countries_has_no_cells(world):
    assert grid(world[0], Area(bbox=(-60, -10, -55, -5)), date(2020, 1, 1), date(2020, 12, 31)) == []


def test_difference_map_agrees_with_the_grid(world):
    db, _, _ = world
    result = difference_grid(db, INDIA, 2023, 4)
    assert result["years"] == list(range(2016, 2023))
    now = sum(cell["harmonized"] for cell in grid(db, INDIA, date(2023, 4, 1), date(2023, 4, 30)))
    assert sum(cell["value"] for cell in result["cells"]) == pytest.approx(now, rel=0.001)
    assert difference_grid(db, INDIA, 2024, 3)["cells"] == []  # that month is not finished


def test_drawn_area_is_a_polygon_and_not_its_box(world):
    db, _, _ = world
    box = Area(bbox=(73.0, 28.0, 78.0, 33.0))
    triangle = Area(polygon=((73.0, 28.0), (78.0, 28.0), (75.5, 33.0)))
    first, last = date(2020, 11, 1), date(2020, 11, 30)
    inside, whole = (count_detections(db, area, first, last, "ALL") for area in (triangle, box))
    assert 0 < inside < whole
    assert all(triangle.contains(row["longitude"], row["latitude"]) for row in detections(db, triangle, first, last))


def test_a_thinned_list_still_covers_the_whole_period(world):
    db, _, _ = world
    first, last = date(2020, 1, 1), date(2020, 12, 31)
    total = count_detections(db, INDIA, first, last, "ALL")
    sample = list(detections(db, INDIA, first, last, every=10))
    assert total / 10 * 0.8 < len(sample) < total / 10 * 1.2
    assert len({row["acq_datetime"][:7] for row in sample}) >= 11


def test_after_2022_viirs_leads(world):
    db, _, _ = world
    weights = {row["satellite"]: row["modis_equivalent"] for row in
               detections(db, INDIA, date(2023, 4, 1), date(2023, 4, 30))}
    assert weights["Terra"] == weights["Aqua"] == 0 < weights["NOAA-20"]


def test_single_detections_add_up_to_the_record(world):
    db, _, _ = world
    first, last = date(2021, 1, 1), date(2021, 12, 31)
    single = sum(row["modis_equivalent"] for row in detections(db, INDIA, first, last))
    total = sum(row["harmonized"] for row in time_series(db, INDIA, first, last)["series"])
    assert abs(single - total) / total < 0.001
