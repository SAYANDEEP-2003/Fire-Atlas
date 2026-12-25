"""Read NASA FIRMS CSV files into plain detections."""
from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from datetime import date
from typing import NamedTuple

from fireatlas.database import to_day

SATELLITES = {
    "terra": "T", "t": "T", "aqua": "A", "a": "A",
    "n": "NPP", "npp": "NPP", "snpp": "NPP", "suomi-npp": "NPP", "suomi npp": "NPP",
    "n20": "N20", "noaa-20": "N20", "noaa20": "N20", "j1": "N20", "jpss-1": "N20", "1": "N20",
}


class Detection(NamedTuple):
    day: int
    satellite: str
    minute: int
    lat: float
    lon: float
    confidence: str
    frp: float | None
    daynight: str


def confident(satellite: str, confidence: str) -> bool:
    """Keep nominal and high confidence: 30 % or more for MODIS, n or h for VIIRS."""
    value = confidence.strip().lower()
    if value in {"n", "h", "nominal", "high"}:
        return True
    if satellite in {"NPP", "N20"}:
        return False
    try:
        return float(value) >= 30
    except ValueError:
        return False


def read_csv(lines: Iterable[str], counter: dict | None = None) -> Iterator[Detection]:
    """Yield usable rows. ``counter`` receives how many rows were read and dropped."""
    counter = counter if counter is not None else {}
    counter.update(read=0, low_confidence=0, invalid=0)
    reader = csv.DictReader(lines)
    names = {name.strip().lower().lstrip("\ufeff"): name for name in reader.fieldnames or []}
    missing = {"latitude", "longitude", "acq_date", "acq_time", "satellite", "confidence"} - names.keys()
    if missing:
        raise ValueError("This is not a FIRMS hot spot file. Missing columns: " + ", ".join(sorted(missing)))
    days: dict[str, int] = {}
    for row in reader:
        counter["read"] += 1
        try:
            lat, lon = float(row[names["latitude"]]), float(row[names["longitude"]])
            text = row[names["acq_date"]]
            day = days.get(text)
            if day is None:
                day = days[text] = to_day(date.fromisoformat(text))
            clock = row[names["acq_time"]].strip().replace(":", "").zfill(4)
            minute = int(clock[:2]) * 60 + int(clock[2:4])
            satellite = SATELLITES[row[names["satellite"]].strip().lower()]
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 <= minute < 1440):
                raise ValueError("out of range")
        except (KeyError, ValueError, TypeError, AttributeError):
            counter["invalid"] += 1
            continue
        confidence = (row[names["confidence"]] or "").strip()
        if not confident(satellite, confidence):
            counter["low_confidence"] += 1
            continue
        try:
            frp = max(0.0, float(row[names["frp"]]))
        except (KeyError, ValueError, TypeError):
            frp = None
        daynight = (row.get(names.get("daynight", "")) or "").strip().upper()[:1]
        if daynight not in {"D", "N"}:
            # Local solar time from longitude; both sensors pass near 10:30, 13:30, 22:30 and 01:30.
            daynight = "D" if 6 <= (minute / 60 + lon / 15) % 24 < 18 else "N"
        yield Detection(day, satellite, minute, lat, lon, confidence, frp, daynight)
