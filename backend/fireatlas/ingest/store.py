"""Write detections to the store, so that every day and source is counted once.

NASA first publishes near-real-time data and replaces it some months later with
standard data. The replacement moves points slightly, so the two versions of a
fire do not match row by row and adding both would count it twice. Each import
therefore owns a range of days for one region and source:

* standard data replaces everything stored for its days;
* near-real-time data is only added on days that have no standard data;
* importing the same file again replaces its own rows.

All of it happens in one transaction: either the whole import is stored or none.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from fireatlas.areas import Bounds
from fireatlas.ingest.firms_csv import Detection

SATELLITES = {"MODIS": ("T", "A"), "SNPP": ("NPP",), "NOAA20": ("N20",)}


DATA_TABLES = ("detection", "daily", "coverage", "regime", "merged", "merged_total", "merged_month", "import_log")


def remove_region(db: sqlite3.Connection, region_id: int) -> None:
    for table in DATA_TABLES:
        db.execute(f"DELETE FROM {table} WHERE region_id = ?", (region_id,))
    db.execute("DELETE FROM region WHERE id = ?", (region_id,))


def ensure_region(db: sqlite3.Connection, code: str, name: str, bbox: Bounds, synthetic: bool = False) -> int:
    """Get or create a region. Made-up and real data never share a store."""
    others = [row[0] for row in db.execute("SELECT id FROM region WHERE synthetic <> ?", (int(synthetic),))]
    if others and synthetic:
        raise ValueError("Real data is stored here already, so the made-up demo data is not added.")
    for other in others:
        remove_region(db, other)
    db.execute("""INSERT INTO region (code, name, west, south, east, north, synthetic)
                  VALUES (?, ?, ?, ?, ?, ?, ?)
                  ON CONFLICT (code) DO UPDATE SET name = excluded.name""",
               (code, name, *bbox, int(synthetic)))
    return db.execute("SELECT id FROM region WHERE code = ?", (code,)).fetchone()[0]


def store_detections(db: sqlite3.Connection, region_id: int, source: str, quality: str,
                     first_day: int, last_day: int, detections: Iterable[Detection],
                     file: str, sha256: str, rows_read: int | None = None) -> int:
    """Store one import and return how many detections were kept."""
    satellites = SATELLITES[source]
    marks = ",".join("?" * len(satellites))
    with db:  # one transaction, rolled back on any error
        locked = set()
        if quality == "near-real-time":
            locked = {row[0] for row in db.execute(
                """SELECT day FROM coverage WHERE region_id = ? AND source = ? AND day BETWEEN ? AND ?
                   AND quality = 'standard'""", (region_id, source, first_day, last_day))}
        owned = [day for day in range(first_day, last_day + 1) if day not in locked]
        db.execute("CREATE TEMP TABLE IF NOT EXISTS owned_day (day INTEGER PRIMARY KEY)")
        db.execute("DELETE FROM owned_day")
        db.executemany("INSERT INTO owned_day VALUES (?)", ((d,) for d in owned))
        for table in ("detection", "daily"):
            db.execute(f"""DELETE FROM {table} WHERE region_id = ? AND satellite IN ({marks})
                           AND day IN (SELECT day FROM owned_day)""", (region_id, *satellites))
        owned_set = set(owned)
        db.executemany(
            "INSERT OR IGNORE INTO detection VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ((region_id, d.day, d.satellite, d.minute, d.lat, d.lon, d.confidence, d.frp, d.daynight, quality)
             for d in detections if d.day in owned_set and d.satellite in satellites))
        db.execute(f"""
            INSERT INTO daily
            SELECT region_id,
                   min(719, CAST((lat + 90) * 4 AS INTEGER)) * 1440 + min(1439, CAST((lon + 180) * 4 AS INTEGER)),
                   day, satellite, daynight, count(*), coalesce(sum(frp), 0), count(frp)
            FROM detection
            WHERE region_id = ? AND day BETWEEN ? AND ? AND satellite IN ({marks})
              AND day IN (SELECT day FROM owned_day)
            GROUP BY 1, 2, 3, 4, 5""", (region_id, first_day, last_day, *satellites))
        db.executemany("INSERT OR REPLACE INTO coverage VALUES (?, ?, ?, ?)",
                       ((region_id, source, day, quality) for day in owned))
        kept = db.execute(f"""SELECT count(*) FROM detection WHERE region_id = ? AND day BETWEEN ? AND ?
                              AND satellite IN ({marks}) AND day IN (SELECT day FROM owned_day)""",
                          (region_id, first_day, last_day, *satellites)).fetchone()[0]
        db.execute("""INSERT INTO import_log (region_id, source, quality, first_day, last_day,
                                              rows_read, rows_kept, file, sha256)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                   (region_id, source, quality, first_day, last_day,
                    kept if rows_read is None else rows_read, kept, file, sha256))
    return kept
