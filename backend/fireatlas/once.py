"""Work something out once, however many visitors ask for it at the same moment."""
from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache, wraps
from threading import Lock
from typing import TypeVar

Work = TypeVar("Work", bound=Callable)


def once(size: int) -> Callable[[Work], Work]:
    """Like ``lru_cache``, which lets everybody who asks before the first answer is ready do the whole work too."""
    def wrap(work: Work) -> Work:
        kept, lock = lru_cache(maxsize=size)(work), Lock()

        @wraps(work)
        def ask(*question):
            with lock:
                return kept(*question)
        ask.cache_clear = kept.cache_clear
        return ask
    return wrap
