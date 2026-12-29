"""The weather and the news of one day, from free services on the internet.

On the public server this runs as a program of its own: it may go out to the three
addresses below and knows neither the database nor any key, while the website, which
reads the database, cannot go out at all.

- Weather: NASA POWER (every day since 1981, some days behind), or Open-Meteo when POWER does not answer.
- News: GDELT, a list of news stories from around the world. Only title, date, outlet and link are passed on.

Nothing here is needed: when a service does not answer, the page says that there is no information.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import threading
import time
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, FastAPI, Path, Query

from fireatlas.config import get_settings
from fireatlas.security import hide_secrets_in_logs, protect

log = logging.getLogger("fireatlas")
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive"
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
LARGEST = 2_000_000                 # bytes of one answer
USUAL_YEARS, USUAL_DAYS = 10, 7     # the usual warmth: the same week around the date, in the ten years before
FIRST_NEWS = date(2017, 1, 1)
router = APIRouter()


class _NoWay(urllib.request.HTTPRedirectHandler):
    """A service must answer itself, and cannot send us to another address."""

    def redirect_request(self, *_):
        return None


_opener = urllib.request.build_opener(_NoWay)


def ask(address: str, values: dict, seconds: float = 12) -> dict | None:
    """The answer of one of the services above, or None."""
    try:
        request = urllib.request.Request(f"{address}?{urllib.parse.urlencode(values)}", headers={"User-Agent": "fire-atlas/1.0"})
        with _opener.open(request, timeout=seconds) as response:
            body = response.read(LARGEST + 1)
        answer = json.loads(body) if len(body) <= LARGEST else None
        return answer if isinstance(answer, dict) else None
    except (OSError, ValueError) as error:
        log.warning("%s gave no answer: %s", urllib.parse.urlsplit(address).hostname, type(error).__name__)
        return None


class Remembered:
    """The last answers, so that a service is not asked twice for the same."""

    def __init__(self, size: int, hours: float) -> None:
        self.size, self.seconds = size, hours * 3600
        self.kept: OrderedDict = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key, find):
        with self.lock:
            if key in self.kept and self.kept[key][0] > time.monotonic():
                self.kept.move_to_end(key)
                return self.kept[key][1]
        value = find()
        with self.lock:
            # Something that was not there may come soon; what is there will not change.
            self.kept[key] = (time.monotonic() + (self.seconds if value and value.get("available") else 600), value)
            while len(self.kept) > self.size:
                self.kept.popitem(last=False)
        return value


_weather, _news = Remembered(2000, 24 * 7), Remembered(1000, 24)
_news_turn = threading.Lock()
_last_news = [0.0]


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def _facts(days: dict[date, dict[str, float]], day: date, source: str, url: str) -> dict | None:
    today = days.get(day, {})
    if today.get("warmest") is None:
        return None
    week = [days.get(day - timedelta(days=back), {}).get("rain") for back in range(7)]
    usual = [values["warmest"] for moment, values in days.items() if moment.year < day.year and values.get("warmest") is not None]
    return {"available": True, "warmest_c": _round(today["warmest"]), "coolest_c": _round(today.get("coolest")), "rain_mm": _round(today.get("rain")),
            "rain_week_mm": _round(sum(week)) if None not in week else None, "humidity_percent": _round(today.get("humidity")),
            "wind_kmh": _round(today.get("wind")), "usual_warmest_c": _round(statistics.median(usual)) if len(usual) >= 50 else None,
            "source": source, "source_url": url}


def _from_power(lat: float, lon: float, day: date) -> dict | None:
    names = {"T2M_MAX": "warmest", "T2M_MIN": "coolest", "PRECTOTCORR": "rain", "RH2M": "humidity", "WS10M": "wind"}
    first = date(max(1981, day.year - USUAL_YEARS), 1, 1)
    answer = ask(POWER, {"parameters": ",".join(names), "community": "AG", "latitude": lat, "longitude": lon,
                         "start": f"{first:%Y%m%d}", "end": f"{day:%Y%m%d}", "format": "JSON"}, 25)
    days: dict[date, dict[str, float]] = {}
    try:
        for name, short in names.items():
            for text, value in answer["properties"]["parameter"][name].items():
                moment = datetime.strptime(text, "%Y%m%d").date()
                gap = abs((moment.timetuple().tm_yday - day.timetuple().tm_yday + 182) % 365 - 182)
                if value > -900 and (gap <= USUAL_DAYS or moment > day - timedelta(days=8)):       # -999 stands for "not known"
                    days.setdefault(moment, {})[short] = value * 3.6 if short == "wind" else value
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return _facts(days, day, "NASA POWER", "https://power.larc.nasa.gov/")


def _from_open_meteo(lat: float, lon: float, day: date) -> dict | None:
    names = {"temperature_2m_max": "warmest", "temperature_2m_min": "coolest", "precipitation_sum": "rain",
             "relative_humidity_2m_mean": "humidity", "wind_speed_10m_mean": "wind"}
    answer = ask(OPEN_METEO, {"latitude": lat, "longitude": lon, "start_date": day - timedelta(days=6), "end_date": day, "daily": ",".join(names), "timezone": "auto"})
    try:
        days = {date.fromisoformat(text): {short: answer["daily"][name][i] for name, short in names.items() if answer["daily"].get(name)}
                for i, text in enumerate(answer["daily"]["time"])}
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    return _facts(days, day, "Open-Meteo", "https://open-meteo.com/")


def find_weather(lat: float, lon: float, day: date) -> dict:
    return _from_power(lat, lon, day) or _from_open_meteo(lat, lon, day) or {"available": False}


@router.get("/day/{day}/weather", tags=["One day"])
def weather(day: date, latitude: Annotated[float, Query(ge=-90, le=90)], longitude: Annotated[float, Query(ge=-180, le=180)]) -> dict:
    """The weather of a place on one day. The place is rounded to half a degree, which is as fine as the source is."""
    if not date(1981, 1, 1) <= day <= date.today():
        return {"available": False}
    lat, lon = round(latitude * 2) / 2, round(longitude * 2) / 2
    return _weather.get((lat, lon, day), lambda: find_weather(lat, lon, day))


def find_news(place: str, day: date) -> dict:
    words = re.sub(r"[^\w\s.\-']", " ", place).replace("_", " ").strip()
    with _news_turn:                                     # GDELT asks for some seconds between two questions
        time.sleep(max(0.0, min(6.0, _last_news[0] + 6 - time.monotonic())))
        answer = ask(GDELT, {"query": f'"{words}" (wildfire OR "forest fire" OR "crop fire" OR "stubble burning" OR "farm fires") sourcelang:english',
                             "mode": "artlist", "format": "json", "maxrecords": 30, "sort": "hybridrel",
                             "startdatetime": f"{day - timedelta(days=1):%Y%m%d}000000", "enddatetime": f"{day + timedelta(days=5):%Y%m%d}235959"})
        _last_news[0] = time.monotonic()
    items, seen = [], set()
    for article in (answer or {}).get("articles") or []:
        try:
            title = re.sub(r"\s+", " ", article["title"]).strip()[:240]
            address = urllib.parse.urlsplit(article["url"])
            written = datetime.strptime(article["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except (KeyError, TypeError, ValueError):
            continue
        plain = re.sub(r"\W", "", title).casefold()
        if address.scheme not in {"https", "http"} or not address.hostname or not title or plain in seen or len(article["url"]) > 500:
            continue
        seen.add(plain)
        items.append({"kind": "News", "title": title, "outlet": address.hostname.removeprefix("www."), "day": written.date().isoformat(), "url": article["url"]})
    return {"available": bool(items), "items": items[:6], "source": "GDELT", "source_url": "https://www.gdeltproject.org/"}


@router.get("/day/{day}/news", tags=["One day"])
def news(day: Annotated[date, Path()], place: Annotated[str, Query(min_length=2, max_length=80)]) -> dict:
    """News stories that name the place and fires, from the day before until five days after."""
    if not FIRST_NEWS <= day <= date.today():
        return {"available": False, "items": []}
    return _news.get((place.casefold(), day), lambda: find_news(place, day))


def create_app() -> FastAPI:
    """This part alone, for the public server."""
    hide_secrets_in_logs()
    app = FastAPI(title="Fire Atlas, weather and news", docs_url=None, redoc_url=None, openapi_url=None)
    protect(app, get_settings())
    app.include_router(router, prefix="/api/v1")
    return app
