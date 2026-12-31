"""Many visitors at once.

The server is small, so only a few questions are worked out from the database at the same time. The
others wait in a line for a moment, and when even the line is full, the page is told to ask again a little
later, which it does by itself. So a crowd makes the website slower for a moment, but never jams it.

The same question from several visitors is worked out once, and all of them get that answer.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from threading import BoundedSemaphore, Lock
from time import monotonic

from fastapi import HTTPException

AT_ONCE = 4                     # questions that the database works on; the other connections are for downloads and small questions
IN_LINE = 40                    # questions that may wait
PATIENCE = 20                   # seconds in the line
FILES = BoundedSemaphore(2)     # long lists of hot spots that are being sent
CHECKS = BoundedSemaphore(2)    # and looks at whether they are ready, which take a moment


def busy(seconds: int = 3) -> HTTPException:
    return HTTPException(503, "Many people are using Fire Atlas right now. Try again in a moment.", {"Retry-After": str(seconds)})


class Moment:
    """An answer that every visitor needs, worked out at most once in a few seconds."""

    def __init__(self, seconds: float) -> None:
        self.seconds, self.lock, self.until, self.value = seconds, Lock(), 0.0, None

    def get(self, work_out: Callable):
        with self.lock:
            if monotonic() >= self.until:
                self.value, self.until = work_out(), monotonic() + self.seconds
            return self.value


class Crowd:
    def __init__(self, at_once: int = AT_ONCE, in_line: int = IN_LINE, patience: float = PATIENCE) -> None:
        self.free, self.room, self.patience, self.inside = asyncio.Semaphore(at_once), at_once + in_line, patience, 0
        self.going: dict[str, asyncio.Future] = {}

    @asynccontextmanager
    async def turn(self):
        """A place at the database, after a moment in the line."""
        if self.inside >= self.room:
            raise busy()
        self.inside += 1
        try:
            try:
                await asyncio.wait_for(self.free.acquire(), self.patience)
            except asyncio.TimeoutError:        # before Python 3.11 this is not the TimeoutError of Python itself
                raise busy(5) from None
            try:
                yield
            finally:
                self.free.release()
        finally:
            self.inside -= 1

    async def once(self, question: str, work_out: Callable[[], Awaitable]):
        """The answer to a question. Whoever asks the same meanwhile gets the same answer."""
        if (going := self.going.get(question)) is not None:
            return await asyncio.shield(going)
        going = self.going[question] = asyncio.ensure_future(self._work(question, work_out))
        going.add_done_callback(lambda done: done.cancelled() or done.exception())      # it is told to everybody who waits, and to nobody else
        return await asyncio.shield(going)

    async def _work(self, question: str, work_out: Callable[[], Awaitable]):
        try:
            async with self.turn():
                return await work_out()
        finally:
            self.going.pop(question, None)
