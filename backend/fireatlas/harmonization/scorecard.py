"""How far can the common scale be trusted for an area of this size?

A country's monthly total hides errors that a small area shows, so one figure
for a whole country says little about a district. Here the test of
``validation`` is repeated for squares of 2, 1, 0.5 and 0.25 degrees, with two
kinds of years that the factors have not seen:

- left out: each year in turn is worked out with factors from the other years;
- later years: the factors come from the first years only and are then left
  alone, which is what happens when the record goes on after MODIS has ended.

Two simpler methods are scored beside it: one ratio for everything, and the
ratio of the two pixel areas (1 km against 375 m), which needs no data at all.

Part of every error is luck. Even a perfect scale could not say exactly how
many detections MODIS reports in a small square, because small counts scatter.
``chance_percent`` is the error that a perfect scale would still have if
detections were independent. Fires come in clusters, so the real floor is higher.
"""
from __future__ import annotations

import math

import numpy as np

from fireatlas.database import COLUMNS, Store
from fireatlas.harmonization.merging import read_shared
from fireatlas.harmonization.model import Factors, Stats
from fireatlas.harmonization.scale import zone_of

SIZES = {"2": 8, "1": 4, "0.5": 2, "0.25": 1}      # degrees -> cells along one side
PIXEL_AREA = (0.375 / 1.0) ** 2                    # one 375 m pixel is this share of a 1 km pixel
METHODS = ("fire_atlas", "single_ratio", "pixel_area")


def chance_error(expected: float) -> float:
    """The mean distance between a Poisson count and its expected value."""
    if expected <= 0:
        return 0.0
    whole = math.floor(expected)
    return 2 * math.exp((whole + 1) * math.log(expected) - expected - math.lgamma(whole + 1))


class Tally:
    """Errors added up for one size of area."""

    def __init__(self) -> None:
        self.observed = self.chance = 0.0
        self.errors = dict.fromkeys(METHODS, 0.0)
        self.areas = 0

    def add(self, observed: np.ndarray, estimates: list[np.ndarray]) -> None:
        self.observed += float(observed.sum())
        expected, times = np.unique(np.round(estimates[0], 3), return_counts=True)
        self.chance += sum(chance_error(value) * n for value, n in zip(expected.tolist(), times.tolist(), strict=True))
        self.areas += len(observed)
        for method, estimate in zip(METHODS, estimates, strict=True):
            self.errors[method] += float(np.abs(estimate - observed).sum())

    def result(self) -> dict | None:
        if not self.observed:
            return None
        return {**{f"{m}_percent": round(100 * e / self.observed, 4) for m, e in self.errors.items()},
                "chance_percent": round(100 * self.chance / self.observed, 4), "compared": self.areas}


def _score(db: Store, satellite: str, models: dict[int, Factors]) -> dict:
    """Compare what each year's model makes of VIIRS with what MODIS reported, month by month."""
    tallies = {name: Tally() for name in ("country", *SIZES)}
    for year, factors in models.items():
        rows = read_shared(db, satellite, year)
        if not factors.single or not len(rows):
            continue
        cell, month, viirs = rows["cell"].astype(np.int64), rows["month"].astype(np.int64), rows["source"].astype(float)
        line, column = cell // COLUMNS, cell % COLUMNS
        values = (rows["target"].astype(float), viirs * factors.many(zone_of(cell), month, rows["night"]),
                  viirs * factors.single, viirs * PIXEL_AREA)
        places = {"country": rows["region"].astype(np.int64)}
        places.update({name: line // side * COLUMNS + column // side for name, side in SIZES.items()})
        for name, place in places.items():
            _, at = np.unique(place * 13 + month, return_inverse=True)
            observed, *estimates = (np.bincount(at, value) for value in values)
            tallies[name].add(observed, estimates)
    return {name: tally.result() for name, tally in tallies.items()}


def scorecard(db: Store, satellite: str, stats: Stats) -> dict | None:
    """The typical monthly error for every size of area, for one VIIRS satellite."""
    years = sorted(stats)
    if len(years) < 2:
        return None
    half = (len(years) + 1) // 2
    early, later = years[:half], years[half:]
    frozen = Factors({year: stats[year] for year in early})
    return {
        "years": years,
        "left_out": _score(db, satellite, {y: Factors(stats, skip_year=y) for y in years}),
        "later_years": {"made_from": early, "tested_on": later,
                        **_score(db, satellite, dict.fromkeys(later, frozen))},
    }


def expected_error(model: dict | None, cells: int | None) -> float | None:
    """The typical error, in percent, of a monthly total for an area of so many cells. None cells: a whole country."""
    found = []
    for facts in (model or {}).get("sources", {}).values():
        card = (facts.get("scorecard") or {}).get("left_out") if facts.get("calibrated") else None
        if not card:
            continue
        side = math.sqrt(cells) if cells is not None else None
        # Take the largest tested size that fits in the area, so the error is not made to look smaller than it is.
        name = "country" if side is None else next((n for n, s in SIZES.items() if side >= s), "0.25")
        if card.get(name):
            found.append(card[name]["fire_atlas_percent"])
    return max(found) if found else None
