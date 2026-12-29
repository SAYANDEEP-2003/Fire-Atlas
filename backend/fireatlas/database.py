"""The PostgreSQL store.

Space is a 0.25 degree grid. A cell number is ``row * 1440 + column`` with row 0
at 90 S and column 0 at 180 W. A tile is a square of 1 degree, numbered the same
way with 360 columns. Time is whole UTC days since 1970-01-01. All of them are
plain integers, so areas and dates are quick to find without a spatial extension.

MODIS and VIIRS have a table each. One row holds the hot spots of one tile, month
and satellite, packed together (see ``spots``). As one row per hot spot the world
since November 2000 would need about 55 GB, and this way it needs a small part of
that. Many years of one place are few rows, so they are quick to read as well.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta

import psycopg

from fireatlas.config import get_settings

GRID = 0.25
COLUMNS = 1440
ROWS = 720
ZONE_CELLS = 8  # a calibration zone is 8 x 8 cells, which is 2 x 2 degrees
EPOCH = date(1970, 1, 1)
WORLD = "WORLD"   # the region that holds what lies in no country. What is known for it is known for the whole world
Store = psycopg.Connection

SCHEMA = """
CREATE TABLE IF NOT EXISTS region (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    west real, south real, east real, north real,
    synthetic boolean NOT NULL DEFAULT false
);
-- Which days are known for a region and source. MODIS is Terra and Aqua; SNPP and NOAA20 carry VIIRS. A day outside is unknown, not zero.
CREATE TABLE IF NOT EXISTS coverage (
    region_id integer NOT NULL REFERENCES region(id),
    source text NOT NULL CHECK (source IN ('MODIS', 'SNPP', 'NOAA20')),
    day integer NOT NULL,
    quality text NOT NULL CHECK (quality IN ('standard', 'near-real-time')),
    PRIMARY KEY (region_id, source, day)
);
-- The same without the days on which a satellite was silent, as one byte for each day (see harmonization/seen.py).
CREATE TABLE IF NOT EXISTS seen (region_id integer PRIMARY KEY, first_day integer NOT NULL, flags bytea NOT NULL);
-- How far the import of the whole world is. The website shows it, so it holds numbers and dates and nothing else.
CREATE TABLE IF NOT EXISTS import_state (id integer PRIMARY KEY CHECK (id = 1), state jsonb NOT NULL, at timestamptz NOT NULL DEFAULT now());
-- Years with new hot spots, which the merged record does not hold yet.
CREATE TABLE IF NOT EXISTS changed_year (year integer PRIMARY KEY);
-- What MODIS and each VIIRS satellite counted on the days that both saw: the factors and their tests are made from it.
CREATE TABLE IF NOT EXISTS shared (
    satellite text NOT NULL, year integer NOT NULL, part integer NOT NULL, record bytea NOT NULL,
    PRIMARY KEY (satellite, year, part)
);
CREATE TABLE IF NOT EXISTS import_log (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    region_id integer NOT NULL REFERENCES region(id),
    source text NOT NULL, quality text NOT NULL,
    first_day integer NOT NULL, last_day integer NOT NULL,
    rows_read integer NOT NULL, rows_kept integer NOT NULL,
    file text NOT NULL, sha256 text NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now()
);
-- Hot spots of Terra and Aqua.
CREATE TABLE IF NOT EXISTS modis_spots (
    tile integer NOT NULL, month integer NOT NULL, region_id integer NOT NULL,      -- month: year * 12 + month - 1
    n integer NOT NULL, spots bytea NOT NULL,
    PRIMARY KEY (tile, month, region_id)
);
-- Hot spots of Suomi NPP (NPP) and NOAA-20 (N20).
CREATE TABLE IF NOT EXISTS viirs_spots (
    tile integer NOT NULL, month integer NOT NULL, satellite text NOT NULL, region_id integer NOT NULL,
    n integer NOT NULL, spots bytea NOT NULL,
    PRIMARY KEY (tile, month, satellite, region_id)
);
-- The tiles in which a region has hot spots, so that a country is found without looking through the whole world.
CREATE TABLE IF NOT EXISTS region_tile (region_id integer NOT NULL, tile integer NOT NULL, PRIMARY KEY (region_id, tile));
CREATE INDEX IF NOT EXISTS modis_month ON modis_spots USING brin (month) WITH (pages_per_range = 16);
CREATE INDEX IF NOT EXISTS viirs_month ON viirs_spots USING brin (month) WITH (pages_per_range = 16);
ALTER TABLE modis_spots ALTER spots SET STORAGE EXTERNAL;  -- packed already
ALTER TABLE viirs_spots ALTER spots SET STORAGE EXTERNAL;
-- Counts and fire power (in 0.01 MW) per region, day, satellite and day/night pass.
CREATE TABLE IF NOT EXISTS day_count (
    region_id integer NOT NULL, day integer NOT NULL, satellite text NOT NULL, daynight text NOT NULL,
    n integer NOT NULL, power_sum bigint NOT NULL, power_n integer NOT NULL, power_max integer NOT NULL,
    PRIMARY KEY (region_id, day, satellite, daynight)
);
CREATE TABLE IF NOT EXISTS calendar (
    day integer PRIMARY KEY, year integer NOT NULL, month integer NOT NULL, dom integer NOT NULL
);
CREATE TABLE IF NOT EXISTS factor (
    kind text PRIMARY KEY,            -- snpp, noaa20 or terra: MODIS detections per detection of that source
    zones bytea NOT NULL,             -- the calibration zones, as whole numbers of 4 bytes in rising order
    k bytea NOT NULL                  -- for each zone, and at the end for all other places, the 12 months with day and night, as numbers of 8 bytes
);
CREATE TABLE IF NOT EXISTS model (id integer PRIMARY KEY CHECK (id = 1), built_at text, details text);
-- The merged record, in MODIS-equivalent detections, with the raw counts beside it. The same numbers are kept
-- by place and year (for a series) and by day or month and part of the world (for a map), packed like the hot spots.
CREATE TABLE IF NOT EXISTS merged_cell (
    cell integer NOT NULL, year integer NOT NULL, region_id integer NOT NULL, record bytea NOT NULL,
    PRIMARY KEY (cell, year, region_id)
);
CREATE TABLE IF NOT EXISTS merged_day (
    day integer NOT NULL, block integer NOT NULL, record bytea NOT NULL,
    PRIMARY KEY (day, block)
);
CREATE TABLE IF NOT EXISTS merged_total (
    region_id integer NOT NULL, day integer NOT NULL,
    modis integer NOT NULL, viirs integer NOT NULL, harmonized double precision NOT NULL,
    frp_sum double precision NOT NULL, frp_n integer NOT NULL,
    PRIMARY KEY (region_id, day)
);
-- Month 0 is the whole year.
CREATE TABLE IF NOT EXISTS merged_month (
    year integer NOT NULL, month integer NOT NULL, block integer NOT NULL, record bytea NOT NULL,
    PRIMARY KEY (year, month, block)
);
"""


def to_day(value: date) -> int:
    return (value - EPOCH).days


def month_of(day: int) -> int:
    """The month of a day, as year * 12 + month - 1."""
    moment = from_day(day)
    return moment.year * 12 + moment.month - 1


def month_start(month: int) -> int:
    return to_day(date(month // 12, month % 12 + 1, 1))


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
    return f"({column} / {COLUMNS} / {ZONE_CELLS} * 1000 + mod({column}, {COLUMNS}) / {ZONE_CELLS})"


def _rows(cursor: psycopg.Cursor):
    """Rows that can be read by position and by name."""
    names = {column.name: index for index, column in enumerate(cursor.description or [])}

    class Row(tuple):
        def __getitem__(self, key):
            return tuple.__getitem__(self, names[key] if isinstance(key, str) else key)

        def keys(self):
            return list(names)
    return Row


MOST_SPOTS = {True: 1_500_000, False: 30_000_000}   # hot spots that one question may read, on the public website and at home
READ_ONLY = {"options": "-c default_transaction_read_only=on -c statement_timeout=15000"}


def address(url: str | None = None) -> tuple[str, dict]:
    """Where the store is, and how to open it."""
    settings = get_settings()
    password = {"password": settings.database_password} if settings.database_password and not url else {}
    return url or settings.database_url, {"autocommit": True, "row_factory": _rows, "connect_timeout": 10, **password}


def connect(url: str | None = None, read_only: bool = False) -> Store:
    """Open the store. Changes that belong together are made inside ``with db.transaction():``."""
    url, options = address(url)
    try:
        return psycopg.connect(url, **options, **(READ_ONLY if read_only else {}))
    except psycopg.OperationalError as error:
        raise StoreMissing(
            "PostgreSQL could not be opened. Check that it is running, and that DATABASE_PASSWORD in the .env file is "
            "the password that you chose for the user fireatlas.") from error


class StoreMissing(RuntimeError):
    """The database server did not answer. The message never contains the password."""


def prepare(db: Store) -> None:
    """Create any missing tables. Safe to run on every start."""
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(2000)")
        db.execute(SCHEMA)
        if not db.execute("SELECT 1 FROM calendar LIMIT 1").fetchone():
            db.execute("""INSERT INTO calendar SELECT d - date '1970-01-01', extract(year FROM d), extract(month FROM d), extract(day FROM d)
                          FROM (SELECT generate_series(date '2000-01-01', date '2040-12-31', interval '1 day')::date AS d) days""")


@contextmanager
def session(url: str | None = None, read_only: bool = False) -> Iterator[Store]:
    db = connect(url, read_only)
    try:
        yield db
    finally:
        db.close()
