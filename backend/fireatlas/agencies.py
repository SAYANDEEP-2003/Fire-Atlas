"""Large fires that space agencies reported in a place around a day.

Two public lists, both free and without a key:

- NASA's Earth Observatory Natural Event Tracker (EONET) lists wildfires all over the world with the day, the spot, often
  the burned area, and a link to the report behind each: NASA's Earth Observatory, the alert system GDACS of the United Nations
  and the European Commission, and the fire services of the United States. It is steady since 2015 and has few fires before.
  Until 2024 it has few fires outside North America. NASA asks to use it as a general reference, not as an exact record.
- The rapid mapping of Copernicus, the Earth observation programme of the European Union, lists the fires that its satellites
  mapped for fire services. Its open list begins in March 2023, and most of its fires are in Europe.

A fire counts for a place only if its spot lies inside the borders of the place. Planned burns are left out, and so is a fire
whose burned area is known and small (see ``about.ENOUGH``).
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from fireatlas.about import ENOUGH, Place, plain
from fireatlas.asking import NoAnswer, Remembered, ask
from fireatlas.once import once

EONET = "https://eonet.gsfc.nasa.gov/api/v3/events"
COPERNICUS = "https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations-info/"
FIRST, FIRST_COPERNICUS = date(2000, 1, 1), date(2023, 3, 1)
BEFORE, AFTER = 1, 5                # days around the day, as for the news
BURNING = 30                        # days before the day in which a fire may have begun that is still open on the day
SHOWN = 3
HECTARES = {"acres": 0.404686, "hectare": 1.0, "hectares": 1.0, "ha": 1.0}
# Where a report may be opened. A list that sends the reader anywhere else is not followed: the entry of the list itself is linked.
REPORTS = {"www.gdacs.org": "GDACS", "earthobservatory.nasa.gov": "NASA Earth Observatory", "inciweb.wildfire.gov": "InciWeb", "inciweb.nwcg.gov": "InciWeb", "www.fire.ca.gov": "CAL FIRE",
           "disasterscharter.org": "International Charter"}
REFERENCE = Path(__file__).parent / "reference"
_lists = Remembered(600, 12)


@dataclass(frozen=True)
class Report:
    url: str
    day: date
    title: str
    summary: str
    source: str
    hectares: float = 0


@once(60)
def _borders(name: str, within: str | None) -> tuple[list, ...]:
    """The outlines of a country, or of a state in it, each as a list of rings. Only this one place is kept in memory."""
    codes = {}
    for one in json.loads((REFERENCE / "countries.geojson").read_text(encoding="utf-8"))["features"]:
        codes[one["properties"]["name"]] = one["properties"]["code"]
        if one["properties"]["name"] == name and not within:
            return tuple(one["geometry"]["coordinates"])
    states = json.loads((REFERENCE / "states.json").read_text(encoding="utf-8"))
    found = [states.get(codes.get(within, ""), {}).get(name)] if within else [inner[name] for inner in states.values() if name in inner]
    return tuple([ring] for ring in found[0]) if len(found) == 1 and found[0] else ()


def _inside(borders: tuple[list, ...], lon: float, lat: float) -> bool:
    def in_ring(ring: list) -> bool:
        inside, (x1, y1) = False, ring[-1][:2]
        for x2, y2, *_ in ring:
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                inside = not inside
            x1, y1 = x2, y2
        return inside
    return any(in_ring(rings[0]) and not any(in_ring(hole) for hole in rings[1:]) for rings in borders)


def _day(text: str) -> date:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).date()


def _spot(geometry: dict) -> tuple[float, float]:
    """A point, or the middle of an outline."""
    points = [geometry["coordinates"]] if geometry["type"] == "Point" else geometry["coordinates"][0]
    return sum(float(point[0]) for point in points) / len(points), sum(float(point[1]) for point in points) / len(points)


def _said(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def _from_eonet(borders: tuple[list, ...], day: date) -> list[Report]:
    xs, ys = ([point[axis] for rings in borders for point in rings[0]] for axis in (0, 1))
    events = ask(EONET, {"category": "wildfires", "status": "all", "start": day - timedelta(days=BURNING), "end": day + timedelta(days=AFTER),
                         "bbox": f"{min(xs):.2f},{max(ys):.2f},{max(xs):.2f},{min(ys):.2f}"}, 25).get("events")
    if not isinstance(events, list):
        raise NoAnswer("unclear")
    found = []
    for event in events:
        try:
            title = " ".join(plain(event["title"]).split())[:160]
            begun = min(_day(one["date"]) for one in event["geometry"])
            last = max([_day(one["date"]) for one in event["geometry"]] + ([_day(event["closed"])] if event.get("closed") else []))
            if re.search(r"prescribed|\brx\b|planned|training|false alarm", title, re.I) or begun > day + timedelta(days=AFTER) or last < day - timedelta(days=BEFORE):
                continue
            if not any(_inside(borders, *_spot(one)) for one in event["geometry"]):
                continue
            sizes = [float(one["magnitudeValue"]) * HECTARES[str(one.get("magnitudeUnit")).lower()] for one in event["geometry"]
                     if one.get("magnitudeValue") is not None and str(one.get("magnitudeUnit")).lower() in HECTARES]
            size = max(sizes, default=0)
            if sizes and size < ENOUGH:
                continue
            number = re.fullmatch(r"EONET_\d{1,9}", event["id"])[0]
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            continue
        links = {}
        for one in event.get("sources") or []:
            parts = urllib.parse.urlsplit(str(one.get("url") if isinstance(one, dict) else ""))
            if parts.scheme in {"http", "https"} and parts.netloc in REPORTS and len(parts.geturl()) < 300:
                links[REPORTS[parts.netloc]] = parts._replace(scheme="https").geturl()
        name = next((name for name in REPORTS.values() if name in links and name.startswith("NASA")), next(iter(links), ""))
        title = re.sub(r"\s\d{6,}$", "", re.sub(r"^Wildfires? - ", "Wildfires in ", title)).replace("WIldfires", "Wildfires")
        facts = [f"About {size:,.0f} hectares burned."] if size else []
        facts.append(f"The fire is in the list from {_said(begun)}{f' to {_said(last)}' if last > begun else ''}.")
        found.append(Report(links.get(name) or f"{EONET}/{number}", begun, title, " ".join(facts), "NASA EONET" + (f", with {name}" if name and not name.startswith("NASA") else " and Earth Observatory" if name else ""), size))
    return found


def _from_copernicus(borders: tuple[list, ...], day: date) -> list[Report]:
    listed = _lists.get("copernicus", lambda: {"available": True, "rows": ask(COPERNICUS, {"limit": 1000}, 25).get("results") or []})["rows"]
    found = []
    for row in listed:
        try:
            begun, code, point = _day(row["eventTime"]), re.fullmatch(r"EMSR\d{3,5}", row["code"])[0], re.fullmatch(r"POINT \((-?[\d.]+) (-?[\d.]+)\)", row["centroid"])
            if row["category"] != "Wildfire" or not day - timedelta(days=BEFORE) <= begun <= day + timedelta(days=AFTER) or not _inside(borders, float(point[1]), float(point[2])):
                continue
            found.append(Report(f"https://mapping.emergency.copernicus.eu/activations/{code}", begun, " ".join(row["name"].split())[:160],
                                "Satellites of Copernicus, the Earth observation programme of the European Union, mapped this fire for the fire services.", "Copernicus Emergency Management Service"))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return found


def reports(place: Place, within: str | None, day: date) -> tuple[list[Report], str | None]:
    """The largest fires of the place around the day, and why a list is missing, if one is."""
    if day < FIRST or not (borders := _borders(place.name, within)):
        return [], None
    found, missing = [], None
    for name, begins, find in (("eonet", FIRST, _from_eonet), ("copernicus", FIRST_COPERNICUS, _from_copernicus)):
        if day + timedelta(days=AFTER) < begins:
            continue
        try:
            found += _lists.get((name, place.name, within, day), lambda find=find: {"available": True, "found": find(borders, day)})["found"]
        except NoAnswer as error:
            missing = error.why
    found.sort(key=lambda report: (not report.source.endswith("Observatory"), -report.hectares, abs((report.day - day).days)))
    return found[:SHOWN], missing
