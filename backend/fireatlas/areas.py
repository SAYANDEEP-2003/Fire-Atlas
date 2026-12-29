"""The study area of a request: whole regions, a rectangle or a drawn polygon."""
from __future__ import annotations

import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from fireatlas.database import COLUMNS, GRID, ROWS, Store, cell_bounds

COUNTRY_FILE = Path(__file__).parent / "reference" / "countries.geojson"
Bounds = tuple[float, float, float, float]


class AreaError(ValueError):
    """The request describes an area that cannot be used."""


@lru_cache
def countries() -> dict[str, dict]:
    features = json.loads(COUNTRY_FILE.read_text(encoding="utf-8"))["features"]
    return {f["properties"]["code"]: {**f["properties"], "polygons": f["geometry"]["coordinates"]}
            for f in features}


def find_country(text: str) -> dict:
    wanted = simple_name(text)
    for country in countries().values():
        if wanted in (simple_name(country["name"]), country["code"].lower()):
            return country
    raise AreaError(f"“{text}” is not a country name that Fire Atlas knows.")


def simple_name(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def in_ring(lon, lat, ring) -> np.ndarray | bool:
    """Whether places are inside a closed line: single numbers, or columns of them at once."""
    if isinstance(lon, np.ndarray) and lon.ndim:
        inside = np.zeros(lon.shape, bool)
        points = np.asarray(ring, float)[:, :2]
        for (x1, y1), (x2, y2) in zip(np.roll(points, 1, axis=0), points, strict=True):
            if y1 != y2:
                crosses = (y1 > lat) != (y2 > lat)
                inside ^= crosses & (lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1)
        return inside
    inside = False
    x1, y1 = ring[-1][0], ring[-1][1]
    for point in ring:
        x2, y2 = point[0], point[1]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
        x1, y1 = x2, y2
    return inside


def in_polygons(lon: float, lat: float, polygons: list) -> bool:
    return any(in_ring(lon, lat, p[0]) and not any(in_ring(lon, lat, hole) for hole in p[1:])
               for p in polygons)


def rows_inside(polygons: list, first: int, last: int, step: float) -> Iterator[tuple[int, int, int]]:
    """For each row of squares of ``step`` degrees, the columns whose middle is inside, as (row, first column, column after the last)."""
    edges = [np.concatenate([points := np.asarray(ring, float)[:, :2], points[:1]]) for polygon in polygons for ring in polygon]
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


@dataclass(frozen=True)
class Area:
    region: str | None = None
    bbox: Bounds | None = None
    polygon: tuple[tuple[float, float], ...] | None = None
    state: str | None = None                  # a state or province of the region, by its name

    @classmethod
    def parse(cls, region: str | None, west: float | None, south: float | None,
              east: float | None, north: float | None, polygon: str | None, state: str | None = None) -> Area:
        box = (west, south, east, north)
        if any(v is not None for v in box):
            if any(v is None for v in box):
                raise AreaError("Give all four edges of the area: west, south, east and north.")
            if not (-180 <= west <= 180 and -180 <= east <= 180 and west != east and -90 <= south < north <= 90):
                raise AreaError("West and east must differ, and south must be less than north.")
            if west > east:
                east += 360  # the rectangle crosses the 180 degree line
        points = None
        if polygon:
            try:
                points = tuple((float(x), float(y)) for x, y in
                               (pair.split(",") for pair in polygon.split(";") if pair))
            except ValueError as error:
                raise AreaError("Write the polygon as lon,lat;lon,lat;lon,lat.") from error
            if not 3 <= len(points) <= 500 or any(
                    not (math.isfinite(x) and math.isfinite(y) and abs(x) <= 180 and abs(y) <= 90)
                    for x, y in points):
                raise AreaError("A polygon needs 3 to 500 points with valid longitude and latitude.")
            if max(x for x, _ in points) - min(x for x, _ in points) > 180:
                points = tuple((x + 360 if x < 0 else x, y) for x, y in points)  # it crosses the 180 degree line
        area = cls(region or None, (west, south, east, north) if west is not None else None, points, state or None)
        if area.state:
            from fireatlas.states import state_number
            if not area.region or area.bbox or area.polygon:
                raise AreaError("Give a state together with its country, and no rectangle or drawing.")
            state_number(area.region, area.state)
        return area

    @property
    def is_whole(self) -> bool:
        return self.bbox is None and self.polygon is None and self.state is None

    @property
    def extent(self) -> Bounds | None:
        """The rectangle around the area. East is more than 180 when the area crosses the 180 degree line."""
        if self.polygon:
            xs, ys = [p[0] for p in self.polygon], [p[1] for p in self.polygon]
            return min(xs), min(ys), max(xs), max(ys)
        if self.state:
            cells = np.array(self.cells())
            row, column = cells // COLUMNS, cells % COLUMNS
            return tuple(float(edge) for edge in (column.min() * GRID - 180, row.min() * GRID - 90, column.max() * GRID - 179.75, row.max() * GRID - 89.75))
        return self.bbox

    def cells(self) -> list[int]:
        """Grid cells whose centre is in the area, or that hold it when it is smaller than a cell."""
        return _cells(self)

    def contains(self, lon: np.ndarray | float, lat: np.ndarray | float) -> np.ndarray | bool:
        """Which places are in the area. Takes single numbers or whole columns."""
        if self.is_whole:
            return np.ones(np.shape(lon), bool)[()]
        if self.state:
            from fireatlas.states import layout, state_number
            return (layout(self.region).at(np.asarray(lon), np.asarray(lat)) == state_number(self.region, self.state))[()]
        west, south, east, north = self.extent
        lon, lat = np.where(np.less(lon, west), np.add(lon, 360), lon), np.asarray(lat)
        inside = (lon >= west) & (lon <= east) & (lat >= south) & (lat <= north)
        if self.polygon:
            inside &= in_ring(lon, lat, self.polygon)
        return inside[()]


@lru_cache(maxsize=32)
def _cells(area: Area) -> list[int]:
    if area.state:
        from fireatlas.states import cell_states, state_number
        cells, numbers = cell_states(area.region)
        return cells[numbers == state_number(area.region, area.state)].tolist()
    west, south, east, north = area.extent
    if area.polygon:
        rows = rows_inside([[area.polygon]], int((south + 90) // GRID), min(ROWS, int((north + 90) // GRID) + 1), GRID)
        result = [row * COLUMNS + column % COLUMNS for row, begin, end in rows for column in range(begin, end)]
    else:
        first, last = (math.ceil((edge + 90) / GRID - 0.5) for edge in (south, north + GRID))
        left, right = (math.ceil((edge + 180) / GRID - 0.5) for edge in (west, east + GRID))
        result = [row * COLUMNS + column % COLUMNS for row in range(max(0, first), min(ROWS, last)) for column in range(left, min(right, left + COLUMNS))
                  if (row + 0.5) * GRID - 90 <= north and (column + 0.5) * GRID - 180 <= east]
    if not result:
        row = min(ROWS - 1, int(((south + north) / 2 + 90) // GRID))
        result = [row * COLUMNS + int(((west + east) / 2 + 180) // GRID) % COLUMNS]
    return result


def region_ids(db: Store, area: Area) -> list[int]:
    if area.region:
        row = db.execute("SELECT id FROM region WHERE code = %s", (area.region,)).fetchone()
        if not row:
            raise AreaError(f"No data has been imported for “{area.region}” yet.")
        return [row["id"]]
    return [row["id"] for row in db.execute("SELECT id FROM region ORDER BY id")]


__all__ = ["Area", "AreaError", "cell_bounds", "countries", "find_country", "in_polygons",
           "region_ids", "simple_name"]
