"""Read NASA FIRMS CSV files into plain detections."""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Iterator
from datetime import date
from itertools import islice
from typing import NamedTuple

import numpy as np

from fireatlas import spots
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


def _names(fields: list[str] | None) -> dict[str, str]:
    names = {name.strip().lower().lstrip("\ufeff"): name for name in fields or []}
    missing = {"latitude", "longitude", "acq_date", "acq_time", "satellite", "confidence"} - names.keys()
    if missing:
        raise ValueError("This is not a FIRMS hot spot file. Missing columns: " + ", ".join(sorted(missing)))
    return names


def read_columns(lines: Iterable[str], counter: dict | None = None, size: int = 40_000) -> Iterator[spots.Spots]:
    """The same usable rows as ``read_csv``, but as columns and many times quicker. For files of the whole world."""
    counter = counter if counter is not None else {}
    counter.update(read=0, low_confidence=0, invalid=0)
    reader = csv.reader(lines)
    header = next(reader, None)
    at = {name: index for index, name in enumerate(_names(header))}
    while rows := list(islice(reader, size)):
        counter["read"] += len(rows)
        try:
            columns = list(zip(*rows, strict=True))
            yield _columns(columns, at, counter)
        except (ValueError, KeyError, IndexError):       # a row that is not as it should be: look at them one by one
            text = io.StringIO()
            csv.writer(text).writerows([header, *rows])
            text.seek(0)
            own: dict = {}
            usable = list(read_csv(text, own))
            for name in ("low_confidence", "invalid"):
                counter[name] += own[name]
            yield spots.from_detections(0, usable)


def _columns(columns: list[tuple[str, ...]], at: dict[str, int], counter: dict) -> spots.Spots:
    def each(name: str, meaning) -> np.ndarray:
        """Turn the few different texts of a column into numbers."""
        texts, index = np.unique(np.array(columns[at[name]]), return_inverse=True)
        return np.array([meaning(text) for text in texts.tolist()])[index]

    lat, lon = (np.array(columns[at[name]]).astype(float) for name in ("latitude", "longitude"))
    minute = each("acq_time", lambda t: int((t := t.strip().replace(":", "").zfill(4))[:2]) * 60 + int(t[2:4]))
    satellite = each("satellite", lambda t: spots.CODES[SATELLITES[t.strip().lower()]])
    day = each("acq_date", lambda t: to_day(date.fromisoformat(t)))
    if not ((np.abs(lat) <= 90) & (np.abs(lon) <= 180) & (minute >= 0) & (minute < 1440)).all():
        raise ValueError("out of range")
    confidence = np.zeros(len(lat), np.int16)
    for code in np.unique(satellite).tolist():
        here = satellite == code
        name = spots.SATELLITES[code]
        confidence[here] = each("confidence", lambda t, name=name: spots.confidence_number(t) if confident(name, t) else -1)[here]
    power = np.full(len(lat), spots.NO_POWER)
    if "frp" in at:
        power = each("frp", spots.power_number)
    local = (minute / 60 + lon / 15) % 24
    night = (local < 6) | (local >= 18)
    if "daynight" in at:
        said = each("daynight", lambda t: {"D": 0, "N": 1}.get(t.strip().upper()[:1], 2))
        night = np.where(said == 2, night, said == 1)
    keep = confidence >= 0
    counter["low_confidence"] += int((~keep).sum())
    return spots.in_order(spots.Spots(
        np.zeros(len(lat), np.int32), day.astype(np.int32), satellite.astype(np.int8), np.rint((lat + 90) * spots.STEPS).astype(np.int64),
        np.rint((lon + 180) * spots.STEPS).astype(np.int64), minute.astype(np.int32), power.astype(np.int64), confidence, night).take(keep))


def read_csv(lines: Iterable[str], counter: dict | None = None) -> Iterator[Detection]:
    """Yield usable rows. ``counter`` receives how many rows were read and dropped."""
    counter = counter if counter is not None else {}
    counter.update(read=0, low_confidence=0, invalid=0)
    reader = csv.DictReader(lines)
    names = _names(reader.fieldnames)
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
