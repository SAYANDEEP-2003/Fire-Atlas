"""Headlines from other languages in English, with Azure Translator and its free tier.

The free tier (F0) translates 2 million characters a month. After that it refuses until the next
month and costs nothing. Every translation is kept in a small file, so none is asked for twice.
Without a key nothing is translated, and the app shows only the stories that are in English.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import urllib.request
from contextlib import closing
from pathlib import Path

from fireatlas.config import Settings, get_settings

log = logging.getLogger("fireatlas")
TRANSLATOR = "https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&to=en&textType=plain"
LONGEST = 240                       # characters of one headline
KEPT = 200_000                      # headlines in the file, about 50 MB


class _NoWay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None                 # the key goes to one address only


_opener = urllib.request.build_opener(_NoWay)


def _ask(texts: list[str], key: str) -> list[str]:
    body = json.dumps([{"Text": text} for text in texts]).encode()
    request = urllib.request.Request(TRANSLATOR, body, {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/json; charset=UTF-8"})
    with _opener.open(request, timeout=12) as response:
        answer = json.loads(response.read(1_000_000))
    found = [" ".join(item["translations"][0]["text"].split())[:LONGEST] for item in answer]
    if len(found) != len(texts):
        raise ValueError("a translation is missing")
    return found


def _open(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    file = sqlite3.connect(path, timeout=5)
    file.execute("CREATE TABLE IF NOT EXISTS english (original TEXT PRIMARY KEY, translated TEXT NOT NULL) WITHOUT ROWID")
    return file


def _known(path: Path, texts: list[str]) -> dict[str, str]:
    try:
        with closing(_open(path)) as file:
            return dict(file.execute(f"SELECT original, translated FROM english WHERE original IN ({','.join('?' * len(texts))})", texts).fetchall())
    except (OSError, sqlite3.Error) as error:
        log.warning("The kept translations could not be read: %s", type(error).__name__)
        return {}


def _keep(path: Path, found: dict[str, str]) -> None:
    try:
        with closing(_open(path)) as file, file:
            if file.execute("SELECT count(*) FROM english").fetchone()[0] < KEPT:
                file.executemany("INSERT OR REPLACE INTO english VALUES (?, ?)", found.items())
    except (OSError, sqlite3.Error) as error:
        log.warning("The translations could not be kept: %s", type(error).__name__)


def to_english(texts: list[str], settings: Settings | None = None) -> dict[str, str]:
    """The English of each text. What could not be translated is not in the answer."""
    settings = settings or get_settings()
    texts = list(dict.fromkeys(text[:LONGEST] for text in texts if text))
    if not texts:
        return {}
    path = settings.data_dir / "translations.sqlite"
    known = _known(path, texts)
    new = [text for text in texts if text not in known]
    if new and settings.translator_key:
        try:
            found = dict(zip(new, _ask(new, settings.translator_key), strict=True))
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            log.warning("The headlines could not be translated: %s %s", type(error).__name__, getattr(error, "code", ""))
        else:
            _keep(path, found := {text: english for text, english in found.items() if english})
            known.update(found)
    return known
