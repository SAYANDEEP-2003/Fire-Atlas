"""What the map draws."""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query

from fireatlas.analysis import maps, view
from fireatlas.analysis.summary import imagery
from fireatlas.areas import Area, AreaError
from fireatlas.kept import KeptRoute
from fireatlas.routes.common import AreaQuery, Db, Range, Sensor, stored_range

MAP_POINTS = 6000
WIDEST = 4000                   # square degrees of a rectangle or drawing that is sent cell by cell


def one_place(area: AreaQuery) -> Area:
    """These maps list every cell, so they are for one place. The whole world is drawn from pieces."""
    if area.extent:
        west, south, east, north = area.extent
        wide = (east - west) * (north - south) > WIDEST and not area.state
    else:
        wide = not area.region
    if wide:
        raise AreaError("This map is too large to list cell by cell. Choose a country or a smaller area.")
    return area


PlaceQuery = Annotated[Area, Depends(one_place)]

router = APIRouter(route_class=KeptRoute)


@router.get("/map/grid", tags=["Map"])
def map_grid(db: Db, area: PlaceQuery, dates: Range) -> dict:
    """Every detection of the period, added up per 0.25 degree cell. ``west`` and ``south`` are a cell's corner."""
    stored = stored_range(db, area)
    if not stored:
        return {"resolution": 0.25, "cells": []}
    return {"resolution": 0.25, "cells": maps.grid(db, area, dates[0] or stored[0], dates[1] or stored[1])}


@router.get("/map/piece/{level}/{row}/{column}", tags=["Map"])
def map_piece(db: Db, area: AreaQuery, dates: Range, level: Literal["far", "near", "spots"],
              row: Annotated[int, Path(ge=0)], column: Annotated[int, Path(ge=0)]) -> dict:
    """One piece of the globe: soft density from far, a honeycomb from near, and single hot spots close by.

    Pieces measure 30, 10 and 2 degrees and are counted from 90° S and 180° W. The page asks only for those in view.
    """
    view.piece(level, row, column)
    stored = stored_range(db, area)
    if not stored:
        return {"level": level, "columns": [], "rows": []}
    return view.LEVELS[level](db, area, dates[0] or stored[0], dates[1] or stored[1], row, column)


@router.get("/map/brightest", tags=["Map"])
def map_brightest(db: Db, area: AreaQuery, dates: Range) -> dict:
    """What the brightest colour of the map stands for, so that every piece uses the same colours."""
    stored = stored_range(db, area)
    if not stored:
        return {measure: {"far": 0, "near": 0} for measure in ("modis", "viirs", "harmonized")}
    return view.brightest(db, area, dates[0] or stored[0], dates[1] or stored[1])


@router.get("/map/difference", tags=["Map"])
def map_difference(db: Db, area: PlaceQuery, year: Annotated[int, Query(ge=2000, le=2100)],
                   month: Annotated[int, Query(ge=1, le=12)]) -> dict:
    """Each cell's month against the median of the same month in all other years."""
    return {"resolution": 0.25, **maps.difference_grid(db, area, year, month)}


@router.get("/map/months", tags=["Map"])
def map_months(db: Db, area: PlaceQuery, year: Annotated[int, Query(ge=2000, le=2100)]) -> dict:
    """The twelve months of one year per cell, on one scale."""
    return {"resolution": 0.25, "year": year, "cells": maps.year_grid(db, area, year)}


@router.get("/map/steady", tags=["Map"])
def map_steady(db: Db, area: PlaceQuery) -> dict:
    """Cells that burn in nearly every month of the year, which are often factories, gas flares or volcanoes."""
    return {"resolution": 0.25, **maps.steady_cells(db, area)}


@router.get("/map/hotspots", tags=["Map"])
def map_hotspots(db: Db, area: AreaQuery, dates: Range, sensor: Sensor = "ALL",
                 limit: Annotated[int, Query(ge=1, le=20000)] = MAP_POINTS) -> dict:
    """Single detections. A long list is thinned evenly, and ``shown_of`` says from how many.

    With a very large choice, only an even part of the squares and months is read, and ``exact`` says that the number is about right.
    """
    part = maps.part_of(db, area, *dates, sensor)
    total = maps.count_detections(db, area, *dates, sensor, part) * part
    every = max(1, -(-total // part // limit))
    points = list(maps.detections(db, area, *dates, sensor, every, part))
    return {"shown": len(points), "shown_of": total, "exact": part == 1, "every": every * part, "points": points}


@router.get("/imagery", tags=["Map"])
def imagery_link(area: AreaQuery, day: date) -> dict:
    return imagery(day, area.extent or (-180, -90, 180, 90))
