"""The SQLite store. One file holds everything; no database server is needed.

Space is stored as a 0.25 degree grid. A cell number is ``row * 1440 + column``
with row 0 at 90 S and column 0 at 180 W. Time is stored as whole UTC days
since 1970-01-01. Both are plain integers, so areas and date ranges are quick
to filter without a spatial extension.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from fireatlas.config import get_settings

GRID = 0.25
COLUMNS = 1440
ROWS = 720
ZONE_CELLS = 8  # a calibration zone is 8 x 8 cells, which is 2 x 2 degrees
EPOCH = date(1970, 1, 1)

SCHEMA = """
CREATE TABLE IF NOT EXISTS region (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    west REAL, south REAL, east REAL, north REAL,
    synthetic INTEGER NOT NULL DEFAULT 0
);
-- Which days are known for a region and source. MODIS is Terra and Aqua; SNPP and NOAA20 carry VIIRS. A day outside is unknown, not zero.
CREATE TABLE IF NOT EXISTS coverage (
    region_id INTEGER NOT NULL REFERENCES region(id),
    source TEXT NOT NULL CHECK (source IN ('MODIS', 'SNPP', 'NOAA20')),
    day INTEGER NOT NULL,
    quality TEXT NOT NULL CHECK (quality IN ('standard', 'near-real-time')),
    PRIMARY KEY (region_id, source, day)
) WITHOUT ROWID;
-- The same as one row per day: did each source see it?
CREATE TABLE IF NOT EXISTS regime (
    region_id INTEGER NOT NULL, day INTEGER NOT NULL,
    modis INTEGER NOT NULL, snpp INTEGER NOT NULL, noaa20 INTEGER NOT NULL,
    PRIMARY KEY (region_id, day)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS import_log (
    id INTEGER PRIMARY KEY,
    region_id INTEGER NOT NULL REFERENCES region(id),
    source TEXT NOT NULL, quality TEXT NOT NULL,
    first_day INTEGER NOT NULL, last_day INTEGER NOT NULL,
    rows_read INTEGER NOT NULL, rows_kept INTEGER NOT NULL,
    file TEXT NOT NULL, sha256 TEXT NOT NULL,
    imported_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS detection (
    region_id INTEGER NOT NULL,
    day INTEGER NOT NULL,
    satellite TEXT NOT NULL,          -- T = Terra, A = Aqua, NPP = Suomi NPP, N20 = NOAA-20
    minute INTEGER NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL,
    confidence TEXT, frp REAL, daynight TEXT NOT NULL,
    quality TEXT NOT NULL,
    PRIMARY KEY (region_id, day, satellite, minute, lat, lon)
) WITHOUT ROWID;
-- Counts per cell, day, satellite and day/night pass, built from detection.
CREATE TABLE IF NOT EXISTS daily (
    region_id INTEGER NOT NULL, cell INTEGER NOT NULL, day INTEGER NOT NULL,
    satellite TEXT NOT NULL, daynight TEXT NOT NULL,
    n INTEGER NOT NULL, frp_sum REAL NOT NULL, frp_n INTEGER NOT NULL,
    PRIMARY KEY (region_id, cell, day, satellite, daynight)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS calendar (
    day INTEGER PRIMARY KEY, year INTEGER NOT NULL, month INTEGER NOT NULL, dom INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS factor (
    kind TEXT NOT NULL,               -- snpp, noaa20 or terra: MODIS detections per detection of that source
    zone INTEGER NOT NULL, month INTEGER NOT NULL, daynight TEXT NOT NULL,
    k REAL NOT NULL,
    PRIMARY KEY (kind, zone, month, daynight)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS model (id INTEGER PRIMARY KEY CHECK (id = 1), built_at TEXT, details TEXT);
-- The merged record, in MODIS-equivalent detections, with the raw counts beside it.
CREATE TABLE IF NOT EXISTS merged (
    region_id INTEGER NOT NULL, cell INTEGER NOT NULL, day INTEGER NOT NULL,
    modis INTEGER NOT NULL, viirs INTEGER NOT NULL, harmonized REAL NOT NULL,
    frp_sum REAL NOT NULL, frp_n INTEGER NOT NULL,
    PRIMARY KEY (region_id, cell, day)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS merged_total (
    region_id INTEGER NOT NULL, day INTEGER NOT NULL,
    modis INTEGER NOT NULL, viirs INTEGER NOT NULL, harmonized REAL NOT NULL,
    frp_sum REAL NOT NULL, frp_n INTEGER NOT NULL,
    PRIMARY KEY (region_id, day)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS merged_month (
    region_id INTEGER NOT NULL, cell INTEGER NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL,
    modis INTEGER NOT NULL, viirs INTEGER NOT NULL, harmonized REAL NOT NULL,
    PRIMARY KEY (region_id, cell, year, month)
) WITHOUT ROWID;
"""


def to_day(value: date) -> int:
    return (value - EPOCH).days


def from_day(day: int) -> date:
    return EPOCH + timedelta(days=day)


def cell_of(lat: float, lon: float) -> int:
    row = min(ROWS - 1, max(0, int((lat + 90) // GRID)))
    column = min(COLUMNS - 1, max(0, int((lon + 180) // GRID)))
    return row * COLUMNS + column


def cell_bounds(cell: int) -> tuple[float, float, float, float]:
    row, column = divmod(cell, COLUMNS)
    west, south = column * GRID - 180, row * GRID - 90
    return west, south, west + GRID, south + GRID


def zone_sql(column: str = "cell") -> str:
    """The SQL that turns a cell number into its calibration zone number."""
    return f"({column} / {COLUMNS} / {ZONE_CELLS} * 1000 + {column} % {COLUMNS} / {ZONE_CELLS})"


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or get_settings().database
    path.parent.mkdir(parents=True, exist_ok=True)
    # The web server may open a request's connection on one thread and use it on another, one at a time.
    db = sqlite3.connect(path, timeout=60, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA synchronous = NORMAL")
    db.execute("PRAGMA cache_size = -200000")
    db.execute("PRAGMA temp_store = MEMORY")
    return db


def prepare(db: sqlite3.Connection) -> None:
    """Create any missing tables. Safe to run on every start."""
    db.executescript(SCHEMA)
    if not db.execute("SELECT 1 FROM calendar LIMIT 1").fetchone():
        days = range(to_day(date(2000, 1, 1)), to_day(date(2041, 1, 1)))
        db.executemany("INSERT INTO calendar VALUES (?, ?, ?, ?)",
                       ((d, x.year, x.month, x.day) for d in days for x in (from_day(d),)))
    db.commit()


@contextmanager
def session(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    db = connect(path)
    try:
        yield db
    finally:
        db.close()
