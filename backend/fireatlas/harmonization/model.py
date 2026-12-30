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
from collections.abc import Callable, Collection
from datetime import date, datetime, timezone

import numpy as np

from fireatlas.database import COLUMNS, Store, from_day, to_day, zone_sql
from fireatlas.harmonization import merging
from fireatlas.harmonization.scale import AQUA_START, NO_LIMIT, zone_of
from fireatlas.harmonization.seen import FLAGS, Seen, coverage_flags, read_seen, write_seen
from fireatlas.harmonization.silence import leave_out_silent_days
from fireatlas.kept import forget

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

    def many(self, zone: np.ndarray, month: np.ndarray, night: np.ndarray) -> np.ndarray:
        """The same for whole columns."""
        found, at = np.unique((zone.astype(np.int64) * 13 + month) * 2 + night, return_inverse=True)
        return np.array([self(key // 26, key // 2 % 13, "DN"[key % 2]) for key in found.tolist()], float)[at]


def _collect(db: Store, satellite: str) -> Stats:
    """What was counted on the days that both saw, per year, zone, month and pass."""
    stats: Stats = {}
    for (year,) in db.execute("SELECT DISTINCT year FROM shared WHERE satellite = %s ORDER BY year", (satellite,)).fetchall():
        rows = merging.read_shared(db, satellite, year)
        found, at = np.unique((zone_of(rows["cell"].astype(np.int64)) * 13 + rows["month"]) * 2 + rows["night"], return_inverse=True)
        sums = [np.bincount(at, rows[name]).tolist() for name in ("target", "source")]
        stats[year] = {(key // 26, key // 2 % 13, "DN"[key % 2]): pair
                       for key, pair in zip(found.tolist(), zip(*sums, strict=True), strict=True)}
    return stats


def _overlap(seen: Seen, flag: int, stable: int) -> tuple[int, bool]:
    """On how many days MODIS and this satellite both flew, and whether the years of drift are needed to have enough."""
    both = (seen.flags & (1 | flag) == (1 | flag)).any(axis=0)
    stable_days, all_days = int(both[:max(0, stable - seen.first + 1)].sum()), int(both.sum())
    drift = stable_days < MIN_OVERLAP_DAYS <= all_days
    return (all_days if drift else stable_days), drift


def stored_years(db: Store) -> list[int]:
    first, last = db.execute("SELECT min(day), max(day) FROM day_count").fetchone()
    return list(range(from_day(first).year, from_day(last).year + 1)) if first is not None else []


def waiting(db: Store) -> list[int]:
    """The years with new hot spots, which the merged record does not hold yet."""
    return [row[0] for row in db.execute("SELECT year FROM changed_year ORDER BY year DESC")]


def build(db: Store, mode: str = "all", progress: Callable[[str], None] = lambda _: None, only: Collection[int] | None = None) -> dict:
    """Work out the factors, test them and rebuild the merged record.

    ``mode`` says how much of it is needed: "all"; "scale", which counts only the years
    with new hot spots again and then makes new factors for the whole record; or
    "changed", which keeps the factors and merges only the years with new hot spots.
    A daily update needs no more than that. With ``only``, the other years with new hot
    spots wait for a later merge, because they are still being loaded.
    """
    stable = to_day(STABLE_UNTIL)
    seen = coverage_flags(db)
    silent = leave_out_silent_days(db, seen)
    model = read_model(db)
    changed = [year for year in waiting(db) if only is None or year in only]
    overlap = {source: _overlap(seen, FLAGS[source.upper()], stable) for source in VIIRS_SATELLITES}
    drift = any(needed for _, needed in overlap.values())
    counted = {row[0] for row in db.execute("SELECT DISTINCT year FROM shared")}
    for year in stored_years(db) if only is None else changed:
        if (year <= STABLE_UNTIL.year or drift) and (mode == "all" or year in changed or year not in counted):
            progress(f"Comparing the satellites: {year}")
            merging.count_shared(db, seen, [year], TERRA_YEARS)
    if mode != "changed" or not model or (only is None and not model["calibrated"]):
        details = _calibrate(db, overlap)
        years = stored_years(db)[::-1]
    else:
        details, years = {k: v for k, v in model.items() if k != "built_at"}, changed
    details["silent_days"] = silent
    with db.transaction():
        db.execute("""INSERT INTO model VALUES (1, %s, %s)
                      ON CONFLICT (id) DO UPDATE SET built_at = excluded.built_at, details = excluded.details""",
                   (datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(details)))
    shown = seen.with_years([*years, *waiting(db)], read_seen(db))
    with db.transaction():
        write_seen(db, shown)
    for year in years:
        progress(f"Putting both sensors on one scale: {year}")
        merging.merge(db, modis_limit(details), [year], seen, shown)
        forget()
    db.execute("DELETE FROM changed_year WHERE NOT year = ANY(%s)", (stored_years(db),))
    with db.transaction():
        write_seen(db, seen.with_years(waiting(db), shown))
    forget()
    return details


def _calibrate(db: Store, overlap: dict[str, tuple[int, bool]]) -> dict:
    """Work out the factors from the days that MODIS and VIIRS both saw, and test them."""
    from fireatlas.harmonization.scorecard import scorecard
    from fireatlas.harmonization.validation import validate

    db.execute("DELETE FROM shared WHERE NOT year = ANY(%s)", (stored_years(db),))
    models, sources = {}, {}
    for source, satellite in VIIRS_SATELLITES.items():
        days, drift = overlap[source]
        stats = {year: rows for year, rows in _collect(db, satellite).items() if drift or year <= STABLE_UNTIL.year}
        factors = models[source] = Factors(stats)
        usable = bool(factors.single) and days >= MIN_OVERLAP_DAYS
        sources[source] = {
            "calibrated": usable, "overlap_days": days,
            "calibration_years": sorted(stats), "drift_years_used": drift, "single_ratio": factors.single,
            "viirs_per_modis": 1 / factors.single if factors.single else None,
            "validation": validate(stats) if usable else None, "scorecard": scorecard(db, satellite, stats) if usable else None}
    calibrated = any(facts["calibrated"] for facts in sources.values())
    drift_used = calibrated and all(f["drift_years_used"] for f in sources.values() if f["calibrated"])

    terra_stats = _collect(db, "T")
    terra = Factors(terra_stats)
    terra_scaled = bool(terra.single) and len(terra_stats) >= 2
    zones = np.array([row[0] for row in db.execute(f"""SELECT DISTINCT {zone_sql("cell.cell")} FROM (
        SELECT DISTINCT tile / 360 * 4 * {COLUMNS} + mod(tile, 360) * 4 AS cell FROM region_tile) cell ORDER BY 1""")], np.int64)
    zone, month, night = (values.ravel() for values in np.meshgrid(np.append(zones, -1), np.arange(1, 13), np.arange(2), indexing="ij"))
    # The last zone, -1, is nowhere: its factors are the wide averages, for a place that burns for the first time later on.
    with db.transaction():
        db.execute("DELETE FROM factor")
        for kind, model, usable in (*((name, models[name], sources[name]["calibrated"]) for name in models), ("terra", terra, terra_scaled)):
            if usable:
                db.execute("INSERT INTO factor VALUES (%s, %s, %s)",
                           (kind, zones.astype("<i4").tobytes(), model.many(zone, month, night).astype("<f8").tobytes()))
    return {
        "calibrated": calibrated,
        "scale": "MODIS-equivalent detections (Terra + Aqua)",
        "sources": sources,
        "modis_used_until": None if drift_used else STABLE_UNTIL.isoformat(),
        "drift_years_used": drift_used,
        "terra_only_scaled": terra_scaled,
        "terra_only_until": AQUA_START.isoformat(),
        "terra_single_ratio": terra.single,
        "terra_validation": validate(terra_stats) if terra_scaled else None,
        "zone_size_degrees": 2,
        "shrink": SHRINK,
    }


def modis_limit(model: dict | None) -> int:
    """The last day on which MODIS is still used beside VIIRS."""
    until = (model or {}).get("modis_used_until")
    return to_day(date.fromisoformat(until)) if until else NO_LIMIT


def read_model(db: Store) -> dict | None:
    row = db.execute("SELECT built_at, details FROM model").fetchone()
    return {"built_at": row["built_at"], **json.loads(row["details"])} if row else None
