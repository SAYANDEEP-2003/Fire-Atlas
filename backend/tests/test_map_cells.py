from datetime import date

import pytest

from fireatlas.analysis.maps import difference_grid, grid
from fireatlas.areas import Area

INDIA = Area("IND")


def test_a_place_outside_the_imported_countries_has_no_cells(world):
    assert grid(world[0], Area(bbox=(-60, -10, -55, -5)), date(2020, 1, 1), date(2020, 12, 31)) == []


def test_difference_map_agrees_with_the_grid(world):
    db, _, _ = world
    result = difference_grid(db, INDIA, 2023, 4)
    assert result["years"] == list(range(2016, 2023))
    now = sum(cell["harmonized"] for cell in grid(db, INDIA, date(2023, 4, 1), date(2023, 4, 30)))
    assert sum(cell["value"] for cell in result["cells"]) == pytest.approx(now, rel=0.001)
    assert difference_grid(db, INDIA, 2024, 3)["cells"] == []  # that month is not finished
