"""Hot spots come back from the store exactly as NASA gave them, and exactly inside the asked area."""
import random
from datetime import date

import numpy as np
import pytest

from fireatlas import spots
from fireatlas.analysis.maps import count_detections, detections, grid
from fireatlas.analysis.series import time_series
from fireatlas.areas import Area, in_ring
from fireatlas.database import cell_of, to_day
from fireatlas.harmonization.model import build
from fireatlas.ingest.firms_csv import Detection
from fireatlas.ingest.store import ensure_region, store_detections

DAY = to_day(date(2020, 5, 4))
MAY = (date(2020, 5, 1), date(2020, 5, 31))


def put(db, fires, source="MODIS", code="IND", name="India"):
    region = ensure_region(db, code, name, (-180, -90, 180, 90))
    store_detections(db, region, source, "standard", to_day(MAY[0]), to_day(MAY[1]), fires, "x", "0")
    build(db)


def at(lon, lat, satellite="T", **more):
    return Detection(**{"day": DAY, "satellite": satellite, "minute": 725, "lat": lat, "lon": lon, "confidence": "85", "frp": 12.34,
                        "daynight": "D", **more})


def test_everything_that_nasa_reports_comes_back(db):
    rng = random.Random(3)
    fires = [at(round(rng.uniform(68, 97), 5), round(rng.uniform(8, 37), 5), rng.choice("TA"), minute=rng.randrange(1440), day=DAY + rng.randrange(9),
                confidence=str(rng.randint(30, 100)), frp=rng.choice([None, 0.0, 0.07, 1234.56, 18765.4]), daynight=rng.choice("DN")) for _ in range(500)]
    viirs = [at(77.12345, 28.54321, "N20", confidence="n", frp=3.21), at(77.12346, 28.54321, "N20", confidence="h", frp=3.2, daynight="N")]
    put(db, fires)
    put(db, viirs, "NOAA20")
    found = {(row["satellite"], row["longitude"], row["latitude"], row["confidence"], row["frp_mw"], row["daynight"], row["acq_datetime"][11:16])
             for row in detections(db, Area("IND"), None, None)}
    names = {"T": "Terra", "A": "Aqua", "N20": "NOAA-20"}
    assert found == {(names[f.satellite], f.lon, f.lat, f.confidence, f.frp, f.daynight, f"{f.minute // 60:02d}:{f.minute % 60:02d}")
                     for f in [*fires, *viirs]}


def test_one_day_is_found_without_opening_everything(db):
    rng = random.Random(5)
    fires = [at(round(77 + rng.random() * 0.4, 5), round(28 + rng.random() * 0.4, 5), rng.choice("TA"), minute=rng.randrange(1440), day=to_day(MAY[0]) + rng.choice([0, 3, 3, 3, 30]),
                frp=round(rng.random() * 90, 2)) for _ in range(400)]
    put(db, [*fires, at(80.5, 20.5, day=DAY), at(81.5, 20.5, day=DAY + 1)])                        # a full piece that is compressed, and two short ones
    whole = spots.together(list(spots.read(db, to_day(MAY[0]), to_day(MAY[1]))))
    for dom in range(31):
        day = to_day(MAY[0]) + dom
        parts, wanted = list(spots.read(db, day, day)), whole.take(whole.day == day)
        assert sum(map(len, parts)) == len(wanted)
        if parts:
            one = spots.together(parts)
            assert all((getattr(one, name) == getattr(wanted, name)).all() for name in one.__dataclass_fields__)


def test_the_corners_of_the_world_can_be_stored(db):
    corners = [at(lon, lat) for lon in (-180.0, -179.99999, 0.0, 179.99999, 180.0) for lat in (-90.0, 0.0, 89.99999, 90.0)]
    put(db, corners)
    found = list(spots.read(db, 0, 10 ** 6))
    assert sum(map(len, found)) == len(corners)
    for part in found:
        lon, lat = part.lon / spots.STEPS - 180, part.lat / spots.STEPS - 90
        assert part.cell.tolist() == [cell_of(round(y, 5), round(x, 5)) for x, y in zip(lon, lat, strict=True)]


def test_a_rectangle_is_exact_at_its_edges(db):
    put(db, [at(80.0, 20.0), at(79.99999, 20.0), at(80.0, 19.99999), at(81.0, 21.0), at(81.00001, 21.0), at(80.5, 20.5)])
    inside = {(row["longitude"], row["latitude"]) for row in detections(db, Area(bbox=(80, 20, 81, 21)), *MAY)}
    assert inside == {(80.0, 20.0), (81.0, 21.0), (80.5, 20.5)}


def test_a_drawn_shape_is_exact_for_every_single_hot_spot(db):
    rng = random.Random(5)
    star = tuple((80 + r * np.cos(a), 22 + r * np.sin(a)) for a, r in ((i * np.pi / 5, 3 if i % 2 else 1.1) for i in range(10)))
    fires = [at(round(rng.uniform(76, 84), 5), round(rng.uniform(18, 26), 5)) for _ in range(800)]
    put(db, fires)
    inside = {(row["longitude"], row["latitude"]) for row in detections(db, Area(polygon=star), *MAY)}
    assert inside == {(f.lon, f.lat) for f in fires if in_ring(f.lon, f.lat, star)} and 100 < len(inside) < 400


@pytest.mark.parametrize("area", [
    Area.parse(None, 177.0, -20.0, -178.0, -15.0, None),
    Area.parse(None, None, None, None, None, "177,-20;-178,-20;-178,-15;177,-15")])
def test_an_area_may_cross_the_180_degree_line(db, area):
    """Fiji lies on both sides of it."""
    both = [at(178.4, -18.1), at(-179.2, -17.3), at(179.99999, -16.0), at(-180.0, -16.0)]
    put(db, [*both, at(-177.5, -17.0), at(176.0, -17.0), at(0.0, -17.0)], code="FJI", name="Fiji")
    found = {(row["longitude"], row["latitude"]) for row in detections(db, area, *MAY)}
    assert found == {(f.lon, f.lat) for f in both} and count_detections(db, area, *MAY, "ALL") == 4
    assert sum(cell["modis"] for cell in grid(db, area, *MAY)) == 4
    assert time_series(db, area, *MAY)["series"][0]["modis"] == 4


def test_columns_and_single_places_are_judged_the_same():
    ring = [(0, 0), (4, 0), (4, 4), (2, 1), (0, 4)]
    lon, lat = (np.array(values, float) for values in zip(*[(x / 4, y / 4) for x in range(-1, 18) for y in range(-1, 18)], strict=True))
    assert in_ring(lon, lat, ring).tolist() == [bool(in_ring(float(x), float(y), ring)) for x, y in zip(lon, lat, strict=True)]


def test_a_period_is_the_same_from_months_and_from_days(world):
    """Whole months are added up beforehand, and the days at both ends are read one by one."""
    area = Area("IND")
    whole = sum(cell["harmonized"] for cell in grid(world[0], area, date(2020, 2, 11), date(2020, 6, 9)))
    days = sum(row["harmonized"] for row in time_series(world[0], area, date(2020, 2, 11), date(2020, 6, 9), "day")["series"])
    assert whole == pytest.approx(days, rel=1e-4)
