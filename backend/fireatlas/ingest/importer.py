"""Import a country: its history, then the merged record."""
from __future__ import annotations

import gzip
import hashlib
import io
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fireatlas.areas import find_country
from fireatlas.config import get_settings
from fireatlas.database import to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest import firms
from fireatlas.ingest.firms_csv import read_csv
from fireatlas.ingest.store import ensure_region, store_detections

Progress = Callable[[str, float], None]
NAMES = {"MODIS": "MODIS", "SNPP": "VIIRS on Suomi NPP", "NOAA20": "VIIRS on NOAA-20"}


def _keep_download(body: bytes, name: str) -> str:
    """Keep the untouched source file, so that every number can be traced."""
    folder = get_settings().downloads
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / (name + ".gz.part")
    temporary.write_bytes(gzip.compress(body, 6))
    temporary.replace(folder / (name + ".gz"))
    return hashlib.sha256(body).hexdigest()


def import_file(db: sqlite3.Connection, path: Path, country: str, source: str, first: date, last: date,
                quality: str = "standard") -> int:
    """Import a FIRMS CSV that was downloaded by hand."""
    place = find_country(country)
    region = ensure_region(db, place["code"], place["name"], place["bbox"])
    body = path.read_bytes()
    counter: dict = {}
    rows = list(read_csv(io.StringIO(body.decode("utf-8-sig")), counter))
    return store_detections(db, region, source, quality, to_day(first), to_day(last), rows,
                            path.name, hashlib.sha256(body).hexdigest(), counter["read"])


def import_history(db: sqlite3.Connection, country: str, first_year: int, last_year: int,
                   progress: Progress) -> int:
    """Yearly standard data. A year that is stored already is skipped, so a stop costs little."""
    place = find_country(country)
    region = ensure_region(db, place["code"], place["name"], place["bbox"])
    db.commit()
    jobs = [(source, year) for source in firms.ARCHIVE_NAME
            for year in range(max(first_year, firms.FIRST_DAY[source].year), last_year + 1)]
    total = 0
    for index, (source, year) in enumerate(jobs):
        first = max(date(year, 1, 1), firms.FIRST_DAY[source])
        first_day, last_day = to_day(first), to_day(date(year, 12, 31))
        done = db.execute("""SELECT count(*) FROM coverage WHERE region_id = ? AND source = ?
                             AND day BETWEEN ? AND ? AND quality = 'standard'""",
                          (region, source, first_day, last_day)).fetchone()[0]
        if done == last_day - first_day + 1:
            continue
        progress(f"{NAMES[source]} {year}: downloading {place['name']}", index / len(jobs))
        body = firms.fetch_country_year(source, year, place["name"])
        name = f"{firms.ARCHIVE_NAME[source]}_{year}_{place['code']}.csv"
        counter: dict = {"read": 0}
        rows = list(read_csv(io.StringIO(body.decode("utf-8-sig")), counter)) if body else []
        if body is None:
            continue  # the country is not listed; leave the year unknown rather than calling it zero
        digest = _keep_download(body, name)
        # NASA adds a year's months as they are finished: only claim days up to the last one seen.
        newest = max((row.day for row in rows), default=first_day)
        if year >= date.today().year - 1:
            last_day = min(last_day, newest)
        total += store_detections(db, region, source, "standard", first_day, last_day, rows,
                                  name, digest, counter["read"])
    return total


def rebuild(db: sqlite3.Connection, progress: Progress) -> dict:
    progress("Putting both sensors on one scale", 0.97)
    return build(db)


__all__ = ["import_file", "import_history", "rebuild"]
