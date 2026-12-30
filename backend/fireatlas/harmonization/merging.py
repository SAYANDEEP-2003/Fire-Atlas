"""Go through all stored hot spots, a year and a part of the world at a time, and write the sums that the pages read.

Working in portions keeps the memory small enough for a server with 1 GB: the whole
world has several hundred million hot spots, and a portion has one or two million.
"""
from __future__ import annotations

import zlib
from collections.abc import Iterator
from datetime import date

import numpy as np

from fireatlas import spots
from fireatlas.database import COLUMNS, Store, from_day, month_of, month_start, to_day
from fireatlas.harmonization.scale import Scale
from fireatlas.harmonization.seen import Seen, write_seen

BLOCK = 60                                   # a map block is 60 x 60 cells, which is 15 x 15 degrees
BLOCK_COLUMNS = COLUMNS // BLOCK
PORTION = 1_500_000                          # hot spots that are worked on together
CELL_YEAR = np.dtype([("day", "<u2"), ("modis", "<u2"), ("viirs", "<u2"), ("one", "<f4"), ("power", "<f4"), ("measured", "<u2")])
MAP = np.dtype([("cell", "<u4"), ("region", "<u2"), ("modis", "<u4"), ("viirs", "<u4"), ("one", "<f4")])

SHARED = np.dtype([("region", "<u2"), ("cell", "<u4"), ("month", "u1"), ("night", "u1"), ("target", "<u4"), ("source", "<u4")])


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

    NAMES = ("region", "cell", "day", "satellite", "night", "n", "power", "measured")

    def __init__(self, part: spots.Spots) -> None:
        order, starts = spots.grouped(part.region, cells := part.cell, part.day, part.satellite, part.night)
        known, at = (part.power != spots.NO_POWER)[order], order[starts]
        self.region, self.cell, self.day = part.region[at], cells[at].astype(np.int32), part.day[at]
        self.satellite, self.night = part.satellite[at], part.night[at]
        self.n = np.diff(np.append(starts, len(order))).astype(np.int32)
        self.power = (np.add.reduceat(np.where(known, part.power[order], 0), starts) / 100).astype(np.float32)
        self.measured = np.add.reduceat(known.astype(np.int32), starts)

    @classmethod
    def together(cls, parts: list[Counts]) -> Counts:
        """Counts of different days as one."""
        whole = cls.__new__(cls)
        for name in cls.NAMES:
            setattr(whole, name, np.concatenate([getattr(part, name) for part in parts]))
        return whole


def months_of(first: int, last: int) -> np.ndarray:
    """The month of every day from ``first`` to ``last``."""
    return np.array([from_day(day).month for day in range(first, last + 1)])


def _blocks(db: Store, first: int, last: int) -> list[list[int]]:
    """The blocks of the world with hot spots, put together so that a portion is never much larger than ``PORTION``."""
    sizes: dict[int, int] = {}
    for table in ("modis_spots", "viirs_spots"):
        for block, n in db.execute(f"""SELECT tile / 360 / 15 * {BLOCK_COLUMNS} + mod(tile, 360) / 15, sum(n) FROM {table}
                                       WHERE month BETWEEN %s AND %s GROUP BY 1""", (month_of(first), month_of(last))):
            sizes[block] = sizes.get(block, 0) + n
    found, size = [], PORTION
    for block, n in sorted(sizes.items()):
        if size + n > PORTION:
            found.append([])
            size = 0
        found[-1].append(block)
        size += n
    return found


def portions(db: Store, year: int) -> Iterator[Counts]:
    """The counts of one year, one part of the world after the other."""
    first, last = to_day(date(year, 1, 1)), to_day(date(year, 12, 31))
    for blocks in _blocks(db, first, last):
        tiles = [(block // BLOCK_COLUMNS * 15 + row) * 360 + block % BLOCK_COLUMNS * 15 + column
                 for block in blocks for row in range(15) for column in range(15)]
        parts = []
        for month in range(year * 12, year * 12 + 12):       # so that few hot spots are in memory at once
            found = list(spots.read(db, month_start(month), month_start(month + 1) - 1, tiles=tiles))
            if found:
                parts.append(Counts(spots.together(found)))
        if parts:
            yield Counts.together(parts)


def count_shared(db: Store, seen: Seen, years: list[int], terra_years: tuple[int, int]) -> None:
    """Count, on the days that both saw, MODIS beside each VIIRS satellite, and Terra beside both MODIS satellites."""
    db.execute("DELETE FROM shared WHERE year = ANY(%s)", (years,))
    for year in years:
        start = to_day(date(year, 1, 1))
        months = months_of(start, to_day(date(year, 12, 31)))
        for part, c in enumerate(portions(db, year)):
            month, flags, modis = months[c.day - start], seen.at(c.region, c.day), c.satellite < 2
            for name, code, both in (("NPP", 2, 3), ("N20", 3, 5), ("T", 0, 1)):
                if name == "T" and not terra_years[0] <= year <= terra_years[1]:
                    continue
                here = (flags & both == both) & (modis | (c.satellite == code))
                if not here.any():
                    continue
                keys = [values[here] for values in (c.region, c.cell, month, c.night)]
                order, begin = spots.grouped(*keys)
                rows = np.zeros(len(begin), SHARED)
                for column, values in zip(("region", "cell", "month", "night"), keys, strict=True):
                    rows[column] = values[order[begin]]
                for column, wanted in (("target", modis), ("source", c.satellite == code)):
                    rows[column] = np.add.reduceat((c.n * wanted)[here][order], begin)
                db.execute("INSERT INTO shared VALUES (%s, %s, %s, %s)", (name, year, part, pack_record(rows)))


def read_shared(db: Store, satellite: str, year: int) -> np.ndarray:
    parts = [unpack_record(row[0], SHARED) for row in
             db.execute("SELECT record FROM shared WHERE satellite = %s AND year = %s ORDER BY part", (satellite, year))]
    return np.concatenate(parts) if parts else np.zeros(0, SHARED)


def merge(db: Store, limit: int, years: list[int], seen: Seen | None = None, shown: Seen | None = None) -> None:
    """Write the merged record of some years. Each year is replaced as a whole or not at all.

    ``seen`` says which source saw which day, and ``shown`` is what the website is told of it.
    A year is added to that at the moment when its merged record is there.
    """
    scale = Scale(db, limit, seen=seen)
    for year in years:
        span = (to_day(date(year, 1, 1)), to_day(date(year, 12, 31)))
        with db.transaction():
            for table in ("merged_cell", "merged_month"):
                db.execute(f"DELETE FROM {table} WHERE year = %s", (year,))
            for table in ("merged_day", "merged_total"):
                db.execute(f"DELETE FROM {table} WHERE day BETWEEN %s AND %s", span)
            db.execute("CREATE TEMP TABLE part_total (LIKE merged_total) ON COMMIT DROP")
            for counts in portions(db, year):
                _write(db, year, counts, scale)
            db.execute("""INSERT INTO merged_total SELECT region_id, day, sum(modis), sum(viirs), sum(harmonized), sum(frp_sum), sum(frp_n)
                          FROM part_total GROUP BY region_id, day""")
            db.execute("DELETE FROM changed_year WHERE year = %s", (year,))
            db.execute("DROP TABLE part_total")
            if seen and shown:
                shown.flags[:] = shown.with_years([year], seen).flags
                write_seen(db, shown)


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
    for month_of_row in (month, np.zeros(len(month), month.dtype)):          # the twelve months, and as month 0 the whole year
        order, begin = spots.grouped(month_of_row, cell, region)
        first = order[begin]
        _write_maps(db, "merged_month (year, month, block, record)", (np.full(len(first), year), month_of_row[first]), cell[first],
                    region[first], *(np.add.reduceat(values[order], begin) for values in (n_modis, n_viirs, one)))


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
