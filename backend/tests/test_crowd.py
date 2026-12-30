"""Many visitors at once: one working-out for the same question, a short line, and a kind no when it is full."""
import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from fireatlas import crowd, kept
from fireatlas.analysis import view
from fireatlas.asking import Remembered
from fireatlas.main import app
from fireatlas.routes import downloads


def test_only_a_few_are_served_at_once_and_the_rest_is_told_when_to_come_back():
    async def scene():
        line, most, now = crowd.Crowd(at_once=2, in_line=3, patience=5), 0, 0

        async def work():
            nonlocal most, now
            now += 1
            most = max(most, now)
            await asyncio.sleep(.02)
            now -= 1
            return "answer"
        answers = await asyncio.gather(*(line.once(str(n), work) for n in range(9)), return_exceptions=True)
        served = [a for a in answers if a == "answer"]
        refused = [a for a in answers if isinstance(a, HTTPException)]
        assert most == 2 and len(served) == 5 and len(refused) == 4 and all(a.status_code == 503 and int(a.headers["Retry-After"]) > 0 for a in refused)
        assert await line.once("later", work) == "answer" and not line.going and not line.waiting          # nothing stays taken
        slow = crowd.Crowd(at_once=1, in_line=3, patience=.01)
        first = asyncio.ensure_future(slow.once("a", lambda: asyncio.sleep(.1, "a")))
        await asyncio.sleep(0)
        with pytest.raises(HTTPException):
            await slow.once("b", work)
        assert await first == "a"
    asyncio.run(scene())


def test_the_same_question_is_worked_out_once_also_when_the_first_visitor_leaves():
    async def scene():
        line, asked = crowd.Crowd(), []

        async def work():
            asked.append(1)
            await asyncio.sleep(.03)
            return len(asked)

        async def wrong():
            raise ValueError("no such place")
        visitors = [asyncio.ensure_future(line.once("same", work)) for _ in range(20)]
        await asyncio.sleep(.01)
        visitors[0].cancel()
        assert (await asyncio.gather(*visitors[1:])) == [1] * 19
        assert await line.once("same", work) == 2                                     # later it is asked anew
        failed = await asyncio.gather(*(line.once("wrong", wrong) for _ in range(3)), return_exceptions=True)
        assert all(isinstance(error, ValueError) for error in failed) and not line.going
    asyncio.run(scene())


def test_a_crowd_on_the_website_gets_answers_and_no_error(world, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", world[2])
    monkeypatch.setenv("REDIS_URL", "")
    count, real = [], view.LEVELS["far"]
    monkeypatch.setitem(view.LEVELS, "far", lambda *values: (count.append(1), time.sleep(.2), real(*values))[2])
    with TestClient(app) as client, ThreadPoolExecutor(12) as visitors:
        kept.forget()
        address = "/api/v1/map/piece/far/3/8?start=2020-01-01&end=2020-12-31"
        answers = list(visitors.map(lambda _: client.get(address), range(12)))
        assert {answer.status_code for answer in answers} == {200} and len({answer.content for answer in answers}) == 1 and len(count) < 12
        assert answers[0].headers["cache-control"] == "max-age=90"


def test_a_report_is_drawn_once_and_long_files_have_a_limit(world, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", world[2])
    drawn = []
    monkeypatch.setattr(downloads, "_reports", Remembered(6, 1))
    monkeypatch.setattr(downloads, "_draw", lambda area, dates: drawn.append(area) or time.sleep(.1) or {"available": True, "body": b"%PDF-", "name": "a.pdf"})
    with TestClient(app) as client, ThreadPoolExecutor(4) as visitors:
        address = "/api/v1/reports/summary.pdf?region=IND&start=2020-01-01&end=2020-12-31"
        assert [answer.content for answer in visitors.map(lambda _: client.get(address), range(4))] == [b"%PDF-"] * 4 and len(drawn) == 1
        client.get(address.replace("2020-12", "2020-11").replace("-31", "-30"))
        assert len(drawn) == 2
        monkeypatch.setattr(downloads, "FILES", threading.BoundedSemaphore(1))
        spots = "/api/v1/reports/hotspots.csv?region=IND&start=2020-01-01&end=2020-12-31"
        assert client.get(spots).status_code == client.get(spots).status_code == 200                     # it gives its place back
        with downloads.FILES:
            answer = client.get(spots)
        assert answer.status_code == 503 and answer.headers["retry-after"] == "10"
