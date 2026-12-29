"""Which country a hot spot is in, looked up for very many at once.

The world is a grid of 0.25 degree squares. A square that lies in one country gives
the answer at once. A square with a border in it has a finer grid of 0.01 degree,
about 1 km, which is as fine as a MODIS pixel. Working this out takes some seconds,
so it is done once and kept in the data folder.
"""
from __future__ import annotations

import hashlib
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

from fireatlas.areas import COUNTRY_FILE, countries
from fireatlas.config import get_settings
from fireatlas.database import COLUMNS, GRID, ROWS

FINE = 25                 # fine squares along one side of a 0.25 degree square
MIXED = 255
STEP = GRID / FINE


def _rows(polygons: list, first: int, last: int, step: float):
    """For each row of squares, the columns whose middle is inside, as (row, first column, column after the last)."""
    edges = [np.concatenate([np.asarray(ring, float)[:, :2], np.asarray(ring, float)[:1, :2]]) for polygon in polygons for ring in polygon]
    x1, y1 = np.concatenate([e[:-1] for e in edges]).T
    x2, y2 = np.concatenate([e[1:] for e in edges]).T
    slanted = y1 != y2
    x1, y1, x2, y2 = x1[slanted], y1[slanted], x2[slanted], y2[slanted]
    low, high = np.minimum(y1, y2), np.maximum(y1, y2)
    for row in range(first, last):
        middle = (row + 0.5) * step - 90
        cut = (low <= middle) & (high > middle)
        if cut.any():
            x = np.sort(x1[cut] + (middle - y1[cut]) * (x2[cut] - x1[cut]) / (y2[cut] - y1[cut]))
            columns = np.ceil((x + 180) / step - 0.5).astype(int)
            for begin, end in zip(columns[::2].tolist(), columns[1::2].tolist(), strict=True):
                if end > begin:
                    yield row, max(0, begin), end


def _make() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    coarse = np.zeros(ROWS * COLUMNS, np.uint8)
    border = np.zeros(ROWS * COLUMNS, bool)
    for country in countries().values():
        for polygon in country["polygons"]:
            for ring in polygon:
                points = np.asarray(ring, float)[:, :2]
                steps = np.maximum(1, np.ceil(np.abs(np.diff(points, axis=0)).max(axis=1) / (STEP / 2)).astype(int))
                at = np.repeat(np.arange(len(steps)), steps)
                part = (np.arange(len(at)) - np.repeat(np.cumsum(steps) - steps, steps)) / steps[at]
                line = points[at] + (points[at + 1] - points[at]) * part[:, None]
                column = np.clip(((line[:, 0] + 180) / GRID).astype(int), 0, COLUMNS - 1)
                border[np.clip(((line[:, 1] + 90) / GRID).astype(int), 0, ROWS - 1) * COLUMNS + column] = True
    mixed = np.flatnonzero(border)
    fine = np.zeros((len(mixed), FINE, FINE), np.uint8)
    where = np.full(ROWS * COLUMNS, -1, np.int32)
    where[mixed] = np.arange(len(mixed))
    for number, country in enumerate(countries().values(), 1):
        ys = [y for polygon in country["polygons"] for ring in polygon for _, y, *_ in ring]
        first, last = int((min(ys) + 90) / GRID), min(ROWS, int((max(ys) + 90) / GRID) + 1)
        for row, begin, end in _rows(country["polygons"], first, last, GRID):
            coarse[row * COLUMNS + begin:row * COLUMNS + min(end, COLUMNS)] = number
        for row, begin, end in _rows(country["polygons"], first * FINE, last * FINE, STEP):
            line, inner = divmod(row, FINE)
            for column in range(begin // FINE, min(COLUMNS, (end - 1) // FINE + 1)):
                piece = where[line * COLUMNS + column]
                if piece >= 0:
                    fine[piece, inner, max(0, begin - column * FINE):end - column * FINE] = number
    coarse[mixed] = MIXED
    return coarse, mixed, fine


@lru_cache(maxsize=1)
def _table() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mark = hashlib.sha256(COUNTRY_FILE.read_bytes()).hexdigest()[:12]
    file = get_settings().data_dir / f"places-{mark}.npz"
    if not file.exists():
        coarse, mixed, fine = _make()
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=file.parent, suffix=".part", delete=False) as target:
            np.savez_compressed(target, coarse=coarse, mixed=mixed, fine=fine)
        Path(target.name).replace(file)
    with np.load(file) as saved:
        coarse, mixed, fine = saved["coarse"], saved["mixed"], saved["fine"]
    where = np.zeros(ROWS * COLUMNS, np.int32)
    where[mixed] = np.arange(len(mixed))
    return coarse, where, fine


def country_numbers(lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """1 for the first country of ``countries()``, 2 for the second, and 0 for the sea and other places without one."""
    coarse, where, fine = _table()
    x, y = np.clip((lon + 180) / GRID, 0, COLUMNS - 1e-6), np.clip((lat + 90) / GRID, 0, ROWS - 1e-6)
    column, row = x.astype(np.int64), y.astype(np.int64)
    cell = row * COLUMNS + column
    result = coarse[cell]
    mixed = np.flatnonzero(result == MIXED)
    inner = [((part[mixed] % 1) * FINE).astype(np.int64) for part in (y, x)]
    result[mixed] = fine[where[cell[mixed]], inner[0], inner[1]]
    return result
