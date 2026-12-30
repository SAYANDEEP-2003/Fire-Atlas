"""Which source saw which day, for every region.

One row of ``seen`` holds all days of a region, a byte for each: 1 for MODIS, 2 for
Suomi NPP and 4 for NOAA-20, added together. No byte, or 0, means that the day is unknown.
A day stays unknown until it is part of the merged record. Without this, a year that is
still being loaded would look like a year without any fire.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np

from fireatlas.database import WORLD, Store, from_day, to_day

FLAGS = {"MODIS": 1, "SNPP": 2, "NOAA20": 4}


@dataclass
class Seen:
    regions: np.ndarray            # region numbers, in rising order
    first: int                     # the day of the first column
    flags: np.ndarray              # one row for each region, one column for each day

    @property
    def last(self) -> int:
        return self.first + self.flags.shape[1] - 1

    @property
    def known(self) -> np.ndarray:
        """The days that are known for all of these regions."""
        return self.first + np.flatnonzero((self.flags > 0).all(axis=0)) if len(self.regions) else np.zeros(0, np.int64)

    def at(self, region: np.ndarray, day: np.ndarray) -> np.ndarray:
        row, column = np.searchsorted(self.regions, region), day - self.first
        inside = (column >= 0) & (column < self.flags.shape[1])
        return np.where(inside, self.flags[row, np.clip(column, 0, self.flags.shape[1] - 1)], 0)

    def with_years(self, years: list[int], other: Seen) -> Seen:
        """The same, but with what ``other`` says about these years."""
        flags = self.flags.copy()
        for year in years:
            begin, end = (min(max(to_day(date(year + i, 1, 1)) - self.first, 0), flags.shape[1]) for i in (0, 1))
            day = np.arange(begin, end) + self.first
            flags[:, begin:end] = 0
            for row, region in enumerate(self.regions):
                if region in other.regions and other.flags.shape[1]:
                    flags[row, begin:end] = other.at(np.full(len(day), region), day)
        return Seen(self.regions, self.first, flags)

    def complete(self, month: int | None = None) -> list[int]:
        """The years, or the years of one calendar month, of which every day is known."""
        known, whole = set(self.known.tolist()), []
        for year in range(from_day(self.first).year, from_day(self.last).year + 1):
            begin = date(year, month or 1, 1).toordinal()
            end = (date(year, month + 1, 1) if month and month < 12 else date(year + 1, 1, 1)).toordinal()
            shift = date(1970, 1, 1).toordinal()
            if known.issuperset(range(begin - shift, end - shift)):
                whole.append(year)
        return whole


def coverage_flags(db: Store) -> Seen:
    """What the imports say. An import of the whole world counts for every region."""
    first, last = db.execute("SELECT min(day), max(day) FROM coverage").fetchone()
    regions = np.array([row[0] for row in db.execute("SELECT id FROM region ORDER BY id")] or [0])
    if first is None:
        return Seen(regions, 0, np.zeros((len(regions), 0), np.uint8))
    flags = np.zeros((len(regions), last - first + 1), np.uint8)
    for region, code, source, days in db.execute("""SELECT region_id, code, source, array_agg(day) FROM coverage
                                                    JOIN region ON region.id = region_id GROUP BY 1, 2, 3"""):
        row = slice(None) if code == WORLD else np.searchsorted(regions, region)
        flags[row, np.array(days) - first] |= FLAGS[source]
    return Seen(regions, first, flags)


def write_seen(db: Store, seen: Seen) -> None:
    db.execute("DELETE FROM seen")
    with db.cursor() as cursor, cursor.copy("COPY seen (region_id, first_day, flags) FROM STDIN") as copy:
        for region, flags in zip(seen.regions.tolist(), seen.flags, strict=True):
            days = np.flatnonzero(flags)
            if len(days):
                copy.write_row((region, seen.first + int(days[0]), flags[days[0]:days[-1] + 1].tobytes()))


def stored_days(db: Store, regions: list[int]) -> tuple[int, int] | None:
    """The first and the last day that is stored for any of these regions."""
    first, last = db.execute("SELECT min(first_day), max(first_day + length(flags) - 1) FROM seen WHERE region_id = ANY(%s)",
                             (regions,)).fetchone()
    return (first, last) if first is not None else None


def read_seen(db: Store, regions: list[int] | None = None) -> Seen:
    rows = db.execute("SELECT region_id, first_day, flags FROM seen " + ("" if regions is None else "WHERE region_id = ANY(%s) ")
                      + "ORDER BY region_id", () if regions is None else (regions,)).fetchall()
    if not rows or (regions is not None and len(rows) < len(set(regions))):
        return Seen(np.array([row[0] for row in rows] or [0]), 0, np.zeros((max(1, len(rows)), 0), np.uint8))
    first = min(row[1] for row in rows)
    flags = np.zeros((len(rows), max(row[1] + len(row[2]) for row in rows) - first), np.uint8)
    for line, (_, begin, days) in zip(flags, rows, strict=True):
        line[begin - first:begin - first + len(days)] = np.frombuffer(days, np.uint8)
    return Seen(np.array([row[0] for row in rows]), first, flags)
