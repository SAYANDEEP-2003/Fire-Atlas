"""The CSV files and the PDF."""
from __future__ import annotations

from itertools import chain, islice
from threading import BoundedSemaphore, Lock

from fastapi import APIRouter
from fastapi.responses import Response, StreamingResponse

from fireatlas import reports
from fireatlas.analysis import maps
from fireatlas.analysis.climatology import compare_month
from fireatlas.analysis.series import regions_for, time_series
from fireatlas.areas import Area
from fireatlas.asking import Remembered
from fireatlas.crowd import FILES, busy
from fireatlas.reading import reading
from fireatlas.report import Facts, NothingToTell, region_report
from fireatlas.routes.common import (
    AreaQuery,
    Db,
    Month,
    Period,
    Range,
    Sensor,
    Year,
    area_name,
    is_synthetic,
    written_summary,
)

ONE_REPORT = Lock()                # a report takes a few seconds and some memory, so they are drawn one after the other
IN_LINE = BoundedSemaphore(5)      # requests that may wait for theirs
_reports = Remembered(6, .5)       # the last ones, for whoever wants the same place and dates, about 2 MB each

router = APIRouter()


def _csv(rows, columns: list[str], name: str, synthetic: bool) -> StreamingResponse:
    filename = ("DEMO-" if synthetic else "") + name
    return StreamingResponse(reports.csv_lines(columns, rows, synthetic), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/reports/hotspots.csv", tags=["Downloads"])
def hotspots_csv(area: AreaQuery, dates: Range, sensor: Sensor = "ALL") -> StreamingResponse:
    """Every detection of the selection, each with its MODIS-equivalent weight."""
    with reading() as db:
        synthetic = is_synthetic(db)
        regions_for(db, area)

    def rows():
        if not FILES.acquire(blocking=False):
            raise busy(10)
        try:
            with reading() as own:  # stays open while the file is being sent
                yield from maps.detections(own, area, *dates, sensor)
        finally:
            FILES.release()
    # The first row is read before the answer begins, so that a refusal reaches the page as one, and a file that nobody fetches ends.
    lines = rows()
    first = list(islice(lines, 1))
    return _csv(chain(first, lines), reports.DETECTION_COLUMNS, "fire-atlas-hotspots.csv", synthetic)


@router.get("/reports/series.csv", tags=["Downloads"])
def series_csv(db: Db, area: AreaQuery, dates: Range, period: Period = "month") -> StreamingResponse:
    rows = time_series(db, area, *dates, period)["series"]
    return _csv(rows, reports.SERIES_COLUMNS, f"fire-atlas-per-{period}.csv", is_synthetic(db))


@router.get("/reports/climatology.csv", tags=["Downloads"])
def climatology_csv(db: Db, area: AreaQuery, year: Year = None,
                    month: Month = None) -> StreamingResponse:
    """The median, middle half and range of each calendar month, next to the chosen year."""
    result = compare_month(db, area, year, month)
    rows = [{**row, "year": result.get("year")} for row in result.get("months", [])]
    return _csv(rows, ["month", "n", "min", "p25", "median", "p75", "max", "year", "current"],
                "fire-atlas-usual-months.csv", is_synthetic(db))


def _draw(area: Area, dates: tuple) -> dict:
    """The report as a file. Only one is drawn at a time, and the database is asked only when it is its turn."""
    with ONE_REPORT, reading() as db:
        synthetic, name = is_synthetic(db), area_name(db, area)
        body = None
        if area.region or area.extent:
            try:
                body = region_report(Facts(db, area, name, *dates, synthetic))
            except NothingToTell:
                pass
        if body is None:
            monthly = time_series(db, area, *dates, "month")["series"]
            body = reports.summary_pdf(name, written_summary(db, area, dates), [(r["period_start"][:7], r["harmonized"] or 0) for r in monthly], synthetic)
    return {"available": True, "body": body, "name": f"{'DEMO-' if synthetic else ''}fire-atlas-report.pdf"}


@router.get("/reports/summary.pdf", tags=["Downloads"])
def summary_pdf(area: AreaQuery, dates: Range) -> Response:
    """The region report of up to twelve months. The whole world, or a place without any fire, gets one plain page.

    The last reports are kept for half an hour, so the next one who wants the same gets it at once.
    """
    if not IN_LINE.acquire(blocking=False):
        raise busy(8)
    try:
        report = _reports.get((area, dates), lambda: _draw(area, dates))
    finally:
        IN_LINE.release()
    return Response(report["body"], media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{report["name"]}"', "Cache-Control": "private, max-age=600"})
