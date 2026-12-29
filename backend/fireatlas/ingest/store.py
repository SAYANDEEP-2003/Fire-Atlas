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

from collections.abc import Iterable

import numpy as np

from fireatlas import spots
from fireatlas.areas import Bounds, countries
from fireatlas.database import WORLD, Store, from_day
from fireatlas.ingest.firms_csv import Detection

SATELLITES = {"MODIS": ("T", "A"), "SNPP": ("NPP",), "NOAA20": ("N20",)}
BY_REGION = ("modis_spots", "viirs_spots", "day_count", "coverage", "seen", "merged_cell", "merged_total", "import_log")


def remove_region(db: Store, region_id: int) -> None:
    for table in BY_REGION:
        db.execute(f"DELETE FROM {table} WHERE region_id = %s", (region_id,))
    for table in ("merged_day", "merged_month"):  # they hold all regions together, and the next merge makes them again
        db.execute(f"DELETE FROM {table}")
    db.execute("DELETE FROM region WHERE id = %s", (region_id,))


def ensure_region(db: Store, code: str, name: str, bbox: Bounds, synthetic: bool = False) -> int:
    """Get or create a region. Made-up and real data never share a store."""
    others = [row[0] for row in db.execute("SELECT id FROM region WHERE synthetic <> %s", (synthetic,))]
    if others and synthetic:
        raise ValueError("Real data is stored here already, so the made-up demo data is not added.")
    with db.transaction():
        for other in others:
            remove_region(db, other)
        db.execute("""INSERT INTO region (code, name, west, south, east, north, synthetic)
                      VALUES (%s, %s, %s, %s, %s, %s, %s)
                      ON CONFLICT (code) DO UPDATE SET name = excluded.name""",
                   (code, name, *bbox, synthetic))
    return db.execute("SELECT id FROM region WHERE code = %s", (code,)).fetchone()[0]


def store_detections(db: Store, region_id: int, source: str, quality: str,
                     first_day: int, last_day: int, detections: Iterable[Detection],
                     file: str, sha256: str, rows_read: int | None = None) -> int:
    """Store one import and return how many detections were kept."""
    satellites = SATELLITES[source]
    table, own = ("modis_spots", "") if source == "MODIS" else ("viirs_spots", f"AND satellite = '{satellites[0]}'")
    with db.transaction():  # rolled back on any error
        locked = set()
        if quality == "near-real-time":
            locked = {row[0] for row in db.execute(
                """SELECT day FROM coverage WHERE region_id = %s AND source = %s AND day BETWEEN %s AND %s
                   AND quality = 'standard'""", (region_id, source, first_day, last_day))}
        owned = [day for day in range(first_day, last_day + 1) if day not in locked]
        db.execute(f"DELETE FROM {table} WHERE region_id = %s AND day = ANY(%s) {own}", (region_id, owned))
        db.execute("DELETE FROM day_count WHERE region_id = %s AND day = ANY(%s) AND satellite = ANY(%s)",
                   (region_id, owned, list(satellites)))
        owned_set = set(owned)
        kept = spots.from_detections(region_id, [d for d in detections if d.day in owned_set and d.satellite in satellites])
        if len(kept):
            _write(db, table, kept)
        db.execute("""INSERT INTO coverage SELECT %s, %s, unnest(%s::integer[]), %s
                      ON CONFLICT (region_id, source, day) DO UPDATE SET quality = excluded.quality""",
                   (region_id, source, owned, quality))
        mark_changed(db, owned)
        db.execute("""INSERT INTO import_log (region_id, source, quality, first_day, last_day,
                                              rows_read, rows_kept, file, sha256)
                      VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                   (region_id, source, quality, first_day, last_day,
                    len(kept) if rows_read is None else rows_read, len(kept), file, sha256))
    return len(kept)


def ensure_world(db: Store) -> np.ndarray:
    """A region for every country, and one for all other places. Gives their numbers in the order of ``country_numbers``."""
    ensure_region(db, WORLD, "Outside all countries", (-180, -90, 180, 90))
    with db.transaction():
        for country in countries().values():
            db.execute("""INSERT INTO region (code, name, west, south, east, north) VALUES (%s, %s, %s, %s, %s, %s)
                          ON CONFLICT (code) DO NOTHING""", (country["code"], country["name"], *country["bbox"]))
    known = {row[0]: row[1] for row in db.execute("SELECT code, id FROM region")}
    return np.array([known[code] for code in (WORLD, *countries())], np.int32)


def store_world(db: Store, source: str, quality: str, days: list[int], found: spots.Spots, file: str, sha256: str, rows_read: int) -> int:
    """Replace some days of one source for the whole world. ``found`` has its regions already."""
    satellites = SATELLITES[source]
    table, own = ("modis_spots", "") if source == "MODIS" else ("viirs_spots", f"AND satellite = '{satellites[0]}'")
    kept = found.take(np.isin(found.day, days) & np.isin(found.satellite, [spots.CODES[name] for name in satellites]))
    with db.transaction():
        world = db.execute("SELECT id FROM region WHERE code = %s", (WORLD,)).fetchone()[0]
        db.execute(f"DELETE FROM {table} WHERE day = ANY(%s) {own}", (days,))
        db.execute("DELETE FROM day_count WHERE day = ANY(%s) AND satellite = ANY(%s)", (days, list(satellites)))
        db.execute("DELETE FROM coverage WHERE day = ANY(%s) AND source = %s", (days, source))
        if len(kept):
            _write(db, table, kept)
        db.execute("INSERT INTO coverage SELECT %s, %s, unnest(%s::integer[]), %s", (world, source, days, quality))
        mark_changed(db, days)
        db.execute("""INSERT INTO import_log (region_id, source, quality, first_day, last_day, rows_read, rows_kept, file, sha256)
                      VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                   (world, source, quality, min(days), max(days), rows_read, len(kept), file, sha256))
    return len(kept)


def mark_changed(db: Store, days: Iterable[int]) -> None:
    """Remember the years of these days, so that the next merge includes them."""
    years = sorted({from_day(day).year for day in days})
    db.execute("INSERT INTO changed_year SELECT unnest(%s::integer[]) ON CONFLICT DO NOTHING", (years,))


def _write(db: Store, table: str, kept: spots.Spots) -> None:
    order, starts = spots.grouped(kept.day, kept.tile, kept.region)
    ends = np.append(starts[1:], len(order))
    modis = table == "modis_spots"
    columns = "day, tile, region_id, n, spots" if modis else "day, tile, satellite, region_id, n, spots"
    tiles, days, regions = kept.tile, kept.day, kept.region
    satellite = () if modis else (spots.SATELLITES[kept.satellite[0]],)
    with db.cursor() as cursor, cursor.copy(f"COPY {table} ({columns}) FROM STDIN") as copy:
        for start, end in zip(starts.tolist(), ends.tolist(), strict=True):
            which = order[start:end]
            copy.write_row((int(days[which[0]]), int(tiles[which[0]]), *satellite, int(regions[which[0]]), end - start, spots.pack(kept.take(which))))
    order, starts = spots.grouped(regions, kept.day, kept.satellite, kept.night)
    ends = np.append(starts[1:], len(order))
    with db.cursor() as cursor, cursor.copy("COPY day_count (region_id, day, satellite, daynight, n) FROM STDIN") as copy:
        for start, end in zip(starts.tolist(), ends.tolist(), strict=True):
            at = order[start]
            copy.write_row((int(regions[at]), int(days[at]), spots.SATELLITES[kept.satellite[at]], "N" if kept.night[at] else "D", end - start))
