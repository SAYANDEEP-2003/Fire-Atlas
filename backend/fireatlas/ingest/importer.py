"""Import a country: its history, then the recent months, then the merged record."""
from __future__ import annotations

import gzip
import hashlib
import io
import sqlite3
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from fireatlas.areas import Area, find_country, in_polygons
from fireatlas.config import get_settings
from fireatlas.database import from_day, to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest import firms
from fireatlas.ingest.firms_csv import read_csv
from fireatlas.ingest.store import ensure_region, store_detections

Progress = Callable[[str, float], None]
RECENT_DAYS = 550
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


def import_with_key(db: sqlite3.Connection, country: str, progress: Progress,
                    recent: bool = True, suomi: bool = False) -> int:
    """What the yearly files lack, from the Area API: the latest months, and VIIRS on Suomi NPP from 2012."""
    key = get_settings().firms_api_key
    if not key:
        raise firms.FirmsError("This part needs the free NASA key. Put it in the .env file as FIRMS_API_KEY.")
    place = find_country(country)
    region = ensure_region(db, place["code"], place["name"], place["bbox"])
    db.commit()
    available = firms.availability(key)
    yesterday = date.today() - timedelta(days=1)
    jobs = []
    for source, products in firms.API_SOURCES.items():
        if not (suomi if source == "SNPP" else recent):
            continue
        known = {row[0]: row[1] for row in db.execute(
            "SELECT day, quality FROM coverage WHERE region_id = ? AND source = ?", (region, source))}
        start = firms.FIRST_DAY[source] if source == "SNPP" else max(
            yesterday - timedelta(days=RECENT_DAYS), firms.FIRST_DAY[source])
        for product in products:
            if product not in available:
                continue
            quality = "standard" if product.endswith("_SP") else "near-real-time"
            low, high = available[product]
            day, high = max(start, low), min(high, yesterday, firms.LAST_DAY.get(source, yesterday))
            while day <= high:
                stored = known.get(to_day(day))
                # The last week of near-real-time data is still being completed, so read it again.
                settled = quality == "standard" or day <= yesterday - timedelta(days=7)
                if stored == "standard" or (stored == quality and settled):
                    day += timedelta(days=1)
                    continue
                days = min(5, (high - day).days + 1)
                jobs.append((source, product, quality, day, days))
                if quality == "standard":
                    known.update({to_day(day + timedelta(days=i)): "standard" for i in range(days)})
                day += timedelta(days=days)
    total = 0
    for index, (source, product, quality, first, days) in enumerate(jobs):
        last = first + timedelta(days=days - 1)
        progress(f"{NAMES[source]}, {first} to {last}: downloading {place['name']}", index / len(jobs))
        body = firms.fetch_area(key, product, place["bbox"], first, days)
        digest = _keep_download(body, f"{product}_{first}_{last}_{place['code']}.csv")
        counter: dict = {}
        # The API returns a rectangle; keep only the points that are in the country.
        rows = [row for row in read_csv(io.StringIO(body.decode("utf-8-sig")), counter)
                if in_polygons(row.lon, row.lat, place["polygons"])]
        total += store_detections(db, region, source, quality, to_day(first), to_day(last), rows,
                                  product, digest, counter["read"])
    return total


def rebuild(db: sqlite3.Connection, progress: Progress) -> dict:
    progress("Putting both sensors on one scale", 0.97)
    return build(db)


__all__ = ["Area", "from_day", "import_file", "import_history", "import_with_key", "rebuild"]
