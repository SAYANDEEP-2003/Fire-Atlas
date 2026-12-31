"""Answers of the news archives that will not change any more, kept in one small file.

Without it, every restart of the server would forget them, and the archives would be asked again for days
that are long over. The file never grows past ``MOST`` answers: the ones that nobody read for the longest go first.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import time
import zlib
from contextlib import closing
from pathlib import Path

from fireatlas.config import get_settings

log = logging.getLogger("fireatlas")
RULE = 3                                    # goes up when the rule for the news changes, and then everything kept before is thrown away
MOST = {"day": 1500, "search": 6000}        # about 300 MB and 60 MB at the most


def _open() -> sqlite3.Connection:
    path: Path = get_settings().data_dir / "news.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    file = sqlite3.connect(path, timeout=5)
    file.execute("CREATE TABLE IF NOT EXISTS kept (kind TEXT, name TEXT, read_at INTEGER NOT NULL, value BLOB NOT NULL, PRIMARY KEY (kind, name)) WITHOUT ROWID")
    if file.execute("PRAGMA user_version").fetchone()[0] != RULE:
        with file:
            file.execute("BEGIN IMMEDIATE")
            # Two questions can come here at the same time. The second one looks again, or it would throw away what the first one just kept.
            if file.execute("PRAGMA user_version").fetchone()[0] != RULE:
                file.execute("DELETE FROM kept")
                file.execute(f"PRAGMA user_version = {RULE}")
    return file


def take(kind: str, name: str):
    """What was kept under a name, or None."""
    try:
        with closing(_open()) as file, file:
            row = file.execute("SELECT value FROM kept WHERE kind = ? AND name = ?", (kind, name)).fetchone()
            if row:
                file.execute("UPDATE kept SET read_at = ? WHERE kind = ? AND name = ?", (int(time.time()), kind, name))
        return json.loads(zlib.decompress(row[0])) if row else None
    except (OSError, sqlite3.Error, zlib.error, ValueError) as error:
        log.warning("The kept news could not be read: %s", type(error).__name__)
        return None


def put(kind: str, name: str, value) -> None:
    try:
        with closing(_open()) as file, file:
            file.execute("INSERT OR REPLACE INTO kept VALUES (?, ?, ?, ?)", (kind, name, int(time.time()), zlib.compress(json.dumps(value).encode(), 6)))
            if file.execute("SELECT count(*) FROM kept WHERE kind = ?", (kind,)).fetchone()[0] > MOST[kind]:
                file.execute("DELETE FROM kept WHERE kind = ? AND name IN (SELECT name FROM kept WHERE kind = ? ORDER BY read_at LIMIT ?)", (kind, kind, MOST[kind] // 10))
    except (OSError, sqlite3.Error) as error:
        log.warning("The news could not be kept: %s", type(error).__name__)
