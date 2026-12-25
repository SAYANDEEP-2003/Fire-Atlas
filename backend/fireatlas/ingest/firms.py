"""Download hot spots from NASA FIRMS.

History comes from the yearly country files on https://firms.modaps.eosdis.nasa.gov/country/.
NASA publishes one zip per source and year with a CSV for every country, and
asks for no key. The zips are large, so this reads the zip's index first and
then only the part that holds the wanted country.
"""
from __future__ import annotations

import io
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date

from fireatlas.areas import simple_name

SITE = "https://firms.modaps.eosdis.nasa.gov"
# The first day of each record, as NASA lists it on https://firms.modaps.eosdis.nasa.gov/download/.
FIRST_DAY = {"MODIS": date(2000, 11, 1), "SNPP": date(2012, 1, 20), "NOAA20": date(2018, 4, 1)}
ARCHIVE_NAME = {"MODIS": "modis", "NOAA20": "viirs-jpss1"}
HEADERS = {"User-Agent": "fire-atlas/1.0"}
BLOCK = 1 << 18


class FirmsError(RuntimeError):
    """NASA FIRMS did not return the data."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class KeyRefused(FirmsError):
    """NASA answered, but not to this map key."""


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
