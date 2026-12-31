"""News about large fires in one place on one day, from anywhere on Earth.

Fires that space agencies reported come first (see ``agencies``). The stories of newspapers come from two sources that both belong to
the GDELT Project, which reads papers all over the world. Its data may be used freely if it is named and linked. Neither needs a key.

- The search finds stories in 65 languages through their English translations, since 2017. It takes one
  question every few seconds and does not answer every time. So a question goes on by itself in the
  background, and the page asks again until it is answered.
- The daily files list the events of a day with the place and the address of the story, since April 2013.
  They are plain files, so they answer when the search does not. A story is found by the words in
  its address and by its place, and its headline is read from the page itself.

A story is shown only if its headline and its publisher's own short description speak of a large fire on the land, or of a fire
that killed many people, and if that fire is in the place (see ``about``). What is in another language is translated (see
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
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as NotYet
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Path, Query

from fireatlas import agencies, shelf
from fireatlas.about import Place, large_fire_in, may_be_large, news_names, place_of
from fireatlas.asking import NoAnswer, Remembered, ask, get_file
from fireatlas.summaries import stories
from fireatlas.translate import to_english

log = logging.getLogger("fireatlas")
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
FILES = "https://data.gdeltproject.org/events/"
FIRST_SEARCH, FIRST_FILE = date(2017, 1, 1), date(2013, 4, 1)
FIRES = '(wildfire OR wildfires OR "forest fire" OR "forest fires" OR bushfire OR "crop fire" OR "stubble burning" OR "farm fires" OR "landfill fire" OR "killed in fire" OR "fire kills")'
BEFORE, AFTER = 1, 5                # days around the day from which stories are taken
BETWEEN = 6                         # seconds between two questions to the search, which asks for at least five
PATIENCE = 45                       # seconds for one answer of the search, which is often slow
WAIT = 6                            # seconds that a visitor waits for the search before the page gets what there is
TRIES, PAUSE = 8, 15                # how often a question is asked that gets no answer, and the seconds after the first try, which grow with each
QUEUE = 12                          # questions that may wait for their turn
FILES_WAIT = 6                      # seconds that a visitor waits for the daily files before the page gets what there is
FILES_QUEUE = 45                    # days that may wait to be read
SETTLED = timedelta(days=30)        # the archives do not add to a day that is longer ago
LANDS = {"au": "Australia", "bd": "Bangladesh", "br": "Brazil", "ca": "Canada", "cl": "Chile", "cn": "China", "de": "Germany", "es": "Spain", "fr": "France", "gr": "Greece", "ie": "Ireland", "in": "India",
         "it": "Italy", "jp": "Japan", "ke": "Kenya", "lk": "Sri Lanka", "mx": "Mexico", "my": "Malaysia", "ng": "Nigeria", "np": "Nepal", "nz": "New Zealand", "ph": "Philippines", "pk": "Pakistan",
         "pt": "Portugal", "sg": "Singapore", "uk": "United Kingdom", "za": "South Africa"}       # where a paper is from, by the end of its address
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
    from_address: bool = False      # the page could not be read, so the words of its address stand in for the headline


# --- The search ---

class _Question:
    """A question that is on its way to the search. It is asked again by itself until there is an answer."""

    def __init__(self) -> None:
        self.asked, self.tries, self.over = time.monotonic(), 0, threading.Event()
        self.found: list | None = None
        self.why: str | None = None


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


def _work(question: _Question, key: tuple, names: str) -> None:
    place, day = key
    question.tries += 1
    try:
        question.found, question.why = _ask_search(names, day), None
        if question.found and datetime.now(timezone.utc).date() - day > SETTLED:
            shelf.put("search", f"{place} {day}", question.found)
    except NoAnswer as error:
        question.why = error.why
        if question.tries < TRIES:
            again = threading.Timer(PAUSE * question.tries, lambda: _searching.submit(_work, question, key, names))
            again.daemon = True
            again.start()
            return
    question.over.set()


def _search(place: str, day: date) -> tuple[list | None, str | None]:
    """The stories that the search has, or why there are none yet: "asking" while there is hope, and else the reason."""
    if day < FIRST_SEARCH:
        return [], None
    names = [f'"{name}"' for name in news_names(place)]
    key, query, now = (place, day), names[0] if len(names) == 1 else f"({' OR '.join(names)})", time.monotonic()
    with _lock:
        for old in [old for old, question in _questions.items() if question.over.is_set() and now - question.asked > 900]:
            del _questions[old]
        while len(_questions) > 300 and next(iter(_questions.values())).over.is_set():
            del _questions[next(iter(_questions))]
        question = _questions.get(key)
        if question is None:
            if (kept := shelf.take("search", f"{place} {day}")) is not None:
                return kept, None
            if sum(not other.over.is_set() for other in _questions.values()) >= QUEUE:
                return None, "asking"
            question = _questions[key] = _Question()
            _searching.submit(_work, question, key, query)
    # The first answer is worth a moment. A question that failed once goes on without the visitor.
    question.over.wait(WAIT if question.tries <= 1 else 0.1)
    return (question.found, None if question.found is not None else question.why) if question.over.is_set() else (None, "asking")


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

_days, _listed = Remembered(150, 24 * 30), Remembered(300, 1)
_filing, _filed, _line = ThreadPoolExecutor(1), {}, threading.Lock()      # one file at a time, because the server is small
_FIRE = re.compile(rb"fire|blaze|burn|inferno|flames|charred", re.I)


def _words(url: str) -> str:
    """The words in an address, as in /news/forest-fire-in-odisha-123.html."""
    return " ".join(re.findall(r"[A-Za-z]{2,}", urllib.parse.unquote(urllib.parse.urlsplit(url).path)))


def _read_day(day: date) -> dict:
    """The stories of one day that may be about a large fire by the words of their address, each with the places of its events."""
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
                    if text not in found and (len(found) >= MOST or not may_be_large(_words(text))):
                        continue
                    # A place is a kind from 1 to 5 and then its name, such as "Cuttack, Orissa, India".
                    cells = line.decode("utf-8", "replace").split("\t")
                    found.setdefault(text, set()).update(name for kind, name in zip(cells[30:-1], cells[31:], strict=False) if kind in {"1", "2", "3", "4", "5"} and re.search(r"[A-Za-z]{3}", name))
    except (zipfile.BadZipFile, OSError, EOFError, IndexError, ValueError) as error:
        log.warning("A daily file could not be read: %s", type(error).__name__)
        raise NoAnswer("unclear") from error
    return {"available": True, "stories": [(url, tuple(sorted(places))) for url, places in found.items()]}


def _day_of(moment: date) -> dict:
    """One day from the shelf, or from its file, which then goes on the shelf."""
    if (kept := shelf.take("day", str(moment))) is not None:
        return {"available": True, "stories": [(url, tuple(places)) for url, places in kept]}
    found = _read_day(moment)
    if found["available"]:
        shelf.put("day", str(moment), found["stories"])
    return found


def _wait_for(moment: date, until: float) -> dict:
    """The stories of a day. While its file is still on the way, the reason is "asking"."""
    with _line:
        reading = _filed.get(moment)
        if reading is None:
            if len(_filed) >= FILES_QUEUE:
                raise NoAnswer("asking")
            reading = _filed[moment] = _filing.submit(_days.get, moment, lambda: _day_of(moment))
    try:
        found = reading.result(max(0.01, until - time.monotonic()))
    except NotYet:
        raise NoAnswer("asking") from None
    except NoAnswer:
        with _line:
            _filed.pop(moment, None)
        raise
    with _line:
        _filed.pop(moment, None)
    return found


def _from_files(place: Place, day: date) -> dict:
    found, missing, until = [], None, time.monotonic() + FILES_WAIT
    # The day itself comes first, so that a page which does not wait has the nearest stories.
    for back in sorted(range(-BEFORE, AFTER + 1), key=lambda back: (abs(back), -back)):
        moment = day + timedelta(days=back)
        if not FIRST_FILE <= moment < datetime.now(timezone.utc).date():
            continue
        try:
            rows = _days.kept[moment][1]["stories"] if moment in _days.kept else _wait_for(moment, until)["stories"]
        except NoAnswer as error:
            missing = "asking" if "asking" in (error.why, missing) else error.why
            continue
        for url, places in rows:
            near = place.near(places)
            if near is not None or place.named_in(_words(url).title()):
                found.append(Story(url, moment, land=LANDS.get((urllib.parse.urlsplit(url).hostname or "").rsplit(".", 1)[-1], ""), near=near or ()))
    return {"available": bool(found) and not missing, "why": "busy" if missing == "asking" else missing, "stories": found}


def _spelled(url: str) -> str | None:
    """The words of an address, when they read like a headline: /news/forest-fire-in-odisha-123.html."""
    parts = [re.sub(r"\.(?:html?|php|aspx?|cms|ece|amp)$", "", part) for part in urllib.parse.unquote(urllib.parse.urlsplit(url).path).split("/")]
    # "1.62 lakh litres" is 1-62-lakh-litres in an address, and nobody can tell what stood between them: such a number is left out.
    parts = [re.sub(r"(?<![^-_+ ])\d+(?:[-_+ ]+\d+[a-z]?)+(?:[-_+ ]+(?:lakh|crore|million|thousand|k|l))?(?![^-_+ ])", "", part) for part in parts]
    words = max(([word for word in re.split(r"[-_+ ]+", part) if re.fullmatch(r"[A-Za-z']+|\d{1,3}", word)] for part in parts), key=len, default=[])
    words = [word for word, after in zip(words, [*words[1:], ""], strict=True) if not (word == "1" and re.fullmatch(r"lit(?:re|er)s|hectares|acres|people|homes|villages", after, re.I))]
    while words and words[-1].isdigit():
        words.pop()
    return " ".join(words)[:1].upper() + " ".join(words)[1:] if len(words) >= 5 else None


# --- Which stories are shown ---

_pages = Remembered(1500, 24)


def _open(chosen: list[Story]) -> list[Story]:
    new = [story for story in chosen if story.url not in _pages.kept]
    read = dict(zip((story.url for story in new), stories([(story.url, story.title if story.language == "English" else None) for story in new]), strict=True))
    pages = [_pages.get(story.url, lambda story=story: dict(zip(("available", "title", "summary"), (True, *read.get(story.url, (None, None))), strict=True))) for story in chosen]
    return [replace(story, title=story.title or page["title"], summary=page["summary"]) for story, page in zip(chosen, pages, strict=True)]


def choose(place: Place, day: date, candidates: list[Story]) -> tuple[list[Story], str]:
    """The stories that are about a large fire in the place, and why there are none."""
    foreign = [story for story in candidates if story.language != "English"][:3 * SHOWN]
    english = to_english([story.title for story in foreign if story.title])
    known = [story for story in candidates if story.language == "English"] + [replace(story, title=english[story.title]) for story in foreign if story.title in english]
    likely, seen = [], set()
    for story in known:
        if story.url in seen:
            continue
        seen.add(story.url)
        text = story.title or _words(story.url).title()
        if not may_be_large(text):
            continue
        # The page is opened in any case, because its description may say more than the headline.
        large, there = large_fire_in(text), place.burns_in(text, "", story.land, story.near)
        likely.append(replace(story, score=4 + large if large and there else 2 if there else 1 if large else 0))
    likely.sort(key=lambda story: (-story.score, abs((story.day - day).days)))
    good, titles, until = [], set(), time.monotonic() + READING
    for first in range(0, min(len(likely), OPENED), AT_A_TIME):
        if len(good) >= SHOWN or time.monotonic() > until:
            break
        read = _open(likely[first:min(first + AT_A_TIME, OPENED)])
        read = [story if story.title else replace(story, title=words, from_address=True) if (words := _spelled(story.url)) else story for story in read]
        in_english = to_english([story.summary for story in read if story.summary and story.language != "English"])
        for story in read:
            if story.language != "English":
                story = replace(story, summary=in_english.get(story.summary))
            same = re.sub(r"\W", "", story.title or "").casefold()
            headline = (story.title or "").title() if story.from_address else story.title or ""        # an address has no capital letters, and names are found by theirs
            if story.title and same not in titles and (large := large_fire_in(story.title, story.summary or "")) and place.burns_in(headline, story.summary or "", story.land, story.near):
                titles.add(same)
                good.append(replace(story, score=large * 2 - story.from_address))
    good.sort(key=lambda story: (-story.score, abs((story.day - day).days)))
    return good[:SHOWN], "" if good else "not about" if known else "not in English" if foreign else "no story"


_chosen = Remembered(1000, 24)


def _answer(place: str, items: list[Story], seen: list[agencies.Report], why: str = "", unfinished: bool = False) -> dict:
    none = {} if items or seen else {"why": why}
    return {"available": not none, "place": place, "source": "GDELT", "source_url": "https://www.gdeltproject.org/", "unfinished": unfinished, **none,
            "items": [{"kind": "Space agency", "title": report.title, "outlet": report.source, "day": report.day.isoformat(), "url": report.url, "translated_from": None, "summary": report.summary, "from_address": False} for report in seen]
            + [{"kind": "News", "title": story.title, "outlet": (urllib.parse.urlsplit(story.url).hostname or "").removeprefix("www."), "day": story.day.isoformat(), "url": story.url,
                "translated_from": None if story.language == "English" else story.language, "summary": story.summary, "from_address": story.from_address} for story in items]}


def find_news(name: str, within: str | None, day: date) -> dict:
    """The stories about one place and nothing else. A place without any gets none of another place."""
    place = place_of(name, within)
    if day < FIRST_FILE:
        seen, silent = agencies.reports(place, within, day)
        return _answer(name, [], seen, silent or "too old")
    with ThreadPoolExecutor(2) as helper:                       # all sources at the same time
        listed, seeing = helper.submit(_listed.get, (name, within, day), lambda: _from_files(place, day)), helper.submit(agencies.reports, place, within, day)
        articles, why = _search(name, day)
        files, (seen, silent) = listed.result(), seeing.result()
    if files["why"]:                                            # a day is still missing, so the next question looks again
        _listed.kept.pop((name, within, day), None)
    unfinished = why == "asking" or bool(files["why"])

    def look() -> dict:
        items, reason = choose(place, day, _from_search(articles or []) + files["stories"])
        if not items and (why or files["why"] or silent):
            reason = "busy" if unfinished else why or silent or reason
        return _answer(name, items, seen, reason, unfinished)
    return _chosen.get((name, within, day, unfinished, len(articles or []), len(files["stories"]), len(seen), silent), look)


@router.get("/day/{day}/news", tags=["One day"])
def news(day: Annotated[date, Path()], place: Annotated[str, Query(min_length=2, max_length=80)],
         within: Annotated[str | None, Query(min_length=2, max_length=80)] = None) -> dict:
    """Large fires in the place, from the day before until five days after: what space agencies reported, and news stories.

    ``kind`` is "Space agency" or "News". A story counts when it is about a large fire on the land, or about a fire in
    which at least ten people died.

    ``within`` is a larger place around it, such as the country of a state. It only helps to tell places of the same
    name apart: a place without news never gets the news of another one.

    ``from_address`` is true when the page of a paper could not be read, so that the words of its address stand in
    for its headline.

    ``unfinished`` is true while a source has not answered yet. It is asked again in the background,
    so the same question a little later may bring more.

    ``translated_from`` is the language of a headline that was translated. When there are no
    stories, ``why`` says what happened: "no story" when the archive has none, "not about" when it has
    some, but none is about a large fire in this place, "not in English" when no headline could be translated,
    "too old" before the archive begins, and "busy", "slow", "unclear" or "down" when it gave no answer.
    """
    if not agencies.FIRST <= day <= date.today():
        return {"available": False, "items": [], "unfinished": False, "why": "too old" if day < FIRST_FILE else "no story"}
    return find_news(place, within, day)
