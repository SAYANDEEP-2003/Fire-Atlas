"""Keep the views that people are looking at in Redis, so that the next person gets them at once.

PostgreSQL holds the whole record. Redis holds only finished answers: a view is one
address with its place, zoom, dates and measure. It is kept for ten minutes after
the last time that somebody asked for it, and shared by all visitors. When new data
has been merged, ``forget`` starts a new version, and the older answers are never read again.

Redis is optional. Without REDIS_URL, or while Redis does not answer, every view is
worked out from the database.
"""
from __future__ import annotations

import gzip
import hashlib
import logging
import time
from collections.abc import Callable
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode

from fastapi import Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.routing import APIRoute

from fireatlas.config import get_settings

log = logging.getLogger("fireatlas")
MINUTES = 10
LARGEST = 1_000_000                # bytes of one packed answer
QUIET = 30                         # seconds without Redis after it did not answer
VERSION = "fireatlas:version"
_silent_until = 0.0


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


def name_of(request: Request, version: bytes | None) -> str:
    """The same view has the same name, in whatever order its choices are written."""
    text = request.url.path + "?" + urlencode(sorted(parse_qsl(request.url.query)))
    return f"fireatlas:{(version or b'0').decode()}:{hashlib.sha256(text.encode()).hexdigest()[:40]}"


def look(request: Request) -> tuple[str | None, bytes | None]:
    """The name under which an answer is kept, and the answer if it is there. Reading it keeps it for longer."""
    version = _ask(lambda client: client.get(VERSION) or b"0")
    if version is None:
        return None, None
    name = name_of(request, version)
    return name, _ask(lambda client: client.getex(name, ex=MINUTES * 60))


def keep(name: str, packed: bytes) -> None:
    if len(packed) <= LARGEST:
        _ask(lambda client: client.set(name, packed, ex=MINUTES * 60))


def forget() -> None:
    """The data has changed: nothing that was kept before is used any more."""
    _ask(lambda client: client.incr(VERSION))


class KeptRoute(APIRoute):
    """An address whose answers are kept."""

    def get_route_handler(self) -> Callable:
        work_out = super().get_route_handler()

        async def handler(request: Request) -> Response:
            if request.method != "GET":
                return await work_out(request)
            name, packed = await run_in_threadpool(look, request)
            if packed is None:
                response = await work_out(request)
                body = getattr(response, "body", None)
                if name is None or response.status_code != 200 or body is None or response.media_type != "application/json":
                    return response
                packed = await run_in_threadpool(gzip.compress, body, 5)
                await run_in_threadpool(keep, name, packed)
            headers = {"Vary": "Accept-Encoding"}
            if "gzip" in request.headers.get("accept-encoding", ""):
                return Response(packed, media_type="application/json", headers={**headers, "Content-Encoding": "gzip"})
            return Response(gzip.decompress(packed), media_type="application/json", headers=headers)
        return handler
