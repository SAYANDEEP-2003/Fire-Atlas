"""The study area of a request: whole regions, a rectangle or a drawn polygon."""
from __future__ import annotations

import json
import math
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


@dataclass(frozen=True)
class Area:
    region: str | None = None
    bbox: Bounds | None = None
    polygon: tuple[tuple[float, float], ...] | None = None

    @classmethod
    def parse(cls, region: str | None, west: float | None, south: float | None,
              east: float | None, north: float | None, polygon: str | None) -> Area:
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
        return cls(region or None, (west, south, east, north) if west is not None else None, points)

    @property
    def is_whole(self) -> bool:
        return self.bbox is None and self.polygon is None

    @property
    def extent(self) -> Bounds | None:
        """The rectangle around the area. East is more than 180 when the area crosses the 180 degree line."""
        if self.polygon:
            xs, ys = [p[0] for p in self.polygon], [p[1] for p in self.polygon]
            return min(xs), min(ys), max(xs), max(ys)
        return self.bbox

    def cells(self) -> list[int]:
        """Grid cells whose centre is in the area, or that hold it when it is smaller than a cell."""
        west, south, east, north = self.extent
        first_row, last_row = int((south + 90) // GRID), min(ROWS - 1, int((north + 90) // GRID))
        first_col, last_col = int((west + 180) // GRID), int((east + 180) // GRID)
        if east <= 180:
            last_col = min(COLUMNS - 1, last_col)
        result = []
        for row in range(first_row, last_row + 1):
            lat = (row + 0.5) * GRID - 90
            for column in range(first_col, last_col + 1):
                lon = (column + 0.5) * GRID - 180
                if self.polygon:
                    if in_ring(lon, lat, self.polygon):
                        result.append(row * COLUMNS + column % COLUMNS)
                elif west <= lon <= east and south <= lat <= north:
                    result.append(row * COLUMNS + column % COLUMNS)
        if not result:
            centre_row = min(ROWS - 1, int(((south + north) / 2 + 90) // GRID))
            centre_col = int(((west + east) / 2 + 180) // GRID) % COLUMNS
            result = [centre_row * COLUMNS + centre_col]
        return result

    def contains(self, lon: np.ndarray | float, lat: np.ndarray | float) -> np.ndarray | bool:
        """Which places are in the area. Takes single numbers or whole columns."""
        if self.is_whole:
            return np.ones(np.shape(lon), bool)[()]
        west, south, east, north = self.extent
        lon, lat = np.where(np.less(lon, west), np.add(lon, 360), lon), np.asarray(lat)
        inside = (lon >= west) & (lon <= east) & (lat >= south) & (lat <= north)
        if self.polygon:
            inside &= in_ring(lon, lat, self.polygon)
        return inside[()]


def region_ids(db: Store, area: Area) -> list[int]:
    if area.region:
        row = db.execute("SELECT id FROM region WHERE code = %s", (area.region,)).fetchone()
        if not row:
            raise AreaError(f"No data has been imported for “{area.region}” yet.")
        return [row["id"]]
    return [row["id"] for row in db.execute("SELECT id FROM region ORDER BY id")]


__all__ = ["Area", "AreaError", "cell_bounds", "countries", "find_country", "in_polygons",
           "region_ids", "simple_name"]
