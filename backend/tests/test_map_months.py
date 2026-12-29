"""The months of a year on the map, and places that burn all year."""
from datetime import date

from fireatlas.analysis.maps import grid, steady_cells, year_grid
from fireatlas.areas import Area

FACTORY = Area(None, (83.5, 21, 85.5, 23))   # the invented place that burns all year
PUNJAB = Area(None, (73, 28, 78, 33))


def test_the_months_add_up_to_the_map_of_the_year(world):
    cells = year_grid(world[0], PUNJAB, 2020)
    whole = grid(world[0], PUNJAB, date(2020, 1, 1), date(2020, 12, 31))
    assert len(cells) == len(whole)
    assert abs(sum(map(sum, (c["months"] for c in cells))) / sum(c["harmonized"] for c in whole) - 1) < 0.001


def test_a_place_that_burns_all_year_is_steady_and_fields_are_not(world):
    assert steady_cells(world[0], PUNJAB)["cells"] == []
    result = steady_cells(world[0], FACTORY)
    assert result["cells"] and result["share"] > 0.3


def test_nothing_is_said_about_steady_places_without_enough_years(db):
    assert steady_cells(db, Area()) == {"years": [], "cells": [], "share": None}
