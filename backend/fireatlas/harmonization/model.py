"""Put MODIS and VIIRS detections on one scale, so that it no longer matters which sensor saw a fire.

VIIRS has 375 m pixels and MODIS 1 km pixels, so VIIRS reports several times as
many detections for the same burning. Adding the two, or switching from one to
the other, creates a jump that looks like more fire. Here every count is
expressed in *MODIS-equivalent detections*: what Terra and Aqua together would
have reported.

1. Factors. VIIRS flies on two satellites here, Suomi NPP (from 2012) and NOAA-20
   (from 2018), and each gets its own factor k: MODIS detections divided by that
   satellite's detections, in the years when both were flying and MODIS was stable.
   It is worked out per 2 x 2 degree zone, calendar month and day or night pass,
   because the ratio changes with the size and the timing of fires. Where a zone
   and month has few detections, its factor is pulled towards the zone's and the
   month's own average (see ``Factors``).
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict

from fireatlas.database import zone_sql

SHRINK = 50.0         # detections that the wider average counts for
MIN_OVERLAP_DAYS = 330
NO_LIMIT = 10 ** 9

Key = tuple[int, int, str]          # zone, month, day or night
Stats = dict[int, dict[Key, tuple[float, float]]]  # year -> key -> (target, source)


class Factors:
    """target = k * source, with k estimated per zone, month and pass and shrunk to wider averages."""

    def __init__(self, stats: Stats, skip_year: int | None = None, shrink: float = SHRINK) -> None:
        cells: dict = defaultdict(lambda: [0.0, 0.0])
        zones: dict = defaultdict(lambda: [0.0, 0.0])
        months: dict = defaultdict(lambda: [0.0, 0.0])
        passes: dict = defaultdict(lambda: [0.0, 0.0])
        for year, rows in stats.items():
            if year == skip_year:
                continue
            for (zone, month, daynight), (target, source) in rows.items():
                for table, key in ((cells, (zone, month, daynight)), (zones, (zone, daynight)),
                                   (months, (month, daynight)), (passes, daynight)):
                    table[key][0] += target
                    table[key][1] += source
        target_sum = sum(t for t, _ in passes.values())
        source_sum = sum(s for _, s in passes.values())
        self.single = target_sum / source_sum if source_sum else None
        self.shrink, self.cells, self.zones, self.months, self.passes = shrink, cells, zones, months, passes

    def _blend(self, table: dict, key, average: float) -> float:
        target, source = table[key] if key in table else (0.0, 0.0)
        return (target + self.shrink * average) / (source + self.shrink)

    def __call__(self, zone: int, month: int, daynight: str) -> float:
        base = self._blend(self.passes, daynight, self.single)
        if not base:
            return 0.0
        by_zone = self._blend(self.zones, (zone, daynight), base)
        by_month = self._blend(self.months, (month, daynight), base)
        return self._blend(self.cells, (zone, month, daynight), by_zone * by_month / base)


def _collect(db: sqlite3.Connection, target: str, source: str, where: str, values: tuple) -> Stats:
    stats: Stats = defaultdict(dict)
    for row in db.execute(f"""
            SELECT c.year, {zone_sql('d.cell')} AS zone, c.month, d.daynight,
                   sum(d.n * (d.satellite IN {target})) AS target,
                   sum(d.n * (d.satellite IN {source})) AS source
            FROM daily d JOIN calendar c ON c.day = d.day
            JOIN regime r ON r.region_id = d.region_id AND r.day = d.day
            WHERE {where} GROUP BY 1, 2, 3, 4""", values):
        stats[row["year"]][(row["zone"], row["month"], row["daynight"])] = (row["target"], row["source"])
    return dict(stats)


def _regimes(db: sqlite3.Connection) -> None:
    """Note which sources saw each region and day."""
    db.execute("DELETE FROM regime")
    db.execute("""INSERT INTO regime
                  SELECT region_id, day, max(source = 'MODIS'), max(source = 'SNPP'), max(source = 'NOAA20')
                  FROM coverage GROUP BY region_id, day""")


def _calibrate(db: sqlite3.Connection, source: str, satellite: str, stable: int) -> tuple[Factors, Stats, dict]:
    """Compare one VIIRS satellite with MODIS on the days that both saw."""
    shared = f"SELECT count(DISTINCT day) FROM regime WHERE modis AND {source}"
    stable_days = db.execute(shared + " AND day <= ?", (stable,)).fetchone()[0]
    all_days = db.execute(shared).fetchone()[0]
    drift = stable_days < MIN_OVERLAP_DAYS <= all_days
    stats = _collect(db, "('T', 'A')", f"('{satellite}')", f"r.modis AND r.{source} AND d.day <= ?",
                     (NO_LIMIT if drift else stable,))
    factors = Factors(stats)
    days = all_days if drift else stable_days
    return factors, stats, {
        "calibrated": bool(factors.single) and days >= MIN_OVERLAP_DAYS, "overlap_days": days,
        "calibration_years": sorted(stats), "drift_years_used": drift, "single_ratio": factors.single,
        "viirs_per_modis": 1 / factors.single if factors.single else None}
