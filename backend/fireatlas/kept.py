"""Keep the views that people are looking at in Redis, so that the next person gets them at once.

PostgreSQL holds the whole record. Redis holds only finished answers: a view is one
address with its place, zoom, dates and measure. It is kept for a day after the last
time that somebody asked for it, and shared by all visitors. When Redis is full, it
drops the views that nobody asked for the longest.

New data arrives often while old years are being loaded, and it would make everybody
wait if all views were dropped each time. So ``forget`` only marks them as older. An
older view is given at once, with a note that it is older, and worked out again right
after that. The page sees the note and asks once more, so it soon shows the new figures.
``keep_fresh`` does the same for the views of the last hours before anybody asks.

A view belongs to the code that made it, so a new version of the app starts with none.

The same question from several visitors at once is worked out only once (see ``crowd``).

Redis is optional. Without REDIS_URL, or while Redis does not answer, every view is
worked out from the database.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import logging
import time
import weakref
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.asyncexitstack import AsyncExitStackMiddleware
from fastapi.routing import APIRoute
from starlette.background import BackgroundTask

from fireatlas.config import get_settings
from fireatlas.crowd import Crowd

log = logging.getLogger("fireatlas")
HOURS = 24
LARGEST = 1_000_000                # bytes of one packed answer
QUIET = 30                         # seconds without Redis after it did not answer
VERSION = "fireatlas:version"
ASKED = "fireatlas:asked"          # the addresses of the last views, with the time of each
MOST = 80                          # views that are kept fresh before anybody asks
ALWAYS = ("/api/v1/days?measure=harmonized",)      # every day of the whole world, for the ring on Home, which every visitor sees first
RECENT = 6 * 3600                  # seconds: a view that nobody asked for longer than this is not kept fresh
AGAIN = 60                         # seconds until an older view may be worked out once more
LOOK = 30                          # seconds between two looks at whether there is new data
OLDER = "X-Older"                  # the note that comes with an older view
NOW = "max-age=90"                 # an answer of now is good for a minute and a half in the visitor's own browser
_silent_until = 0.0


@lru_cache(maxsize=1)
def _code() -> str:
    """A few letters that change with every change of the program."""
    found = hashlib.sha256()
    for file in sorted(Path(__file__).parent.rglob("*.py")):
        found.update(file.read_bytes())
    return found.hexdigest()[:10]


@lru_cache(maxsize=4)
def _client(url: str):
    import redis
    return redis.Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)


def _ask(question: Callable):
    """Ask Redis something. None when it is not set up or does not answer."""
    global _silent_until
    url = get_settings().redis_url
    if not url or time.monotonic() < _silent_until:
        return None
    try:
        return question(_client(url))
    except Exception as error:                     # never let the store of views break an answer
        _silent_until = time.monotonic() + QUIET
        log.warning("Redis did not answer (%s). Views come from the database for now.", type(error).__name__)
        return None


def view_of(scope: dict) -> str:
    """The same view has the same address, in whatever order its choices are written."""
    return scope["path"] + "?" + urlencode(sorted(parse_qsl(scope["query_string"].decode("latin-1"))))


def name_of(view: str) -> str:
    return f"fireatlas:{_code()}:{hashlib.sha256(view.encode()).hexdigest()[:40]}"


def look(view: str) -> tuple[bytes | None, bytes | None, bool]:
    """The version of the data now, the answer if it is there, and whether it is of that version. Reading it keeps it for longer."""
    name = name_of(view)

    def read(client):
        asking = client.pipeline(transaction=False)
        asking.get(VERSION).getex(name, ex=HOURS * 3600)
        if "/map/" not in view and len(view) < 500:      # a map is made of very many small pieces, and those are only kept
            asking.zadd(ASKED, {view: time.time()})
        return asking.execute()[:2]
    found = _ask(read)
    if found is None:
        return None, None, False
    version, value = found[0] or b"0", found[1]
    made, _, packed = value.partition(b"\n") if value else (b"", b"", None)
    return version, packed, made == version


def keep(view: str, version: bytes, packed: bytes) -> None:
    if len(packed) <= LARGEST:
        _ask(lambda client: client.set(name_of(view), version + b"\n" + packed, ex=HOURS * 3600))


def forget() -> None:
    """The data has changed: what was kept before is older now, and is worked out again."""
    _ask(lambda client: client.incr(VERSION))


def _may_start(view: str) -> bool:
    """One of all requests works an older view out again."""
    return bool(_ask(lambda client: client.set(name_of(view) + ":again", 1, nx=True, ex=AGAIN)))


async def _work_out_again(app: Callable, scope: dict, view: str) -> None:
    """Ask our own address once more, for Redis and not for a visitor."""
    if not await run_in_threadpool(_may_start, view):
        return

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(_: dict) -> None:
        return None
    path, _, query = view.partition("?")
    try:
        await app({**scope, "state": {}, "path": path, "raw_path": path.encode(), "query_string": query.encode(), "headers": [], "fireatlas.again": True}, receive, send)
    except Exception as error:                     # the visitor has an answer already
        log.warning("A view could not be worked out again: %s", type(error).__name__)


_crowds: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()      # one line of waiting questions for the whole website


class KeptRoute(APIRoute):
    """An address whose answers are kept."""

    def get_route_handler(self) -> Callable:
        work_out = super().get_route_handler()

        async def handler(request: Request) -> Response:
            if request.method != "GET":
                return await work_out(request)
            view, again = view_of(request.scope), request.scope.get("fireatlas.again", False)
            version, packed, fresh = await run_in_threadpool(look, view) if not again else (await run_in_threadpool(_ask, lambda client: client.get(VERSION) or b"0"), None, False)
            headers, after = {"Vary": "Accept-Encoding", "Cache-Control": NOW}, None
            if packed is None:
                async def answer() -> bytes | Response:
                    response = await work_out(request)
                    body = getattr(response, "body", None)
                    if response.status_code != 200 or body is None or response.media_type != "application/json":
                        return response
                    made = await run_in_threadpool(gzip.compress, body, 5)
                    if version is not None:
                        await run_in_threadpool(keep, view, version, made)
                    return made
                crowd = _crowds.setdefault(asyncio.get_running_loop(), Crowd())
                packed = await crowd.once(f"{view} {again}", answer)
                if isinstance(packed, Response):
                    return packed
            elif not fresh:
                headers |= {OLDER: "1", "Cache-Control": "no-store"}
                after = BackgroundTask(_work_out_again, self.app, dict(request.scope), view)
            if "gzip" in request.headers.get("accept-encoding", ""):
                return Response(packed, media_type="application/json", headers={**headers, "Content-Encoding": "gzip"}, background=after)
            return Response(gzip.decompress(packed), media_type="application/json", headers=headers, background=after)
        return handler


def _older_views() -> tuple[bytes, list[str]] | None:
    """The version of the data, and the last views that people asked for."""
    def read(client):
        now = time.time()
        asking = client.pipeline(transaction=False)
        asking.get(VERSION).zremrangebyscore(ASKED, 0, now - RECENT).zremrangebyrank(ASKED, 0, -500).zrevrange(ASKED, 0, MOST - 1)
        answers = asking.execute()
        return answers[0] or b"0", [view.decode() for view in answers[3]]
    return _ask(read)


def _is_older(view: str, version: bytes) -> bool:
    value = _ask(lambda client: client.get(name_of(view)))
    return value is None or value.partition(b"\n")[0] != version


async def keep_fresh(app: FastAPI) -> None:
    """After new data and after a start, work the last views out again, one after the other, before anybody asks for them."""
    done, inside = None, AsyncExitStackMiddleware(app.router)      # without the parts that guard the way in: this comes from ourselves
    while True:
        found = await run_in_threadpool(_older_views)
        if found and found[0] != done:
            for view in dict.fromkeys((*ALWAYS, *found[1])):
                if await run_in_threadpool(_is_older, view, found[0]):
                    await _work_out_again(inside, {"type": "http", "app": app, "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "root_path": "",
                                                "client": ("127.0.0.1", 0), "server": ("127.0.0.1", 80)}, view)
                    await asyncio.sleep(0.2)
            done = found[0]
        await asyncio.sleep(LOOK)
