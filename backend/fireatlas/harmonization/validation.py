"""Test the factors on years that they were not made from.

Each year is left out in turn. The factors are made from the other years and
turn the left-out year's VIIRS detections into MODIS-equivalent detections,
without looking at that year's MODIS. The result is compared with what MODIS
really reported. Two simpler methods are tested the same way for comparison:
counting a VIIRS detection as one MODIS detection, and one single ratio.
"""
from __future__ import annotations

from collections import defaultdict

from fireatlas.harmonization.model import Factors, Stats

METHODS = ("fire_atlas", "single_ratio", "no_conversion")


def scores(pairs: list[tuple[float, float]]) -> dict | None:
    """How close estimates are to observations, for (observed, estimated) pairs."""
    observed_sum = sum(o for o, _ in pairs)
    if len(pairs) < 2 or not observed_sum:
        return None
    n = len(pairs)
    mean_o, mean_e = observed_sum / n, sum(e for _, e in pairs) / n
    var_o = sum((o - mean_o) ** 2 for o, _ in pairs)
    var_e = sum((e - mean_e) ** 2 for _, e in pairs)
    cov = sum((o - mean_o) * (e - mean_e) for o, e in pairs)
    r = cov / (var_o * var_e) ** 0.5 if var_o and var_e else None
    kge = None
    if r is not None and mean_e:
        # Kling-Gupta efficiency (2012 form): 1 is perfect.
        spread = (var_e ** 0.5 / mean_e) / (var_o ** 0.5 / mean_o)
        kge = 1 - ((r - 1) ** 2 + (mean_e / mean_o - 1) ** 2 + (spread - 1) ** 2) ** 0.5
    return {
        "bias_percent": 100 * (mean_e / mean_o - 1),
        "typical_error_percent": 100 * sum(abs(e - o) for o, e in pairs) / observed_sum,
        "correlation": r, "kge": kge, "n": n,
    }


def validate(stats: Stats) -> dict | None:
    years = sorted(stats)
    if len(years) < 2:
        return None
    monthly = {m: defaultdict(lambda: [0.0, 0.0]) for m in METHODS}
    zonal = {m: defaultdict(lambda: [0.0, 0.0]) for m in METHODS}
    for year in years:
        factors = Factors(stats, skip_year=year)
        if not factors.single:
            continue
        for (zone, month, daynight), (target, source) in stats[year].items():
            for method, k in (("fire_atlas", factors(zone, month, daynight)),
                              ("single_ratio", factors.single), ("no_conversion", 1.0)):
                for table, key in ((monthly[method], (year, month)), (zonal[method], (year, month, zone))):
                    table[key][0] += target
                    table[key][1] += k * source
    errors = sorted(abs(e / o - 1) for o, e in monthly["fire_atlas"].values() if o >= 50)
    return {
        "years": years,
        "monthly": {m: scores([tuple(v) for v in monthly[m].values()]) for m in METHODS},
        "zone_monthly": {m: scores([tuple(v) for v in zonal[m].values()]) for m in METHODS},
        "monthly_error_p90": errors[min(len(errors) - 1, int(0.9 * len(errors)))] if errors else None,
        "months": [{"month": f"{y}-{m:02d}", "observed": round(o, 1), "fire_atlas": round(e, 1),
                    "single_ratio": round(monthly["single_ratio"][(y, m)][1], 1)}
                   for (y, m), (o, e) in sorted(monthly["fire_atlas"].items())],
    }
