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
from collections import defaultdict
from datetime import date, datetime, timezone

from fireatlas.database import COLUMNS, Store, to_day, zone_sql
from fireatlas.harmonization import merging
from fireatlas.harmonization.scale import AQUA_START, NO_LIMIT

STABLE_UNTIL = date(2022, 12, 31)
TERRA_YEARS = (2003, 2007)
VIIRS_SATELLITES = {"snpp": "NPP", "noaa20": "N20"}
SHRINK = 50.0         # detections that the wider average counts for
MIN_OVERLAP_DAYS = 330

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


def _regimes(db: Store) -> None:
    """Note which sources saw each region and day."""
    db.execute("DELETE FROM regime")
    db.execute("""INSERT INTO regime
                  SELECT region_id, day, bool_or(source = 'MODIS'), bool_or(source = 'SNPP'), bool_or(source = 'NOAA20')
                  FROM coverage GROUP BY region_id, day""")


def _collect(db: Store, satellite: str, first_year: int, last_year: int) -> Stats:
    """What was counted on the days that both saw, per year, zone, month and pass, from ``shared_month``."""
    stats: Stats = defaultdict(dict)
    for year, zone, month, daynight, target, source in db.execute(f"""
            SELECT year, {zone_sql()} AS zone, month, daynight, sum(target), sum(source) FROM shared_month
            WHERE satellite = %s AND year BETWEEN %s AND %s GROUP BY 1, 2, 3, 4""", (satellite, first_year, last_year)):
        stats[year][(zone, month, daynight)] = (target, source)
    return dict(stats)


def _overlap(db: Store, source: str, stable: int) -> tuple[int, bool]:
    """On how many days MODIS and this satellite both flew, and whether the years of drift are needed to have enough."""
    shared = f"SELECT count(DISTINCT day) FROM regime WHERE modis AND {source}"
    stable_days = db.execute(shared + " AND day <= %s", (stable,)).fetchone()[0]
    all_days = db.execute(shared).fetchone()[0]
    drift = stable_days < MIN_OVERLAP_DAYS <= all_days
    return (all_days if drift else stable_days), drift


def build(db: Store) -> dict:
    """Work out the factors, test them and rebuild the merged record."""
    from fireatlas.harmonization.scorecard import scorecard
    from fireatlas.harmonization.silence import leave_out_silent_days
    from fireatlas.harmonization.validation import validate

    stable = to_day(STABLE_UNTIL)
    with db.transaction():
        _regimes(db)
        silent = leave_out_silent_days(db)
    overlap = {source: _overlap(db, source, stable) for source in VIIRS_SATELLITES}
    merging.count_shared(db, STABLE_UNTIL.year, [VIIRS_SATELLITES[s] for s, (_, drift) in overlap.items() if drift], TERRA_YEARS)
    models, sources = {}, {}
    for source, satellite in VIIRS_SATELLITES.items():
        days, drift = overlap[source]
        stats = _collect(db, satellite, 0, 9999)
        factors = models[source] = Factors(stats)
        usable = bool(factors.single) and days >= MIN_OVERLAP_DAYS
        sources[source] = {
            "calibrated": usable, "overlap_days": days,
            "calibration_years": sorted(stats), "drift_years_used": drift, "single_ratio": factors.single,
            "viirs_per_modis": 1 / factors.single if factors.single else None,
            "validation": validate(stats) if usable else None, "scorecard": scorecard(db, satellite, stats) if usable else None}
    calibrated = any(facts["calibrated"] for facts in sources.values())
    drift_used = calibrated and all(f["drift_years_used"] for f in sources.values() if f["calibrated"])
    limit = NO_LIMIT if drift_used else stable

    terra_stats = _collect(db, "T", *TERRA_YEARS)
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
    zones = [row[0] for row in db.execute(f"""SELECT DISTINCT {zone_sql("cell.cell")} FROM (
        SELECT DISTINCT tile / 360 * 4 * {COLUMNS} + mod(tile, 360) * 4 AS cell FROM (
            SELECT DISTINCT tile FROM modis_spots UNION SELECT DISTINCT tile FROM viirs_spots) tiles) cell ORDER BY 1""")]
    with db.transaction():
        db.execute("DELETE FROM factor")
        with db.cursor() as cursor, cursor.copy("COPY factor (kind, zone, month, daynight, k) FROM STDIN") as copy:
            for kind, model, usable in (*((name, models[name], sources[name]["calibrated"]) for name in models),
                                        ("terra", terra, terra_scaled)):
                for zone in zones if usable else ():
                    for month in range(1, 13):
                        for daynight in "DN":
                            copy.write_row((kind, zone, month, daynight, model(zone, month, daynight)))
        db.execute("""INSERT INTO model VALUES (1, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET built_at = excluded.built_at, details = excluded.details""",
                   (datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(details)))
        merging.merge(db, limit)
    return details


def modis_limit(model: dict | None) -> int:
    """The last day on which MODIS is still used beside VIIRS."""
    until = (model or {}).get("modis_used_until")
    return to_day(date.fromisoformat(until)) if until else NO_LIMIT


def read_model(db: Store) -> dict | None:
    row = db.execute("SELECT built_at, details FROM model").fetchone()
    return {"built_at": row["built_at"], **json.loads(row["details"])} if row else None
