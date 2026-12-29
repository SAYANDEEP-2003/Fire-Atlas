"""The states or provinces of a country, and which of them a place is in.

A country is laid out in squares of 0.05 degree, about 5 km, each with the number of
its state. A square of the country that lies in no outline, at a coast for example,
belongs to the nearest state, so that the states together always make up the whole country.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from fireatlas.areas import AreaError, countries, rows_inside
from fireatlas.database import COLUMNS, GRID, ROWS

FILE = Path(__file__).parent / "reference" / "states.json"
STEP = 0.05
SIDE = round(GRID / STEP)
NEAR = 40                       # squares, about 200 km, around a state that still count as its own, or more where the country goes on


@lru_cache(maxsize=1)
def _outlines() -> dict[str, dict[str, list]]:
    return json.loads(FILE.read_text(encoding="utf-8"))


def outlines(code: str) -> dict[str, list]:
    """Each state's name with its rings."""
    return _outlines().get(code, {})


@dataclass(frozen=True)
class Layout:
    names: tuple[str, ...]
    top: int                    # the first row of 0.05 degree squares, counted from 90 S
    left: int                   # the first column, counted from 180 W
    numbers: np.ndarray         # for each square the state's number from 0, or 255 far away from all of them

    def at(self, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
        row, column = np.floor((lat + 90) / STEP).astype(int) - self.top, np.floor((lon + 180) / STEP).astype(int) - self.left
        height, width = self.numbers.shape
        inside = (row >= 0) & (row < height) & (column >= 0) & (column < width)
        return np.where(inside, self.numbers[np.clip(row, 0, height - 1), np.clip(column, 0, width - 1)], 255)


@lru_cache(maxsize=24)
def layout(code: str) -> Layout | None:
    states = outlines(code)
    if not states:
        return None
    points = np.array([point for rings in states.values() for ring in rings for point in ring])
    (west, south), (east, north) = points.min(axis=0), points.max(axis=0)
    top, left = max(0, int((south + 90) / STEP) - NEAR), max(0, int((west + 180) / STEP) - NEAR)
    height = min(ROWS * SIDE, int((north + 90) / STEP) + NEAR) - top
    width = min(COLUMNS * SIDE, int((east + 180) / STEP) + NEAR) - left
    numbers = np.full((height, width), 255, np.uint8)
    for number, rings in enumerate(states.values()):
        for row, begin, end in rows_inside([[ring] for ring in rings], top, top + height, STEP):
            numbers[row - top, max(0, begin - left):max(0, end - left)] = number
        for ring in rings:        # a very small state gets at least the square that it begins in
            row, column = int((ring[0][1] + 90) / STEP) - top, int((ring[0][0] + 180) / STEP) - left
            if not (numbers == number).any() and 0 <= row < height and 0 <= column < width:
                numbers[row, column] = number
    own = np.zeros(numbers.shape, bool)
    for row, begin, end in rows_inside(countries()[code]["polygons"], top, top + height, STEP):
        own[row - top, max(0, begin - left):max(0, end - left)] = True
    for step in range(200):       # grow every state into the empty squares around it, one step at a time
        empty = numbers == 255
        if step >= NEAR and not (empty & own).any():
            break
        grown = numbers.copy()
        for move, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            beside = np.roll(numbers, move, axis)
            edge = (0 if move == 1 else -1)
            beside[(edge, slice(None)) if axis == 0 else (slice(None), edge)] = 255
            take = empty & (grown == 255) & (beside != 255)
            grown[take] = beside[take]
        numbers = grown
    return Layout(tuple(states), top, left, numbers)


@lru_cache(maxsize=24)
def cell_states(code: str) -> tuple[np.ndarray, np.ndarray]:
    """The 0.25 degree cells of a country, and the one state that each belongs to: the state of its middle.

    A state so small that it holds no middle gets the cell with the most of it, so that every state has a cell.
    """
    found = layout(code)
    height, width = found.numbers.shape
    row, column = np.mgrid[found.top // SIDE:min(ROWS, (found.top + height) // SIDE + 1), found.left // SIDE:min(COLUMNS, (found.left + width) // SIDE + 1)]
    cell = (row * COLUMNS + column).ravel()
    number = found.at((cell % COLUMNS + 0.5) * GRID - 180, (cell // COLUMNS + 0.5) * GRID - 90)
    for small in set(range(len(found.names))) - set(np.unique(number).tolist()):
        rows, columns = np.nonzero(found.numbers == small)
        if len(rows):
            inside = (rows + found.top) // SIDE * COLUMNS + (columns + found.left) // SIDE
            number[cell == np.bincount(inside).argmax()] = small
    keep = number != 255
    return cell[keep], number[keep]


def state_number(code: str, name: str) -> int:
    found = layout(code)
    wanted = name.casefold()
    for number, known in enumerate(found.names if found else ()):
        if known.casefold() == wanted:
            return number
    raise AreaError(f"“{name}” is not a state or province of this country that Fire Atlas knows.")
