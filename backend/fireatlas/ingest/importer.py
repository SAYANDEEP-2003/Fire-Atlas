"""Import hot spots, then rebuild the merged record."""
from __future__ import annotations

import hashlib
import io
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fireatlas.areas import find_country
from fireatlas.database import to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest.firms_csv import read_csv
from fireatlas.ingest.store import ensure_region, store_detections

Progress = Callable[[str, float], None]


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


def rebuild(db: sqlite3.Connection, progress: Progress) -> dict:
    progress("Putting both sensors on one scale", 0.97)
    return build(db)


__all__ = ["import_file", "rebuild"]
