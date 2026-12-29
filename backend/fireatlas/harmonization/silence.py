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
included, and nothing is said when no other satellite was watching.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import groupby

from fireatlas.database import Store

SOURCE = {"T": "modis", "A": "modis", "NPP": "snpp", "N20": "noaa20"}
NAMES = {"T": "Terra", "A": "Aqua", "NPP": "Suomi NPP", "N20": "NOAA-20"}
ENOUGH = 15


def silent_days(db: Store) -> dict[tuple[int, str], list[tuple[int, int]]]:
    """The silent spans per region and satellite, as first and last day."""
    counts: dict[int, dict[int, dict[str, int]]] = defaultdict(lambda: defaultdict(dict))
    months = {}
    for region, day, month, satellite, n in db.execute(
            """SELECT d.region_id, d.day, c.month, d.satellite, sum(d.n) FROM day_count d
               JOIN calendar c ON c.day = d.day GROUP BY 1, 2, 3, 4"""):
        counts[region][day][satellite] = n
        months[day] = month
    covered = defaultdict(set)
    for region, source, day in db.execute("SELECT region_id, source, day FROM coverage"):
        covered[(region, source.lower())].add(day)

    found = {}
    for region, days in counts.items():
        for satellite, source in SOURCE.items():
            known = covered[(region, source)]
            first = min((day for day, row in days.items() if satellite in row), default=None)
            if first is None:
                continue  # never seen in this region, for example Aqua before its first day
            usual: dict[int, list[int]] = defaultdict(lambda: [0, 0])
            others = {}
            for day, row in days.items():
                rest = sum(n for name, n in row.items() if name != satellite)
                if day < first or day not in known or not rest:
                    continue
                others[day] = rest
                if satellite in row:
                    usual[months[day]][0] += row[satellite]
                    usual[months[day]][1] += rest
            telling = []
            for day in sorted(others):
                own, rest = usual[months[day]]
                expected = others[day] * own / rest if rest else 0
                if satellite in days[day]:
                    telling.append((day, False))
                elif expected >= ENOUGH:
                    telling.append((day, True))
            spans = []
            for silent, run in groupby(telling, key=lambda item: item[1]):
                run = list(run)
                if silent and len(run) >= 2:
                    spans.append((run[0][0], run[-1][0]))
            if spans:
                found[(region, satellite)] = spans
    return found


def leave_out_silent_days(db: Store) -> dict[str, int]:
    """Mark the silent days in ``regime``. MODIS is left out for a day only when VIIRS can stand in for it."""
    left_out: dict[str, int] = {}
    for (region, satellite), spans in silent_days(db).items():
        source = SOURCE[satellite]
        condition = "AND (snpp OR noaa20)" if source == "modis" else "AND (modis OR (snpp AND noaa20))"
        for first, last in spans:
            changed = db.execute(f"""UPDATE regime SET {source} = false
                                     WHERE region_id = %s AND day BETWEEN %s AND %s AND {source} {condition}""",
                                 (region, first, last)).rowcount
            left_out[NAMES[satellite]] = left_out.get(NAMES[satellite], 0) + changed
    return {name: days for name, days in left_out.items() if days}
