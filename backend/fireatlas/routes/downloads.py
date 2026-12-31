"""The CSV files and the PDF."""
from __future__ import annotations

import re
import unicodedata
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
from fireatlas.crowd import CHECKS, FILES, busy
from fireatlas.harmonization.model import read_model
from fireatlas.harmonization.scorecard import expected_error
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

SHORT = 20_000                     # hot spots in a file that a page may keep, about 2 MB

router = APIRouter()


def _filename(kind: str, ending: str, area: Area, dates: tuple, synthetic: bool) -> str:
    """A name that says what is inside, so that the files of two places or years never look the same in a folder."""
    if area.polygon or area.bbox:
        place = "drawn-area"
    else:
        place = "-".join(filter(None, (area.region or "world", area.state)))
    place = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", place).encode("ascii", "ignore").decode().lower()).strip("-")
    parts = ["fire-atlas", place, kind, *(day.isoformat() for day in dates if day)]
    return f"{'DEMO-' if synthetic else ''}{'-'.join(filter(None, parts))}.{ending}"


def _csv(rows, columns: list[str], filename: str, synthetic: bool) -> StreamingResponse:
    return StreamingResponse(reports.csv_lines(columns, rows, synthetic), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/reports/hotspots.csv", tags=["Downloads"])
def hotspots_csv(area: AreaQuery, dates: Range, sensor: Sensor = "ALL", check: bool = False) -> Response:
    """Every detection of the selection, each with its MODIS-equivalent weight.

    With ``check``, a page asks whether the file is ready. It gets a list of up to 20,000 as it is. Of a longer one, which can be
    larger than the memory of a page, it gets the size alone in the header ``X-File-Size``, measured on an even part of its rows.
    """
    with reading() as db:
        synthetic = is_synthetic(db)
        regions_for(db, area)
    if check:
        if not CHECKS.acquire(timeout=8):
            raise busy(5)
        try:
            with reading() as db:
                many = maps.count_detections(db, area, *dates, sensor)
                every = -(-many // SHORT) or 1
                part = list(maps.detections(db, area, *dates, sensor, every))
        finally:
            CHECKS.release()
        if every == 1:
            return _csv(part, reports.DETECTION_COLUMNS, _filename("hotspots", "csv", area, dates, synthetic), synthetic)
        head, whole = (sum(map(len, reports.csv_lines(reports.DETECTION_COLUMNS, rows, synthetic))) for rows in ([], part))
        return Response(status_code=204, headers={"X-File-Size": str(round(head + (whole - head) / max(1, len(part)) * many))})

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
    return _csv(chain(first, lines), reports.DETECTION_COLUMNS, _filename("hotspots", "csv", area, dates, synthetic), synthetic)


@router.get("/reports/series.csv", tags=["Downloads"])
def series_csv(db: Db, area: AreaQuery, dates: Range, period: Period = "month") -> StreamingResponse:
    rows = time_series(db, area, *dates, period)["series"]
    synthetic = is_synthetic(db)
    return _csv(rows, reports.SERIES_COLUMNS, _filename(f"per-{period}", "csv", area, dates, synthetic), synthetic)


@router.get("/reports/about.txt", tags=["Downloads"])
def about_txt(db: Db, area: AreaQuery, dates: Range) -> Response:
    """What the columns of the other files mean, in which units, how exact they are, and how to name the source."""
    synthetic, model = is_synthetic(db), read_model(db)
    error = expected_error(model, None if area.is_whole else len(area.cells())) if model and model["calibrated"] else None
    return Response(reports.about_text(area_name(db, area) if area.region or area.extent else "The whole world", dates, model, error, synthetic), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{_filename("about", "txt", area, dates, synthetic)}"'})


@router.get("/reports/climatology.csv", tags=["Downloads"])
def climatology_csv(db: Db, area: AreaQuery, year: Year = None,
                    month: Month = None) -> StreamingResponse:
    """The median, middle half and range of each calendar month, next to the chosen year."""
    result = compare_month(db, area, year, month)
    rows = [{**row, "year": result.get("year")} for row in result.get("months", [])]
    return _csv(rows, ["month", "n", "min", "p25", "median", "p75", "max", "year", "current"],
                _filename("usual-months", "csv", area, (), is_synthetic(db)), is_synthetic(db))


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
    return {"available": True, "body": body, "name": _filename("report", "pdf", area, dates, synthetic)}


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
