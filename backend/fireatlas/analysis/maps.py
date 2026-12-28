"""What the map draws: grid cells and differences from a usual month."""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date

from fireatlas.analysis.series import regions_for
from fireatlas.areas import Area, load_cells
from fireatlas.database import cell_bounds, from_day, to_day


def _month_range(start: date, end: date) -> bool:
    return start.day == 1 and from_day(to_day(end) + 1).day == 1


def grid(db: sqlite3.Connection, area: Area, start: date, end: date) -> list[dict]:
    """All detections of the period added up per 0.25 degree cell."""
    regions = regions_for(db, area)
    if not regions:
        return []
    marks = ",".join("?" * len(regions))
    if area.is_whole:
        join = ""
    else:
        load_cells(db, area)
        join = "area_cell a CROSS JOIN"
    on = "" if area.is_whole else "ON m.cell = a.cell"
    if _month_range(start, end):
        table = "merged_month"
        when, values = "m.year * 12 + m.month BETWEEN ? AND ?", (start.year * 12 + start.month, end.year * 12 + end.month)
    else:
        table = "merged"
        when, values = "m.day BETWEEN ? AND ?", (to_day(start), to_day(end))
    rows = db.execute(f"""SELECT m.cell, sum(m.modis), sum(m.viirs), sum(m.harmonized) FROM {join} {table} m {on}
                          WHERE m.region_id IN ({marks}) AND {when} GROUP BY m.cell""", (*regions, *values))
    result = []
    for cell, modis, viirs, merged in rows:
        west, south, _, _ = cell_bounds(cell)
        result.append({"west": west, "south": south, "modis": modis, "viirs": viirs, "harmonized": round(merged, 2)})
    return result


def difference_grid(db: sqlite3.Connection, area: Area, year: int, month: int) -> dict:
    """Each cell's month minus the median of the same month in earlier complete years."""
    regions = regions_for(db, area)
    if not regions:
        return {"years": [], "cells": []}
    marks = ",".join("?" * len(regions))
    complete = [row[0] for row in db.execute(
        f"""SELECT c.year FROM regime r JOIN calendar c ON c.day = r.day
            WHERE r.region_id IN ({marks}) AND c.month = ? GROUP BY c.year
            HAVING count(*) = ? * (SELECT count(*) FROM calendar x WHERE x.year = c.year AND x.month = c.month)""",
        (*regions, month, len(regions)))]
    years = [y for y in complete if y < year]
    if len(years) < 5 or year not in complete:
        return {"years": years, "cells": []}
    if not area.is_whole:
        load_cells(db, area)
    where = "" if area.is_whole else "AND m.cell IN (SELECT cell FROM area_cell)"
    values: dict[int, dict[int, float]] = defaultdict(dict)
    for cell, then, total in db.execute(
            f"""SELECT m.cell, m.year, sum(m.harmonized) FROM merged_month m
                WHERE m.region_id IN ({marks}) AND m.month = ? {where} GROUP BY 1, 2""", (*regions, month)):
        values[cell][then] = total
    cells = []
    for cell, by_year in values.items():
        history = sorted(by_year.get(y, 0.0) for y in years)
        middle = len(history) // 2
        median = history[middle] if len(history) % 2 else (history[middle - 1] + history[middle]) / 2
        now = by_year.get(year, 0.0)
        if now or median:
            west, south, _, _ = cell_bounds(cell)
            cells.append({"west": west, "south": south, "value": round(now, 2), "median": round(median, 2),
                          "difference": round(now - median, 2)})
    return {"years": years, "cells": cells}
