"""One import at a time, in the background, with progress that the page can show."""
from __future__ import annotations

import logging
import threading
from datetime import date

from fireatlas import demo
from fireatlas.database import prepare, session
from fireatlas.ingest.firms import FirmsError
from fireatlas.ingest.importer import import_history, import_with_key, rebuild

log = logging.getLogger("fireatlas")
_lock = threading.Lock()
_state: dict = {"running": False, "message": "", "progress": 0.0, "error": None}
_stop = threading.Event()


class Stopped(Exception):
    """The person pressed Stop."""


def state() -> dict:
    return dict(_state)


def _report(message: str, progress: float) -> None:
    if _stop.is_set():
        raise Stopped
    _state.update(message=message, progress=round(progress, 3))
    log.info("%s", message)


def _work(country: str, first_year: int, last_year: int, history: bool, recent: bool, suomi: bool) -> None:
    try:
        with session() as db:
            prepare(db)
            stopped = False
            try:
                if history:
                    import_history(db, country, first_year, last_year,
                                   lambda m, p: _report(m, p * (0.4 if recent or suomi else 0.95)))
                if recent or suomi:
                    import_with_key(db, country, lambda m, p: _report(m, 0.4 + p * 0.55), recent, suomi)
            except Stopped:
                stopped = True
            finally:
                # What did arrive is still useful, so merge it even after a stop or an error.
                _stop.clear()
                if db.execute("SELECT 1 FROM coverage LIMIT 1").fetchone():
                    rebuild(db, _report)
        _state.update(message="Stopped. Everything read so far is kept." if stopped else "Import finished.", progress=1.0)
    except (FirmsError, ValueError) as error:
        _state.update(error=str(error))
    except Exception:
        log.exception("Import failed")
        _state.update(error="The import stopped because of an unexpected error. The terminal window shows the details.")
    finally:
        _state.update(running=False)


def _demo() -> None:
    try:
        _report("Making demo data", 0.3)
        with session() as db:
            prepare(db)
            demo.fill(db)
        _state.update(message="Demo data is ready.", progress=1.0)
    except ValueError as error:
        _state.update(error=str(error))
    except Exception:
        log.exception("Demo failed")
        _state.update(error="The demo data could not be made. The terminal window shows the details.")
    finally:
        _state.update(running=False)


def _start(target, *values) -> bool:
    with _lock:
        if _state["running"]:
            return False
        _stop.clear()
        _state.update(running=True, message="Starting", progress=0.0, error=None)
    threading.Thread(target=target, args=values, daemon=True).start()
    return True


def start_import(country: str, first_year: int = 2000, last_year: int | None = None,
                 history: bool = True, recent: bool = False, suomi: bool = False) -> bool:
    return _start(_work, country, first_year, last_year or date.today().year - 1, history, recent, suomi)


def start_demo() -> bool:
    return _start(_demo)


def stop() -> None:
    _stop.set()
