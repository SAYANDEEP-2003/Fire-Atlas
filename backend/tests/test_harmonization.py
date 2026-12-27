"""The invented world has known ratios between its satellites, so the right answer is known."""
from datetime import date

from fireatlas.database import to_day
from fireatlas.harmonization.model import Factors, build
from fireatlas.harmonization.validation import scores
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections


def test_finds_how_much_more_viirs_reports(world):
    _, details, _ = world
    assert details["calibrated"]
    assert 3.6 < details["sources"]["snpp"]["viirs_per_modis"] < 4.7
    assert details["sources"]["noaa20"]["viirs_per_modis"] > details["sources"]["snpp"]["viirs_per_modis"]


def test_predicts_years_it_has_not_seen(world):
    _, details, _ = world
    for facts in details["sources"].values():
        monthly = facts["validation"]["monthly"]
        assert abs(monthly["fire_atlas"]["bias_percent"]) < 3
        assert monthly["fire_atlas"]["typical_error_percent"] < 7
        assert monthly["fire_atlas"]["typical_error_percent"] < monthly["single_ratio"]["typical_error_percent"]
        assert monthly["no_conversion"]["bias_percent"] > 200


def test_few_detections_lean_on_the_average():
    stats = {2020: {(1, 3, "D"): (2500, 10000), (2, 3, "D"): (0, 2)}}
    factors = Factors(stats)
    assert abs(factors(1, 3, "D") - 0.25) < 0.01
    assert 0.2 < factors(2, 3, "D") < 0.25  # two detections are no reason to say "never"
    assert abs(factors(9, 7, "N") - 0.25) < 0.01  # an unseen place gets the overall ratio


def test_terra_alone_is_scaled_up(db):
    region = ensure_region(db, "IND", "India", (68, 6, 98, 38))
    fires = []
    for year in (2001, 2003, 2004, 2005):
        for offset in range(0, 360, 2):
            day = to_day(date(year, 1, 1)) + offset
            fires.append(Detection(day, "T", 300, 20.1, 78.1, "80", 1.0, "D"))
            if year > 2002:
                fires += [Detection(day, "A", 500 + i, 20.1, 78.1, "80", 1.0, "D") for i in range(2)]
    store_detections(db, region, "MODIS", "standard", to_day(date(2001, 1, 1)), to_day(date(2005, 12, 31)), fires, "x", "0")
    assert build(db)["terra_only_scaled"]
    years = {row[0]: row[1:] for row in db.execute("""SELECT c.year, sum(m.modis), sum(m.harmonized)
             FROM merged_total m JOIN calendar c ON c.day = m.day GROUP BY 1""").fetchall()}
    assert years[2001][0] == 180
    assert abs(years[2001][1] / years[2004][1] - 1) < 0.02


def test_scores_of_a_perfect_estimate():
    result = scores([(10, 10), (20, 20), (30, 30)])
    assert result["bias_percent"] == 0 and result["typical_error_percent"] == 0
    assert abs(result["kge"] - 1) < 1e-9 and scores([(0, 1), (0, 2)]) is None
