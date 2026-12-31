"""How does a month compare with the same month in all other years?"""
from __future__ import annotations

import calendar as months
from collections import defaultdict
from datetime import date

from fireatlas.analysis.series import daily_counts, known_days, regions_for
from fireatlas.areas import Area
from fireatlas.database import Store, from_day, to_day
from fireatlas.harmonization.model import STABLE_UNTIL, read_model
from fireatlas.harmonization.scorecard import expected_error

MIN_YEARS = 5
COLUMN = {"modis": 0, "viirs": 1, "harmonized": 2}


def quantile(ordered: list[float], q: float) -> float:
    position = q * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def spread(values: list[float]) -> dict | None:
    if not values:
        return None
    ordered = sorted(values)
    return {"n": len(ordered), "min": ordered[0], "p25": quantile(ordered, .25), "median": quantile(ordered, .5),
            "p75": quantile(ordered, .75), "max": ordered[-1]}


def usual(values: list[float]) -> dict | None:
    """What is usual, or nothing while there are too few years to say."""
    return spread(values) if len(values) >= MIN_YEARS else None


def describe(value: float, baseline: list[float]) -> dict:
    """Place a value among the same month of other years, in plain terms."""
    stats = spread(baseline)
    if not stats or stats["n"] < MIN_YEARS:
        return {"level": "unknown", "label": "More history needed", "difference_percent": None, "years_below": None}
    ordered = sorted(baseline)
    below = sum(v < value for v in ordered)
    low, high = quantile(ordered, .1), quantile(ordered, .9)
    if value > stats["max"]:
        level, label = "record_high", "Highest on record"
    elif value > high:
        level, label = "well_above", "Well above normal"
    elif value > stats["p75"]:
        level, label = "above", "Above normal"
    elif value < stats["min"]:
        level, label = "record_low", "Lowest on record"
    elif value < low:
        level, label = "well_below", "Well below normal"
    elif value < stats["p25"]:
        level, label = "below", "Below normal"
    else:
        level, label = "normal", "Near normal"
    median = stats["median"]
    return {"level": level, "label": label, "years_below": below,
            "difference_percent": 100 * (value / median - 1) if median else None}


def beyond_error(value: float, median: float, error_percent: float | None) -> dict:
    """Is a difference larger than what the conversion between the sensors can explain?

    The conversion is off by ``error_percent`` in a typical month. A difference counts
    as clear when it is more than twice that, which is a rule of thumb and not a test.
    """
    if error_percent is None:
        return {"conversion_error_percent": None, "clear": None}
    return {"conversion_error_percent": round(error_percent, 1),
            "clear": abs(value - median) > 2 * error_percent / 100 * max(value, median)}


def later_fires(year: int, modis: float | None, one: float | None) -> dict | None:
    """MODIS saw at least twice as much as the common scale says, in a year in which the scale follows VIIRS.

    Since 2023 the two pass at different hours. Where people burn after the early afternoon pass of VIIRS, as in
    Punjab, the common scale is too low, and a fall of it is no proof that less burned. A few hot spots prove nothing.
    """
    if year <= STABLE_UNTIL.year or modis is None or one is None or modis < 50 or modis < 2 * one:
        return None
    return {"modis": modis, "times": round(modis / one, 1) if one else None}


def compare_month(db: Store, area: Area, year: int | None = None, month: int | None = None,
                  measure: str = "harmonized", first_year: int | None = None, last_year: int | None = None) -> dict:
    """One month against its history, plus the same for all twelve months of that year.

    When the month is not complete yet, only its first days are compared, with the
    same first days of every other year. Years with missing days are left out. All
    other years count, also later ones: "the most on record" has to be true of the whole
    record. ``first_year`` and ``last_year`` narrow them.
    """
    regions = regions_for(db, area)
    known, counts = known_days(db, regions), daily_counts(db, area, regions)
    model = read_model(db)
    column = COLUMN[measure]
    if measure == "harmonized" and not (model and model["calibrated"]):
        column, measure = 0, "modis"
    seen: dict[tuple[int, int], dict[int, float]] = defaultdict(dict)
    for day, sensors in known.items():
        if (measure == "modis" and not sensors[0]) or (measure == "viirs" and not sensors[1]):
            continue
        moment = from_day(day)
        seen[(moment.year, moment.month)][moment.day] = counts.get(day, (0, 0, 0.0, 0, 0))[column]
    if not seen:
        return {"available": False, "measure": measure}
    if year is None or month is None:
        year, month = max(seen)
    here = seen.get((year, month), {})
    through = 0
    while through + 1 in here:
        through += 1
    length = months.monthrange(year, month)[1]
    complete = through == length

    def total(y: int, m: int, days: int | None = None) -> float | None:
        length_then = months.monthrange(y, m)[1]
        wanted = length_then if days is None else min(days, length_then)
        rows = seen.get((y, m), {})
        return sum(rows[d] for d in range(1, wanted + 1)) if all(d in rows for d in range(1, wanted + 1)) else None

    years = sorted({y for y, _ in seen})
    baseline_years = [y for y in years if y != year and (first_year or 0) <= y <= (last_year or 9999)]
    history = [{"year": y, "value": round(v, 2)} for y in baseline_years
               if (v := total(y, month, None if complete else through)) is not None] if through else []
    values = [row["value"] for row in history]
    current = total(year, month, through) if through else None
    by_month = []
    for m in range(1, 13):
        others = [v for y in baseline_years if (v := total(y, m)) is not None]
        by_month.append({"month": m, "n": len(others), **(usual(others) or {}), "current": total(year, m)})

    # Running total through the year, for "are we ahead of a usual year?"
    running = []
    paths = {}
    for y in (*baseline_years, year):
        path, so_far, broken = [], 0.0, False
        for m in range(1, 13):
            for d in range(1, months.monthrange(2001, m)[1] + 1):  # 29 February is counted with the 28th
                rows = seen.get((y, m), {})
                broken = broken or d not in rows
                if not broken:
                    so_far += rows[d] + (rows.get(29, 0) if (m, d) == (2, 28) else 0)
                path.append(None if broken else so_far)
        paths[y] = path
    for index in range(0, 365, 5):
        stats = usual([paths[y][index] for y in baseline_years if paths[y][-1] is not None])
        moment = date(2001, 1, 1).toordinal() + index
        running.append({"day": date.fromordinal(moment).strftime("%m-%d"),
                        "median": stats["median"] if stats else None, "p25": stats["p25"] if stats else None,
                        "p75": stats["p75"] if stats else None, "current": paths[year][index]})
    result = {"available": current is not None, "measure": measure, "year": year, "month": month,
              "value": current, "through_day": through, "complete": complete, "history": history,
              "baseline": usual(values), "months": by_month, "running": running}
    if current is not None:
        result.update(describe(current, values))
        error = expected_error(model, None if area.is_whole else len(area.cells())) if measure == "harmonized" else None
        result.update(beyond_error(current, result["baseline"]["median"], error) if result["baseline"] else {})
        if measure == "harmonized":
            first = to_day(date(year, month, 1))
            result["later_fires"] = later_fires(year, sum(counts[d][0] for d in range(first, first + through) if d in counts), current)
    return result
