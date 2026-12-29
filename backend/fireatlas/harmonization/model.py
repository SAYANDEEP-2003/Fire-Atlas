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
2. Merging. A day seen by several sources has several measurements of the same
   thing. Treating detections as Poisson counts, the best single estimate is all
   detections together divided by how many they would be per MODIS detection:
   sum(n) / sum(1 / k), where k is 1 for MODIS. With one source this is simply
   n * k, so a new satellite adds certainty and not fires.
3. The first years. Aqua's record starts on 4 July 2002. Before that there is only
   Terra, so those days are scaled up with the same method, using how Terra
   compared with Terra + Aqua in 2003 to 2007.
4. The last years. Terra and Aqua stopped holding their orbits and their overpass
   times now drift, so MODIS counts after 2022 are not used on days that VIIRS saw.

Days on which a satellite was silent are found first and left out: see ``silence``.
The factors are tested on years that they were not made from: see ``validation``
for whole countries and ``scorecard`` for every size of area.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timezone

from fireatlas.database import to_day, zone_sql

STABLE_UNTIL = date(2022, 12, 31)
AQUA_START = date(2002, 7, 4)
TERRA_YEARS = (2003, 2007)
VIIRS_SATELLITES = {"snpp": "NPP", "noaa20": "N20"}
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


def weight_sql(limit: int) -> str:
    """How many MODIS-equivalent detections one stored detection stands for.

    Expects the aliases d (detections), r (regime) and s, n, t (the factors of
    Suomi NPP, NOAA-20 and Terra alone). ``limit`` is the last day on which MODIS
    is still used beside VIIRS. A source without a factor cannot be converted.
    """
    snpp, noaa20 = "(r.snpp AND s.k IS NOT NULL)", "(r.noaa20 AND n.k IS NOT NULL)"
    modis = f"(r.modis AND (d.day <= {int(limit)} OR NOT ({snpp} OR {noaa20})))"
    parts = f"({modis} + {snpp} * coalesce(1 / s.k, 0) + {noaa20} * coalesce(1 / n.k, 0))"
    return f"""CASE
        WHEN d.satellite = 'NPP' AND NOT {snpp} THEN 0
        WHEN d.satellite = 'N20' AND NOT {noaa20} THEN 0
        WHEN d.satellite IN ('T', 'A') AND NOT {modis} THEN 0
        WHEN d.day < {to_day(AQUA_START)} AND d.satellite = 'T' THEN coalesce(t.k, 1)
        ELSE 1.0 / {parts} END"""


def weight_joins(cell: str) -> str:
    """The joins that ``weight_sql`` needs."""
    factor = "LEFT JOIN factor {0} ON {0}.kind = '{1}' AND {0}.zone = " + zone_sql(cell) + (
        " AND {0}.month = c.month AND {0}.daynight = d.daynight")
    return f"""
        JOIN calendar c ON c.day = d.day
        JOIN regime r ON r.region_id = d.region_id AND r.day = d.day
        {factor.format('s', 'snpp')} {factor.format('n', 'noaa20')} {factor.format('t', 'terra')}"""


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


def build(db: sqlite3.Connection) -> dict:
    """Work out the factors, test them and rebuild the merged record."""
    from fireatlas.harmonization.scorecard import scorecard
    from fireatlas.harmonization.silence import leave_out_silent_days
    from fireatlas.harmonization.validation import validate

    stable = to_day(STABLE_UNTIL)
    _regimes(db)
    silent = leave_out_silent_days(db)
    models, sources = {}, {}
    for source, satellite in VIIRS_SATELLITES.items():
        factors, stats, facts = _calibrate(db, source, satellite, stable)
        models[source] = factors
        last_day = NO_LIMIT if facts["drift_years_used"] else stable
        sources[source] = {**facts, "validation": validate(stats) if facts["calibrated"] else None,
                           "scorecard": scorecard(db, satellite, source, last_day, stats) if facts["calibrated"] else None}
    calibrated = any(facts["calibrated"] for facts in sources.values())
    drift_used = calibrated and all(f["drift_years_used"] for f in sources.values() if f["calibrated"])
    limit = NO_LIMIT if drift_used else stable

    terra_stats = _collect(db, "('T', 'A')", "('T')", "r.modis AND c.year BETWEEN ? AND ?", TERRA_YEARS)
    terra = Factors(terra_stats)
    terra_scaled = bool(terra.single) and len(terra_stats) >= 2

    details = {
        "calibrated": calibrated,
        "scale": "MODIS-equivalent detections (Terra + Aqua)",
        "sources": sources,
        "modis_used_until": None if drift_used else STABLE_UNTIL.isoformat(),
        "drift_years_used": drift_used,
        "silent_days": silent,
        "terra_only_scaled": terra_scaled,
        "terra_only_until": AQUA_START.isoformat(),
        "terra_single_ratio": terra.single,
        "terra_validation": validate(terra_stats) if terra_scaled else None,
        "zone_size_degrees": 2,
        "shrink": SHRINK,
    }
    zones = [row[0] for row in db.execute(f"SELECT DISTINCT {zone_sql()} FROM daily")]
    with db:
        db.execute("DELETE FROM factor")
        for kind, model, usable in (*((name, models[name], sources[name]["calibrated"]) for name in models),
                                    ("terra", terra, terra_scaled)):
            if usable:
                db.executemany("INSERT INTO factor VALUES (?, ?, ?, ?, ?)",
                               ((kind, zone, month, daynight, model(zone, month, daynight))
                                for zone in zones for month in range(1, 13) for daynight in "DN"))
        for table in ("merged", "merged_total", "merged_month"):
            db.execute(f"DELETE FROM {table}")
        db.execute(f"""
            INSERT INTO merged
            SELECT d.region_id, d.cell, d.day,
                   sum(d.n * (d.satellite IN ('T', 'A'))), sum(d.n * (d.satellite NOT IN ('T', 'A'))),
                   sum(d.n * ({weight_sql(limit)})), sum(d.frp_sum), sum(d.frp_n)
            FROM daily d {weight_joins('d.cell')}
            GROUP BY d.region_id, d.cell, d.day""")
        db.execute("""INSERT INTO merged_total
                      SELECT region_id, day, sum(modis), sum(viirs), sum(harmonized), sum(frp_sum), sum(frp_n)
                      FROM merged GROUP BY region_id, day""")
        db.execute("""INSERT INTO merged_month
                      SELECT m.region_id, m.cell, c.year, c.month, sum(m.modis), sum(m.viirs), sum(m.harmonized)
                      FROM merged m JOIN calendar c ON c.day = m.day GROUP BY 1, 2, 3, 4""")
        db.execute("INSERT OR REPLACE INTO model VALUES (1, ?, ?)",
                   (datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(details)))
    db.execute("ANALYZE")
    db.commit()
    return details


def modis_limit(model: dict | None) -> int:
    """The last day on which MODIS is still used beside VIIRS."""
    until = (model or {}).get("modis_used_until")
    return to_day(date.fromisoformat(until)) if until else NO_LIMIT


def read_model(db: sqlite3.Connection) -> dict | None:
    row = db.execute("SELECT built_at, details FROM model").fetchone()
    return {"built_at": row["built_at"], **json.loads(row["details"])} if row else None
