"""Find days on which a satellite was silent, so that its silence is not read as "no fire".

NASA's files say what a satellite detected, not whether it was working. Every
satellite has had pauses of days or weeks. A file of that time has no rows, and a
day without rows looks like a day without fire. Merged with the other satellites,
it would pull their count down.

The other satellites show the difference. From how a satellite usually compares
with them in that country and month, one can say how many detections it should
have had. When it should have had at least 15 and had none, twice in a row, it is
taken as silent from the first such day to the last. A single day is not enough,
because a satellite can pass beside a small country. Quiet days in between are
included, and nothing is said when no other satellite was watching. Terra after its
last day is not silent but gone, and Aqua alone stands for MODIS from then on.
"""
from __future__ import annotations

import numpy as np

from fireatlas.database import Store, from_day, to_day
from fireatlas.harmonization.seen import Seen, coverage_flags
from fireatlas.ingest.firms import TERRA_LAST
from fireatlas.spots import SATELLITES

NAMES = ("Terra", "Aqua", "Suomi NPP", "NOAA-20")
FLAG = (1, 1, 2, 4)                # the byte of the source that each satellite belongs to
ENOUGH = 15


def _spans(telling: np.ndarray, silent: np.ndarray) -> list[tuple[int, int]]:
    """Runs of at least two silent days among the days that can tell, as first and last day."""
    spans, begin = [], None
    for index in range(len(telling) + 1):
        if index < len(telling) and silent[index]:
            begin = index if begin is None else begin
        elif begin is not None:
            if index - begin >= 2:
                spans.append((int(telling[begin]), int(telling[index - 1])))
            begin = None
    return spans


def silent_days(db: Store, seen: Seen | None = None) -> dict[tuple[int, str], list[tuple[int, int]]]:
    """The silent spans per region and satellite, as first and last day."""
    seen = seen or coverage_flags(db)
    days = seen.flags.shape[1]
    month = np.array([from_day(seen.first + day).month for day in range(days)], int)
    found = {}
    for row, region in enumerate(seen.regions.tolist()):
        counts = np.zeros((4, days), np.int64)
        for satellite, at, n in db.execute("""SELECT satellite, array_agg(day), array_agg(n) FROM (
                SELECT satellite, day, sum(n)::integer AS n FROM day_count WHERE region_id = %s GROUP BY 1, 2) d GROUP BY 1""", (region,)):
            at = np.array(at) - seen.first
            inside = (at >= 0) & (at < days)
            counts[SATELLITES.index(satellite)][at[inside]] = np.array(n)[inside]
        total = counts.sum(axis=0)
        for satellite, own in enumerate(counts):
            if not own.any():
                continue  # never seen in this region, for example Aqua before its first day
            rest = total - own
            telling = (rest > 0) & (seen.flags[row] & FLAG[satellite] > 0)
            telling[:np.argmax(own > 0)] = False
            if satellite == 0:
                telling[max(0, to_day(TERRA_LAST) + 1 - seen.first):] = False      # ended, and not silent. Aqua is MODIS from then on
            usual_own, usual_rest = (np.bincount(month[telling], values[telling], 13) for values in (own, rest))
            expected = rest * np.divide(usual_own, usual_rest, out=np.zeros(13), where=usual_rest > 0)[month]
            telling &= (own > 0) | (expected >= ENOUGH)
            at = np.flatnonzero(telling)
            if spans := _spans(at + seen.first, own[at] == 0):
                found[(region, SATELLITES[satellite])] = spans
    return found


def leave_out_silent_days(db: Store, seen: Seen) -> dict[str, int]:
    """Take the silent days out of ``seen``. MODIS is left out for a day only when VIIRS can stand in for it."""
    left_out: dict[str, int] = {}
    for (region, satellite), spans in silent_days(db, seen).items():
        name, source = NAMES[SATELLITES.index(satellite)], FLAG[SATELLITES.index(satellite)]
        flags = seen.flags[np.searchsorted(seen.regions, region)]
        for first, last in spans:
            part = flags[first - seen.first:last - seen.first + 1]
            others = (part & 6 > 0) if source == 1 else (part & 1 > 0) | (part & 6 == 6)
            silent = (part & source > 0) & others
            part[silent] &= 7 - source
            left_out[name] = left_out.get(name, 0) + int(silent.sum())
    return {name: days for name, days in left_out.items() if days}
