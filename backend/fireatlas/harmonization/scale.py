"""How many MODIS-equivalent detections one stored detection stands for."""
from __future__ import annotations

from datetime import date

import numpy as np

from fireatlas.database import COLUMNS, ZONE_CELLS, Store, to_day
from fireatlas.harmonization.seen import Seen, read_seen

AQUA_START = date(2002, 7, 4)
NO_LIMIT = 10 ** 9


def zone_of(cell: np.ndarray) -> np.ndarray:
    return cell // COLUMNS // ZONE_CELLS * 1000 + cell % COLUMNS // ZONE_CELLS


class Scale:
    """The factors, and which satellites saw which day, ready for many detections at once.

    ``limit`` is the last day on which MODIS is still used beside VIIRS. A source
    without a factor cannot be converted, so its detections count as nothing.
    """

    def __init__(self, db: Store, limit: int, regions: list[int] | None = None, seen: Seen | None = None) -> None:
        self.limit = limit
        self.seen = seen or read_seen(db, regions)
        # One row more than there are zones: it is for places that had no fire yet when the factors were made.
        stored = {kind: (np.frombuffer(zones, "<i4"), np.frombuffer(k, "<f8").reshape(-1, 12, 2)) for kind, zones, k in
                  db.execute("SELECT kind, zones, k FROM factor")}
        self.zones = next((zones for zones, _ in stored.values()), np.array([-1]))
        self.k = {kind: np.full((len(self.zones) + 1, 13, 2), np.nan) for kind in ("snpp", "noaa20", "terra")}
        for kind, (_, k) in stored.items():
            self.k[kind][:, 1:] = k

    def weights(self, region, day, month, cell, satellite, night) -> np.ndarray:
        """``satellite`` holds the numbers 0 Terra, 1 Aqua, 2 Suomi NPP and 3 NOAA-20."""
        if not len(day):
            return np.zeros(0)
        zone = zone_of(cell)
        at = np.searchsorted(self.zones, zone)
        at = np.where((at < len(self.zones)) & (self.zones[np.minimum(at, len(self.zones) - 1)] == zone), at, len(self.zones))
        snpp, noaa20, terra = (self.k[kind][at, month, night.astype(int)] for kind in ("snpp", "noaa20", "terra"))
        flags = self.seen.at(region, day)
        use_snpp, use_noaa20 = (flags & 2 > 0) & ~np.isnan(snpp), (flags & 4 > 0) & ~np.isnan(noaa20)
        use_modis = (flags & 1 > 0) & ((day <= self.limit) | ~(use_snpp | use_noaa20))
        with np.errstate(divide="ignore", invalid="ignore"):
            parts = (use_modis + np.where(use_snpp & (snpp > 0), 1 / snpp, 0) + np.where(use_noaa20 & (noaa20 > 0), 1 / noaa20, 0))
            weight = np.where(parts > 0, 1 / parts, 0)
        used = np.select([satellite == 2, satellite == 3], [use_snpp, use_noaa20], use_modis)
        early = used & (day < to_day(AQUA_START)) & (satellite == 0)
        return np.where(used, np.where(early, np.where(np.isnan(terra), 1.0, terra), weight), 0.0)
