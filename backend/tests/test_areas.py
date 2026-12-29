import pytest

from fireatlas.areas import Area, AreaError, find_country
from fireatlas.database import cell_bounds, cell_of


def test_cells_and_their_corners():
    assert cell_bounds(cell_of(20.1, 78.3)) == (78.25, 20.0, 78.5, 20.25)
    assert cell_bounds(cell_of(-0.01, -0.01)) == (-0.25, -0.25, 0.0, 0.0)
    assert cell_of(90, 180) == 720 * 1440 - 1


def test_areas_are_checked():
    assert find_country("united states")["code"] == "USA"
    with pytest.raises(AreaError):
        find_country("Atlantis")
    for wrong in ((None, 1, None, None, None, None), (None, 5, 0, 5, 1, None), (None, None, None, None, None, "1,2;3,4"),
                  (None, None, None, None, None, "a,b;c,d;e,f")):
        with pytest.raises(AreaError):
            Area.parse(*wrong)
    assert len(Area(bbox=(78.01, 20.01, 78.02, 20.02)).cells()) == 1  # smaller than a cell
