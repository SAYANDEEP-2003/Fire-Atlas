"""The fire of one piece of the globe, in as much detail as its size on the screen allows.

The page asks only for the pieces that face the reader, and gets

- ``far``: soft density, one point for each 0.5 degree square, in pieces of 30 x 30 degrees;
- ``near``: a honeycomb of H3 cells of size 4 (about 45 km across), in pieces of 10 x 10 degrees;
- ``spots``: single hot spots, in pieces of 2 x 2 degrees.

Pieces are numbered from 90 S and 180 W. They always cover the same ground, so a
piece that one reader has looked at can be kept and used again.
"""
from __future__ import annotations

import math
from datetime import date
from functools import lru_cache

import h3
import numpy as np

from fireatlas.analysis.maps import cell_sums
from fireatlas.analysis.series import regions_for
from fireatlas.areas import Area, AreaError
from fireatlas.database import COLUMNS, ROWS, Store, to_day
from fireatlas.harmonization.merging import block_of, months_of
from fireatlas.harmonization.model import modis_limit, read_model
from fireatlas.harmonization.scale import Scale
from fireatlas.spots import NO_POWER, STEPS, how_many, read

DEGREES = {"far": 30, "near": 10, "spots": 2}
HONEYCOMB = 4                    # the H3 size: 288,122 cells for the whole world
MOST_SPOTS = 1500                # in one piece; more would lie on top of each other
MOST_READ = 300_000              # hot spots that are unpacked for one piece
FULL_COLOR = 0.995               # the brightest colour stands for this share of all squares, not for one extreme place
HEXAGON_SQUARES = 2.3            # how many 0.25 degree squares an H3 cell of this size covers, about


def piece(level: str, row: int, column: int) -> tuple[int, int, int, int]:
    """West, south, east and north of a piece."""
    size = DEGREES[level]
    if not (0 <= row < 180 // size and 0 <= column < 360 // size):
        raise AreaError(f"There is no piece {row}, {column} of this size.")
    return column * size - 180, row * size - 90, column * size - 180 + size, row * size - 90 + size


@lru_cache(maxsize=400_000)
def _hexagons(cell: int) -> tuple[int, ...]:
    """The honeycomb cells under the four quarters of a square, one for each quarter."""
    south, west = cell // COLUMNS / 4 - 90, cell % COLUMNS / 4 - 180
    return tuple(h3.str_to_int(h3.latlng_to_cell(south + a, west + b, HONEYCOMB)) for a in (0.0625, 0.1875) for b in (0.0625, 0.1875))


@lru_cache(maxsize=300_000)
def _middle(hexagon: int) -> tuple[float, float]:
    return h3.cell_to_latlng(h3.int_to_str(hexagon))


def _squares(box: tuple[int, int, int, int], margin: bool = False) -> np.ndarray:
    """The 0.25 degree cells of a piece. With a margin, also those whose honeycomb cells may reach into it."""
    west, south, east, north = box
    widest = max(abs(south), abs(north))
    down, side = 3 * margin, margin * (3 + math.ceil(1.6 / math.cos(math.radians(widest))) if widest < 85 else COLUMNS // 2)
    rows = np.arange(max(0, (south + 90) * 4 - down), min(ROWS, (north + 90) * 4 + down))
    columns = np.unique(np.arange((west + 180) * 4 - side, (east + 180) * 4 + side) % COLUMNS)
    return (rows[:, None] * COLUMNS + columns).ravel()


def _sums(db: Store, area: Area, cells: np.ndarray, start: date, end: date) -> np.ndarray:
    regions = regions_for(db, area) if area.region else None
    if not area.is_whole:
        cells = np.intersect1d(cells, np.array(area.cells()))
    return cell_sums(db, start, end, regions, np.unique(block_of(cells)).tolist(), cells)


def far(db: Store, area: Area, start: date, end: date, row: int, column: int) -> dict:
    """Half-degree squares as longitude and latitude of the middle, MODIS, VIIRS and the common scale."""
    rows = _sums(db, area, _squares(piece("far", row, column)), start, end)
    line, side = rows["cell"] // COLUMNS // 2, rows["cell"] % COLUMNS // 2
    found, at = np.unique(line * COLUMNS + side, return_inverse=True)
    sums = [np.bincount(at, rows[name], len(found)) for name in ("modis", "viirs", "one")]
    return {"level": "far", "columns": ["longitude", "latitude", "modis", "viirs", "harmonized"],
            "rows": [[int(f % COLUMNS) / 2 - 179.75, int(f // COLUMNS) / 2 - 89.75, int(m), int(v), round(float(one), 1)]
                     for f, m, v, one in zip(found, *sums, strict=True)]}


def near(db: Store, area: Area, start: date, end: date, row: int, column: int) -> dict:
    """Honeycomb cells by their H3 name. A cell belongs to the piece that its middle is in, so no cell comes twice."""
    west, south, east, north = box = piece("near", row, column)
    rows = _sums(db, area, _squares(box, margin=True), start, end)
    sums: dict[int, list[float]] = {}
    for cell, modis, viirs, one in zip(rows["cell"].tolist(), rows["modis"].tolist(), rows["viirs"].tolist(), rows["one"].tolist(), strict=True):
        for hexagon in _hexagons(cell):
            total = sums.setdefault(hexagon, [0.0, 0.0, 0.0])
            total[0] += modis / 4
            total[1] += viirs / 4
            total[2] += one / 4
    result = []
    for hexagon, (modis, viirs, one) in sums.items():
        latitude, longitude = _middle(hexagon)
        if south <= latitude < north and west <= longitude < east:
            result.append([h3.int_to_str(hexagon), round(modis, 2), round(viirs, 2), round(one, 2)])
    return {"level": "near", "columns": ["hexagon", "modis", "viirs", "harmonized"], "rows": result}


def spots(db: Store, area: Area, start: date, end: date, row: int, column: int) -> dict:
    """Single hot spots. A piece with very many is thinned evenly, and ``shown_of`` says from how many."""
    west, south, east, north = piece("spots", row, column)
    tiles = [y * 360 + x for y in range(south + 90, north + 90) for x in range(west + 180, east + 180)]
    first, last = to_day(start), to_day(end)
    regions = regions_for(db, area) if area.region else None
    # A place that burns a lot has more hot spots in many years than anyone could see, so only some of its months are read.
    part_of = max(1, -(-how_many(db, first, last, regions, tiles) // MOST_READ))
    parts = list(read(db, first, last, regions, tiles, every=part_of))
    if not area.is_whole:
        parts = [part.take(area.contains(part.lon / STEPS - 180, part.lat / STEPS - 90)) for part in parts]
    total = sum(map(len, parts))
    every = max(1, -(-total // MOST_SPOTS))
    rows: list[list] = []
    if total:
        first, last = min(int(p.day.min()) for p in parts if len(p)), max(int(p.day.max()) for p in parts if len(p))
        scale, months = Scale(db, modis_limit(read_model(db)), sorted({int(r) for part in parts for r in np.unique(part.region)})), months_of(first, last)
        for part in parts:
            if every > 1:
                part = part.take((part.lat * 31 + part.lon * 17 + part.minute) % every == 0)
            weight = scale.weights(part.region, part.day, months[part.day - first], part.cell, part.satellite, part.night)
            columns = (part.lon, part.lat, part.satellite, part.power, part.day, part.minute, part.confidence, part.night, weight)
            rows += [[round(lon / STEPS - 180, 5), round(lat / STEPS - 90, 5), satellite, None if power == NO_POWER else power / 100,
                      day, minute, confidence, int(night), round(one, 3)]
                     for lon, lat, satellite, power, day, minute, confidence, night, one in zip(*(c.tolist() for c in columns), strict=True)]
    return {"level": "spots", "shown_of": total * part_of, "exact": part_of == 1, "rows": rows,
            "columns": ["longitude", "latitude", "satellite", "frp_mw", "day", "minute", "confidence", "night", "modis_equivalent"]}


LEVELS = {"far": far, "near": near, "spots": spots}


def brightest(db: Store, area: Area, start: date, end: date) -> dict:
    """What the brightest colour stands for, for each measure. It is the same for all pieces of a map."""
    regions = regions_for(db, area) if area.region or not area.is_whole else None
    cells = None if area.is_whole else np.array(area.cells())
    rows = cell_sums(db, start, end, regions, None if cells is None else np.unique(block_of(cells)).tolist(), cells)
    found, at = np.unique(rows["cell"] // COLUMNS // 2 * COLUMNS + rows["cell"] % COLUMNS // 2, return_inverse=True)
    result = {}
    for name, measure in (("modis", "modis"), ("viirs", "viirs"), ("one", "harmonized")):
        sums = np.bincount(at, rows[name], len(found))
        sums = np.sort(sums[sums > 0])
        half = float(sums[min(len(sums) - 1, int(len(sums) * FULL_COLOR))]) if len(sums) else 0.0
        result[measure] = {"far": round(half, 2), "near": round(half * HEXAGON_SQUARES / 4, 2)}
    return result
