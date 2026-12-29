"""Every day of the record in one compact answer, for the day-by-day calendar.

``usual`` places a day among the other years: the fire of the 15 days around it
against the same 15 days of every other year. 0 means that every other year had
more, 100 that every other year had less, and ties count half. One day says
little by itself, which is why its neighbours count.
"""
from __future__ import annotations

import sqlite3
from bisect import bisect_left, bisect_right
from collections import defaultdict

from fireatlas.analysis.climatology import COLUMN, MIN_YEARS
from fireatlas.analysis.seasons import _position
from fireatlas.analysis.series import daily_counts, known_days, regions_for
from fireatlas.areas import Area
from fireatlas.database import from_day
from fireatlas.harmonization.model import read_model

AROUND = 7


def day_record(db: sqlite3.Connection, area: Area, measure: str = "harmonized") -> dict:
    regions = regions_for(db, area)
    known = known_days(db, regions)
    if not known:
        return {"available": False, "measure": measure}
    model = read_model(db)
    if measure == "harmonized" and not (model and model["calibrated"]):
        measure = "modis"
    column = COLUMN[measure]
    counts = daily_counts(db, area, regions)
    first, last = min(known), max(known)
    values: list[float | None] = []
    seen = []
    for day in range(first, last + 1):
        modis, viirs = known.get(day, (False, False))
        seen.append("B" if modis and viirs else "M" if modis else "V" if viirs else "-")
        usable = {"modis": modis, "viirs": viirs, "harmonized": modis or viirs}[measure]
        values.append(counts.get(day, (0, 0, 0.0, 0.0, 0))[column] if usable else None)

    around: list[float | None] = [None] * len(values)
    total, unknown = 0.0, 0
    for index, value in enumerate(values):
        total, unknown = total + (value or 0.0), unknown + (value is None)
        if index >= 2 * AROUND + 1:
            left = values[index - 2 * AROUND - 1]
            total, unknown = total - (left or 0.0), unknown - (left is None)
        if index >= 2 * AROUND and not unknown:
            around[index - AROUND] = max(0.0, round(total, 6))
    same_date: dict[int, list[float]] = defaultdict(list)
    for index, value in enumerate(around):
        if value is not None:
            same_date[_position(from_day(first + index))].append(value)
    for history in same_date.values():
        history.sort()
    usual: list[int | None] = []
    for index, value in enumerate(around):
        history = same_date[_position(from_day(first + index))] if value is not None else []
        if len(history) <= MIN_YEARS:
            usual.append(None)
            continue
        below, ties = bisect_left(history, value), bisect_right(history, value) - bisect_left(history, value) - 1
        usual.append(round(100 * (below + ties / 2) / (len(history) - 1)))
    return {"available": True, "measure": measure, "first": from_day(first).isoformat(), "last": from_day(last).isoformat(),
            "values": [None if v is None else round(v, 1) for v in values], "usual": usual, "seen": "".join(seen)}
