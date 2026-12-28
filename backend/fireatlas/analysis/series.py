"""Counts over time for an area: days, months, years and the burning calendar."""
from __future__ import annotations

import sqlite3
from datetime import date

from fireatlas.areas import Area, countries, in_polygons, load_cells, region_ids
from fireatlas.database import cell_bounds, from_day, to_day
from fireatlas.harmonization.model import read_model

Daily = dict[int, tuple[int, int, float, float, int]]  # day -> modis, viirs, harmonized, frp sum, frp count


def regions_for(db: sqlite3.Connection, area: Area) -> list[int]:
    """The imported regions that the area really touches."""
    ids = region_ids(db, area)
    if area.is_whole or not ids:
        return ids
    cells = area.cells()
    centres = [(west + 0.125, south + 0.125) for west, south, _, _ in
               (cell_bounds(c) for c in cells[::max(1, len(cells) // 400)])]
    chosen = []
    for region_id in ids:
        row = db.execute("SELECT * FROM region WHERE id = ?", (region_id,)).fetchone()
        polygons = countries().get(row["code"], {}).get("polygons")
        if any(row["west"] <= x <= row["east"] and row["south"] <= y <= row["north"]
               and (not polygons or in_polygons(x, y, polygons)) for x, y in centres):
            chosen.append(region_id)
    return chosen


def daily_counts(db: sqlite3.Connection, area: Area, regions: list[int],
                 first: int | None = None, last: int | None = None) -> Daily:
    if not regions:
        return {}
    marks = ",".join("?" * len(regions))
    first, last = first if first is not None else -10 ** 6, last if last is not None else 10 ** 6
    columns = "sum(m.modis), sum(m.viirs), sum(m.harmonized), sum(m.frp_sum), sum(m.frp_n)"
    if area.is_whole:
        query = f"""SELECT m.day, {columns} FROM merged_total m
                    WHERE m.region_id IN ({marks}) AND m.day BETWEEN ? AND ? GROUP BY m.day"""
    else:
        load_cells(db, area)
        query = f"""SELECT m.day, {columns} FROM area_cell a CROSS JOIN merged m ON m.cell = a.cell
                    WHERE m.region_id IN ({marks}) AND m.day BETWEEN ? AND ? GROUP BY m.day"""
    return {row[0]: tuple(row)[1:] for row in db.execute(query, (*regions, first, last))}


def known_days(db: sqlite3.Connection, regions: list[int]) -> dict[int, tuple[bool, bool]]:
    """Days that are known for every region of the area, and which sensors saw them."""
    if not regions:
        return {}
    marks = ",".join("?" * len(regions))
    return {row[0]: (bool(row[1]), bool(row[2])) for row in db.execute(
        f"""SELECT day, min(modis), min(snpp OR noaa20) FROM regime WHERE region_id IN ({marks})
            GROUP BY day HAVING count(*) = ?""", (*regions, len(regions)))}


def bucket_start(day: int, period: str) -> date:
    moment = from_day(day)
    if period == "month":
        return moment.replace(day=1)
    return moment.replace(month=1, day=1) if period == "year" else moment


def bucket_length(start: date, period: str) -> int:
    if period == "day":
        return 1
    end = date(start.year + 1, 1, 1) if period == "year" else (
        date(start.year + start.month // 12, start.month % 12 + 1, 1))
    return (end - start).days


def time_series(db: sqlite3.Connection, area: Area, start: date | None = None, end: date | None = None,
                period: str = "month") -> dict:
    """Counts per period. Known days without a detection are zero; unknown days are left out."""
    regions = regions_for(db, area)
    first, last = to_day(start) if start else None, to_day(end) if end else None
    counts = daily_counts(db, area, regions, first, last)
    known = known_days(db, regions)
    model = read_model(db)
    calibrated = bool(model and model["calibrated"])
    buckets: dict[date, list] = {}
    for day, (modis_seen, viirs_seen) in sorted(known.items()):
        if (first is not None and day < first) or (last is not None and day > last):
            continue
        modis, viirs, merged, frp, frp_n = counts.get(day, (0, 0, 0.0, 0.0, 0))
        entry = buckets.setdefault(bucket_start(day, period), [0, 0, 0.0, 0.0, 0, 0, 0, 0])
        for index, value in enumerate((modis, viirs, merged, frp, frp_n, 1, int(modis_seen), int(viirs_seen))):
            entry[index] += value
    series = []
    for begin, (modis, viirs, merged, frp, frp_n, days, modis_days, viirs_days) in buckets.items():
        usable = calibrated or modis_days == days
        series.append({
            "period_start": begin.isoformat(),
            "modis": modis if modis_days else None, "viirs": viirs if viirs_days else None,
            "total": modis + viirs, "harmonized": round(merged, 2) if usable else None,
            "frp_sum_mw": round(frp, 1), "frp_mean_mw": round(frp / frp_n, 2) if frp_n else None,
            "frp_observation_count": frp_n, "covered_days": days,
            "modis_days": modis_days, "viirs_days": viirs_days,
            "complete": days == bucket_length(begin, period),
        })
    return {"period": period, "calibrated": calibrated, "series": series,
            "covered_days": sum(row["covered_days"] for row in series), "data_available": bool(series)}
