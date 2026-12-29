"""The weather and the news of one place on one day, from free services on the internet.

Both work for the whole Earth. On the public server this runs as a program of its own:
it may go out to the internet and knows neither the database nor any key but that of the
translator, while the website, which reads the database, cannot go out at all.

- Weather of a day: NASA POWER (since 1981, some days behind), or Open-Meteo when POWER has nothing.
- Weather of an hour: Open-Meteo (since 1940), or NASA POWER (since 2001).
- News: GDELT, a list of news stories in 65 languages. It searches English translations of them, so
  stories about any place are found with English words. Title, date, outlet and link are passed on,
  and the publisher's own short description (see ``summaries``). What is in another language is
  translated (see ``translate``) and marked. A headline that could not be translated is left out.

Nothing here is needed: when a service does not answer, the page says so, and it says
something else when the service answered and has nothing about that day.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, FastAPI, HTTPException, Path, Query

from fireatlas.config import get_settings
from fireatlas.security import hide_secrets_in_logs, protect
from fireatlas.summaries import summaries
from fireatlas.translate import to_english

log = logging.getLogger("fireatlas")
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_HOURS = "https://power.larc.nasa.gov/api/temporal/hourly/point"
OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_NOW = "https://api.open-meteo.com/v1/forecast"          # the last days, which the archive does not have yet
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
LARGEST = 2_000_000                 # bytes of one answer
BETWEEN = 6                         # seconds between two questions to GDELT, which asks for at least five
PATIENCE = 45                       # seconds for one answer of GDELT, which is often slow
USUAL_YEARS, USUAL_DAYS = 10, 7     # the usual warmth: the same week around the date, in the ten years before
FIRST_NEWS = date(2017, 1, 1)
SHOWN = 6                           # stories on the page
NOTHING = ("no story", "not in English")      # the archive answered, and there is nothing to show
NEWEST = timedelta(days=10)          # days that the weather archives may still be missing
FIRES = '(wildfire OR wildfires OR "forest fire" OR "forest fires" OR bushfire OR "crop fire" OR "stubble burning" OR "farm fires")'
# What the news calls some countries, where the map has a short or an official name for them.
NEWS_NAMES = {"Dem. Rep. Korea": ["North Korea"], "Republic of Korea": ["South Korea"], "Democratic Republic of the Congo": ["Democratic Republic of Congo", "DR Congo"],
              "Republic of the Congo": ["Republic of Congo", "Congo-Brazzaville"], "Central African Rep.": ["Central African Republic"], "S. Sudan": ["South Sudan"],
              "Bosnia and Herz.": ["Bosnia"], "Dominican Rep.": ["Dominican Republic"], "Eq. Guinea": ["Equatorial Guinea"], "Côte d'Ivoire": ["Ivory Coast", "Cote d'Ivoire"],
              "Cabo Verde": ["Cape Verde"], "Czechia": ["Czech Republic", "Czechia"], "eSwatini": ["Eswatini", "Swaziland"], "Timor-Leste": ["East Timor", "Timor-Leste"],
              "Turkey": ["Turkey", "Turkiye"], "Solomon Is.": ["Solomon Islands"], "Antigua and Barb.": ["Antigua"], "Fr. Polynesia": ["French Polynesia"]}
router = APIRouter()


class _NoWay(urllib.request.HTTPRedirectHandler):
    """A service must answer itself, and cannot send us to another address."""

    def redirect_request(self, *_):
        return None


_opener = urllib.request.build_opener(_NoWay)


class NoAnswer(Exception):
    """A service did not give an answer that can be used. ``why`` is one fixed word, never the text of the service."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def ask(address: str, values: dict, seconds: float = 12) -> dict:
    """The answer of one of the services above. A service that says "too many questions" is asked once more."""
    request = urllib.request.Request(f"{address}?{urllib.parse.urlencode(values)}", headers={"User-Agent": "fire-atlas/1.0"})
    for last in (False, True):
        try:
            with _opener.open(request, timeout=seconds) as response:
                body = response.read(LARGEST + 1)
            answer = json.loads(body.strip() or b"{}") if len(body) <= LARGEST else None      # an empty answer is an answer with nothing in it
            if not isinstance(answer, dict):
                raise ValueError("not a set of facts")
            return answer
        except (OSError, ValueError) as error:
            code = getattr(error, "code", None)
            if code == 429 and not last:
                time.sleep(2 * BETWEEN)
                continue
            log.warning("%s gave no answer: %s %s", urllib.parse.urlsplit(address).hostname, type(error).__name__, code or "")
            slow = isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError)
            raise NoAnswer("busy" if code == 429 else "slow" if slow else "unclear" if isinstance(error, ValueError) else "down") from error
    raise NoAnswer("busy")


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
            self.kept[key] = (time.monotonic() + (self.seconds if value and value.get("available") else 600 if value.get("why", "no story") in NOTHING else 120), value)
            while len(self.kept) > self.size:
                self.kept.popitem(last=False)
        return value


_weather, _hours, _news = Remembered(2000, 24 * 7), Remembered(2000, 24 * 7), Remembered(1000, 24)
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


def _from_open_meteo(lat: float, lon: float, day: date, address: str = OPEN_METEO) -> dict | None:
    # Warmth and rain come for each day. Humidity and wind come only for each hour, so their mean is made here.
    daily = {"temperature_2m_max": "warmest", "temperature_2m_min": "coolest", "precipitation_sum": "rain"}
    hourly = {"relative_humidity_2m": "humidity", "wind_speed_10m": "wind"}
    answer = ask(address, {"latitude": lat, "longitude": lon, "start_date": day - timedelta(days=6), "end_date": day,
                           "daily": ",".join(daily), "hourly": ",".join(hourly), "timezone": "auto"})
    try:
        days = {date.fromisoformat(text): {short: answer["daily"][name][i] for name, short in daily.items() if answer["daily"].get(name)}
                for i, text in enumerate(answer["daily"]["time"])}
        hours = answer.get("hourly") or {}
        for name, short in hourly.items():
            known = [value for text, value in zip(hours.get("time") or [], hours.get(name) or [], strict=False) if value is not None and text.startswith(day.isoformat())]
            if known and day in days:
                days[day][short] = statistics.fmean(known)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return None
    return _facts(days, day, "Open-Meteo", "https://open-meteo.com/")


def _from_open_meteo_now(lat: float, lon: float, day: date) -> dict | None:
    return _from_open_meteo(lat, lon, day, OPEN_METEO_NOW) if date.today() - day <= NEWEST else None


def _hour_from_open_meteo(lat: float, lon: float, hour: datetime, address: str = OPEN_METEO) -> dict | None:
    names = {"temperature_2m": "temperature_c", "relative_humidity_2m": "humidity_percent", "precipitation": "rain_mm", "wind_speed_10m": "wind_kmh"}
    answer = ask(address, {"latitude": lat, "longitude": lon, "start_date": hour.date(), "end_date": hour.date(), "hourly": ",".join(names), "timezone": "GMT"})
    try:
        at = answer["hourly"]["time"].index(f"{hour:%Y-%m-%dT%H}:00")
        found = {short: _round(answer["hourly"][name][at]) for name, short in names.items() if answer["hourly"].get(name)}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return None
    return {**found, "source": "Open-Meteo", "source_url": "https://open-meteo.com/"} if found.get("temperature_c") is not None else None


def _hour_from_open_meteo_now(lat: float, lon: float, hour: datetime) -> dict | None:
    return _hour_from_open_meteo(lat, lon, hour, OPEN_METEO_NOW) if date.today() - hour.date() <= NEWEST else None


def _hour_from_power(lat: float, lon: float, hour: datetime) -> dict | None:
    if hour.year < 2001:
        return None
    names = {"T2M": "temperature_c", "RH2M": "humidity_percent", "PRECTOTCORR": "rain_mm", "WS10M": "wind_kmh"}
    answer = ask(POWER_HOURS, {"parameters": ",".join(names), "community": "AG", "latitude": lat, "longitude": lon,
                               "start": f"{hour:%Y%m%d}", "end": f"{hour:%Y%m%d}", "format": "JSON", "time-standard": "UTC"}, 25)
    try:
        values = {short: answer["properties"]["parameter"][name][f"{hour:%Y%m%d%H}"] for name, short in names.items()}
        found = {short: _round(value * 3.6 if short == "wind_kmh" else value) for short, value in values.items() if value > -900}
    except (KeyError, TypeError, AttributeError):
        return None
    return {**found, "source": "NASA POWER", "source_url": "https://power.larc.nasa.gov/"} if "temperature_c" in found else None


def _first_answer(sources: tuple, *question) -> dict | None:
    """What the first source gives that has something."""
    for source in sources:
        try:
            if found := source(*question):
                return found
        except NoAnswer:
            continue
    return None


def find_hour(lat: float, lon: float, hour: datetime) -> dict:
    found = _first_answer((_hour_from_open_meteo, _hour_from_open_meteo_now, _hour_from_power), lat, lon, hour)
    return {"available": True, "utc": f"{hour:%Y-%m-%dT%H}:00Z", **found} if found else {"available": False}


def find_weather(lat: float, lon: float, day: date) -> dict:
    return _first_answer((_from_power, _from_open_meteo, _from_open_meteo_now), lat, lon, day) or {"available": False}


@router.get("/day/{day}/weather", tags=["One day"])
def weather(day: date, latitude: Annotated[float, Query(ge=-90, le=90)], longitude: Annotated[float, Query(ge=-180, le=180)],
            at: Annotated[str | None, Query(pattern=r"^\d{4}-\d\d-\d\dT\d\d$", description="An hour in UTC, like 2020-11-05T08")] = None) -> dict:
    """The weather of any place on Earth on one day, and at one hour if ``at`` is given.

    The place is rounded to half a degree, which is as fine as the source is. ``hour`` holds
    the figures of that hour. When no source has them, its ``available`` is false.
    """
    if not date(1981, 1, 1) <= day <= date.today():
        return {"available": False}
    lat, lon = round(latitude * 2) / 2, round(longitude * 2) / 2
    result = _weather.get((lat, lon, day), lambda: find_weather(lat, lon, day))
    if at is None:
        return result
    try:
        hour = datetime.strptime(at, "%Y-%m-%dT%H")
    except ValueError as error:
        raise HTTPException(422, "The hour is not a real one. Write it like 2020-11-05T08.") from error
    if abs((hour.date() - day).days) > 1:                # the day of a far time zone may begin or end on the next date in UTC
        raise HTTPException(422, "The hour has to belong to the day.")
    return {**result, "hour": _hours.get((lat, lon, hour), lambda: find_hour(lat, lon, hour))}


def _named(place: str) -> str:
    """A place as GDELT should look for it: under each of its names, with and without accents."""
    names = [re.sub(r"[^\w\s.\-']", " ", name).replace("_", " ").strip() for name in NEWS_NAMES.get(place, [place])]
    plain = [unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode() for name in names]
    every = [f'"{name}"' for name in dict.fromkeys([*names, *(name for name in plain if len(name) > 2)])]
    return every[0] if len(every) == 1 else f"({' OR '.join(every)})"


def find_news(place: str, day: date) -> dict:
    nothing = {"available": False, "items": [], "place": place, "source": "GDELT", "source_url": "https://www.gdeltproject.org/"}
    now = datetime.now(timezone.utc)
    until = min(datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=timezone.utc) + timedelta(days=5), now)
    if not _news_turn.acquire(timeout=PATIENCE):         # GDELT asks for some seconds between two questions, so they go one by one
        return {**nothing, "why": "busy"}
    try:
        time.sleep(max(0.0, min(BETWEEN, _last_news[0] + BETWEEN - time.monotonic())))
        answer = ask(GDELT, {"query": f"{_named(place)} {FIRES}", "mode": "artlist", "format": "json", "maxrecords": 100,
                             "startdatetime": f"{day - timedelta(days=1):%Y%m%d}000000", "enddatetime": f"{until:%Y%m%d%H%M%S}"}, PATIENCE)
    except NoAnswer as error:
        return {**nothing, "why": error.why}
    finally:
        _last_news[0] = time.monotonic()
        _news_turn.release()
    items, foreign, seen = [], [], set()
    for article in answer.get("articles") or []:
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
        language = re.sub(r"[^A-Za-z ]", "", str(article.get("language") or "English"))[:30]
        (items if language == "English" else foreign).append({
            "kind": "News", "title": title, "outlet": address.hostname.removeprefix("www."), "day": written.date().isoformat(), "url": article["url"],
            "translated_from": None if language == "English" else language})
    # Stories in English come first. Others fill the free places, in English words.
    foreign = foreign[:max(0, SHOWN - len(items))]
    english = to_english([item["title"] for item in foreign])
    items = items[:SHOWN] + [item for item in foreign if item["title"] in english]
    if not items:
        return {**nothing, "why": "not in English" if foreign else "no story"}
    texts = summaries([(item["url"], item["title"]) for item in items])
    english |= to_english([text for item, text in zip(items, texts, strict=True) if text and item["translated_from"]])
    return {**nothing, "available": True, "items": [
        {**item, "title": english[item["title"]], "summary": english.get(text)} if item["translated_from"] else {**item, "summary": text}
        for item, text in zip(items, texts, strict=True)]}


@router.get("/day/{day}/news", tags=["One day"])
def news(day: Annotated[date, Path()], place: Annotated[str, Query(min_length=2, max_length=80)],
         within: Annotated[str | None, Query(min_length=2, max_length=80)] = None) -> dict:
    """News stories from anywhere that name the place and fires, from the day before until five days after.

    ``within`` is a larger place around it, such as the country of a state. It is asked
    when no story names the place itself, and ``place`` in the answer says which one it was.

    ``translated_from`` is the language of a headline that was translated. When there are no
    stories, ``why`` says what happened: "no story" when the archive answered and has none,
    "not in English" when no headline could be translated, "too old" before its first year, and "busy", "slow", "unclear" or "down"
    when it gave no answer that can be used.
    """
    if not FIRST_NEWS <= day <= date.today():
        return {"available": False, "items": [], "why": "too old" if day < FIRST_NEWS else "no story"}
    result = _news.get((place, day), lambda: find_news(place, day))
    if within and within != place and result.get("why") in NOTHING:
        wider = _news.get((within, day), lambda: find_news(within, day))
        return wider if wider["available"] else result
    return result


def create_app() -> FastAPI:
    """This part alone, for the public server."""
    hide_secrets_in_logs()
    app = FastAPI(title="Fire Atlas, weather and news", docs_url=None, redoc_url=None, openapi_url=None)
    protect(app, get_settings())
    app.include_router(router, prefix="/api/v1")
    return app
