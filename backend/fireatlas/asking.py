"""Asking the free services on the internet, and keeping what they said."""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict

log = logging.getLogger("fireatlas")
LARGEST = 2_000_000                 # bytes of one answer
LARGEST_FILE = 25_000_000           # bytes of one file, which is packed
AGAIN = 12                          # seconds before a service that says "too many questions" is asked once more
AGENT = {"User-Agent": "fire-atlas/1.0"}


class _NoWay(urllib.request.HTTPRedirectHandler):
    """A service must answer itself, and cannot send us to another address."""

    def redirect_request(self, *_):
        return None


_opener = urllib.request.build_opener(_NoWay)
NO_ANSWER = ("busy", "slow", "unclear", "down")      # why a service gave nothing that can be used


class NoAnswer(Exception):
    """A service did not give an answer that can be used. ``why`` is one fixed word, never the text of the service."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def ask(address: str, values: dict, seconds: float = 12) -> dict:
    """The answer of one of the services above. A service that says "too many questions" is asked once more."""
    request = urllib.request.Request(f"{address}?{urllib.parse.urlencode(values)}", headers=AGENT)
    for last in (False, True):
        try:
            with _opener.open(request, timeout=seconds) as response:
                body = response.read(LARGEST + 1)
            if b"limit requests" in body[:300]:                       # GDELT says so in words, with the code of a good answer
                raise urllib.error.HTTPError(address, 429, "too many questions", None, None)
            answer = json.loads(body.strip() or b"{}") if len(body) <= LARGEST else None      # an empty answer is an answer with nothing in it
            if not isinstance(answer, dict):
                raise ValueError("not a set of facts")
            return answer
        except (OSError, ValueError) as error:
            code = getattr(error, "code", None)
            if code == 429 and not last:
                time.sleep(AGAIN)
                continue
            log.warning("%s gave no answer: %s %s", urllib.parse.urlsplit(address).hostname, type(error).__name__, code or "")
            slow = isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError)
            raise NoAnswer("busy" if code == 429 else "slow" if slow else "unclear" if isinstance(error, ValueError) else "down") from error
    raise NoAnswer("busy")


def get_file(address: str, seconds: float = 30) -> bytes | None:
    """A file of one of the services, or None when it does not have it."""
    try:
        with _opener.open(urllib.request.Request(address, headers=AGENT), timeout=seconds) as response:
            body = response.read(LARGEST_FILE + 1)
    except OSError as error:
        if getattr(error, "code", None) in {403, 404}:
            return None
        log.warning("%s gave no file: %s %s", urllib.parse.urlsplit(address).hostname, type(error).__name__, getattr(error, "code", ""))
        raise NoAnswer("down") from error
    if len(body) > LARGEST_FILE:
        raise NoAnswer("unclear")
    return body


class Remembered:
    """The last answers, so that a service is not asked twice for the same."""

    def __init__(self, size: int, hours: float) -> None:
        self.size, self.seconds = size, hours * 3600
        self.kept: OrderedDict = OrderedDict()
        self.lock = threading.Lock()
        self.finding: dict = {}

    def get(self, key, find):
        with self.lock:
            if key in self.kept and self.kept[key][0] > time.monotonic():
                self.kept.move_to_end(key)
                return self.kept[key][1]
            mine = self.finding.setdefault(key, threading.Lock())
        # Whoever asks the same meanwhile waits for this answer and does not ask once more.
        with mine:
            with self.lock:
                if key in self.kept and self.kept[key][0] > time.monotonic():
                    return self.kept[key][1]
            try:
                value = find()
            finally:
                with self.lock:
                    self.finding.pop(key, None)
        with self.lock:
            # Something that was not there may come soon; what is there will not change.
            self.kept[key] = (time.monotonic() + (self.seconds if value and value.get("available") else 600 if value.get("why") not in NO_ANSWER else 20), value)
            while len(self.kept) > self.size:
                self.kept.popitem(last=False)
        return value
