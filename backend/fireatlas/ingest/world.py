"""Keep the fire record of the whole world: fetch what is missing, newest first, and then stay up to date.

Everything comes from the FIRMS Area API, five days of one source at a time. What
is stored already is in ``coverage``, so nothing else has to be remembered: after a
stop or a restart the import looks at what is missing and goes on from there.

- Final ("standard") data is taken where NASA has it, and near-real-time data after
  that. When the final data of a day appears, it replaces the earlier version.
- The last week of near-real-time data is still being completed, so it is read again
  on every round.
- The first round takes days. While the old years load, it stops every few hours, between
  two months, and fetches the days that NASA has completed since then.
- NASA allows 5,000 transactions in ten minutes, and a day of VIIRS for the whole
  world takes about 36. The import asks how much is used and waits when it has to.
- The whole record takes about 10 GB. Before each month, the import looks at how much of the disk
  is free. It stops before the disk is full, says so, and the website goes on with what is stored.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import shutil
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import chain, groupby

from fireatlas import spots
from fireatlas.config import get_settings
from fireatlas.database import WORLD, Store, from_day, month_of, to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest import firms
from fireatlas.ingest.firms_csv import read_columns
from fireatlas.ingest.store import ensure_world, store_world
from fireatlas.places import country_numbers

log = logging.getLogger("fireatlas")
DAYS = 5                          # the most that one request may ask for
UNFINISHED = 7                    # days of near-real-time data that may still grow
RECENT = 90                       # days that are fetched before everything else
LOOK_AGAIN = 3 * 3600             # seconds after which a long round looks for new days
AHEAD = 2                         # downloads that run while the last one is being stored
ROOM = 3_000_000_000              # bytes that stay free on the disk
SPARE = 700                       # transactions that stay unused, for the downloads under way
NEW_SCALE = (2021, 2012)          # after these years there is clearly more to make the factors from


@dataclass(frozen=True)
class Piece:
    source: str
    product: str
    first: int
    days: int

    @property
    def quality(self) -> str:
        return "standard" if self.product.endswith("_SP") else "near-real-time"


def wanted_days(source: str, available: dict[str, tuple[date, date]], today: date) -> Iterator[tuple[int, str]]:
    """Every day of a source that NASA has, with the best product for it."""
    final, early = firms.API_SOURCES[source]
    first = to_day(firms.FIRST_DAY[source])
    last = to_day(min(today - timedelta(days=1), firms.LAST_DAY.get(source, today)))
    spans = {product: tuple(map(to_day, available[product])) for product in (final, early) if product in available}
    for day in range(first, last + 1):
        for product, (begin, end) in spans.items():
            if begin <= day <= end:
                yield day, product
                break


def missing(db: Store, available: dict[str, tuple[date, date]], today: date) -> dict[str, dict[int, str]]:
    """For each source, the days that have to be fetched and the product to take them from."""
    result = {}
    for source in firms.API_SOURCES:
        stored = {row[0]: row[1] for row in db.execute(
            "SELECT day, quality FROM coverage JOIN region ON id = region_id WHERE code = %s AND source = %s", (WORLD, source))}
        result[source] = {}
        for day, product in wanted_days(source, available, today):
            final = product.endswith("_SP")
            settled = final or day < to_day(today) - UNFINISHED
            if stored.get(day) != "standard" and (day not in stored or final or not settled):
                result[source][day] = product
    return result


def pieces(days: dict[str, dict[int, str]], first: int, last: int) -> list[Piece]:
    """The requests for a span of days: the newest month first, and in it one source after the other."""
    found = []
    for source, wanted in days.items():
        run: list[int] = []
        for day in [*(d for d in sorted(wanted, reverse=True) if first <= d <= last), None]:
            if run and (day is None or day != run[-1] - 1 or len(run) == DAYS or wanted[day] != wanted[run[-1]]
                        or month_of(day) != month_of(run[-1])):
                found.append(Piece(source, wanted[run[0]], run[-1], len(run)))
                run = []
            run.append(day)
    return sorted(found, key=lambda piece: (-month_of(piece.first), piece.source, -piece.first))


def stages(days: dict[str, dict[int, str]], today: date) -> list[tuple[int, int, int]]:
    """The order of the work: the latest months, then one year after the other, as (year, first day, last day)."""
    every = [day for wanted in days.values() for day in wanted]
    if not every:
        return []
    recent = to_day(today) - RECENT
    result = [(today.year, recent, to_day(today))] if max(every) >= recent else []
    for year in range(from_day(max(every)).year, from_day(min(every)).year - 1, -1):
        first, last = to_day(date(year, 1, 1)), min(recent - 1, to_day(date(year, 12, 31)))
        if any(first <= day <= last for day in every):
            result.append((year, first, last))
    return result


class WorldImport:
    """One round of the import. ``run`` can be called again and again, and goes on where the last one ended."""

    def __init__(self, db: Store, wait: Callable[[float], None] = time.sleep, today: Callable[[], date] = date.today,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.db, self.wait, self.today, self.clock = db, wait, today, clock
        self.key = get_settings().firms_api_key
        if not self.key:
            raise firms.FirmsError("The import needs the free NASA key. Put it in the .env file as FIRMS_API_KEY.")
        self.failed = 0

    def run(self) -> dict:
        """Fetch everything that is missing, and merge it stage by stage. Gives what was done."""
        self.regions = ensure_world(self.db)
        begin, looked = self.today(), self.clock()
        days = missing(self.db, firms.availability(self.key), begin)
        plan = stages(days, begin)
        self.failed = self.stored = self.requests = 0
        for number, (year, first, last) in enumerate(plan):
            recent = last >= to_day(begin) - RECENT
            work = pieces(days, first, last)
            log.info("%s to %s: %s requests", from_day(first), from_day(last), len(work))
            for _, month in groupby(work, key=lambda piece: month_of(piece.first)):
                self._load(list(month))
                if not recent and self.clock() - looked >= LOOK_AGAIN:
                    self.new_days(to_day(begin) - RECENT)
                    looked = self.clock()
            oldest = number == len(plan) - 1 and first <= to_day(date(2001, 1, 1))
            self.merge("scale" if oldest or (year in NEW_SCALE and first == to_day(date(year, 1, 1))) else "changed")
        if not plan:
            self.merge("changed")     # a merge that was interrupted by a restart
        self.say("waiting")
        return {"requests": self.requests, "stored": self.stored, "failed": self.failed}

    def _room(self) -> None:
        """The website and the database share one disk, and both stop when it is full. So the import stops before."""
        free = shutil.disk_usage(get_settings().data_dir if get_settings().data_dir.is_dir() else "/").free
        if free < ROOM:
            self.say("full")
            raise firms.FirmsError(f"Only {free / 1e9:.1f} GB of the disk are free, so nothing more is stored. The website goes on with what is there.")

    def _load(self, work: list[Piece]) -> None:
        self._room()
        for piece, rows in self._stored(self._fetch(work)):
            self.stored += rows
            self.say("loading", from_day(piece.first))
        self.requests += len(work)

    def new_days(self, since: int) -> None:
        """Between two months of old data: fetch what NASA has added to the latest days, and show it on the site."""
        try:
            days = missing(self.db, firms.availability(self.key), self.today())
        except firms.KeyRefused:
            raise
        except firms.FirmsError as error:
            log.warning("NASA did not say what is new, so the old years go on: %s", error)
            return
        work = pieces(days, since, to_day(self.today()))
        log.info("New days since the round began: %s requests", len(work))
        self._load(work)
        self.say("merging")
        years = {from_day(day).year for piece in work for day in (piece.first, piece.first + piece.days - 1)}
        build(self.db, "changed", lambda message: log.info("%s", message), years)

    def merge(self, mode: str) -> None:
        if self.db.execute("SELECT 1 FROM changed_year LIMIT 1").fetchone() or mode == "scale":
            self.say("merging")
            build(self.db, mode, lambda message: log.info("%s", message))

    def _stored(self, arrived: Iterator[tuple[Piece, spots.Spots, dict]]) -> Iterator[tuple[Piece, int]]:
        """Store what arrives, a month of one source at a time, because that is how the store keeps it."""
        waiting: list[tuple[Piece, spots.Spots, dict]] = []
        for group in chain(arrived, [None]):
            if waiting and (group is None or self._place(group[0]) != self._place(waiting[0][0])):
                pieces, parts, notes = zip(*waiting, strict=True)
                days = sorted(day for piece in pieces for day in range(piece.first, piece.first + piece.days))
                rows = store_world(self.db, pieces[0].source, pieces[0].quality, days, spots.together(list(parts)), pieces[0].product,
                                   " ".join(note["sha256"][:16] for note in notes), sum(note["read"] for note in notes))
                yield pieces[-1], rows
                waiting = []
            if group:
                waiting.append(group)

    @staticmethod
    def _place(piece: Piece) -> tuple:
        return piece.product, month_of(piece.first)

    def _fetch(self, work: list[Piece]) -> Iterator[tuple[Piece, spots.Spots, dict]]:
        """Download a few pieces ahead, and give them in their order."""
        work = list(work)
        with ThreadPoolExecutor(AHEAD) as pool:
            under_way: list[tuple[Piece, Future]] = []
            try:
                while work or under_way:
                    while work and len(under_way) <= AHEAD:
                        self._allowance(len(under_way))
                        under_way.append((work[0], pool.submit(self._download, work.pop(0))))
                    piece, download = under_way.pop(0)
                    try:
                        yield self._read(piece, download.result())
                    except firms.Limited:
                        self.wait(600)
                        yield from self._again(piece)
                    except (firms.FirmsError, ValueError) as error:
                        if isinstance(error, firms.KeyRefused):
                            raise
                        yield from self._again(piece)
            finally:
                for _, download in under_way:
                    download.cancel()

    def _download(self, piece: Piece) -> bytes:
        return firms.fetch_world(self.key, piece.product, from_day(piece.first), piece.days)

    def _again(self, piece: Piece) -> Iterator[tuple[Piece, spots.Spots, dict]]:
        """Ask for a piece day by day. What still fails is left for the next round."""
        for day in range(piece.first, piece.first + piece.days):
            single = Piece(piece.source, piece.product, day, 1)
            try:
                yield self._read(single, self._download(single))
            except (firms.FirmsError, ValueError) as error:
                self.failed += 1
                log.warning("%s %s was not stored and is tried again in the next round: %s", piece.product, from_day(day), error)

    def _allowance(self, under_way: int) -> None:
        """Wait until NASA's allowance leaves room for one more request."""
        for _ in range(60):
            used = firms.transactions(self.key)
            if used is None:
                return self.wait(20) if under_way else None     # NASA does not say: about 180 transactions in 20 seconds at most
            if used[0] <= used[1] - SPARE:
                return None
            self.wait(15)
        return None

    def _read(self, piece: Piece, body: bytes) -> tuple[Piece, spots.Spots, dict]:
        counter: dict = {}
        parts = list(read_columns(io.TextIOWrapper(io.BytesIO(body), "utf-8-sig", newline=""), counter))
        found = spots.in_order(spots.together(parts)) if parts else spots.from_detections(0, [])
        found.region = self.regions[country_numbers(found.lon / spots.STEPS - 180, found.lat / spots.STEPS - 90)]
        return piece, found, {"sha256": hashlib.sha256(body).hexdigest(), "read": counter["read"]}

    def say(self, doing: str, at: date | None = None) -> None:
        """Leave a note of the progress for the website: numbers and dates only."""
        state = {"doing": doing, "at": at.isoformat() if at else None, "sources": {}}
        settled = to_day(self.today()) - UNFINISHED
        lacking = total = 0
        for source, first in firms.FIRST_DAY.items():
            last = min(self.today() - timedelta(days=1), firms.LAST_DAY.get(source, self.today()))
            days, oldest, newest = self.db.execute("""SELECT count(*), min(day), max(day) FROM coverage JOIN region ON id = region_id
                                                      WHERE code = %s AND source = %s""", (WORLD, source)).fetchone()
            state["sources"][source] = {"days": days, "of": (last - first).days + 1, "oldest": oldest and from_day(oldest).isoformat(),
                                        "newest": newest and from_day(newest).isoformat()}
            older = self.db.execute("SELECT count(*) FROM coverage JOIN region ON id = region_id WHERE code = %s AND source = %s AND day < %s",
                                    (WORLD, source, settled)).fetchone()[0]
            wanted = min(to_day(last) + 1, settled) - to_day(first)
            lacking, total = lacking + max(0, wanted - older), total + wanted
        # The record is whole once a round has gone through to its end and put everything on one scale. After that, only new days
        # come. A few days that NASA cannot give do not change that, and the page of the progress says how many they are.
        before = self.db.execute("SELECT state FROM import_state").fetchone()
        state["lacking"] = lacking
        state["whole"] = lacking * 200 <= total and (doing == "waiting" or bool(before and before[0].get("whole")))
        self.db.execute("""INSERT INTO import_state VALUES (1, %s, now())
                           ON CONFLICT (id) DO UPDATE SET state = excluded.state, at = excluded.at""", (json.dumps(state),))


def progress(db: Store) -> dict | None:
    """What the import has done so far, for the website."""
    row = db.execute("SELECT state, at FROM import_state").fetchone()
    if not row:
        return None
    state, sources = row[0], row[0]["sources"].values()
    whole, share = state.get("whole", False), 100 * sum(s["days"] for s in sources) / sum(s["of"] for s in sources)
    # A new day begins every day, so the share would never stay at 100. And 100 is not said before everything is there.
    return {**state, "whole": whole, "percent": 100 if whole else min(99.9, int(share * 10) / 10),
            "updated": row[1].isoformat(timespec="seconds")}


def keep_up(db: Store, hours: float = 3) -> None:
    """Import, then look for new data every few hours, for as long as the server runs."""
    while True:
        try:
            done = WorldImport(db).run()
            log.info("Up to date: %s", done)
            pause = 900 if done["failed"] else hours * 3600
        except firms.FirmsError as error:
            log.error("%s", error)
            pause = 900
        time.sleep(pause)


__all__ = ["WorldImport", "keep_up", "missing", "pieces", "progress", "stages"]
