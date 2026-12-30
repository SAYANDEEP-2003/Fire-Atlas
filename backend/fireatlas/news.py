"""News about fires in one place on one day, from anywhere on Earth.

Both sources belong to the GDELT Project, which reads newspapers all over the world. Its data may be
used freely if it is named and linked. Neither needs a key.

- The search finds stories in 65 languages through their English translations, since 2017. It takes one
  question every few seconds and does not answer every time. So the question goes on in the background,
  and the page asks again until it is answered.
- The daily files list the events of a day with the place and the address of the story, since April 2013.
  They are plain files, so they answer when the search does not. A story is found by the words in
  its address and by its place, and its headline is read from the page itself.

A story is shown only if its headline or its publisher's own short description speaks of fire and names
the place or a place inside it (see ``about``). What is in another language is translated (see
``translate``) and marked, and judged by the translation.
"""
from __future__ import annotations

import io
import logging
import re
import threading
import time
import urllib.parse
import zipfile
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as NotYet
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Path, Query

from fireatlas.about import Place, fire_in, news_names, place_of
from fireatlas.asking import NO_ANSWER, NoAnswer, Remembered, ask, get_file
from fireatlas.summaries import stories
from fireatlas.translate import to_english

log = logging.getLogger("fireatlas")
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
FILES = "https://data.gdeltproject.org/events/"
FIRST_SEARCH, FIRST_FILE = date(2017, 1, 1), date(2013, 4, 1)
FIRES = '(wildfire OR wildfires OR "forest fire" OR "forest fires" OR bushfire OR "crop fire" OR "stubble burning" OR "farm fires")'
BEFORE, AFTER = 1, 5                # days around the day from which stories are taken
BETWEEN = 6                         # seconds between two questions to the search, which asks for at least five
PATIENCE = 45                       # seconds for one answer of the search, which is often slow
WAIT = 15                           # seconds that a visitor waits for the search before the page gets what there is
TRIES, PAUSE = 5, 15                # how often a question is asked that gets no answer, and the seconds in between
QUEUE = 12                          # questions that may wait for their turn
SHOWN = 6                           # stories on the page
OPENED, AT_A_TIME, READING = 18, 6, 20      # pages that are opened for one answer, how many together, and the seconds for all of them
LARGEST_DAY = 600_000_000           # bytes of one daily file when it is unpacked, about ten times the usual
MOST = 5000                         # stories that are kept of one day
router = APIRouter()


@dataclass(frozen=True)
class Story:
    url: str
    day: date
    title: str | None = None        # as the page has it, or its translation
    language: str = "English"
    land: str = ""                  # the country of the paper
    near: tuple[str, ...] = ()      # names of places inside the place that the daily file gives for the story
    summary: str | None = None
    score: int = 0


# --- The search ---

@dataclass
class _Question:
    answer: Future
    asked: float
    tries: int = 1


_searching, _questions, _lock = ThreadPoolExecutor(1), {}, threading.Lock()
_last = [0.0]


def _ask_search(names: str, day: date) -> list:
    until = min(datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=timezone.utc) + timedelta(days=AFTER), datetime.now(timezone.utc))
    time.sleep(max(0.0, min(BETWEEN, _last[0] + BETWEEN - time.monotonic())))
    try:
        return ask(GDELT, {"query": f"{names} {FIRES}", "mode": "artlist", "format": "json", "maxrecords": 200,
                           "startdatetime": f"{day - timedelta(days=BEFORE):%Y%m%d}000000", "enddatetime": f"{until:%Y%m%d%H%M%S}"}, PATIENCE).get("articles") or []
    finally:
        _last[0] = time.monotonic()


def _search(place: str, day: date) -> tuple[list | None, str | None]:
    """The stories that the search has, or why there are none yet: "asking" while there is hope, and else the reason."""
    if day < FIRST_SEARCH:
        return [], None
    names = [f'"{name}"' for name in news_names(place)]
    key, query, now = (place, day), names[0] if len(names) == 1 else f"({' OR '.join(names)})", time.monotonic()
    with _lock:
        for old in [old for old, question in _questions.items() if question.answer.done() and now - question.asked > 900]:
            del _questions[old]
        while len(_questions) > 300 and next(iter(_questions.values())).answer.done():
            del _questions[next(iter(_questions))]
        question = _questions.get(key)
        failed = question is not None and question.answer.done() and question.answer.exception() is not None
        if question is None or (failed and question.tries < TRIES and now - question.asked > PAUSE):
            if sum(not other.answer.done() for other in _questions.values()) >= QUEUE:
                return None, "asking"
            question = _questions[key] = _Question(_searching.submit(_ask_search, query, day), now, question.tries + 1 if question else 1)
    try:
        return question.answer.result(WAIT), None
    except NotYet:
        return None, "asking"
    except NoAnswer as error:
        return None, "asking" if question.tries < TRIES else error.why


def _from_search(articles: list) -> list[Story]:
    found, seen = [], set()
    for article in articles:
        try:
            title, address = re.sub(r"\s+", " ", article["title"]).strip()[:240], urllib.parse.urlsplit(article["url"])
            written = datetime.strptime(article["seendate"], "%Y%m%dT%H%M%SZ").date()
        except (KeyError, TypeError, ValueError):
            continue
        same = re.sub(r"\W", "", title).casefold()
        if address.scheme not in {"https", "http"} or not address.hostname or not title or same in seen or len(article["url"]) > 500:
            continue
        seen.add(same)
        language, land = (re.sub(r"[^A-Za-z ]", "", str(article.get(name) or ""))[:40] for name in ("language", "sourcecountry"))
        found.append(Story(article["url"], written, title, language or "English", land))
    return found


# --- The daily files ---

_days, _listed, _reading = Remembered(150, 24 * 30), Remembered(300, 1), threading.Lock()
_FIRE = re.compile(rb"fire|blaze|burn|inferno|flames", re.I)


def _words(url: str) -> str:
    """The words in an address, as in /news/forest-fire-in-odisha-123.html."""
    return " ".join(re.findall(r"[A-Za-z]{2,}", urllib.parse.unquote(urllib.parse.urlsplit(url).path)))


def _read_day(day: date) -> dict:
    """The stories of one day with a word of fire in their address, each with the places of its events."""
    found: dict[str, set[str]] = {}
    try:
        packed = get_file(f"{FILES}{day:%Y%m%d}.export.CSV.zip")
        if packed is None:
            return {"available": False, "stories": []}           # not there yet
        with zipfile.ZipFile(io.BytesIO(packed)) as folder:
            inside = folder.infolist()[0]
            if inside.file_size > LARGEST_DAY:
                raise NoAnswer("unclear")
            with folder.open(inside) as lines:
                for line in lines:
                    url = line[line.rfind(b"\t") + 1:].strip()
                    if not _FIRE.search(url) or not url.startswith((b"http://", b"https://")) or len(url) > 500:
                        continue
                    text = url.decode("utf-8", "replace")
                    if text not in found and (len(found) >= MOST or not fire_in(_words(text))):
                        continue
                    # A place is a kind from 1 to 5 and then its name, such as "Cuttack, Orissa, India".
                    cells = line.decode("utf-8", "replace").split("\t")
                    found.setdefault(text, set()).update(name for kind, name in zip(cells[30:-1], cells[31:], strict=False) if kind in {"1", "2", "3", "4", "5"} and re.search(r"[A-Za-z]{3}", name))
    except (zipfile.BadZipFile, OSError, EOFError, IndexError, ValueError) as error:
        log.warning("A daily file could not be read: %s", type(error).__name__)
        raise NoAnswer("unclear") from error
    return {"available": True, "stories": [(url, tuple(sorted(places))) for url, places in found.items()]}


def _from_files(place: Place, day: date) -> dict:
    found, missing = [], None
    for back in range(-BEFORE, AFTER + 1):
        moment = day + timedelta(days=back)
        if not FIRST_FILE <= moment < datetime.now(timezone.utc).date():
            continue
        with _reading:                              # one at a time, because the server is small
            try:
                rows = _days.get(moment, lambda moment=moment: _read_day(moment))["stories"]
            except NoAnswer as error:
                missing = error.why
                continue
        for url, places in rows:
            near = place.near(places)
            if near is not None or place.named_in(_words(url).title()):
                found.append(Story(url, moment, near=near or ()))
    return {"available": bool(found) and not missing, "why": missing, "stories": found}


# --- Which stories are shown ---

_pages = Remembered(1500, 24)


def _open(chosen: list[Story]) -> list[Story]:
    new = [story for story in chosen if story.url not in _pages.kept]
    read = dict(zip((story.url for story in new), stories([(story.url, story.title if story.language == "English" else None) for story in new]), strict=True))
    pages = [_pages.get(story.url, lambda story=story: dict(zip(("available", "title", "summary"), (True, *read.get(story.url, (None, None))), strict=True))) for story in chosen]
    return [replace(story, title=story.title or page["title"], summary=page["summary"]) for story, page in zip(chosen, pages, strict=True)]


def choose(place: Place, day: date, candidates: list[Story]) -> tuple[list[Story], str]:
    """The stories that are about fire in the place, and why there are none."""
    foreign = [story for story in candidates if story.language != "English"][:3 * SHOWN]
    english = to_english([story.title for story in foreign if story.title])
    known = [story for story in candidates if story.language == "English"] + [replace(story, title=english[story.title]) for story in foreign if story.title in english]
    likely, seen = [], set()
    for story in known:
        if story.url in seen:
            continue
        seen.add(story.url)
        text = story.title or _words(story.url).title()
        fire, named = fire_in(text), place.named_in(text, story.land, story.near)
        likely.append(replace(story, score=4 + fire if fire and named else 2 if fire else 1 if named else 0))
    likely.sort(key=lambda story: (-story.score, abs((story.day - day).days)))
    good, titles, until = [], set(), time.monotonic() + READING
    for first in range(0, min(len(likely), OPENED), AT_A_TIME):
        if len(good) >= SHOWN or time.monotonic() > until:
            break
        read = _open(likely[first:min(first + AT_A_TIME, OPENED)])
        in_english = to_english([story.summary for story in read if story.summary and story.language != "English"])
        for story in read:
            if story.language != "English":
                story = replace(story, summary=in_english.get(story.summary))
            same = re.sub(r"\W", "", story.title or "").casefold()
            text = f"{story.title}. {story.summary or ''}"
            if story.title and same not in titles and (fire := fire_in(text)) and place.named_in(text, story.land, story.near):
                titles.add(same)
                good.append(replace(story, score=fire))
    good.sort(key=lambda story: (-story.score, abs((story.day - day).days)))
    return good[:SHOWN], "" if good else "not about" if known else "not in English" if foreign else "no story"


_chosen = Remembered(1000, 24)


def _answer(place: str, day: date, items: list[Story], why: str = "", unfinished: bool = False) -> dict:
    return {"available": bool(items), "place": place, "source": "GDELT", "source_url": "https://www.gdeltproject.org/", "unfinished": unfinished, **({} if items else {"why": why}),
            "items": [{"kind": "News", "title": story.title, "outlet": (urllib.parse.urlsplit(story.url).hostname or "").removeprefix("www."), "day": story.day.isoformat(), "url": story.url,
                       "translated_from": None if story.language == "English" else story.language, "summary": story.summary} for story in items]}


def find_news(name: str, within: str | None, day: date) -> dict:
    place = place_of(name, within)
    articles, why = None, None
    with ThreadPoolExecutor(1) as helper:                       # both sources at the same time
        files = helper.submit(_listed.get, (name, within, day), lambda: _from_files(place, day))
        articles, why = _search(name, day)
        listed = files.result()["stories"]
    unfinished = why == "asking"

    def look() -> dict:
        items, reason = choose(place, day, _from_search(articles or []) + listed)
        if not items and why:
            reason = "busy" if unfinished else why
        return _answer(name, day, items, reason, unfinished)
    return _chosen.get((name, within, day, unfinished, len(listed)), look)


@router.get("/day/{day}/news", tags=["One day"])
def news(day: Annotated[date, Path()], place: Annotated[str, Query(min_length=2, max_length=80)],
         within: Annotated[str | None, Query(min_length=2, max_length=80)] = None) -> dict:
    """News stories about fires in the place, from the day before until five days after.

    ``within`` is a larger place around it, such as the country of a state. It is asked
    when no story is about the place itself, and ``place`` in the answer says which one it was.

    ``unfinished`` is true while a source has not answered yet. It is asked again in the background,
    so the same question a little later may bring more.

    ``translated_from`` is the language of a headline that was translated. When there are no
    stories, ``why`` says what happened: "no story" when the archive has none, "not about" when it has
    some, but none is about fire in this place, "not in English" when no headline could be translated,
    "too old" before the archive begins, and "busy", "slow", "unclear" or "down" when it gave no answer.
    """
    if not FIRST_FILE <= day <= date.today():
        return {"available": False, "items": [], "unfinished": False, "why": "too old" if day < FIRST_FILE else "no story"}
    result = find_news(place, within, day)
    if result["available"] or result["unfinished"] or not within or within == place:
        return result
    wider = find_news(within, None, day)
    if wider["available"]:
        return wider
    return {**result, "unfinished": wider["unfinished"], "why": wider["why"] if wider["why"] in NO_ANSWER else result["why"]}
