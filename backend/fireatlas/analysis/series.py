"""Counts over time for an area: days, months, years and the burning calendar."""
from __future__ import annotations

from datetime import date

import numpy as np

from fireatlas.areas import Area, countries, region_ids
from fireatlas.database import COLUMNS, GRID, WORLD, Store, from_day, to_day
from fireatlas.harmonization.merging import CELL_YEAR, unpack_record
from fireatlas.harmonization.model import read_model
from fireatlas.harmonization.scorecard import expected_error
from fireatlas.harmonization.seen import read_seen
from fireatlas.places import country_numbers

Daily = dict[int, tuple[int, int, float, float, int]]  # day -> modis, viirs, harmonized, frp sum, frp count


def regions_for(db: Store, area: Area) -> list[int]:
    """The imported regions that the area really touches."""
    ids = region_ids(db, area)
    if area.is_whole or not ids:
        return ids
    cells = np.array(area.cells())
    cells = cells[::max(1, len(cells) // 20_000)]
    # Nine places in each cell show which countries it touches.
    inner = np.array([0.04, 0.125, 0.21])
    lon = (cells % COLUMNS * GRID - 180)[:, None, None] + inner[None, :, None]
    lat = (cells // COLUMNS * GRID - 90)[:, None, None] + inner[None, None, :]
    lon, lat = (np.broadcast_to(values, (len(cells), 3, 3)).ravel() for values in (lon, lat))
    codes = list(countries())
    touched = {WORLD if number == 0 else codes[number - 1] for number in np.unique(country_numbers(lon, lat)).tolist()}
    chosen = []
    for row in db.execute("SELECT * FROM region WHERE id = ANY(%s) ORDER BY id", (ids,)):
        known = row["code"] in codes or row["code"] == WORLD
        if row["code"] in touched or not known and ((lon >= row["west"]) & (lon <= row["east"]) & (lat >= row["south"]) & (lat <= row["north"])).any():
            chosen.append(row["id"])
    if not chosen:
        return chosen
    # When the whole world is stored, a sliver of a country between those nine places counts too.
    tiles = np.unique(cells // COLUMNS // 4 * 360 + cells % COLUMNS // 4).tolist()
    return sorted({*chosen, *(row[0] for row in db.execute("""SELECT DISTINCT region_id FROM region_tile WHERE tile = ANY(%s)
        AND region_id = ANY(%s) AND EXISTS (SELECT 1 FROM region WHERE code = %s)""", (tiles, ids, WORLD)))})


def daily_counts(db: Store, area: Area, regions: list[int],
                 first: int | None = None, last: int | None = None) -> Daily:
    if not regions:
        return {}
    first, last = first if first is not None else -10 ** 6, last if last is not None else 10 ** 6
    if area.is_whole:
        # The whole world is every row, and without a list of countries it is added up three times as fast.
        some = "region_id = ANY(%s) AND" if area.region else ""
        return {row[0]: tuple(row)[1:] for row in db.execute(
            f"""SELECT day, sum(modis), sum(viirs), sum(harmonized), sum(frp_sum), sum(frp_n) FROM merged_total
                WHERE {some} day BETWEEN %s AND %s GROUP BY day""", (*([regions] if some else []), first, last))}
    years = (from_day(max(first, 0)).year, from_day(min(last, 30_000)).year)
    parts = []
    for year, record in db.execute("""SELECT year, record FROM merged_cell
                                      WHERE cell = ANY(%s) AND region_id = ANY(%s) AND year BETWEEN %s AND %s""",
                                   (area.cells(), regions, *years)):
        rows = unpack_record(record, CELL_YEAR)
        parts.append((rows, to_day(date(year, 1, 1)) + rows["day"].astype(np.int64)))
    if not parts:
        return {}
    rows, days = np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
    wanted = (days >= first) & (days <= last)
    rows, (days, at) = rows[wanted], np.unique(days[wanted], return_inverse=True)
    sums = [np.bincount(at, rows[name], len(days)).tolist() for name in ("modis", "viirs", "one", "power", "measured")]
    return {day: (int(m), int(v), one, power, int(n)) for day, m, v, one, power, n in zip(days.tolist(), *sums, strict=True)}


def known_days(db: Store, regions: list[int]) -> dict[int, tuple[bool, bool]]:
    """Days that are known for every region of the area, and which sensors saw them."""
    if not regions:
        return {}
    seen = read_seen(db, regions)
    modis, viirs = ((seen.flags & flag > 0).all(axis=0).tolist() for flag in (1, 6))
    return {day: (modis[day - seen.first], viirs[day - seen.first]) for day in seen.known.tolist()}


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


def time_series(db: Store, area: Area, start: date | None = None, end: date | None = None,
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
            "scale_error_percent": expected_error(model, None if area.is_whole else len(area.cells())) if calibrated else None,
            "covered_days": sum(row["covered_days"] for row in series), "data_available": bool(series)}
