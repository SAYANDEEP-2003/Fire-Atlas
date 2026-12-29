"""Many visitors at the same moment."""
import time
from concurrent.futures import ThreadPoolExecutor

from fireatlas import places, states
from fireatlas.once import once


def test_work_is_done_once_for_everybody_who_asks_at_the_same_moment():
    done = []

    @once(2)
    def slow(name):
        done.append(name)
        time.sleep(.05)
        return name.upper()
    with ThreadPoolExecutor(12) as visitors:
        assert set(visitors.map(slow, ["a"] * 12)) == {"A"} and done == ["a"]
        assert list(visitors.map(slow, ["b", "a", "b"])) == ["B", "A", "B"] and done == ["a", "b"]


def test_the_grid_of_countries_is_made_once(monkeypatch, tmp_path):
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path))
    made, real = [], places._make
    monkeypatch.setattr(places, "_make", lambda: (made.append(1), real())[1])
    places._table.cache_clear()
    with ThreadPoolExecutor(8) as visitors:
        list(visitors.map(lambda _: places.get_ready(), range(8)))
        assert len(made) == 1 and len(list(tmp_path.glob("places-*.npz"))) == 1
        assert len({id(found) for found in visitors.map(states.layout, ["FRA"] * 8)}) == 1
