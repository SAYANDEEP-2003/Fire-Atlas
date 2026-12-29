"""When does a place burn? Its fire seasons, and when each year's season started, peaked and ended.

The usual year is the average share of a year's fire that falls on each date, so
that one extreme year does not decide it. Smoothed over three weeks, a season is
a run of dates on which more burns than the year's average pace (1/365 a day).
Runs that are two weeks or less apart are one season, and a run with less than a
tenth of the year's fire is not counted. A place can have several seasons, or
none when it burns evenly all year.

Within a season's dates, widened by a month on both sides, one year's season
starts on the day by which 10 % of that fire has happened and ends on the day by
which 90 % has. Its peak is the middle of the busiest seven days.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from fireatlas.analysis.climatology import MIN_YEARS, quantile
from fireatlas.analysis.series import daily_counts, known_days, regions_for
from fireatlas.areas import Area
from fireatlas.database import from_day, to_day
from fireatlas.harmonization.model import read_model

YEAR = 365
SMOOTH = 21
JOIN = 14
SMALLEST = 0.10
WIDEN = 30
FEWEST = 20     # detections that a year's season needs before its dates mean anything


def _position(moment: date) -> int:
    """0 for 1 January to 364 for 31 December. 29 February counts with the 28th."""
    day = date(2001, moment.month, 28 if (moment.month, moment.day) == (2, 29) else moment.day)
    return (day - date(2001, 1, 1)).days


def _date_name(position: float) -> str:
    return (date(2001, 1, 1) + timedelta(days=round(position) % YEAR)).strftime("%m-%d")


def usual_year(values: dict[int, float], known: set[int]) -> tuple[list[float], list[int]]:
    """The average share of a year's fire per date, and the complete years it comes from."""
    curve, years = [0.0] * YEAR, []
    for year in sorted({from_day(day).year for day in known}):
        days = range(to_day(date(year, 1, 1)), to_day(date(year + 1, 1, 1)))
        total = sum(values.get(day, 0.0) for day in days)
        if total < FEWEST or any(day not in known for day in days):
            continue
        years.append(year)
        for day in days:
            curve[_position(from_day(day))] += values.get(day, 0.0) / total
    if years:
        half = SMOOTH // 2
        curve = [value / len(years) for value in curve]
        curve = [sum(curve[(i + step) % YEAR] for step in range(-half, half + 1)) / SMOOTH for i in range(YEAR)]
    return curve, years


def season_dates(curve: list[float]) -> list[tuple[int, int, float]]:
    """The runs above the average pace: first date, length in days and share of the year."""
    busy = [value > 1 / YEAR for value in curve]
    if all(busy) or not any(busy):
        return []
    origin = busy.index(False)
    runs: list[list[int]] = []  # first date and the date after the last one, counted on from the origin
    for position in range(origin, origin + YEAR):
        if not busy[position % YEAR]:
            continue
        if runs and position - runs[-1][1] <= JOIN:
            runs[-1][1] = position + 1
        else:
            runs.append([position, position + 1])
    if len(runs) > 1 and runs[0][0] + YEAR - runs[-1][1] <= JOIN:  # the first run goes on where the last one ends
        first = runs.pop(0)
        runs[-1][1] = first[1] + YEAR
    runs = [[start, stop - start] for start, stop in runs]
    seasons = [(start % YEAR, length, sum(curve[(start + i) % YEAR] for i in range(length))) for start, length in runs]
    return sorted((s for s in seasons if s[2] >= SMALLEST), key=lambda s: -s[2])


def _one_year(values: dict[int, float], known: set[int], first: int, last: int) -> dict | None:
    days = range(first, last + 1)
    if any(day not in known for day in days):
        return None
    total = sum(values.get(day, 0.0) for day in days)
    if total < FEWEST:
        return None
    so_far, start, end = 0.0, first, last
    for day in days:
        before = so_far
        so_far += values.get(day, 0.0)
        if before < 0.1 * total <= so_far:
            start = day
        if before < 0.9 * total <= so_far:
            end = day
            break
    peak = max(range(first + 3, last - 2), key=lambda day: sum(values.get(day + i, 0.0) for i in range(-3, 4)))
    return {"start": start, "peak": peak, "end": end, "total": round(total, 1)}


def fire_seasons(db: sqlite3.Connection, area: Area) -> dict:
    regions = regions_for(db, area)
    model = read_model(db)
    column = 2 if model and model["calibrated"] else 0
    values = {day: row[column] for day, row in daily_counts(db, area, regions).items()}
    known = {day for day, sensors in known_days(db, regions).items() if column == 2 or sensors[0]}
    curve, years = usual_year(values, known)
    if len(years) < MIN_YEARS:
        return {"available": False, "years": years, "seasons": []}
    latest = max(known)
    today = _position(from_day(latest))
    seasons = []
    for first, length, share in season_dates(curve):
        # The window stays clear of the date half a year away, so that it never meets its own next season.
        widen = min(WIDEN, (YEAR - length) // 2)
        rows = []
        for year in range(from_day(min(known)).year, from_day(latest).year + 1):
            begin = to_day(date(year, 1, 1)) + first - widen
            found = _one_year(values, known, begin, begin + length + 2 * widen - 1)
            if found:
                named = {name: from_day(found[name]) for name in ("start", "peak", "end")}
                rows.append({"year": named["peak"].year, "total": found["total"], "days": found["end"] - found["start"] + 1,
                             **{name: moment.isoformat() for name, moment in named.items()},
                             "offsets": [found[name] - begin for name in ("start", "peak", "end")]})
        if len(rows) < MIN_YEARS:
            continue
        usual = {}
        for index, name in enumerate(("start", "peak", "end")):
            ordered = sorted(row["offsets"][index] for row in rows)
            usual[name] = {key: _date_name(first - widen + quantile(ordered, q))
                           for key, q in (("early", .25), ("usual", .5), ("late", .75))}
        for row in rows:
            del row["offsets"]
        seasons.append({"share": round(share, 3), "first": _date_name(first), "last": _date_name(first + length - 1),
                        **usual, "years": rows, "open_now": (today - first) % YEAR < length})
    return {"available": True, "years": years, "seasons": seasons, "stored_until": from_day(latest).isoformat(),
            "curve": [round(100 * value, 4) for value in curve]}
