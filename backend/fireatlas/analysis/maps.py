"""What the map draws: grid cells, the months of a year, unusual and steady places, and single detections."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from datetime import date

import numpy as np

from fireatlas import spots
from fireatlas.analysis.series import regions_for
from fireatlas.areas import Area, AreaError
from fireatlas.config import get_settings
from fireatlas.database import COLUMNS, MOST_SPOTS, ROWS, Store, cell_bounds, from_day, to_day
from fireatlas.harmonization.merging import MAP, block_of, months_of, unpack_record
from fireatlas.harmonization.model import modis_limit, read_model
from fireatlas.harmonization.scale import Scale
from fireatlas.harmonization.seen import read_seen, stored_days

SATELLITE_NAMES = ("Terra", "Aqua", "Suomi NPP", "NOAA-20")
STEADY_YEARS, STEADY_MONTHS = 5, 10
SENSORS = {"ALL": ("MODIS", "VIIRS"), "MODIS": ("MODIS",), "VIIRS": ("VIIRS",)}


Span = tuple[int, int]


def _split(start: date, end: date) -> tuple[Span | None, list[Span], list[Span]]:
    """A period as whole years and whole months, which are summed already, and the days left over.

    Years are given as numbers, months as year * 12 + month - 1, and days as days since 1970.
    """
    first, last = to_day(start), to_day(end)
    begin = start.year * 12 + start.month - (start.day == 1)              # the first whole month
    stop = end.year * 12 + end.month - (from_day(last + 1).day != 1)      # the month after the last whole one
    if begin >= stop:
        return None, [], [(first, last)]
    edge = [to_day(date(m // 12, m % 12 + 1, 1)) for m in (begin, stop)]
    days = [span for span in ((first, edge[0] - 1), (edge[1], last)) if span[0] <= span[1]]
    year, after = -(-begin // 12), stop // 12
    if year >= after:
        return None, [(begin, stop - 1)], days
    months = [span for span in ((begin, year * 12 - 1), (after * 12, stop - 1)) if span[0] <= span[1]]
    return (year, after - 1), months, days


def map_blocks(area: Area) -> list[int] | None:
    """The blocks of the world that an area touches, or None for all of them."""
    return None if area.is_whole else np.unique(block_of(np.array(area.cells()))).tolist()


def _records(db: Store, table: str, when: str, values: tuple, regions: list[int] | None, blocks: list[int] | None,
             cells: np.ndarray | None, names: tuple[str, ...] = ()) -> Iterator[tuple[list, np.ndarray]]:
    """Packed cells of ``merged_day`` or ``merged_month``, one piece after the other, with the asked columns beside them."""
    where, more = ("", ()) if blocks is None else ("AND block = ANY(%s)", (blocks,))
    for *named, record in db.execute(f"SELECT {''.join(name + ', ' for name in names)}record FROM {table} WHERE {when} {where}",
                                     (*values, *more)):
        rows = unpack_record(record, MAP)
        if regions is not None:
            rows = rows[np.isin(rows["region"], regions)]
        if cells is not None:
            rows = rows[np.isin(rows["cell"], cells)]
        yield named, rows


def monthly_cells(db: Store, area: Area, regions: list[int], years: Span, month: int | None = None) -> np.ndarray:
    """The cells of an area for each month of some years, or for one calendar month of them."""
    when, values = ("year BETWEEN %s AND %s AND month > 0", years) if month is None else ("year BETWEEN %s AND %s AND month = %s", (*years, month))
    parts = [np.zeros(0, WIDE)]
    for (year, its_month), rows in _records(db, "merged_month", when, values, regions, map_blocks(area),
                                            None if area.is_whole else np.array(area.cells()), ("year", "month")):
        part = np.zeros(len(rows), WIDE)
        for name in MAP.names:
            part[name] = rows[name]
        part["year"], part["month"] = year, its_month
        parts.append(part)
    return np.concatenate(parts)


def cell_sums(db: Store, start: date, end: date, regions: list[int] | None = None, blocks: list[int] | None = None,
              cells: np.ndarray | None = None, by_region: bool = False) -> np.ndarray:
    """Everything of the period added up per cell. ``regions``, ``blocks`` and ``cells`` limit it to a part of the world.

    With ``by_region``, a cell on a border has a row for each country in it. That is for short periods.
    """
    years, months, days = _split(start, end)
    asked = [("merged_day", "day BETWEEN %s AND %s", span) for span in days]
    asked += [("merged_month", "month > 0 AND year * 12 + month - 1 BETWEEN %s AND %s AND year BETWEEN %s AND %s",
               (*span, span[0] // 12, span[1] // 12)) for span in months]
    asked += [("merged_month", "month = 0 AND year BETWEEN %s AND %s", years)] if years else []
    if by_region:
        rows = np.concatenate([np.zeros(0, MAP), *(rows for table, when, values in asked
                                                   for _, rows in _records(db, table, when, values, regions, blocks, cells))])
        order, starts = spots.grouped(rows["cell"], rows["region"])
        result = np.zeros(len(starts), WIDE)
        for name in ("cell", "region"):
            result[name] = rows[name][order[starts]]
        for name in ("modis", "viirs", "one"):
            result[name] = np.add.reduceat(rows[name][order], starts) if len(starts) else 0
        return result
    totals = {name: np.zeros(ROWS * COLUMNS) for name in ("modis", "viirs", "one")}
    waiting: list[np.ndarray] = []

    def add() -> None:
        rows = np.concatenate(waiting) if waiting else np.zeros(0, MAP)
        for name, total in totals.items():
            total += np.bincount(rows["cell"], rows[name], ROWS * COLUMNS)
        waiting.clear()

    for table, when, values in asked:
        for _, rows in _records(db, table, when, values, regions, blocks, cells):
            waiting.append(rows)
            if len(waiting) >= 300:
                add()
    add()
    found = np.flatnonzero(totals["modis"] + totals["viirs"])
    result = np.zeros(len(found), WIDE)
    result["cell"] = found
    for name, total in totals.items():
        result[name] = total[found]
    return result


WIDE = np.dtype([("cell", "<i8"), ("region", "<i4"), ("modis", "<i8"), ("viirs", "<i8"), ("one", "<f8"), ("year", "<i4"), ("month", "<i4")])


def grid(db: Store, area: Area, start: date, end: date) -> list[dict]:
    """All detections of the period added up per 0.25 degree cell."""
    regions = regions_for(db, area)
    if not regions:
        return []
    result = []
    cells = None if area.is_whole else np.array(area.cells())
    for cell, _, modis, viirs, merged, *_ in cell_sums(db, start, end, regions, map_blocks(area), cells).tolist():
        west, south, _, _ = cell_bounds(cell)
        result.append({"west": west, "south": south, "modis": modis, "viirs": viirs, "harmonized": round(merged, 2)})
    return result


def difference_grid(db: Store, area: Area, year: int, month: int) -> dict:
    """Each cell's month minus the median of the same month in earlier complete years."""
    regions = regions_for(db, area)
    if not regions:
        return {"years": [], "cells": []}
    complete = read_seen(db, regions).complete(month)
    years = [y for y in complete if y < year]
    if len(years) < 5 or year not in complete:
        return {"years": years, "cells": []}
    values: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    rows = monthly_cells(db, area, regions, (0, 9999), month)
    for cell, then, total in zip(rows["cell"].tolist(), rows["year"].tolist(), rows["one"].tolist(), strict=True):
        values[cell][then] += total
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


def year_grid(db: Store, area: Area, year: int) -> list[dict]:
    """The twelve months of a year per cell, so that the map can play them without asking again."""
    regions = regions_for(db, area)
    if not regions:
        return []
    months: dict[int, list[float]] = defaultdict(lambda: [0.0] * 12)
    rows = monthly_cells(db, area, regions, (year, year))
    for cell, month, total in zip(rows["cell"].tolist(), rows["month"].tolist(), rows["one"].tolist(), strict=True):
        months[cell][month - 1] += total
    corners = {cell: cell_bounds(cell) for cell in months}
    return [{"west": corners[cell][0], "south": corners[cell][1], "months": [round(value, 2) for value in values]} for cell, values in months.items()]


def steady_cells(db: Store, area: Area) -> dict:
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
    complete = read_seen(db, regions).complete()
    years = complete[-STEADY_YEARS:]
    if len(years) < 3:
        return nothing
    rows = monthly_cells(db, area, regions, (years[0], years[-1]))
    rows = rows[rows["one"] > 0]
    totals: dict[int, float] = defaultdict(float)
    for cell, total in zip(rows["cell"].tolist(), rows["one"].tolist(), strict=True):
        totals[cell] += total
    seen: dict[int, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
    for cell, then, month in zip(rows["cell"].tolist(), rows["year"].tolist(), rows["month"].tolist(), strict=True):
        seen[cell][month].add(then)
    steady = [cell for cell, by_month in seen.items()
              if sum(len(then) * 2 > len(years) for then in by_month.values()) >= STEADY_MONTHS]
    everything = sum(totals.values())
    cells = [{"west": cell_bounds(cell)[0], "south": cell_bounds(cell)[1], "per_year": round(totals[cell] / len(years), 1)}
             for cell in sorted(steady, key=lambda cell: -totals[cell])]
    return {"years": years, "cells": cells,
            "share": sum(totals[cell] for cell in steady) / everything if everything else None}


def _days(db: Store, regions: list[int], start: date | None, end: date | None) -> tuple[int, int] | None:
    """The stored days of the period."""
    limits = stored_days(db, regions)
    if not limits:
        return None
    first, last = limits
    first, last = max(first, to_day(start) if start else first), min(last, to_day(end) if end else last)
    return (first, last) if first <= last else None


def tiles_of(db: Store, area: Area, regions: list[int]) -> list[int] | None:
    """The 1 degree squares that an area touches."""
    if area.extent is None:
        return [row[0] for row in db.execute("SELECT DISTINCT tile FROM region_tile WHERE region_id = ANY(%s)", (regions,))] if area.region else None
    west, south, east, north = area.extent
    rows = range(int(south + 90), min(179, int(north + 90)) + 1)
    columns = range(int(west + 180), int(east + 180) + 1)
    return sorted({row * 360 + min(359, column) if east <= 180 else row * 360 + column % 360 for row in rows for column in columns})


def found_spots(db: Store, area: Area, start: date | None, end: date | None, sensor: str = "ALL", every: int = 1,
                regions: list[int] | None = None) -> Iterator[spots.Spots]:
    """The stored hot spots that are in the area, in portions. The shape of the area is tested for every single one."""
    regions = regions_for(db, area) if regions is None else regions
    days = _days(db, regions, start, end) if regions else None
    if not days:
        return
    tiles = tiles_of(db, area, regions)
    if spots.how_many(db, *days, regions=regions, tiles=tiles, sensors=SENSORS[sensor]) > MOST_SPOTS[bool(get_settings().public_site)]:
        raise AreaError("There are too many hot spots in this choice to list each one. Choose a smaller area or fewer days.")
    for part in spots.read(db, *days, regions=regions, tiles=tiles, sensors=SENSORS[sensor]):
        if not area.is_whole:
            part = part.take(area.contains(part.lon / spots.STEPS - 180, part.lat / spots.STEPS - 90))
        if every > 1:
            # Mixes position and time, so the sample is spread evenly instead of taking the newest.
            part = part.take((part.lat * 31 + part.lon * 17 + part.minute) % every == 0)
        if len(part):
            yield part


def sensor_facts(db: Store, regions: list[int], start: date | None, end: date | None) -> dict:
    """Count, fire power, share at night and satellites of each sensor, for whole regions."""
    result: dict = {"modis": None, "viirs": None}
    rows = db.execute("""SELECT satellite, sum(n), sum(n) FILTER (WHERE daynight = 'N'), sum(power_sum), sum(power_n), max(power_max)
                         FROM day_count WHERE region_id = ANY(%s) AND day BETWEEN %s AND %s GROUP BY satellite""",
                      (regions, to_day(start) if start else -10 ** 6, to_day(end) if end else 10 ** 6)).fetchall()
    for sensor, codes in (("modis", ("T", "A")), ("viirs", ("NPP", "N20"))):
        own = {row[0]: [int(value or 0) for value in row[1:]] for row in rows if row[0] in codes}
        if own:
            n, night, power, measured, _ = (sum(column) for column in zip(*own.values(), strict=True))
            result[sensor] = {
                "detections": n, "mean_frp_mw": power / 100 / measured if measured else None,
                "max_frp_mw": max(row[4] for row in own.values()) / 100 if measured else None, "night_share": night / n,
                "satellites": {SATELLITE_NAMES[spots.SATELLITES.index(code)]: own[code][0] for code in codes if code in own}}
    return result


def count_detections(db: Store, area: Area, start: date | None, end: date | None, sensor: str) -> int:
    if not area.is_whole:
        return sum(len(part) for part in found_spots(db, area, start, end, sensor))
    satellites = {"ALL": ["T", "A", "NPP", "N20"], "MODIS": ["T", "A"], "VIIRS": ["NPP", "N20"]}[sensor]
    return db.execute("""SELECT coalesce(sum(n), 0) FROM day_count WHERE region_id = ANY(%s) AND satellite = ANY(%s)
                         AND day BETWEEN %s AND %s""", (regions_for(db, area), satellites, to_day(start) if start else -10 ** 6,
                                                      to_day(end) if end else 10 ** 6)).fetchone()[0]


def detections(db: Store, area: Area, start: date | None, end: date | None, sensor: str = "ALL",
               every: int = 1) -> Iterator[dict]:
    """Single detections with their MODIS-equivalent weight. ``every`` = 5 takes an even fifth of them."""
    regions = regions_for(db, area)
    days = _days(db, regions, start, end) if regions else None
    if not days:
        return
    first, last = days
    scale = Scale(db, modis_limit(read_model(db)), regions)
    months = months_of(first, last)
    early = {tuple(row) for row in db.execute("""SELECT region_id, source, day FROM coverage WHERE region_id = ANY(%s)
                AND day BETWEEN %s AND %s AND quality = 'near-real-time'""", (regions, first, last))}
    for part in found_spots(db, area, start, end, sensor, every):
        weight = scale.weights(part.region, part.day, months[part.day - first], part.cell, part.satellite, part.night)
        columns = (part.region, part.day, part.minute, part.satellite, part.lat, part.lon, part.confidence, part.power, part.night, weight)
        for region, day, minute, satellite, lat, lon, confidence, power, night, one in zip(*(c.tolist() for c in columns), strict=True):
            source = ("MODIS", "MODIS", "SNPP", "NOAA20")[satellite]
            yield {
                "acq_datetime": f"{from_day(day)}T{minute // 60:02d}:{minute % 60:02d}:00Z",
                "latitude": round(lat / spots.STEPS - 90, 5), "longitude": round(lon / spots.STEPS - 180, 5),
                "sensor": "MODIS" if satellite < 2 else "VIIRS",
                "satellite": SATELLITE_NAMES[satellite], "confidence": spots.confidence_text(confidence),
                "frp_mw": None if power == spots.NO_POWER else power / 100,
                "daynight": "N" if night else "D", "quality": "near-real-time" if (region, source, day) in early else "standard",
                "modis_equivalent": round(one, 4),
            }
