"""Views in Redis: shared, dropped when the data changes, and never needed."""
import shutil
import socket
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from fireatlas import kept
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
    name = next(kept._client(redis_server).scan_iter("fireatlas:*:*"))
    assert 0 < kept._client(redis_server).ttl(name) <= 600


def test_new_data_ends_what_was_kept(client, redis_server, worked_out, monkeypatch):
    monkeypatch.setenv("REDIS_URL", redis_server)
    kept.forget()
    client.get(PIECE)
    kept.forget()
    client.get(PIECE)
    assert len(worked_out) == 2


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
