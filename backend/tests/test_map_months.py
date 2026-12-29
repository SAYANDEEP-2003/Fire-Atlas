"""The months of a year on the map, and places that burn all year."""
from datetime import date

from fireatlas.analysis.maps import grid, year_grid
from fireatlas.areas import Area

PUNJAB = Area(None, (73, 28, 78, 33))


def test_the_months_add_up_to_the_map_of_the_year(world):
    cells = year_grid(world[0], PUNJAB, 2020)
    whole = grid(world[0], PUNJAB, date(2020, 1, 1), date(2020, 12, 31))
    assert len(cells) == len(whole)
    assert abs(sum(map(sum, (c["months"] for c in cells))) / sum(c["harmonized"] for c in whole) - 1) < 0.001
