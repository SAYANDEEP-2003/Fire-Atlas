"""Counts over time, the usual month, the common scale and the written summary."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
from fastapi import APIRouter

from fireatlas.analysis import maps
from fireatlas.analysis.climatology import compare_month
from fireatlas.analysis.day import day_detail
from fireatlas.analysis.day import satellites as satellite_months
from fireatlas.analysis.days import day_record
from fireatlas.analysis.seasons import fire_seasons
from fireatlas.analysis.series import regions_for, time_series
from fireatlas.analysis.summary import imagery
from fireatlas.areas import AreaError
from fireatlas.harmonization.model import read_model
from fireatlas.kept import KeptRoute
from fireatlas.routes.common import (
    AreaQuery,
    Db,
    Measure,
    Month,
    Period,
    Range,
    Year,
    is_synthetic,
    stored_range,
    written_summary,
)
from fireatlas.spots import NO_POWER

router = APIRouter(route_class=KeptRoute)


@router.get("/series", tags=["Analysis"])
def series(db: Db, area: AreaQuery, dates: Range, period: Period = "month") -> dict:
    """MODIS, VIIRS and harmonised counts per day, month or year."""
    return {**time_series(db, area, *dates, period), "synthetic": is_synthetic(db)}


@router.get("/compare", tags=["Analysis"])
def compare(db: Db, area: AreaQuery, year: Year = None,
            month: Month = None, measure: Measure = "harmonized",
            first_year: Year = None,
            last_year: Year = None) -> dict:
    """A month against the median of the same month in all other years, or in those from ``first_year`` to ``last_year``."""
    if (year is None) != (month is None):
        raise AreaError("Give both a year and a month, or neither.")
    return {**compare_month(db, area, year, month, measure, first_year, last_year), "synthetic": is_synthetic(db)}


@router.get("/days", tags=["Analysis"])
def days(db: Db, area: AreaQuery, measure: Measure = "harmonized") -> dict:
    """Every day of the record: its count, its place among other years (0 to 100) and the sensors that saw it.

    ``seen`` has one letter per day: M for MODIS, V for VIIRS, B for both and - for an unknown day.
    """
    return {**day_record(db, area, measure), "synthetic": is_synthetic(db)}


@router.get("/day", tags=["Analysis"])
def day(db: Db, area: AreaQuery, day: date) -> dict:
    """One day in detail. ``places`` are the states of a country, or the countries of a wider area, with their share of the day's fire.

    A cell's ``place`` is a position in that list, and ``hours`` counts the hot spots of each hour of the day in UTC.
    """
    return {**day_detail(db, area, day), "synthetic": is_synthetic(db)}


@router.get("/satellites", tags=["Analysis"])
def satellites(db: Db, area: AreaQuery) -> dict:
    """What each of the four satellites counted, month by month, before harmonisation."""
    if not area.is_whole:
        raise AreaError("The satellites are counted for whole countries. Leave out the state, the rectangle or the drawing.")
    return {**satellite_months(db, area), "synthetic": is_synthetic(db)}


@router.get("/seasons", tags=["Analysis"])
def seasons(db: Db, area: AreaQuery) -> dict:
    """The fire seasons of a place: when they usually start, peak and end, and when they did each year."""
    return {**fire_seasons(db, area), "synthetic": is_synthetic(db)}


@router.get("/harmonization", tags=["Analysis"])
def harmonization(db: Db) -> dict:
    """The factors' settings and how well they did on years that were left out."""
    return {"model": read_model(db), "synthetic": is_synthetic(db)}


@router.get("/sensors", tags=["Analysis"])
def sensors(db: Db, area: AreaQuery, dates: Range) -> dict:
    """The two sensors side by side, before harmonisation."""
    if area.is_whole:
        return maps.sensor_facts(db, regions_for(db, area), *dates)
    result = {}
    for sensor in ("MODIS", "VIIRS"):
        parts = list(maps.found_spots(db, area, *dates, sensor))
        if not parts:
            result[sensor.lower()] = None
            continue
        satellite, night, power = (np.concatenate([getattr(part, name) for part in parts]) for name in ("satellite", "night", "power"))
        power = power[power != NO_POWER] / 100
        result[sensor.lower()] = {
            "detections": len(satellite), "mean_frp_mw": float(power.mean()) if len(power) else None,
            "max_frp_mw": float(power.max()) if len(power) else None, "night_share": float(night.mean()),
            "satellites": {maps.SATELLITE_NAMES[code]: int(n) for code, n in enumerate(np.bincount(satellite)) if n}}
    return result


@router.get("/summary", tags=["Analysis"])
def summary(db: Db, area: AreaQuery, dates: Range) -> dict:
    """The selection in a few sentences, with links to NASA imagery of the last day."""
    lines = written_summary(db, area, dates)
    extent = area.extent
    if extent is None:
        boxes = [tuple(r) for r in db.execute("SELECT west, south, east, north FROM region WHERE %s::text IS NULL OR code = %s",
                                              (area.region, area.region))]
        extent = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes),
                  max(b[3] for b in boxes)) if boxes else (-180, -90, 180, 90)
    stored = stored_range(db, area)
    day = dates[1] or (stored[1] if stored else date.today() - timedelta(days=1))
    return {"lines": lines, "imagery": imagery(day, extent), "synthetic": is_synthetic(db)}
