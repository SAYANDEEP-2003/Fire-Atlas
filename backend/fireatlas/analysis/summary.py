"""A short written summary of a selection."""
from __future__ import annotations

import calendar as months
from datetime import date
from urllib.parse import urlencode

NAMES = {"snpp": "Suomi NPP", "noaa20": "NOAA-20"}
IMAGERY_LAYERS = [
    ("MODIS", "Terra", "MODIS_Terra_CorrectedReflectance_TrueColor"),
    ("MODIS", "Aqua", "MODIS_Aqua_CorrectedReflectance_TrueColor"),
    ("VIIRS", "NOAA-20", "VIIRS_NOAA20_CorrectedReflectance_TrueColor"),
]


def summary_lines(name: str, start: date | None, end: date | None, monthly: list[dict], comparison: dict,
                  model: dict | None, synthetic: bool) -> list[str]:
    period = f"{start or 'the first stored day'} to {end or 'the last stored day'}"
    lines = []
    if synthetic:
        lines.append("MADE-UP DEMO DATA. These numbers are invented and are not NASA observations.")
    lines.append(f"Area: {name}. Period: {period}.")
    if not monthly:
        return [*lines, "Nothing is stored for this selection, so its fire activity is unknown."]
    modis = sum(r["modis"] or 0 for r in monthly)
    viirs = sum(r["viirs"] or 0 for r in monthly)
    merged = [r["harmonized"] for r in monthly if r["harmonized"] is not None]
    lines.append(f"The sensors reported {modis:,} MODIS and {viirs:,} VIIRS detections.")
    if model and model["calibrated"] and merged:
        used = {k: f for k, f in model["sources"].items() if f["calibrated"]}
        lines.append(f"On one scale that is {sum(merged):,.0f} MODIS-equivalent detections. "
                     + "Over all places, " + " and ".join(f"VIIRS on {NAMES[k]} reports {f['viirs_per_modis']:.1f}" for k, f in used.items())
                     + " detections for each MODIS one.")
        for key, facts in used.items():
            check = ((facts["validation"] or {}).get("monthly") or {}).get("fire_atlas")
            if not check:
                continue
            lines.append(f"Tested on years left out of the calibration, monthly totals from {NAMES[key]} were off by "
                         f"{check['typical_error_percent']:.1f} % on average, with a bias of "
                         f"{check['bias_percent']:+.1f} %.")
    else:
        lines.append("The sensors are not on one scale yet, because they do not share enough days in the store.")
    frp_sum, frp_n = sum(r["frp_sum_mw"] for r in monthly), sum(r["frp_observation_count"] for r in monthly)
    if frp_n:
        lines.append(f"Mean fire radiative power was {frp_sum / frp_n:.1f} MW.")
    peak = max(monthly, key=lambda r: r["harmonized"] if r["harmonized"] is not None else -1)
    if peak["harmonized"] is not None:
        when = date.fromisoformat(peak["period_start"])
        lines.append(f"The most active month was {months.month_name[when.month]} {when.year}, "
                     f"with {peak['harmonized']:,.0f} MODIS-equivalent detections.")
    if comparison.get("available") and comparison.get("difference_percent") is not None:
        month = f"{months.month_name[comparison['month']]} {comparison['year']}"
        span = "" if comparison["complete"] else f" (first {comparison['through_day']} days)"
        lines.append(f"The last month of these dates, {month}{span}, is {comparison['difference_percent']:+.0f} % against the median of the same "
                     f"period in {comparison['baseline']['n']} other years: {comparison['label'].lower()}"
                     + (", because it lies within the middle half of those years." if comparison["level"] == "normal" else "."))
        if late := comparison.get("later_fires"):
            lines.append(f"MODIS alone reported {late['modis']:,.0f} hot spots in {month}, far more than one scale says. Since 2023 one scale follows VIIRS, "
                         "which looks in the early afternoon and at night. Where people burn later in the day, a low count does not prove that less burned.")
    lines.append("A detection is a satellite observation, not a separate fire, and says nothing about damage.")
    return lines


def worldview_url(day: date, bounds: tuple[float, float, float, float]) -> str:
    return "https://worldview.earthdata.nasa.gov/?" + urlencode({
        "l": ",".join(layer for _, _, layer in IMAGERY_LAYERS), "lg": "true",
        "t": f"{day.isoformat()}-T12:00:00Z", "v": ",".join(f"{edge:g}" for edge in bounds)})


def imagery(day: date, bounds: tuple[float, float, float, float]) -> dict:
    west, south, east, north = bounds
    images = [{"sensor": sensor, "satellite": satellite, "layer": layer,
               "image_url": "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?" + urlencode({
                   "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.1.1", "LAYERS": layer, "STYLES": "",
                   "SRS": "EPSG:4326", "BBOX": f"{west},{south},{east},{north}", "WIDTH": 1024, "HEIGHT": 768,
                   "FORMAT": "image/png", "TIME": day.isoformat()})}
              for sensor, satellite, layer in IMAGERY_LAYERS]
    return {"provider": "NASA Worldview / GIBS", "day": day.isoformat(), "bounds": list(bounds), "images": images,
            "browse_url": worldview_url(day, bounds),
            "note": "Imagery is background. It is not a hot spot observation, and some days have gaps."}
