"""Is a difference larger than the error of the scale?"""
from fireatlas.analysis.climatology import beyond_error, compare_month
from fireatlas.areas import Area

FACTORY = Area(None, (83.5, 21, 85.5, 23))


def test_a_small_difference_is_not_called_clear():
    assert beyond_error(105, 100, 5)["clear"] is False
    assert beyond_error(130, 100, 5)["clear"] is True and beyond_error(70, 100, 5)["clear"] is True
    assert beyond_error(130, 100, None)["clear"] is None


def test_a_small_area_needs_a_larger_difference(world):
    whole, small = compare_month(world[0], Area("IND"), 2023, 4), compare_month(world[0], FACTORY, 2023, 4)
    assert whole["conversion_error_percent"] < small["conversion_error_percent"]
