"""The import of the whole world, against a stand-in for NASA with a small invented world."""
import json
import random
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from fireatlas import spots
from fireatlas.analysis.series import time_series
from fireatlas.areas import Area
from fireatlas.database import WORLD, from_day, to_day
from fireatlas.harmonization import model
from fireatlas.harmonization.seen import read_seen
from fireatlas.ingest import firms, world
from fireatlas.ingest.firms_csv import read_columns, read_csv

HEAD = "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_t31,frp,daynight"
TODAY = date(2022, 3, 1)
PLACES = [(78.0, 22.0, "IND"), (24.0, -8.0, "COD"), (-55.0, -12.0, "BRA"), (-30.0, 0.0, "WORLD"), (179.5, 68.5, "RUS"), (134.0, -24.0, "AUS")]


class PretendNasa:
    """Answers like the Area API. The same day always has the same fires, and early data lies a little beside the final data."""

    def __init__(self):
        self.final_until = date(2022, 1, 20)
        self.asked, self.fail, self.used = [], lambda *_: None, 0

    def availability(self, key):
        assert key == "secret-key"
        first, last = date(2000, 11, 1), TODAY - timedelta(days=1)
        return {name: span for source in ("MODIS", "VIIRS_SNPP", "VIIRS_NOAA20")
                for name, span in ((f"{source}_SP", (first, self.final_until)), (f"{source}_NRT", (date(2021, 12, 1), last)))}

    def rows(self, product, day):
        rng = random.Random(f"{product.rsplit('_', 1)[0]} {day}")
        moved = 0.0 if product.endswith("_SP") else 0.001
        for lon, lat, _ in PLACES:
            for _ in range(rng.randint(2, 5) * (1 if product.startswith("MODIS") else 3)):
                satellite = rng.choice(["Terra", "Aqua"]) if product.startswith("MODIS") else "N" if "SNPP" in product else "N20"
                yield (f"{lat + rng.uniform(-.4, .4) + moved:.5f},{lon + rng.uniform(-.4, .4):.5f},320,1,1,{day},{rng.randint(0, 23):02d}{rng.randint(0, 59):02d},"
                       f"{satellite},X,{rng.choice(['80', '45']) if product.startswith('MODIS') else rng.choice('nh')},6.1,290,{rng.uniform(1, 90):.2f},{rng.choice('DN')}")

    def fetch_world(self, key, product, first, days):
        self.asked.append((product, first, days))
        self.fail(product, first, days)
        return "\n".join([HEAD, *(row for i in range(days) for row in self.rows(product, first + timedelta(days=i)))]).encode()

    def count(self, until=TODAY, sources=("MODIS", "VIIRS_SNPP", "VIIRS_NOAA20")):
        return sum(1 for source in sources for i in range((until - FIRST).days)
                   for _ in self.rows(source + ("_SP" if FIRST + timedelta(days=i) <= self.final_until else "_NRT"), FIRST + timedelta(days=i)))


FIRST = date(2021, 11, 1)


@pytest.fixture
def nasa(monkeypatch, tmp_path_factory):
    pretend = PretendNasa()
    for name in ("availability", "fetch_world"):
        monkeypatch.setattr(firms, name, getattr(pretend, name))
    monkeypatch.setattr(firms, "transactions", lambda key: (pretend.used, 5000))
    monkeypatch.setattr(firms, "FIRST_DAY", dict.fromkeys(firms.FIRST_DAY, FIRST))
    monkeypatch.setattr(model, "MIN_OVERLAP_DAYS", 30)
    monkeypatch.setattr(world, "RECENT", 40)
    monkeypatch.setenv("FIRMS_API_KEY", "secret-key")
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path_factory.getbasetemp() / "places"))
    return pretend


def importer(db, waits=None):
    return world.WorldImport(db, wait=(waits if waits is not None else []).append, today=lambda: TODAY)


def stored(db):
    return db.execute("SELECT (SELECT sum(n) FROM modis_spots) + (SELECT sum(n) FROM viirs_spots), sum(n) FROM day_count").fetchone()[:]


def test_everything_arrives_once_and_in_its_country(nasa, db):
    done = importer(db).run()
    assert stored(db) == (nasa.count(), nasa.count()) and done["stored"] == nasa.count() and done["failed"] == 0
    by_place = dict(db.execute("SELECT code, sum(n) FROM day_count JOIN region ON id = region_id GROUP BY code").fetchall())
    assert set(by_place) == {code for *_, code in PLACES}
    firsts = [first for product, first, _ in nasa.asked]
    assert min(firsts[:3]) >= date(2022, 2, 1) and max(firsts[-3:]) <= date(2021, 11, 21)        # the newest days come first
    assert max(days for *_, days in nasa.asked) == 5
    # Days on which nothing burned are known for every country, also for one without any fire.
    assert time_series(db, Area("FRA"), None, None, "day")["series"][0]["modis"] == 0
    total = time_series(db, Area("IND"), None, None, "year")["series"]
    assert sum(row["viirs"] + row["modis"] for row in total) == by_place["IND"]


def test_a_stop_costs_little_and_nothing_comes_twice(nasa, db):
    class PowerCut(Exception):
        pass

    def cut(*_):
        if len(nasa.asked) == 20:
            raise PowerCut
    nasa.fail = cut
    with pytest.raises(PowerCut):
        importer(db).run()
    before, already = list(nasa.asked), stored(db)[0]
    assert already > 0
    nasa.fail = lambda *_: None
    importer(db).run()
    assert stored(db) == (nasa.count(), nasa.count())
    again = {first for _, first, _ in set(before[:10]) & set(nasa.asked[len(before):])}
    assert all(first >= TODAY - timedelta(days=8) for first in again)                 # only the last week is read again
    requests = len(nasa.asked)
    importer(db).run()
    assert {first >= TODAY - timedelta(days=8) for _, first, _ in nasa.asked[requests:]} == {True}     # only the last week again


def test_new_days_arrive_while_the_old_years_load(nasa, db, monkeypatch):
    """Three days pass while the first round runs. Each new day is on the site long before the oldest days are stored."""
    now = {"hours": 0.0}
    seen = []

    def today():
        return TODAY + timedelta(days=int(now["hours"] // 24))

    def availability(key):
        found = PretendNasa.availability(nasa, key)
        return {name: (first, today() - timedelta(days=1)) if name.endswith("_NRT") else (first, last) for name, (first, last) in found.items()}

    def an_hour_passes(product, first, days):
        now["hours"] += 1 if first < date(2022, 1, 1) else 0.1
        newest, oldest = db.execute("SELECT (SELECT max(day) FROM merged_total), (SELECT min(day) FROM coverage)").fetchone()
        seen.append((newest, oldest))
        for (year,) in db.execute("SELECT year FROM changed_year").fetchall():       # a year under way is unknown, and not without fire
            begin, end = to_day(date(year, 1, 1)), to_day(date(year, 12, 31))
            if not db.execute("SELECT 1 FROM merged_total WHERE day BETWEEN %s AND %s LIMIT 1", (begin, end)).fetchone():
                known = read_seen(db).known
                under_way.append(year)
                assert not ((known >= begin) & (known <= end)).any()
    under_way = []
    monkeypatch.setattr(firms, "availability", availability)
    nasa.fail = an_hour_passes
    pages = []
    build = world.build
    monkeypatch.setattr(world, "build", lambda store, mode, progress, only=None: (pages.append(only), build(store, mode, progress, only)))
    monkeypatch.setattr(world, "LOOK_AGAIN", 10 * 3600)
    done = world.WorldImport(db, wait=lambda _: None, today=today, clock=lambda: now["hours"] * 3600).run()
    assert today() > TODAY and done["failed"] == 0
    assert any(newest is not None and newest >= to_day(TODAY) and oldest > to_day(FIRST) for newest, oldest in seen)
    assert set(under_way) >= {2021}
    assert {2022} in pages and None in pages                                 # only the year of the new days, and not the year under way
    assert db.execute("SELECT count(*) FROM changed_year").fetchone()[0] == 0
    # Nothing is stored twice, nothing is lost, and no old day was asked for a second time.
    last = from_day(db.execute("SELECT max(day) FROM coverage").fetchone()[0]) + timedelta(days=1)
    assert last > TODAY and stored(db) == (nasa.count(last), nasa.count(last))
    asked = [(product, first + timedelta(days=i)) for product, first, days in nasa.asked for i in range(days)]
    twice = {day for product, day in asked if asked.count((product, day)) > 1}
    assert min(twice) >= TODAY - timedelta(days=8)


def test_the_old_years_go_on_when_nasa_does_not_say_what_is_new(nasa, db, monkeypatch):
    asked = []

    def availability(key):
        asked.append(key)
        if len(asked) > 1:
            raise firms.FirmsError("NASA FIRMS answered with HTTP 503.", 503)
        return PretendNasa.availability(nasa, key)
    monkeypatch.setattr(firms, "availability", availability)
    hours = iter(range(0, 10_000, 5))
    world.WorldImport(db, wait=lambda _: None, today=lambda: TODAY, clock=lambda: next(hours) * 3600).run()
    assert len(asked) > 1 and stored(db) == (nasa.count(), nasa.count())


def test_final_data_replaces_the_early_data(nasa, db):
    importer(db).run()
    day = to_day(date(2022, 2, 10))
    early = [part.lat.tolist() for part in spots.read(db, day, day)]
    nasa.final_until = date(2022, 2, 15)
    importer(db).run()
    final = [part.lat.tolist() for part in spots.read(db, day, day)]
    assert early != final and stored(db) == (nasa.count(), nasa.count())
    qualities = dict(db.execute("SELECT quality, count(*) FROM coverage GROUP BY quality").fetchall())
    assert qualities == {"standard": 3 * 107, "near-real-time": 3 * 13}
    assert db.execute("SELECT count(*) FROM changed_year").fetchone()[0] == 0


def test_a_small_update_ends_at_the_same_numbers_as_a_full_merge(nasa, db):
    importer(db).run()
    nasa.final_until = date(2022, 2, 15)
    importer(db).run()
    model.build(db, "scale")
    record = "SELECT region_id, day, modis, viirs, round(harmonized::numeric, 6) FROM merged_total ORDER BY 1, 2"
    step_by_step = db.execute(record).fetchall()
    model.build(db)
    assert db.execute(record).fetchall() == step_by_step and any(row[4] > 0 for row in step_by_step)


def test_a_request_that_fails_is_split_and_tried_again_later(nasa, db):
    def fail(product, first, days):
        if product == "MODIS_SP" and first <= date(2021, 12, 10) < first + timedelta(days=days):
            raise firms.FirmsError("NASA FIRMS answered with HTTP 504.", 504)
    nasa.fail = fail
    assert importer(db).run()["failed"] == 1                      # one day, and not all five
    nasa.fail = lambda *_: None
    assert importer(db).run()["failed"] == 0
    assert stored(db) == (nasa.count(), nasa.count())


def test_it_waits_when_the_allowance_is_used_up(nasa, db):
    waits = []
    nasa.used = 4900

    def wait(seconds):
        waits.append(seconds)
        nasa.used = 0
    world.WorldImport(db, wait=wait, today=lambda: TODAY).run()
    assert waits == [15]
    refused = iter([True])

    def limited(*_):
        if next(refused, False):
            raise firms.Limited("over the limit")
    nasa.fail = limited
    importer(db, waits).run()
    assert waits[-1] == 600 and stored(db) == (nasa.count(), nasa.count())


def test_the_progress_holds_only_numbers_and_dates(nasa, db):
    assert world.progress(db) is None
    importer(db).run()
    state = world.progress(db)
    assert state["percent"] == 100 and state["doing"] == "waiting"
    assert state["sources"]["SNPP"] == {"days": 120, "of": 120, "oldest": "2021-11-01", "newest": "2022-02-28"}
    assert "secret" not in json.dumps(state)


def test_the_import_needs_a_key(nasa, db, monkeypatch):
    monkeypatch.setenv("FIRMS_API_KEY", "")
    with pytest.raises(firms.FirmsError, match="FIRMS_API_KEY"):
        importer(db)


def test_columns_and_rows_are_read_alike():
    nasa, rng = PretendNasa(), random.Random(4)
    for product in ("MODIS_SP", "VIIRS_SNPP_NRT"):
        rows = [row for i in range(30) for row in nasa.rows(product, date(2021, 5, 1) + timedelta(days=i))]
        low = [row.replace(",80,", ",12,").replace(",n,6", ",l,6") for row in rows[:40]]
        odd = ["91.0,10,320,1,1,2021-05-01,0100,Terra,X,80,6.1,290,5,D", "12,10,320,1,1,2021-05-01,0100,Terra,X,80,6.1,290,,", "broken", "1,2,3"]
        for extra in ([], odd):
            lines = [HEAD, *rng.sample(rows + low + extra, len(rows + low + extra))]
            slow, quick = {}, {}
            one = spots.from_detections(0, list(read_csv(lines, slow)))
            many = spots.in_order(spots.together(list(read_columns(lines, quick, size=100))))
            assert slow == quick and len(one) == len(many) > 0
            for name in spots.Spots.__dataclass_fields__:
                assert (getattr(one, name) == getattr(many, name)).all(), name


def test_a_new_place_counts_from_its_first_day(nasa, db, monkeypatch):
    """A daily update keeps its factors, and a zone that never burned before must not count as nothing."""
    importer(db).run()
    real = PretendNasa.rows

    def rows(self, product, day):
        yield from real(self, product, day)
        if product == "VIIRS_NOAA20_NRT" and day == date(2022, 2, 27):
            yield "-53.0,-71.0,320,1,1,2022-02-27,0512,N20,X,n,6.1,290,5,D"
    monkeypatch.setattr(PretendNasa, "rows", rows)
    importer(db).run()
    chile = time_series(db, Area("CHL"), date(2022, 2, 27), date(2022, 2, 27), "day")["series"][0]
    assert chile["viirs"] == 1 and 0 < chile["harmonized"] < 1


def test_the_record_is_whole_only_after_a_full_round_and_stays_so(nasa, db, monkeypatch):
    said, real = [], world.WorldImport.say

    def say(self, doing, at=None):
        real(self, doing, at)
        said.append((doing, world.progress(db)["whole"], world.progress(db)["percent"]))
    monkeypatch.setattr(world.WorldImport, "say", say)
    importer(db).run()
    assert said[-1] == ("waiting", True, 100) and not any(whole or percent >= 100 for _, whole, percent in said[:-1])      # also not while it is put on one scale
    later = world.WorldImport(db, wait=lambda _: None, today=lambda: TODAY + timedelta(days=2))
    later.say("loading")                                                                          # two new days: the old record is still whole
    assert said[-1] == ("loading", True, 100)
    region = db.execute("SELECT id FROM region WHERE code = %s", (WORLD,)).fetchone()
    db.execute("DELETE FROM coverage WHERE region_id = %s AND day < %s", (region[0], to_day(FIRST) + 60))
    later.say("waiting")
    assert said[-1][1] is False and said[-1][2] < 100 and world.progress(db)["lacking"] == 180      # half of it is gone, so nobody says that it is there


def test_the_import_stops_before_the_disk_is_full(nasa, db, monkeypatch):
    importer(db).run()
    before = stored(db)
    monkeypatch.setattr(world.shutil, "disk_usage", lambda _: SimpleNamespace(free=2e9))
    later = world.WorldImport(db, wait=lambda _: None, today=lambda: TODAY + timedelta(days=2))
    asked = len(nasa.asked)
    with pytest.raises(firms.FirmsError, match="2.0 GB"):
        later.run()
    assert world.progress(db)["doing"] == "full" and stored(db) == before and len(nasa.asked) == asked
