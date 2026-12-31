"""One day in detail: where it burned, at what hours, and its strongest hot spot."""
from __future__ import annotations

from datetime import date

import numpy as np

from fireatlas.analysis.maps import SATELLITE_NAMES, cell_sums, found_spots, map_blocks
from fireatlas.analysis.series import regions_for
from fireatlas.areas import Area
from fireatlas.database import WORLD, Store, cell_bounds, from_day, to_day
from fireatlas.harmonization.model import read_model
from fireatlas.harmonization.seen import read_seen
from fireatlas.spots import NO_POWER, STEPS
from fireatlas.states import cell_states, layout


def day_detail(db: Store, area: Area, day: date) -> dict:
    """Shares are parts of the day's fire on the common scale, or of the hot spots while there is no common scale yet."""
    nothing = {"available": False, "day": day.isoformat(), "night_percent": None, "places": [], "cells": [], "hours": [], "strongest": None}
    regions = regions_for(db, area)
    if not regions or to_day(day) not in set(read_seen(db, regions).known.tolist()):
        return nothing
    model = read_model(db)
    cells = None if area.is_whole else np.array(area.cells())
    rows = cell_sums(db, day, day, regions, map_blocks(area), cells, by_region=True)
    amount = rows["one"] if model and model["calibrated"] else (rows["modis"] + rows["viirs"]).astype(float)
    states = layout(area.region) if area.region else None
    if states:
        cell, of_cell = cell_states(area.region)
        at = np.minimum(np.searchsorted(cell, rows["cell"]), len(cell) - 1)
        number, names = np.where(cell[at] == rows["cell"], of_cell[at], 255), dict(enumerate(states.names))
    else:
        number = rows["region"]
        names = {row[0]: row[1] for row in db.execute("SELECT id, name FROM region WHERE code <> %s", (WORLD,))}
    names.setdefault(255, "Elsewhere")
    whole = float(amount.sum())
    found, at = np.unique(number, return_inverse=True)
    sums = np.bincount(at, amount, len(found)) if len(found) else np.zeros(0)
    order = np.argsort(-sums)
    place_of = np.zeros(len(found), int)
    place_of[order] = np.arange(len(found))
    places = [{"name": names.get(int(found[i]), "Outside all countries"), "share": round(100 * float(sums[i]) / whole, 2) if whole else 0.0} for i in order]

    hours, night, count, best = np.zeros(24, int), 0, 0, None
    for part in found_spots(db, area, day, day):
        hours += np.bincount(part.minute // 60, minlength=24)[:24]
        night, count = night + int(part.night.sum()), count + len(part)
        power = np.where(part.power == NO_POWER, -1, part.power)
        top = int(power.argmax())
        if power[top] >= 0 and (best is None or power[top] > best["power"]):
            best = {name: getattr(part, name)[top].item() for name in ("power", "lon", "lat", "satellite", "minute", "night", "region")}
    strongest = None
    if best:
        lon, lat = best["lon"] / STEPS - 180, best["lat"] / STEPS - 90
        inside = int(states.at(np.array([lon]), np.array([lat]))[0]) if states else best["region"]
        strongest = {"frp_mw": best["power"] / 100, "latitude": round(lat, 5), "longitude": round(lon, 5), "satellite": SATELLITE_NAMES[best["satellite"]],
                     "time_utc": f"{best['minute'] // 60:02d}:{best['minute'] % 60:02d}", "daynight": "N" if best["night"] else "D",
                     "place": names.get(inside, "Outside all countries")}
    return {"available": True, "day": day.isoformat(), "night_percent": round(100 * night / count) if count else None, "places": places,
            "cells": [{"west": cell_bounds(cell)[0], "south": cell_bounds(cell)[1], "amount": round(value, 3), "place": place}
                      for cell, value, place in zip(rows["cell"].tolist(), amount.tolist(), place_of[at].tolist(), strict=True) if value > 0],
            "hours": hours.tolist() if count else [], "strongest": strongest}


def satellites(db: Store, area: Area) -> dict:
    """What each satellite counted in every month, on how many days, and how Aqua compares with Terra on the days of both."""
    regions = regions_for(db, area) if area.region else None
    # The whole world is millions of rows. They are added up once, and without a list of countries, so that it stays quick.
    where = "WHERE region_id = ANY(%s)" if regions is not None else ""
    counts: dict[str, dict[int, int]] = {}
    for satellite, day, n in db.execute(f"SELECT satellite, day, sum(n) FROM day_count {where} GROUP BY 1, 2 ORDER BY 2", (regions,) if where else ()):
        counts.setdefault(satellite, {})[day] = int(n)
    result = []
    for code, name, camera in (("T", "Terra", "MODIS"), ("A", "Aqua", "MODIS"), ("NPP", "Suomi NPP", "VIIRS"), ("N20", "NOAA-20", "VIIRS")):
        if days := counts.get(code):
            months: dict[str, int] = {}
            for day, n in days.items():
                month = from_day(day).isoformat()[:7]
                months[month] = months.get(month, 0) + n
            result.append({"name": name, "camera": camera, "days": len(days), "months": [[month, n] for month, n in months.items()]})
    terra, aqua = counts.get("T", {}), counts.get("A", {})
    shared = [day for day in terra if day >= to_day(date(2002, 7, 4)) and terra[day] > 0 and aqua.get(day, 0) > 0]
    both = sum(terra[day] for day in shared), sum(aqua[day] for day in shared)
    return {"satellites": result, "aqua_per_terra": round(both[1] / both[0], 3) if both[0] else None}

