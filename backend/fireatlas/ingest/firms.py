"""Download hot spots from NASA FIRMS.

History comes from the yearly country files on https://firms.modaps.eosdis.nasa.gov/country/.
NASA publishes one zip per source and year with a CSV for every country, and
asks for no key. The zips are large, so this reads the zip's index first and
then only the part that holds the wanted country.

Two parts are not in those files: the most recent months, and VIIRS on Suomi NPP,
which began in January 2012. They come from the FIRMS Area API, which needs a
free map key in FIRMS_API_KEY.
"""
from __future__ import annotations

import csv
import io
import json
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date
from urllib.parse import quote

from fireatlas.areas import simple_name

SITE = "https://firms.modaps.eosdis.nasa.gov"
# The first day of each record, as NASA lists it on https://firms.modaps.eosdis.nasa.gov/download/.
FIRST_DAY = {"MODIS": date(2000, 11, 1), "SNPP": date(2012, 1, 20), "NOAA20": date(2018, 4, 1)}
# Suomi NPP stopped on 2 November 2026 at 13:00 UTC, so that day is not whole and is not counted as seen:
# https://www.earthdata.nasa.gov/news/blog/transitioning-from-suomi-npp-viirs-omps-what-firms-users-need-know
LAST_DAY = {"SNPP": date(2026, 11, 1)}
# Terra stopped on 1 December 2026 at about 15:50 UTC. Aqua goes on, so the record of MODIS does not end:
# https://mcst.gsfc.nasa.gov/news/terra-modis-end-science
TERRA_LAST = date(2026, 11, 30)
# The yearly country files do not include Suomi NPP, so its record needs the map key.
ARCHIVE_NAME = {"MODIS": "modis", "NOAA20": "viirs-jpss1"}
API_SOURCES = {"MODIS": ("MODIS_SP", "MODIS_NRT"), "SNPP": ("VIIRS_SNPP_SP", "VIIRS_SNPP_NRT"),
               "NOAA20": ("VIIRS_NOAA20_SP", "VIIRS_NOAA20_NRT")}
# A satellite was launched, and its camera took a first picture, before the fire record begins:
# https://mcst.gsfc.nasa.gov/some-information-about-modis, https://science.nasa.gov/earth/earth-observatory/first-global-image-from-viirs-76674/
# and https://www.earthdata.nasa.gov/data/tools/firms/faq
RECORDS = [
    {"source": "MODIS", "sensor": "MODIS", "satellite": "Terra", "launched": "1999-12-18", "first_picture": "2000-02-24",
     "first": "2000-11-01", "last": TERRA_LAST.isoformat(), "needs_key": False},
    {"source": "MODIS", "sensor": "MODIS", "satellite": "Aqua", "launched": "2002-05-04", "first_picture": "2002-06-24",
     "first": "2002-07-04", "last": None, "needs_key": False},
    {"source": "SNPP", "sensor": "VIIRS", "satellite": "Suomi NPP", "launched": "2011-10-28", "first_picture": "2011-11-21",
     "first": "2012-01-20", "last": LAST_DAY["SNPP"].isoformat(), "needs_key": True},
    {"source": "NOAA20", "sensor": "VIIRS", "satellite": "NOAA-20", "launched": "2017-11-18", "first_picture": None,
     "first": "2018-04-01", "last": None, "needs_key": False},
]
HEADERS = {"User-Agent": "fire-atlas/1.0"}
BLOCK = 1 << 18


class FirmsError(RuntimeError):
    """NASA FIRMS did not return the data. The message never contains the map key."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class KeyRefused(FirmsError):
    """NASA answered, but not to this map key."""


class Limited(FirmsError):
    """NASA answered with a message, as it does when the allowance of ten minutes is used up."""


def _open(url: str, headers: dict | None = None, attempts: int = 4):
    for attempt in range(attempts):
        try:
            return urllib.request.urlopen(
                urllib.request.Request(url, headers={**HEADERS, **(headers or {})}), timeout=120)
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429 or attempt == attempts - 1:
                raise FirmsError(f"NASA FIRMS answered with HTTP {error.code}.", error.code) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == attempts - 1:
                raise FirmsError("NASA FIRMS could not be reached. Check the internet connection.") from None
        time.sleep(3 * 2 ** attempt)
    raise AssertionError("unreachable")


class RemoteFile(io.RawIOBase):
    """A read-only file on a web server, read in blocks with HTTP range requests."""

    def __init__(self, url: str) -> None:
        self.url, self.position, self.blocks = url, 0, {}
        with _open(url, {"Range": "bytes=0-0"}) as response:
            content_range = response.headers.get("Content-Range", "")
            if response.status != 206 or "/" not in content_range:
                raise FirmsError("range requests are not supported")
            self.size = int(content_range.rsplit("/", 1)[1])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = {0: 0, 1: self.position, 2: self.size}[whence] + offset
        return self.position

    def readinto(self, buffer) -> int:
        index, offset = divmod(self.position, BLOCK)
        if self.position >= self.size:
            return 0
        if index not in self.blocks:
            first = index * BLOCK
            last = min(first + BLOCK, self.size) - 1
            with _open(self.url, {"Range": f"bytes={first}-{last}"}) as response:
                self.blocks[index] = response.read()
            if len(self.blocks) > 8:
                self.blocks.pop(next(iter(self.blocks)))
        piece = self.blocks[index][offset:offset + len(buffer)]
        buffer[:len(piece)] = piece
        self.position += len(piece)
        return len(piece)


def country_member(names: list[str], country: str) -> str | None:
    """Find a country's CSV in the zip, whatever its folder and spelling of spaces."""
    wanted = simple_name(country)
    for name in names:
        if name.lower().endswith(".csv"):
            stem = name.rsplit("/", 1)[-1][:-4]
            parts = stem.split("_", 2)  # modis_2019_United_States
            if simple_name(parts[2] if len(parts) == 3 else stem) == wanted:
                return name
    return None


def fetch_country_year(source: str, year: int, country: str) -> bytes | None:
    """The CSV of one country, source and year, or None when NASA lists no detections."""
    url = f"{SITE}/data/country/zips/{ARCHIVE_NAME[source]}_{year}_all_countries.zip"
    try:
        archive_file = io.BufferedReader(RemoteFile(url), BLOCK)
    except FirmsError as error:
        if "range" not in str(error):
            raise
        with _open(url) as response:  # a server without range support: take the whole zip
            archive_file = io.BytesIO(response.read())
    with zipfile.ZipFile(archive_file) as archive:
        member = country_member(archive.namelist(), country)
        return archive.read(member) if member else None


def availability(key: str) -> dict[str, tuple[date, date]]:
    refused = KeyRefused("NASA FIRMS did not accept the map key in FIRMS_API_KEY.")
    try:
        with _open(f"{SITE}/api/data_availability/csv/{quote(key, safe='')}/all") as response:
            text = response.read().decode("utf-8-sig")
    except FirmsError as error:
        if error.status in (400, 401, 403):
            raise refused from None
        raise
    try:
        products = {row["data_id"].strip().upper(): (date.fromisoformat(row["min_date"].strip()),
                                                     date.fromisoformat(row["max_date"].strip()))
                    for row in csv.DictReader(io.StringIO(text))}
    except (KeyError, ValueError):
        products = {}
    if not products:
        raise refused
    return products


def transactions(key: str) -> tuple[int, int] | None:
    """How much of the allowance of ten minutes is used, and how large it is. None when NASA does not say."""
    try:
        with _open(f"{SITE}/mapserver/mapkey_status/?MAP_KEY={quote(key, safe='')}", attempts=1) as response:
            answer = json.loads(response.read())
        return int(answer["current_transactions"]), int(answer["transaction_limit"])
    except (FirmsError, ValueError, KeyError, TypeError):
        return None


def fetch_world(key: str, product: str, first: date, days: int) -> bytes:
    """Up to five days of one product for the whole world."""
    return _area(key, product, "world", first, days)


def fetch_area(key: str, product: str, bbox: tuple, first: date, days: int) -> bytes:
    """Up to five days of one product for a rectangle."""
    return _area(key, product, ",".join(f"{edge:g}" for edge in bbox), first, days)


def _area(key: str, product: str, area: str, first: date, days: int) -> bytes:
    with _open(f"{SITE}/api/area/csv/{quote(key, safe='')}/{product}/{area}/{days}/{first}") as response:
        body = response.read()
    if not body.lstrip(b"\xef\xbb\xbf \r\n").lower().startswith((b"latitude", b"country_id")):
        raise Limited("NASA FIRMS answered with a message instead of data. "
                      "The map key may be wrong or over its limit.")
    return body
