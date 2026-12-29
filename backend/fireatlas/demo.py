"""Made-up data for trying the app before NASA data is imported.

This is NOT satellite data. It is drawn from simple random formulas with a
known answer: an invented number of fires, and invented satellites that see
them at different rates. The app marks it on every screen, and the tests use it
to check that the harmonisation recovers the known answer.
"""
from __future__ import annotations

import math
import random
from datetime import date

from fireatlas.areas import find_country, in_polygons
from fireatlas.database import Store, to_day
from fireatlas.harmonization.model import build
from fireatlas.harmonization.scale import AQUA_START
from fireatlas.ingest.firms import FIRST_DAY, LAST_DAY
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections

# Invented clusters: longitude, latitude, spread, share, peak month, season width, VIIRS per MODIS.
CLUSTERS = [
    (75.5, 30.8, 0.9, 0.24, 11.0, 0.55, 4.6), (75.3, 30.6, 0.9, 0.09, 5.2, 0.6, 3.9),
    (93.4, 24.6, 1.3, 0.20, 3.5, 0.7, 3.4), (92.6, 23.2, 1.0, 0.09, 3.4, 0.6, 3.3),
    (81.0, 20.6, 2.0, 0.15, 3.7, 1.0, 4.2), (78.4, 22.4, 2.0, 0.10, 4.3, 0.9, 4.4),
    (79.2, 17.6, 1.6, 0.06, 3.2, 1.0, 4.0), (75.7, 14.6, 1.1, 0.04, 2.8, 0.9, 3.7),
    (84.6, 21.9, 0.8, 0.03, 6.5, 6.0, 6.5),
]
CODE = "IND"


def _poisson(rng: random.Random, mean: float) -> int:
    if mean > 40:
        return max(0, round(rng.gauss(mean, math.sqrt(mean))))
    limit, count, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        count += 1
        product *= rng.random()
    return count


def true_monthly_rate(year: int, month: int, scale: float) -> float:
    """Expected MODIS detections of a month in the invented world, before random noise."""
    wave = 1 + 0.18 * math.sin(year * 1.7) + 0.10 * math.sin(year * 0.6 + 1)
    total = 0.0
    for *_, share, peak, width, _ratio in CLUSTERS:
        gap = min(abs(month + 0.5 - peak - 0.5), 12 - abs(month - peak))
        total += share * math.exp(-0.5 * (gap / width) ** 2) / (width * math.sqrt(2 * math.pi))
    return scale * wave * total


def fill(db: Store, first: date = FIRST_DAY["MODIS"], last: date = date(2026, 11, 30),
         yearly: float = 9000.0, seed: int = 7) -> dict:
    """Create the invented record and merge it like real data."""
    rng = random.Random(seed)
    place = find_country("India")
    region = ensure_region(db, CODE, place["name"], place["bbox"], synthetic=True)
    aqua = to_day(AQUA_START)
    snpp, noaa20 = (max(to_day(first), to_day(FIRST_DAY[source])) for source in ("SNPP", "NOAA20"))

    snpp_end = min(to_day(last), to_day(LAST_DAY["SNPP"]))

    def spot(cluster):
        lon0, lat0, spread = cluster[:3]
        for _ in range(20):
            lon, lat = rng.gauss(lon0, spread), rng.gauss(lat0, spread)
            if in_polygons(lon, lat, place["polygons"]):
                return round(lon, 4), round(lat, 4)
        return lon0, lat0

    modis, viirs = [], {"NPP": [], "N20": []}
    # A pool of places per cluster keeps this quick; points are jittered around them.
    pools = [[spot(c) for _ in range(160)] for c in CLUSTERS]
    for day in range(to_day(first), to_day(last) + 1):
        moment = date.fromordinal(day + 719163)
        position = moment.month + (moment.day - 1) / 30.5
        wave = 1 + 0.18 * math.sin(moment.year * 1.7) + 0.10 * math.sin(moment.year * 0.6 + 1)
        weather = rng.lognormvariate(-0.08, 0.4)
        for cluster, pool in zip(CLUSTERS, pools, strict=True):
            _, _, _, share, peak, width, ratio = cluster
            gap = min(abs(position - peak - 0.5), 12 - abs(position - peak - 0.5))
            rate = yearly / 30.5 * wave * weather * share * math.exp(-0.5 * (gap / width) ** 2) / (
                width * math.sqrt(2 * math.pi))
            for satellite, minute, part, daynight in (("T", 320, .33, "D"), ("A", 500, .52, "D"),
                                                      ("T", 1000, .05, "N"), ("A", 1230, .10, "N")):
                if satellite == "A" and day < aqua:
                    continue
                for _ in range(_poisson(rng, rate * part)):
                    lon, lat = rng.choice(pool)
                    modis.append(Detection(day, satellite, minute + rng.randrange(12),
                                           round(lat + rng.gauss(0, .06), 5), round(lon + rng.gauss(0, .06), 5),
                                           str(rng.randint(35, 100)), round(rng.lognormvariate(2.6, .8), 1), daynight))
            for satellite, since, until, minutes, level in (("NPP", snpp, snpp_end, 0, .92),
                                                            ("N20", noaa20, to_day(last), 50, 1.0)):
                if not since <= day <= until:
                    continue
                for minute, part, daynight, more in ((490, .85, "D", 1.0), (1220, .15, "N", 1.6)):
                    for _ in range(_poisson(rng, rate * part * ratio * more * level)):
                        lon, lat = rng.choice(pool)
                        viirs[satellite].append(Detection(day, satellite, minute + minutes + rng.randrange(14),
                                               round(lat + rng.gauss(0, .05), 5), round(lon + rng.gauss(0, .05), 5),
                                               rng.choice("nnnnh"), round(rng.lognormvariate(1.5, .8), 1), daynight))
    store_detections(db, region, "MODIS", "standard", to_day(first), to_day(last), modis, "made-up demo data", "-")
    for source, satellite, since, until in (("SNPP", "NPP", snpp, snpp_end), ("NOAA20", "N20", noaa20, to_day(last))):
        if until >= since:
            store_detections(db, region, source, "standard", since, until, viirs[satellite],
                             "made-up demo data", "-")
    return build(db)
