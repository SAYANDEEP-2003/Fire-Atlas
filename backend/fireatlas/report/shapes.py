"""Many small shapes in one go, for the maps of the report.

A map has thousands of honeycomb cells, dots and corners of borders. Drawn one by one they take most of the
time of a report and most of its size. Here the places are worked out together, and shapes of the same colour
are written as one path.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from reportlab.pdfgen.canvas import Canvas

from fireatlas.areas import countries

EDGE = 84.0                     # degrees of latitude: the flat map ends here


def mercator(lat) -> np.ndarray:
    lat = np.clip(np.asarray(lat, float), -EDGE, EDGE)
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


@lru_cache(maxsize=1)
def borders() -> list[tuple[str, tuple[float, float, float, float], list[tuple[np.ndarray, np.ndarray]]]]:
    """Every country with its box and its outer borders, already as they lie on the flat map."""
    found = []
    for code, country in countries().items():
        west, south, east, north = country["bbox"]
        low, high = mercator([south, north]).tolist()
        rings = [np.array(polygon[0], np.float64) for polygon in country["polygons"]]
        found.append((code, (west, low, east, high), [(ring[:, 0].astype(np.float32), mercator(ring[:, 1]).astype(np.float32)) for ring in rings]))
    return found


def thinned(x: np.ndarray, y: np.ndarray, least: float = .7, jump: float = math.inf) -> list[list[tuple[float, float]]]:
    """A line without the corners that nobody can see, as one or more pieces. A ``jump`` begins a new piece."""
    if len(x) > 2:
        spot = np.round(np.stack([x, y]) / least)
        keep = np.ones(len(x), bool)
        keep[1:] = (spot[:, 1:] != spot[:, :-1]).any(0)
        x, y = x[keep], y[keep]
    breaks = np.flatnonzero(np.abs(np.diff(x)) > jump) + 1 if jump < math.inf else []
    points = list(zip(x.tolist(), y.tolist(), strict=True))
    edges = [0, *(int(place) for place in breaks), len(points)]
    return [points[a:b] for a, b in zip(edges, edges[1:], strict=False) if b > a]


def draw(canvas: Canvas, pieces: list[list[tuple[float, float]]], how: str, closed: bool = True) -> None:
    """Draw lines as one path. ``how`` is f to fill, S to stroke, or B for both."""
    code = [f"{piece[0][0]:.2f} {piece[0][1]:.2f} m {' '.join([f'{x:.2f} {y:.2f} l' for x, y in piece[1:]])}{' h' if closed else ''}" for piece in pieces if len(piece) > 1]
    if code:
        canvas._code.append("\n".join([*code, how]))


def dots(canvas: Canvas, x: np.ndarray, y: np.ndarray, size: np.ndarray, layers: int = 6) -> None:
    """Round dots of several sizes. They lie in a few layers, so that a place with many of them still looks denser."""
    step = np.round(size * 10).astype(int)
    canvas._code.append("1 J")
    for layer in range(layers):
        for radius in np.unique(step[layer::layers]).tolist():
            mine = np.flatnonzero(step[layer::layers] == radius) * layers + layer
            places = " ".join([f"{a:.2f} {b:.2f} m {a:.2f} {b:.2f} l" for a, b in zip(x[mine].tolist(), y[mine].tolist(), strict=True)])
            canvas._code.append(f"{radius / 5:.1f} w {places} S")
    canvas._code.append("0 J")


def hexagon_sums(go, lon: np.ndarray, lat: np.ndarray, amount: np.ndarray, size: float) -> tuple[np.ndarray, np.ndarray]:
    """Adds map squares up in hexagons on the page. Each square is shared out by its four quarters. Gives a number for each hexagon, and its sum."""
    if not len(lon):
        return np.zeros(0, np.int64), np.zeros(0)
    wide, tall = size * math.sqrt(3), size * 1.5
    names = []
    for dx in (.0625, .1875):
        for dy in (.0625, .1875):
            px, py = go.many(lon + dx, mercator(lat + dy))
            low = np.floor(py / tall).astype(np.int64)
            best, name = np.full(len(px), np.inf), np.zeros(len(px), np.int64)
            for row in (low, low + 1):
                shift = (row % 2) / 2
                column = np.round(px / wide - shift).astype(np.int64)
                far = (px - (column + shift) * wide) ** 2 + (py - row * tall) ** 2
                nearer = far < best
                best[nearer], name[nearer] = far[nearer], (row * 100_000 + column + 50_000)[nearer]
            names.append(name)
    found, place = np.unique(np.concatenate(names), return_inverse=True)
    return found, np.bincount(place, np.tile(amount / 4, 4), len(found))


def place_of_hexagon(names: np.ndarray, size: float) -> tuple[np.ndarray, np.ndarray]:
    """The middle of each hexagon on the page."""
    row, column = names // 100_000, names % 100_000 - 50_000
    return (column + (row % 2) / 2) * size * math.sqrt(3), row * size * 1.5


def hexagons(canvas: Canvas, x: np.ndarray, y: np.ndarray, size: float) -> None:
    """Fill hexagons of one colour."""
    corners = [(size * math.cos(math.radians(60 * i + 30)), -size * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    draw(canvas, [[(a + dx, b + dy) for dx, dy in corners] for a, b in zip(x.tolist(), y.tolist(), strict=True)], "f")
