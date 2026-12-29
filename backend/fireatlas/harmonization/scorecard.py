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
import sqlite3
from collections import defaultdict

from fireatlas.database import COLUMNS, zone_sql
from fireatlas.harmonization.model import Factors, Stats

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

    def add(self, observed: float, estimates: list[float]) -> None:
        self.observed += observed
        self.chance += chance_error(estimates[0])
        self.areas += 1
        for method, estimate in zip(METHODS, estimates, strict=True):
            self.errors[method] += abs(estimate - observed)

    def result(self) -> dict | None:
        if not self.observed:
            return None
        return {**{f"{m}_percent": round(100 * e / self.observed, 4) for m, e in self.errors.items()},
                "chance_percent": round(100 * self.chance / self.observed, 4), "compared": self.areas}


def _score(db: sqlite3.Connection, satellite: str, source: str, last_day: int, models: dict[int, Factors]) -> dict:
    """Compare what each year's model makes of VIIRS with what MODIS reported, month by month."""
    tallies = {name: Tally() for name in ("country", *SIZES)}
    for year, factors in models.items():
        if not factors.single:
            continue
        sums = {name: defaultdict(lambda: [0.0] * (1 + len(METHODS))) for name in tallies}
        for row in db.execute(f"""
                SELECT d.region_id AS region, d.cell, {zone_sql('d.cell')} AS zone, c.month, d.daynight,
                       sum(d.n * (d.satellite IN ('T', 'A'))) AS modis, sum(d.n * (d.satellite = ?)) AS viirs
                FROM daily d JOIN calendar c ON c.day = d.day
                JOIN regime r ON r.region_id = d.region_id AND r.day = d.day
                WHERE r.modis AND r.{source} AND d.day <= ? AND c.year = ?
                GROUP BY 1, 2, 4, 5""", (satellite, last_day, year)):
            viirs, line, column = row["viirs"], row["cell"] // COLUMNS, row["cell"] % COLUMNS
            values = (row["modis"], viirs * factors(row["zone"], row["month"], row["daynight"]),
                      viirs * factors.single, viirs * PIXEL_AREA)
            keys = {"country": (row["region"], row["month"])}
            keys.update({name: (line // side, column // side, row["month"]) for name, side in SIZES.items()})
            for name, key in keys.items():
                total = sums[name][key]
                for index, value in enumerate(values):
                    total[index] += value
        for name, places in sums.items():
            for observed, *estimates in places.values():
                tallies[name].add(observed, estimates)
    return {name: tally.result() for name, tally in tallies.items()}


def scorecard(db: sqlite3.Connection, satellite: str, source: str, last_day: int, stats: Stats) -> dict | None:
    """The typical monthly error for every size of area, for one VIIRS satellite."""
    years = sorted(stats)
    if len(years) < 2:
        return None
    half = (len(years) + 1) // 2
    early, later = years[:half], years[half:]
    frozen = Factors({year: stats[year] for year in early})
    return {
        "years": years,
        "left_out": _score(db, satellite, source, last_day, {y: Factors(stats, skip_year=y) for y in years}),
        "later_years": {"made_from": early, "tested_on": later,
                        **_score(db, satellite, source, last_day, dict.fromkeys(later, frozen))},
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
