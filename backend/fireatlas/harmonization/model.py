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

from collections import defaultdict

SHRINK = 50.0         # detections that the wider average counts for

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
