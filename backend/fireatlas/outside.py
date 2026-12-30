"""The weather and the news of one place on one day, from free services on the internet.

Both work for the whole Earth. On the public server this runs as a program of its own:
it may go out to the internet and knows neither the database nor any key but those of the
translator and of the assistant, while the website, which reads the database, cannot go out at all.

- Weather of a day: NASA POWER (since 1981, some days behind), or Open-Meteo when POWER has nothing.
- Weather of an hour: Open-Meteo (since 1940), or NASA POWER (since 2001).
- News: see ``news``.
- Questions about the day: see ``chat``.

Nothing here is needed: when a service does not answer, the page says so, and it says
something else when the service answered and has nothing about that day.
"""
from __future__ import annotations

import statistics
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, FastAPI, HTTPException, Query

from fireatlas import chat, news
from fireatlas.asking import NoAnswer, Remembered, ask
from fireatlas.config import get_settings
from fireatlas.security import hide_secrets_in_logs, protect

POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_HOURS = "https://power.larc.nasa.gov/api/temporal/hourly/point"
OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_NOW = "https://api.open-meteo.com/v1/forecast"          # the last days, which the archive does not have yet
USUAL_YEARS, USUAL_DAYS = 10, 7     # the usual warmth: the same week around the date, in the ten years before
NEWEST = timedelta(days=10)          # days that the weather archives may still be missing
router = APIRouter()
_weather, _hours = Remembered(2000, 24 * 7), Remembered(2000, 24 * 7)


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


def create_app() -> FastAPI:
    """This part alone, for the public server."""
    hide_secrets_in_logs()
    app = FastAPI(title="Fire Atlas, weather, news and questions", docs_url=None, redoc_url=None, openapi_url=None)
    protect(app, get_settings(), chat.ADDRESS)
    app.include_router(router, prefix="/api/v1")
    app.include_router(news.router, prefix="/api/v1")
    app.include_router(chat.router, prefix="/api/v1")
    return app
