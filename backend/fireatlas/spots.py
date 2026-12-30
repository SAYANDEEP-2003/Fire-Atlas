"""How hot spots are packed: all of one tile, month and satellite in one short piece of bytes.

A hot spot is 14 bytes: the day of the month, its place inside the tile in steps of
0.00001 degree (about 1 m), the minute of the day, the fire power in steps of 0.01 MW, the confidence, and
whether it was night and whether Aqua saw it. The bytes are stored column by column,
because then they compress well, and compressed only when that makes them shorter.
Nothing that FIRMS reports in these columns is lost.
"""
from __future__ import annotations

import zlib
from bisect import bisect_left
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from fireatlas.database import COLUMNS, Store, month_of, month_start

STEPS = 100_000                    # place steps per degree
NO_POWER = 0xFFFFFF
CONFIDENCE = {"n": 101, "nominal": 101, "h": 102, "high": 102}   # MODIS gives 0 to 100 instead
WIDTHS = (1, 3, 3, 2, 3, 1, 1)     # day of the month, latitude, longitude, minute, power, confidence, flags
SIZE = sum(WIDTHS)
CODES = {"T": 0, "A": 1, "NPP": 2, "N20": 3}
SATELLITES = ("T", "A", "NPP", "N20")


@dataclass
class Spots:
    """Hot spots as columns of equal length. ``satellite`` holds the numbers of ``CODES``."""

    region: np.ndarray
    day: np.ndarray
    satellite: np.ndarray
    lat: np.ndarray                # steps from 90 S
    lon: np.ndarray                # steps from 180 W
    minute: np.ndarray
    power: np.ndarray              # 0.01 MW
    confidence: np.ndarray
    night: np.ndarray

    def __len__(self) -> int:
        return len(self.day)

    def take(self, which: np.ndarray) -> Spots:
        return Spots(*(getattr(self, name)[which] for name in self.__dataclass_fields__))

    @property
    def month(self) -> np.ndarray:
        """Year * 12 + month - 1 of every hot spot."""
        whole = self.day.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
        return whole + 1970 * 12

    @property
    def cell(self) -> np.ndarray:
        return np.minimum(self.lat // (STEPS // 4), 719) * COLUMNS + np.minimum(self.lon // (STEPS // 4), 1439)

    @property
    def tile(self) -> np.ndarray:
        return np.minimum(self.lat // STEPS, 179) * 360 + np.minimum(self.lon // STEPS, 359)


def from_detections(region: int, detections: Sequence) -> Spots:
    """Columns from the rows of a FIRMS file, each hot spot once and in a fixed order."""
    def column(values, kind=np.int64):
        return np.fromiter(values, kind, len(detections))
    spots = Spots(
        region=np.full(len(detections), region, np.int32), day=column((d.day for d in detections), np.int32),
        satellite=column((CODES[d.satellite] for d in detections), np.int8),
        lat=column(round((d.lat + 90) * STEPS) for d in detections), lon=column(round((d.lon + 180) * STEPS) for d in detections),
        minute=column((d.minute for d in detections), np.int32),
        power=column(NO_POWER if d.frp is None else min(NO_POWER - 1, round(d.frp * 100)) for d in detections),
        confidence=column((confidence_number(d.confidence) for d in detections), np.int16),
        night=column((d.daynight == "N" for d in detections), bool))
    return in_order(spots)


def in_order(spots: Spots) -> Spots:
    """Each hot spot once and in a fixed order."""
    order = np.lexsort((spots.lon, spots.lat, spots.minute, spots.satellite, spots.tile, spots.day))
    spots = spots.take(order)
    if len(spots) > 1:
        same = np.ones(len(spots) - 1, bool)
        for name in ("day", "satellite", "minute", "lat", "lon"):
            values = getattr(spots, name)
            same &= values[1:] == values[:-1]
        spots = spots.take(np.concatenate(([True], ~same)))
    return spots


def together(parts: list[Spots]) -> Spots:
    return Spots(*(np.concatenate([getattr(part, name) for part in parts]) for name in Spots.__dataclass_fields__))


def confidence_number(text: str) -> int:
    value = text.strip().lower()
    return CONFIDENCE[value] if value in CONFIDENCE else min(100, max(0, round(float(value))))


def power_number(text: str) -> int:
    """The fire power in steps of 0.01 MW, from the text of a FIRMS file."""
    try:
        return min(NO_POWER - 1, round(max(0.0, float(text)) * 100))
    except ValueError:
        return NO_POWER


def confidence_text(value: int) -> str:
    return {101: "n", 102: "h"}.get(value, str(value))


def pack(spots: Spots) -> bytes:
    """The hot spots of one tile, month and satellite (Terra and Aqua together) as bytes."""
    columns = (spots.day - month_start(month_of(int(spots.day[0]))), spots.lat - np.minimum(spots.lat // STEPS, 179) * STEPS, spots.lon - np.minimum(spots.lon // STEPS, 359) * STEPS,
               spots.minute, spots.power, spots.confidence, spots.night + 2 * (spots.satellite == 1))
    raw = b"".join(np.asarray(c, "<u4").view("u1").reshape(-1, 4)[:, :w].T.tobytes() for c, w in zip(columns, WIDTHS, strict=True))
    short = zlib.compress(raw, 6)
    return b"\x01" + short if len(short) < len(raw) else b"\x00" + raw


def _unpack(packed: Sequence[bytes], counts: np.ndarray) -> list[np.ndarray]:
    """The columns of many packed pieces at once."""
    raw = [zlib.decompress(p[1:]) if p[0] else bytes(p[1:]) for p in packed]
    total = int(counts.sum())
    result = [np.zeros(total, np.uint32) for _ in WIDTHS]
    # Pieces of the same length can be read together, which is much quicker than one by one.
    starts = np.concatenate(([0], np.cumsum(counts)[:-1])).astype(np.int64)
    for n in np.unique(counts):
        which = np.flatnonzero(counts == n)
        block = np.frombuffer(b"".join(raw[i] for i in which), "u1").reshape(len(which), SIZE, n)
        places = (starts[which][:, None] + np.arange(n)).ravel()
        at = 0
        for values, width in zip(result, WIDTHS, strict=True):
            value = np.zeros((len(which), n), np.uint32)
            for byte in range(width):
                value |= block[:, at + byte].astype(np.uint32) << (8 * byte)
            values[places] = value.ravel()
            at += width
    return result


def _where(first: int, last: int, regions: Sequence[int] | None, tiles: Sequence[int] | None, every: int = 1) -> tuple[str, list]:
    where, values = ["month BETWEEN %s AND %s"], [month_of(first), month_of(last)]
    if regions is not None:
        where.append("region_id = ANY(%s)")
        values.append(list(regions))
    if tiles is not None:
        where.append("tile = ANY(%s)")
        values.append(list(tiles))
    if every > 1:
        where.append("mod(tile * 7 + month * 11, %s) = 0")
        values.append(every)
    return " AND ".join(where), values


def how_many(db: Store, first: int, last: int, regions: Sequence[int] | None = None, tiles: Sequence[int] | None = None,
             sensors: Sequence[str] = ("MODIS", "VIIRS")) -> int:
    """How many hot spots ``read`` would have to unpack: those of whole months and tiles."""
    where, values = _where(first, last, regions, tiles)
    return sum(int(db.execute(f"SELECT coalesce(sum(n), 0) FROM {sensor.lower()}_spots WHERE {where}", values).fetchone()[0]) for sensor in sensors)


def read(db: Store, first: int, last: int, regions: Sequence[int] | None = None, tiles: Sequence[int] | None = None,
         sensors: Sequence[str] = ("MODIS", "VIIRS"), size: int = 2_000, every: int = 1) -> Iterator[Spots]:
    """Stored hot spots of some days, in portions. ``every`` reads only each so-many-th month and tile, mixed evenly."""
    whole = month_start(month_of(first)) == first and month_start(month_of(last) + 1) == last + 1
    where, values = _where(first, last, regions, tiles, every)
    for sensor in sensors:
        satellite = "'T'" if sensor == "MODIS" else "satellite"
        with db.transaction(), db.cursor(name="spots_" + sensor.lower(), binary=True) as cursor:
            cursor.itersize = size
            cursor.execute(f"SELECT month, tile, region_id, {satellite} AS satellite, n, spots FROM {sensor.lower()}_spots "
                           f"WHERE {where}", values)
            while rows := cursor.fetchmany(size):
                if first == last and not (rows := _of_day(rows, first - month_start(month_of(first)))):
                    continue
                part = _columns(rows)
                yield part if whole else part.take((part.day >= first) & (part.day <= last))


def _of_day(rows: list, dom: int) -> list:
    """The same pieces with nothing but one day of the month. The days are the first column and in order, so most pieces need not be opened further."""
    found = []
    for month, tile, region, satellite, n, packed in rows:
        if packed[0]:
            opened = zlib.decompressobj()
            days = opened.decompress(packed[1:], n)
        else:
            days = bytes(packed[1:n + 1])
        begin = bisect_left(days, dom)
        end = bisect_left(days, dom + 1, begin)
        if begin == end:
            continue
        raw = days + opened.decompress(opened.unconsumed_tail) if packed[0] else bytes(packed[1:])
        found.append((month, tile, region, satellite, end - begin, b"\x00" + b"".join(raw[n * byte + begin:n * byte + end] for byte in range(SIZE))))
    return found


def _columns(rows: list) -> Spots:
    month, tile, region, satellite, counts, packed = zip(*rows, strict=True)
    counts = np.array(counts, np.int64)
    begin = {value: month_start(value) for value in set(month)}
    day, lat, lon, minute, power, confidence, flags = _unpack(packed, counts)
    tile = np.repeat(np.array(tile, np.int64), counts)
    base = np.repeat(np.array([CODES[s] for s in satellite], np.int8), counts)
    return Spots(np.repeat(np.array(region, np.int32), counts), np.repeat(np.array([begin[value] for value in month], np.int32), counts) + day.astype(np.int32),
                 base + (flags >> 1).astype(np.int8), lat + tile // 360 * STEPS, lon + tile % 360 * STEPS, minute.astype(np.int32),
                 power.astype(np.int64), confidence.astype(np.int16), (flags & 1).astype(bool))


def grouped(*keys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sort rows by several columns. Gives the order, and where each group begins in it."""
    order = np.lexsort(keys[::-1])
    if not len(order):
        return order, order
    changed = np.zeros(len(order), bool)
    changed[0] = True
    for key in keys:
        ordered = key[order]
        changed[1:] |= ordered[1:] != ordered[:-1]
    return order, np.flatnonzero(changed)
