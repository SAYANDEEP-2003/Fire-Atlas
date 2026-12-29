"""How many MODIS-equivalent detections one stored detection stands for."""
from __future__ import annotations

from datetime import date

import numpy as np

from fireatlas.database import COLUMNS, ZONE_CELLS, Store, to_day

AQUA_START = date(2002, 7, 4)
NO_LIMIT = 10 ** 9


def zone_of(cell: np.ndarray) -> np.ndarray:
    return cell // COLUMNS // ZONE_CELLS * 1000 + cell % COLUMNS // ZONE_CELLS


class Scale:
    """The factors, and which satellites saw which day, ready for many detections at once.

    ``limit`` is the last day on which MODIS is still used beside VIIRS. A source
    without a factor cannot be converted, so its detections count as nothing.
    """

    def __init__(self, db: Store, limit: int, first: int, last: int, regions: list[int] | None = None) -> None:
        self.limit, self.first = limit, first
        some = "" if regions is None else "AND region_id = ANY(%s)"
        rows = db.execute(f"""SELECT region_id, day, modis::int + 2 * snpp::int + 4 * noaa20::int FROM regime
                              WHERE day BETWEEN %s AND %s {some}""", (first, last, *([regions] if some else []))).fetchall()
        ids = [row[0] for row in db.execute("SELECT id FROM region ORDER BY id")]
        self.regions = np.array(ids or [0])
        self.seen = np.zeros((len(self.regions), last - first + 1), np.uint8)
        if rows:
            region, day, flags = (np.array(column) for column in zip(*rows, strict=True))
            self.seen[np.searchsorted(self.regions, region), day - first] = flags
        zones = [row[0] for row in db.execute("SELECT DISTINCT zone FROM factor ORDER BY 1")]
        self.zones = np.array(zones or [-1])
        self.k = {kind: np.full((len(self.zones) + 1, 13, 2), np.nan) for kind in ("snpp", "noaa20", "terra")}
        for kind, zone, month, daynight, k in db.execute("SELECT kind, zone, month, daynight, k FROM factor"):
            self.k[kind][np.searchsorted(self.zones, zone), month, int(daynight == "N")] = k

    def weights(self, region, day, month, cell, satellite, night) -> np.ndarray:
        """``satellite`` holds the numbers 0 Terra, 1 Aqua, 2 Suomi NPP and 3 NOAA-20."""
        if not len(day):
            return np.zeros(0)
        zone = zone_of(cell)
        at = np.searchsorted(self.zones, zone)
        at = np.where((at < len(self.zones)) & (self.zones[np.minimum(at, len(self.zones) - 1)] == zone), at, len(self.zones))
        snpp, noaa20, terra = (self.k[kind][at, month, night.astype(int)] for kind in ("snpp", "noaa20", "terra"))
        flags = self.seen[np.searchsorted(self.regions, region), day - self.first]
        use_snpp, use_noaa20 = (flags & 2 > 0) & ~np.isnan(snpp), (flags & 4 > 0) & ~np.isnan(noaa20)
        use_modis = (flags & 1 > 0) & ((day <= self.limit) | ~(use_snpp | use_noaa20))
        with np.errstate(divide="ignore", invalid="ignore"):
            parts = (use_modis + np.where(use_snpp & (snpp > 0), 1 / snpp, 0) + np.where(use_noaa20 & (noaa20 > 0), 1 / noaa20, 0))
            weight = np.where(parts > 0, 1 / parts, 0)
        used = np.select([satellite == 2, satellite == 3], [use_snpp, use_noaa20], use_modis)
        early = used & (day < to_day(AQUA_START)) & (satellite == 0)
        return np.where(used, np.where(early, np.where(np.isnan(terra), 1.0, terra), weight), 0.0)
