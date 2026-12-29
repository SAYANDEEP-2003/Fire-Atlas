"""What the map draws: grid cells, the months of a year, unusual and steady places, and single detections."""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from datetime import date

from fireatlas.analysis.series import regions_for
from fireatlas.areas import Area, load_cells
from fireatlas.database import cell_bounds, from_day, to_day
from fireatlas.harmonization.model import modis_limit, read_model, weight_joins, weight_sql

SATELLITE_NAMES = {"T": "Terra", "A": "Aqua", "NPP": "Suomi NPP", "N20": "NOAA-20"}
STEADY_YEARS, STEADY_MONTHS = 5, 10
CELL_SQL = ("(min(719, CAST((d.lat + 90) * 4 AS INTEGER)) * 1440"
            " + min(1439, CAST((d.lon + 180) * 4 AS INTEGER)))")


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


def year_grid(db: sqlite3.Connection, area: Area, year: int) -> list[dict]:
    """The twelve months of a year per cell, so that the map can play them without asking again."""
    regions = regions_for(db, area)
    if not regions:
        return []
    if not area.is_whole:
        load_cells(db, area)
    where = "" if area.is_whole else "AND m.cell IN (SELECT cell FROM area_cell)"
    months: dict[int, list[float]] = defaultdict(lambda: [0.0] * 12)
    for cell, month, total in db.execute(
            f"""SELECT m.cell, m.month, sum(m.harmonized) FROM merged_month m
                WHERE m.region_id IN ({",".join("?" * len(regions))}) AND m.year = ? {where} GROUP BY 1, 2""",
            (*regions, year)):
        months[cell][month - 1] = round(total, 2)
    corners = {cell: cell_bounds(cell) for cell in months}
    return [{"west": corners[cell][0], "south": corners[cell][1], "months": values} for cell, values in months.items()]


def steady_cells(db: sqlite3.Connection, area: Area) -> dict:
    """Cells that burn in nearly every month of the year: often factories, gas flares or volcanoes.

    Fires in fields and forests come and go with the seasons. Over the last complete
    years, a cell is steady when at least ten of the twelve calendar months had a
    detection in most of those years. FIRMS also labels such sources, but only in its
    standard files and not in the same way over the years, so this looks at the
    record itself. It is a hint and not proof, and nothing is left out because of it.
    """
    regions = regions_for(db, area)
    nothing = {"years": [], "cells": [], "share": None}
    if not regions:
        return nothing
    marks = ",".join("?" * len(regions))
    complete = [row[0] for row in db.execute(
        f"""SELECT c.year FROM regime r JOIN calendar c ON c.day = r.day WHERE r.region_id IN ({marks}) GROUP BY c.year
            HAVING count(*) = ? * (SELECT count(*) FROM calendar x WHERE x.year = c.year) ORDER BY c.year""",
        (*regions, len(regions)))]
    years = complete[-STEADY_YEARS:]
    if len(years) < 3:
        return nothing
    if not area.is_whole:
        load_cells(db, area)
    where = "" if area.is_whole else "AND m.cell IN (SELECT cell FROM area_cell)"
    seen: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    totals: dict[int, float] = defaultdict(float)
    for cell, month, times, total in db.execute(
            f"""SELECT cell, month, count(DISTINCT year), sum(total) FROM (
                    SELECT m.cell, m.month, m.year, sum(m.harmonized) AS total FROM merged_month m
                    WHERE m.region_id IN ({marks}) AND m.year BETWEEN ? AND ? {where} GROUP BY 1, 2, 3)
                WHERE total > 0 GROUP BY 1, 2""", (*regions, years[0], years[-1])):
        seen[cell][month] = times
        totals[cell] += total
    steady = [cell for cell, by_month in seen.items()
              if sum(times * 2 > len(years) for times in by_month.values()) >= STEADY_MONTHS]
    everything = sum(totals.values())
    cells = [{"west": cell_bounds(cell)[0], "south": cell_bounds(cell)[1], "per_year": round(totals[cell] / len(years), 1)}
             for cell in sorted(steady, key=lambda cell: -totals[cell])]
    return {"years": years, "cells": cells,
            "share": sum(totals[cell] for cell in steady) / everything if everything else None}


def _select(db: sqlite3.Connection, area: Area, start: date | None, end: date | None, sensor: str):
    regions = regions_for(db, area)
    if not regions:
        return None
    where = [f"d.region_id IN ({','.join(map(str, regions))})"]
    values: list = []
    if start:
        where.append("d.day >= ?")
        values.append(to_day(start))
    if end:
        where.append("d.day <= ?")
        values.append(to_day(end))
    if sensor == "MODIS":
        where.append("d.satellite IN ('T', 'A')")
    elif sensor == "VIIRS":
        where.append("d.satellite IN ('NPP', 'N20')")
    if area.extent:
        west, south, east, north = area.extent
        where.append("d.lon BETWEEN ? AND ? AND d.lat BETWEEN ? AND ?")
        values += [west, east, south, north]
    if area.polygon:
        db.create_function("in_area", 2, lambda lon, lat: area.contains(lon, lat), deterministic=True)
        where.append("in_area(d.lon, d.lat)")
    return " AND ".join(where), values


def count_detections(db: sqlite3.Connection, area: Area, start: date | None, end: date | None, sensor: str) -> int:
    selection = _select(db, area, start, end, sensor)
    if not selection:
        return 0
    return db.execute(f"SELECT count(*) FROM detection d WHERE {selection[0]}", selection[1]).fetchone()[0]


def detections(db: sqlite3.Connection, area: Area, start: date | None, end: date | None, sensor: str = "ALL",
               every: int = 1) -> Iterator[dict]:
    """Single detections with their MODIS-equivalent weight. ``every`` = 5 takes an even fifth of them."""
    selection = _select(db, area, start, end, sensor)
    if not selection:
        return
    where, values = selection
    if every > 1:
        # Mixes position and time, so the sample is spread evenly instead of taking the newest.
        where += " AND (CAST(abs(d.lat) * 1e5 AS INTEGER) * 31 + CAST(abs(d.lon) * 1e5 AS INTEGER) * 17 + d.minute) % ? = 0"
        values = [*values, every]
    limit = modis_limit(read_model(db))
    for row in db.execute(f"""
            SELECT d.day, d.minute, d.satellite, d.lat, d.lon, d.confidence, d.frp, d.daynight, d.quality,
                   {weight_sql(limit)} AS weight
            FROM detection d {weight_joins(CELL_SQL)} WHERE {where}""", values):
        yield {
            "acq_datetime": f"{from_day(row['day'])}T{row['minute'] // 60:02d}:{row['minute'] % 60:02d}:00Z",
            "latitude": row["lat"], "longitude": row["lon"],
            "sensor": "MODIS" if row["satellite"] in ("T", "A") else "VIIRS",
            "satellite": SATELLITE_NAMES[row["satellite"]], "confidence": row["confidence"], "frp_mw": row["frp"],
            "daynight": row["daynight"], "quality": row["quality"], "modis_equivalent": round(row["weight"], 4),
        }
