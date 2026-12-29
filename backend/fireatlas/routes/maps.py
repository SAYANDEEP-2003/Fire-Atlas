"""What the map draws."""
from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from fireatlas.analysis import maps
from fireatlas.analysis.summary import imagery
from fireatlas.routes.common import AreaQuery, Db, Range, Sensor, stored_range

MAP_POINTS = 6000

router = APIRouter()


@router.get("/map/grid", tags=["Map"])
def map_grid(db: Db, area: AreaQuery, dates: Range) -> dict:
    """Every detection of the period, added up per 0.25 degree cell. ``west`` and ``south`` are a cell's corner."""
    stored = stored_range(db, area)
    if not stored:
        return {"resolution": 0.25, "cells": []}
    return {"resolution": 0.25, "cells": maps.grid(db, area, dates[0] or stored[0], dates[1] or stored[1])}


@router.get("/map/difference", tags=["Map"])
def map_difference(db: Db, area: AreaQuery, year: Annotated[int, Query(ge=2000, le=2100)],
                   month: Annotated[int, Query(ge=1, le=12)]) -> dict:
    """Each cell's month against the median of the same month in earlier years."""
    return {"resolution": 0.25, **maps.difference_grid(db, area, year, month)}


@router.get("/map/months", tags=["Map"])
def map_months(db: Db, area: AreaQuery, year: Annotated[int, Query(ge=2000, le=2100)]) -> dict:
    """The twelve months of one year per cell, on one scale."""
    return {"resolution": 0.25, "year": year, "cells": maps.year_grid(db, area, year)}


@router.get("/map/steady", tags=["Map"])
def map_steady(db: Db, area: AreaQuery) -> dict:
    """Cells that burn in nearly every month of the year, which are often factories, gas flares or volcanoes."""
    return {"resolution": 0.25, **maps.steady_cells(db, area)}


@router.get("/map/hotspots", tags=["Map"])
def map_hotspots(db: Db, area: AreaQuery, dates: Range, sensor: Sensor = "ALL",
                 limit: Annotated[int, Query(ge=1, le=20000)] = MAP_POINTS) -> dict:
    """Single detections. A long list is thinned evenly, and ``shown_of`` says from how many."""
    total = maps.count_detections(db, area, *dates, sensor)
    every = max(1, -(-total // limit))
    points = list(maps.detections(db, area, *dates, sensor, every))
    return {"shown": len(points), "shown_of": total, "every": every, "points": points}


@router.get("/imagery", tags=["Map"])
def imagery_link(area: AreaQuery, day: date) -> dict:
    return imagery(day, area.extent or (-180, -90, 180, 90))
