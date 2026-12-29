"""What the addresses share: the store, the chosen area and the chosen dates."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, Query

from fireatlas.analysis.climatology import compare_month
from fireatlas.analysis.series import regions_for, time_series
from fireatlas.analysis.summary import summary_lines
from fireatlas.areas import Area, AreaError, countries
from fireatlas.database import from_day
from fireatlas.harmonization.model import read_model
from fireatlas.harmonization.seen import stored_days
from fireatlas.reading import reading

Sensor = Literal["ALL", "MODIS", "VIIRS"]
Period = Literal["day", "month", "year"]
Measure = Literal["harmonized", "modis", "viirs"]
Year = Annotated[int | None, Query(ge=2000, le=2100)]
Month = Annotated[int | None, Query(ge=1, le=12)]


def get_db() -> Iterator:
    with reading() as db:
        yield db


def get_area(
    region: Annotated[str | None, Query(description="Country code, such as IND. Leave out for all imported data.")] = None,
    west: Annotated[float | None, Query(ge=-180, le=180)] = None,
    south: Annotated[float | None, Query(ge=-90, le=90)] = None,
    east: Annotated[float | None, Query(ge=-180, le=180)] = None,
    north: Annotated[float | None, Query(ge=-90, le=90)] = None,
    state: Annotated[str | None, Query(max_length=80, description="A state or province of the region, by its name.")] = None,
    polygon: Annotated[str | None, Query(description="lon,lat;lon,lat;lon,lat", max_length=20000)] = None,
) -> Area:
    return Area.parse(region, west, south, east, north, polygon, state)


def get_range(start: date | None = None, end: date | None = None) -> tuple[date | None, date | None]:
    if start and end and start > end:
        raise AreaError("The start date must be on or before the end date.")
    return start, end


Db = Annotated[object, Depends(get_db, scope="function")]
AreaQuery = Annotated[Area, Depends(get_area)]
Range = Annotated[tuple, Depends(get_range)]


def is_synthetic(db) -> bool:
    return bool(db.execute("SELECT 1 FROM region WHERE synthetic LIMIT 1").fetchone())


def stored_range(db, area: Area) -> tuple[date, date] | None:
    regions = regions_for(db, area)
    if not regions:
        return None
    days = stored_days(db, regions)
    return (from_day(days[0]), from_day(days[1])) if days else None


def area_name(db, area: Area) -> str:
    if area.polygon:
        return "Drawn area"
    if area.bbox:
        return "Selected rectangle"
    if area.state:
        return f"{area.state}, {countries().get(area.region, {}).get('name', area.region)}"
    if area.region:
        return countries().get(area.region, {}).get("name", area.region)
    names = [row[0] for row in db.execute("SELECT name FROM region ORDER BY name")]
    return ", ".join(names) or "No data"


def written_summary(db, area: Area, dates: tuple) -> list[str]:
    monthly = time_series(db, area, *dates, "month")["series"]
    last = monthly[-1]["period_start"] if monthly else None
    comparison = compare_month(db, area, int(last[:4]), int(last[5:7])) if last else {}
    return summary_lines(area_name(db, area), *dates, monthly, comparison, read_model(db), is_synthetic(db))
