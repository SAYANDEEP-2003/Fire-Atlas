"""Connections for answering questions. They can only read, and give up on a question that takes too long.

The public website keeps a few connections open and lends them out, so that many
visitors at once cannot open more than the database allows.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock

from psycopg_pool import ConnectionPool

from fireatlas.config import get_settings
from fireatlas.database import READ_ONLY, Store, address, session

MOST = 6                 # connections of the public website
_pools: dict[str, ConnectionPool] = {}
_lock = Lock()


@contextmanager
def reading() -> Iterator[Store]:
    """A connection for one request."""
    settings = get_settings()
    if not settings.public_site:
        with session(read_only=True) as db:
            yield db
        return
    url, options = address()
    with _lock:
        if url not in _pools:
            _pools[url] = ConnectionPool(url, min_size=1, max_size=MOST, timeout=10, max_idle=300, kwargs={**options, **READ_ONLY}, open=True)
    with _pools[url].connection() as db:
        yield db


def close_readers() -> None:
    while _pools:
        _pools.popitem()[1].close()
