"""Views in Redis: shared, renewed when the data changes, and never needed."""
import asyncio
import contextlib
import shutil
import socket
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from fireatlas import kept, main
from fireatlas.analysis import view
from fireatlas.main import app

PIECE = "/api/v1/map/piece/far/3/8"


@pytest.fixture(scope="module")
def redis_server(tmp_path_factory):
    program = shutil.which("redis-server")
    if not program:
        pytest.skip("Redis is not installed here")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen([program, "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--requirepass", "word", "--maxmemory", "64mb",
                                "--maxmemory-policy", "allkeys-lru"], cwd=tmp_path_factory.mktemp("redis"), stdout=subprocess.DEVNULL)
    url = f"redis://:word@127.0.0.1:{port}/0"
    for _ in range(50):
        try:
            if kept._client(url).ping():
                break
        except Exception:
            time.sleep(0.1)
    yield url
    process.terminate()
    process.wait()


@pytest.fixture
def client(world, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", world[2])
    monkeypatch.setattr(kept, "_silent_until", 0.0)

    async def nothing(_):
        """The app would work out views beside the tests, at moments that nobody can foresee. One test does it by itself."""
    monkeypatch.setattr(main, "keep_fresh", nothing)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def worked_out(monkeypatch):
    """How often a piece of the map was worked out from the database."""
    count, real = [], view.LEVELS["far"]
    monkeypatch.setitem(view.LEVELS, "far", lambda *values: count.append(1) or real(*values))
    return count


def test_a_view_is_worked_out_once_and_shared(client, redis_server, worked_out, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    kept.forget()
    first = client.get(PIECE + "?start=2020-01-01&end=2020-12-31&region=IND").json()
    second = client.get(PIECE + "?region=IND&end=2020-12-31&start=2020-01-01").json()          # the same, written in another order
    plain = client.get(PIECE + "?start=2020-01-01&end=2020-12-31&region=IND", headers={"Accept-Encoding": "identity"}).json()
    assert first == second == plain and first["rows"] and len(worked_out) == 1
    client.get(PIECE + "?start=2020-01-01&end=2020-12-30&region=IND")
    assert len(worked_out) == 2                                                                  # other dates are another view
    name = next(kept._client(redis_server).scan_iter(f"fireatlas:{kept._code()}:*"))
    assert 23 * 3600 < kept._client(redis_server).ttl(name) <= 24 * 3600


def test_new_data_makes_nobody_wait(client, redis_server, worked_out, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    kept.forget()
    kept._client(redis_server).delete(kept.name_of(PIECE + "?"))
    first = client.get(PIECE)
    assert "x-older" not in first.headers and len(worked_out) == 1
    kept.forget()
    older = client.get(PIECE)                                                                    # the older view comes at once, and is then worked out again
    assert older.headers["x-older"] == "1" and older.json() == first.json() and len(worked_out) == 2
    fresh = client.get(PIECE)
    assert "x-older" not in fresh.headers and fresh.json() == first.json() and len(worked_out) == 2


def test_an_older_view_is_worked_out_again_by_one_request(client, redis_server, worked_out, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    client.get(PIECE)
    done = len(worked_out)
    kept._client(redis_server).set(kept.name_of(PIECE + "?") + ":again", 1, ex=60)               # somebody else is at it already
    kept.forget()
    assert client.get(PIECE).headers["x-older"] == "1" and len(worked_out) == done


def test_another_version_of_the_app_starts_with_none(client, redis_server, worked_out, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    client.get(PIECE)
    done = len(worked_out)
    monkeypatch.setattr(kept, "_code", lambda: "another")
    assert "x-older" not in client.get(PIECE).headers and len(worked_out) == done + 1


def test_the_last_views_are_fresh_before_anybody_asks(client, redis_server, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    view = "/api/v1/days?measure=modis&region=IND"
    store = kept._client(redis_server)
    store.flushdb()
    assert client.get("/api/v1/days?region=IND&measure=modis").status_code == 200
    assert client.get("/api/v1/map/piece/far/3/8").status_code == 200
    assert [name.decode() for name in store.zrange(kept.ASKED, 0, -1)] == [view]                 # not the pieces of a map
    kept.forget()

    async def once():
        turns = []

        async def sleep(seconds):
            turns.append(seconds)
            if seconds == kept.LOOK:
                raise asyncio.CancelledError
        monkeypatch.setattr(kept.asyncio, "sleep", sleep)
        with contextlib.suppress(asyncio.CancelledError):
            await kept.keep_fresh(app)
    client.portal.call(once)
    monkeypatch.undo()
    assert store.get(kept.name_of(view)).split(b"\n", 1)[0] == store.get(kept.VERSION)
    assert store.get(kept.name_of(kept.ALWAYS[0])).split(b"\n", 1)[0] == store.get(kept.VERSION)     # the ring on Home, though nobody asked for it yet


def test_mistakes_are_not_kept(client, redis_server, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    assert client.get("/api/v1/map/piece/far/3/99").status_code == 422
    assert client.get("/api/v1/map/piece/far/3/99").status_code == 422


def test_the_app_works_without_redis(client, worked_out, monkeypatch, caplog):
    client.get(PIECE)
    monkeypatch.setenv("REDIS_URL", "redis://:word@127.0.0.1:9/0")
    began = time.monotonic()
    assert all(client.get(PIECE).status_code == 200 for _ in range(3))
    assert len(worked_out) == 4 and time.monotonic() - began < 5
    assert len([r for r in caplog.records if "Redis" in r.message]) == 1 and "word" not in caplog.text       # said once, without the password
