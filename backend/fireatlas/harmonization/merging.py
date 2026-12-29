"""Go through all stored hot spots, a year and a band of the world at a time, and write the sums that the pages read.

Working in portions keeps the memory small: the whole world has several hundred
million hot spots, and one year of one band has a few million at most.
"""
from __future__ import annotations

import zlib
from collections.abc import Iterator
from datetime import date

import numpy as np

from fireatlas import spots
from fireatlas.database import COLUMNS, Store, from_day, to_day
from fireatlas.harmonization.scale import Scale

BLOCK = 60                                   # a map block is 60 x 60 cells, which is 15 x 15 degrees
BLOCK_COLUMNS = COLUMNS // BLOCK
BANDS = [range(row * 360, (row + 30) * 360) for row in range(0, 180, 30)]
CELL_YEAR = np.dtype([("day", "<u2"), ("modis", "<u2"), ("viirs", "<u2"), ("one", "<f4"), ("power", "<f4"), ("measured", "<u2")])
MAP = np.dtype([("cell", "<u4"), ("region", "<u2"), ("modis", "<u4"), ("viirs", "<u4"), ("one", "<f4")])


def pack_record(rows: np.ndarray) -> bytes:
    """Rows as compressed bytes, with equal bytes beside each other."""
    return zlib.compress(np.ascontiguousarray(rows).view("u1").reshape(len(rows), -1).T.tobytes(), 6)


def unpack_record(data: bytes, kind: np.dtype) -> np.ndarray:
    raw = np.frombuffer(zlib.decompress(data), "u1").reshape(kind.itemsize, -1)
    return np.ascontiguousarray(raw.T).view(kind).ravel()


def block_of(cell: np.ndarray) -> np.ndarray:
    return cell // COLUMNS // BLOCK * BLOCK_COLUMNS + cell % COLUMNS // BLOCK


class Counts:
    """Detections per region, cell, day, satellite and pass, with their fire power."""

    def __init__(self, portions: list[spots.Spots]) -> None:
        columns = [np.concatenate([getattr(p, name) for p in portions]) for name in ("region", "day", "satellite", "night", "power")]
        cell = np.concatenate([p.cell for p in portions])
        region, day, satellite, night, power = columns
        order, starts = spots.grouped(region, cell, day, satellite, night)
        power = np.where(power == spots.NO_POWER, 0, power)[order]
        measured = (columns[4] != spots.NO_POWER)[order]
        at = order[starts]
        self.region, self.cell, self.day, self.satellite, self.night = region[at], cell[at], day[at], satellite[at], night[at]
        self.n = np.diff(np.append(starts, len(order)))
        self.power = np.add.reduceat(power, starts) / 100 if len(starts) else np.zeros(0)
        self.measured = np.add.reduceat(measured.astype(np.int64), starts) if len(starts) else np.zeros(0, np.int64)


def months_of(first: int, last: int) -> np.ndarray:
    """The month of every day from ``first`` to ``last``."""
    return np.array([from_day(day).month for day in range(first, last + 1)])


def portions(db: Store, years: list[int] | None = None) -> Iterator[tuple[int, Counts]]:
    """The counts of one year and band after the other."""
    limits = db.execute("SELECT min(day), max(day) FROM day_count").fetchone()
    if limits[0] is None:
        return
    for year in range(from_day(limits[0]).year, from_day(limits[1]).year + 1):
        if years is not None and year not in years:
            continue
        first, last = to_day(date(year, 1, 1)), to_day(date(year, 12, 31))
        for band in BANDS:
            found = list(spots.read(db, first, last, tiles=band))
            if found:
                yield year, Counts(found)


def count_shared(db: Store, stable_year: int, with_drift: list[str], terra_years: tuple[int, int]) -> None:
    """Count, on the days that both saw, MODIS beside each VIIRS satellite, and Terra beside both MODIS satellites.

    ``shared_month`` lives as long as the connection. The factors and all their tests are made from it.
    """
    db.execute("DROP TABLE IF EXISTS shared_month")
    db.execute("""CREATE TEMP TABLE shared_month (satellite text, year integer, month integer, region_id integer, cell integer,
                                                  daynight text, target integer, source integer)""")
    first, last = db.execute("SELECT min(day), max(day) FROM regime").fetchone()
    if first is None:
        return
    drift_years = range(stable_year + 1, from_day(last).year + 1) if with_drift else ()
    years = sorted({*range(from_day(first).year, stable_year + 1), *drift_years})
    scale = Scale(db, 0, first, last)
    for year, c in portions(db, years):
        start = to_day(date(year, 1, 1))
        month = months_of(start, to_day(date(year, 12, 31)))[c.day - start]
        flags = scale.seen[np.searchsorted(scale.regions, c.region), c.day - first]
        modis = c.satellite < 2
        for name, code, seen in (("NPP", 2, 3), ("N20", 3, 5), ("T", 0, 1)):
            if name == "T" and not terra_years[0] <= year <= terra_years[1]:
                continue
            if name != "T" and year > stable_year and name not in with_drift:
                continue
            both = (flags & seen == seen) & (modis | (c.satellite == code))
            if not both.any():
                continue
            keys = [values[both] for values in (c.region, c.cell, month, c.night)]
            order, starts = spots.grouped(*keys)
            target, source = ((c.n * wanted)[both][order] for wanted in (modis, c.satellite == code))
            columns = [keys[i][order[starts]].tolist() for i in range(4)]
            with db.cursor() as cursor, cursor.copy("COPY shared_month FROM STDIN") as copy:
                for region, cell, m, night, t, s in zip(*columns, np.add.reduceat(target, starts).tolist(),
                                                       np.add.reduceat(source, starts).tolist(), strict=True):
                    copy.write_row((name, year, m, region, cell, "N" if night else "D", t, s))
    db.execute("ANALYZE shared_month")


def merge(db: Store, limit: int, years: list[int] | None = None) -> None:
    """Write the merged record, for all years or only for some."""
    span = "" if years is None else "WHERE year = ANY(%s)"
    values = () if years is None else (years,)
    for table in ("merged_cell", "merged_month"):
        db.execute(f"DELETE FROM {table} {span}", values)
    for table in ("merged_day", "merged_total"):
        db.execute(f"DELETE FROM {table} {span and 'WHERE day IN (SELECT day FROM calendar ' + span + ')'}", values)
    first, last = db.execute("SELECT min(day), max(day) FROM regime").fetchone()
    if first is None:
        return
    scale = Scale(db, limit, first, last)
    db.execute("CREATE TEMP TABLE part_total (LIKE merged_total) ON COMMIT DROP")
    for year, c in portions(db, years):
        _write(db, year, c, scale)
    db.execute("""INSERT INTO merged_total SELECT region_id, day, sum(modis), sum(viirs), sum(harmonized), sum(frp_sum), sum(frp_n)
                  FROM part_total GROUP BY region_id, day""")
    db.execute("DROP TABLE part_total")


def _write(db: Store, year: int, c: Counts, scale: Scale) -> None:
    start = to_day(date(year, 1, 1))
    month = months_of(start, to_day(date(year, 12, 31)))[c.day - start]
    one = c.n * scale.weights(c.region, c.day, month, c.cell, c.satellite, c.night)
    modis = c.satellite < 2
    order, starts = spots.grouped(c.cell, c.region, c.day)     # satellites and passes together

    def total(values):
        return np.add.reduceat(values[order], starts)
    at = order[starts]
    cell, region, day, month = c.cell[at], c.region[at], c.day[at], month[at]
    n_modis, n_viirs, one, power, measured = total(c.n * modis), total(c.n * ~modis), total(one), total(c.power), total(c.measured)
    clip = lambda values: np.minimum(values, 65535)  # noqa: E731

    rows = np.zeros(len(at), CELL_YEAR)
    for name, values in (("day", day - start), ("modis", clip(n_modis)), ("viirs", clip(n_viirs)), ("one", one), ("power", power),
                         ("measured", clip(measured))):
        rows[name] = values
    begin = np.flatnonzero(np.concatenate(([True], (cell[1:] != cell[:-1]) | (region[1:] != region[:-1]))))
    with db.cursor() as cursor, cursor.copy("COPY merged_cell (cell, year, region_id, record) FROM STDIN") as copy:
        for a, b in zip(begin.tolist(), np.append(begin[1:], len(rows)).tolist(), strict=True):
            copy.write_row((int(cell[a]), year, int(region[a]), pack_record(rows[a:b])))

    _write_maps(db, "merged_day (day, block, record)", (day,), cell, region, n_modis, n_viirs, one)
    order, begin = spots.grouped(region, day)
    columns = [region[order[begin]].tolist(), day[order[begin]].tolist()]
    columns += [np.add.reduceat(values[order], begin).tolist() for values in (n_modis, n_viirs, one, power, measured)]
    with db.cursor() as cursor, cursor.copy("COPY part_total (region_id, day, modis, viirs, harmonized, frp_sum, frp_n) FROM STDIN") as copy:
        for row in zip(*columns, strict=True):
            copy.write_row(row)
    order, begin = spots.grouped(month, cell, region)
    first = order[begin]
    _write_maps(db, "merged_month (year, month, block, record)", (np.full(len(first), year), month[first]), cell[first], region[first],
                *(np.add.reduceat(values[order], begin) for values in (n_modis, n_viirs, one)))


def _write_maps(db: Store, table: str, when: tuple, cell, region, modis, viirs, one) -> None:
    """Pack the cells of each day or month, one piece for every block of the world."""
    rows = np.zeros(len(cell), MAP)
    for name, values in (("cell", cell), ("region", region), ("modis", modis), ("viirs", viirs), ("one", one)):
        rows[name] = values
    keys = (*when, block_of(cell))
    order, begin = spots.grouped(*keys)
    rows, names = rows[order], [key[order[begin]].tolist() for key in keys]
    with db.cursor() as cursor, cursor.copy(f"COPY {table} FROM STDIN") as copy:
        for *name, a, b in zip(*names, begin.tolist(), np.append(begin[1:], len(rows)).tolist(), strict=True):
            copy.write_row((*name, pack_record(rows[a:b])))
