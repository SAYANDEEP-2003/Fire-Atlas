"""The accuracy per size of area, on the invented world where the right answer is known."""
import math

import pytest

from fireatlas import accuracy
from fireatlas.harmonization.scorecard import SIZES, chance_error, expected_error


def test_chance_error_is_the_mean_miss_of_a_poisson_count():
    for expected in (0.3, 1, 2.5, 7):
        chances = [math.exp(-expected) * expected ** n / math.factorial(n) for n in range(60)]
        assert abs(chance_error(expected) - sum(p * abs(n - expected) for n, p in enumerate(chances))) < 1e-9
    assert chance_error(0) == 0


def test_smaller_areas_are_less_certain(world):
    for facts in world[1]["sources"].values():
        for card in (facts["scorecard"]["left_out"], facts["scorecard"]["later_years"]):
            errors = [card[name]["fire_atlas_percent"] for name in ("country", *SIZES)]
            assert errors == sorted(errors)


def test_beats_the_simpler_methods_where_there_is_enough_to_count(world):
    for facts in world[1]["sources"].values():
        for row in (facts["scorecard"]["left_out"][name] for name in ("country", "2", "1")):
            assert row["fire_atlas_percent"] < row["single_ratio_percent"] < row["pixel_area_percent"]


def test_comes_close_to_what_chance_allows(world):
    """The invented detections are independent, so little more than chance should be left."""
    row = world[1]["sources"]["snpp"]["scorecard"]["left_out"]["2"]
    assert row["chance_percent"] < row["fire_atlas_percent"] < 1.5 * row["chance_percent"]


def test_later_years_are_not_used_for_their_own_factors(world):
    later = world[1]["sources"]["snpp"]["scorecard"]["later_years"]
    assert max(later["made_from"]) < min(later["tested_on"])


def test_an_area_gets_the_error_of_its_size(world):
    details = world[1]
    assert expected_error(details, None) < expected_error(details, 100) < expected_error(details, 16) < expected_error(details, 1)
    assert expected_error(None, 4) is None


def test_the_page_marks_made_up_data_and_is_never_saved_for_it(world, tmp_path):
    text = accuracy.accuracy_page(world[0])
    assert "For all places together the bias is" in text
    assert "Made-up demo data" in text and "0.25° square" in text
    with pytest.raises(ValueError, match="made up"):
        accuracy.write_page(world[0], tmp_path / "accuracy.md")
    assert not (tmp_path / "accuracy.md").exists()


def test_the_page_needs_data(db):
    with pytest.raises(ValueError, match="2018 to 2022"):
        accuracy.accuracy_page(db)
