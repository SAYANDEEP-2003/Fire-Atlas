"""The news of a day, with pretend sources in place of the real ones."""
import io
import sqlite3
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from test_about import POONCH

from fireatlas import agencies, asking, news, outside, shelf

ASK = "/api/v1/day/2026-06-13/news"


def article(title, n=1, language="English", land="India", day="20260613"):
    return {"title": title, "url": f"https://www.paper{n}.example/story", "seendate": f"{day}T101500Z", "language": language, "sourcecountry": land}


def daily(*rows):
    """A daily file with one event for each (address, place)."""
    lines = ["\t".join([str(n), "20260613", *[""] * 33, "4", "Delhi, Delhi, India", "IN", "IN07", "28.6", "77.2", "-1", "4", "", "", "", "", "", "",
                        "4", place, "IN", "IN21", "20.4", "85.8", "-2", "20260613", url]) for n, (url, place) in enumerate(rows)]
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as folder:
        folder.writestr("20260613.export.CSV", "\n".join(lines) + "\n")
    return packed.getvalue()


class Sources:
    def __init__(self):
        self.search, self.files, self.pages, self.english, self.asked, self.fetched = [], {}, {}, {}, [], []
        self.agency = lambda address, values: {"events": [], "results": []}


@pytest.fixture
def sources(monkeypatch, tmp_path):
    here = Sources()

    def ask(address, values, seconds=0):
        here.asked.append(values)
        found = here.search(values) if callable(here.search) else here.search
        if found is None:
            raise asking.NoAnswer("busy")
        return {"articles": found}

    def get_file(address, seconds=0):
        here.fetched.append(address)
        found = here.files.get(address.rsplit("/", 1)[1][:8])
        if isinstance(found, str):
            raise asking.NoAnswer(found)
        return found
    monkeypatch.setattr(news, "ask", ask)
    monkeypatch.setattr(news, "get_file", get_file)
    monkeypatch.setattr(agencies, "ask", lambda address, values, seconds=0: here.agency(address, values))
    monkeypatch.setattr(agencies, "_lists", asking.Remembered(50, 1))
    monkeypatch.setattr(news, "stories", lambda wanted: [(title or here.pages.get(url, (None, None))[0], here.pages.get(url, (None, None))[1]) for url, title in wanted])
    monkeypatch.setattr(news, "to_english", lambda texts: {text: here.english[text] for text in texts if text in here.english})
    monkeypatch.setattr(news, "BETWEEN", 0)
    monkeypatch.setattr(news, "PAUSE", 0)
    monkeypatch.setattr(news, "_questions", {})
    monkeypatch.setattr(news, "_searching", ThreadPoolExecutor(1))
    monkeypatch.setattr(news, "_filed", {})
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path))
    for name in ("_days", "_listed", "_pages", "_chosen"):
        monkeypatch.setattr(news, name, asking.Remembered(50, 1))
    monkeypatch.setenv("PUBLIC_SITE", "")
    with TestClient(outside.create_app()) as client:
        here.get = lambda place="Odisha", within="India", ask=ASK: client.get(ask, params={"place": place, **({"within": within} if within else {})}).json()
        yield here
        # A question that still goes on by itself would ask the pretend sources of the next test.
        monkeypatch.setattr(news, "TRIES", 0)
        for question in list(news._questions.values()):
            question.over.wait(10)


def test_the_landslide_in_poonch_is_not_shown_for_odisha(sources):
    headline, _, description = POONCH.partition(". ")
    sources.search = [article(headline)]
    sources.pages["https://www.paper1.example/story"] = (headline, description)
    answer = sources.get()
    assert (answer["available"], answer["items"], answer["why"], answer["place"], answer["unfinished"]) == (False, [], "not about", "Odisha", False)
    assert '"Orissa"' in sources.asked[0]["query"] and len(sources.asked) == 1


def test_large_fires_come_first_and_another_place_is_never_shown(sources):
    sources.search = [article("Fire kills 12 in Cuttack hospital", 1), article("Troops open fire in Odisha", 2), article("Heat wave goes on", 3), article("Massive forest fire in Odisha", 4),
                      article("Massive forest fire in Odisha!", 5), article("Fire guts market in Cuttack", 6), article("Forest fire breaks out in Odisha", 7), article("Odisha minister visits massive forest fire", 8)]
    sources.pages["https://www.paper7.example/story"] = (None, "The fire has burned 400 hectares near Koraput, officials said.")
    answer = sources.get()
    assert [item["title"] for item in answer["items"]] == ["Massive forest fire in Odisha", "Forest fire breaks out in Odisha", "Fire kills 12 in Cuttack hospital"]
    assert answer["place"] == "Odisha" and answer["items"][0]["outlet"] == "paper4.example" and answer["items"][0]["day"] == "2026-06-13" and answer["items"][0]["kind"] == "News"
    empty = sources.get("Kerala")
    assert (empty["available"], empty["items"], empty["why"], empty["place"], empty["unfinished"]) == (False, [], "not about", "Kerala", False)
    assert len(sources.get("India", None)["items"]) == 3
    assert len({str(values) for values in sources.asked}) == len(sources.asked)                       # no question twice


def test_six_stories_that_were_shown_for_india_in_april_2016(sources):
    """What the page really showed: only the fire in Bihar, in which ten people died, belongs there."""
    shown = {"https://www.dailyrecord.co.uk/news/firefighters-extinguish-south-lanarkshire-wildfire": "Firefighters extinguish South Lanarkshire wildfire",
             "http://www.newsnow.in/news/sunlight-colony-fire-incident-delhi-police-quizzes-woman": None, "http://www.mangalorean.com/10-burnt-alive-bihar-fire-incident/": None,
             "http://www.unionleader.com/hassan-visits-190-acre-stoddard-brush-fire": None,
             "http://www.bordermail.com.au/story/victoria-bushfires-bushfire-under-control-after-threatening-communities-in-south-west/": None,
             "http://www.deccanchronicle.com/digvijay-singh-to-karnataka-mlas-stay-in-your-constituency-fight-drought": "Digvijay Singh to Karnataka MLAs: Stay in your constituency, fight drought"}
    sources.files["20160421"] = daily(*((url, "Hassan, Karnataka, India" if "hassan" in url else "India") for url in shown), ("https://a.example/uttarakhand-forest-fires-spread-to-more-hills", "Uttaranchal, India"))
    sources.pages.update({url: (title, None) for url, title in shown.items() if title})
    items = sources.get("India", None, "/api/v1/day/2016-04-21/news")["items"]
    assert [item["title"] for item in items] == ["Uttarakhand forest fires spread to more hills", "10 burnt alive bihar fire incident"]
    del sources.files["20160421"]
    assert sources.get("Kerala", ask="/api/v1/day/2016-04-21/news")["why"] in {"no story", "not about"}


def test_fires_that_space_agencies_list_stand_before_the_papers(sources):
    fire = {"id": "EONET_1", "title": "Wildfire in India 1", "geometry": [{"magnitudeValue": 5203, "magnitudeUnit": "hectare", "date": "2026-06-13T19:00:00Z", "type": "Point", "coordinates": [84.0, 21.0]}], "sources": []}
    sources.agency = lambda address, values: {"events": [fire], "results": []}
    sources.search = [article("Massive forest fire in Odisha")]
    assert [(item["kind"], item["outlet"]) for item in sources.get()["items"]] == [("Space agency", "NASA EONET"), ("News", "paper1.example")]
    assert [item["kind"] for item in sources.get("Kerala")["items"]] == []

    def silent(address, values):
        raise asking.NoAnswer("down")
    sources.agency, sources.search = silent, []
    assert sources.get("Bihar")["why"] == "down"                                                     # not known is not the same as none


def test_two_first_questions_do_not_throw_away_each_others_answers(sources, monkeypatch):
    """The slow one has seen that the file is new, and clears it only after the quick one has kept its answer."""
    seen, kept, plain = threading.Event(), threading.Event(), sqlite3.connect

    class Slow(sqlite3.Connection):
        def execute(self, text, *values):
            if threading.current_thread().name == "slow" and text.startswith(("BEGIN", "DELETE")):
                seen.set()
                kept.wait(5)
            return super().execute(text, *values)

    monkeypatch.setattr(shelf.sqlite3, "connect", lambda path, **more: plain(path, factory=Slow, **more))
    slow = threading.Thread(target=shelf.take, args=("day", "2026-06-13"), name="slow")
    slow.start()
    assert seen.wait(5)
    shelf.put("search", "Odisha", [1])
    kept.set()
    slow.join()
    assert shelf.take("search", "Odisha") == [1]


def test_answers_from_before_a_new_rule_are_thrown_away(sources, monkeypatch):
    shelf.put("day", "2026-06-13", [("https://a.example/drought-in-odisha", ["Orissa, India"])])
    assert shelf.take("day", "2026-06-13")
    monkeypatch.setattr(shelf, "RULE", shelf.RULE + 1)
    assert shelf.take("day", "2026-06-13") is None
    shelf.put("day", "2026-06-13", [1])
    assert shelf.take("day", "2026-06-13") == [1]


def test_the_daily_files_answer_when_the_search_does_not(sources):
    sources.search = None
    urls = ["https://a.example/news/forest-fire-spreads-in-similipal-123.html", "https://b.example/2026/ceasefire-in-odisha", "https://c.example/landslide-in-poonch",
            "https://d.example/massive-fire-in-odisha-factory", "https://e.example/forest-fire-in-kerala", "https://f.example/forest-fire-odisha-gone"]
    sources.files["20260613"] = daily((urls[0], "Similipal, Orissa, India"), (urls[1], "Orissa, India"), (urls[2], "Poonch, Jammu And Kashmir, India"),
                                      (urls[3], "India"), (urls[4], "Kochi, Kerala, India"), (urls[5], "Orissa, India"))
    sources.files["20260614"] = "down"
    sources.pages.update({urls[0]: ("Forest fire spreads in Similipal", "Flames were seen on the hills since Friday, the forest office said."), urls[3]: ("Massive fire in Odisha factory", "At least 15 workers died in the fire on Friday."),
                          urls[4]: ("Forest fire in Kerala", None)})
    answer = sources.get()
    assert [(item["title"], item["summary"], item["url"]) for item in answer["items"]] == [("Forest fire spreads in Similipal", "Flames were seen on the hills since Friday, the forest office said.", urls[0]),
                                                                                          ("Massive fire in Odisha factory", "At least 15 workers died in the fire on Friday.", urls[3])]     # no headline is made from an address
    assert answer["unfinished"] and answer["source"] == "GDELT" and answer["source_url"] == "https://www.gdeltproject.org/"
    assert sorted(address[-23:-15] for address in sources.fetched) == [f"202606{n}" for n in range(12, 19)]
    sources.get("Kerala")
    assert sum("20260613" in address for address in sources.fetched) == 1                              # one file serves every place


def test_a_search_without_an_answer_goes_on_by_itself(sources, monkeypatch):
    turns = iter([None, None, [article("Massive forest fire in Odisha")]])
    sources.search = lambda values: next(turns)
    monkeypatch.setattr(news, "PAUSE", .1)
    monkeypatch.setattr(news, "WAIT", .02)
    first = sources.get()
    assert (first["available"], first["unfinished"], first["why"], first["place"]) == (False, True, "busy", "Odisha")       # it is not said that there is no news
    time.sleep(.6)                                                                                    # nobody asks in between
    answer = sources.get()
    assert answer["available"] and not answer["unfinished"] and len(sources.asked) == 3
    sources.search = None
    monkeypatch.setattr(news, "PAUSE", 0)
    sources.get("Peru", None)
    time.sleep(.3)
    last = sources.get("Peru", None)
    assert (last["unfinished"], last["why"]) == (False, "busy") and len(sources.asked) == 3 + news.TRIES


def test_a_slow_search_does_not_hold_the_page(sources, monkeypatch):
    monkeypatch.setattr(news, "WAIT", .05)

    def slowly(values):
        time.sleep(.3)
        return [article("Massive forest fire in Odisha")]
    sources.search = slowly
    assert sources.get()["unfinished"] and sources.get()["unfinished"]
    time.sleep(.4)
    assert sources.get()["available"] and len(sources.asked) == 1
    monkeypatch.setattr(news, "QUEUE", 0)
    assert sources.get("Peru", None)["unfinished"] and len(sources.asked) == 1                          # a visitor cannot fill the queue without end


def test_stories_in_other_languages_are_judged_and_shown_in_english(sources):
    sources.search = [article("Incendios forestales en el Perú", 1, "Spanish", "Peru"), article("Unbekanntes Feuer", 2, "German"), article("Elecciones en Perú", 3, "Spanish")]
    sources.pages["https://www.paper1.example/story"] = (None, "Los incendios siguen")
    sources.english = {"Incendios forestales en el Perú": "Massive forest fires in Peru", "Elecciones en Perú": "Elections in Peru", "Los incendios siguen": "The fires go on"}
    items = sources.get("Peru", None)["items"]
    assert [(item["title"], item["translated_from"], item["summary"]) for item in items] == [("Massive forest fires in Peru", "Spanish", "The fires go on")]
    sources.english = {}
    news._chosen.kept.clear()
    assert sources.get("Peru", None)["why"] == "not in English"


def test_only_real_links_and_no_commands_of_a_visitor(sources):
    sources.search = [{**article("Massive forest fire in Odisha"), "url": url} for url in ("javascript:alert(1)", "ftp://x.example/", "https://", "https://x.example/" + "a" * 500)] + [{"title": 5}, {**article("Forest fire"), "seendate": "soon"}]
    assert sources.get()["why"] == "no story"
    sources.get('Odisha" sourcelang:other (a OR b)', None)
    query = sources.asked[-1]["query"]
    assert ":" not in query and query.startswith('("Odisha  sourcelang other  a OR b" OR ') and sources.asked[0]["startdatetime"] == "20260612000000"


def test_days_before_the_archive_and_the_last_days(sources):
    old = sources.get(ask="/api/v1/day/2013-03-31/news")
    assert (old["available"], old["items"], old["unfinished"], old["why"]) == (False, [], False, "too old") and not sources.asked
    assert sources.get(ask="/api/v1/day/1999-03-31/news") == {"available": False, "items": [], "unfinished": False, "why": "too old"}
    assert sources.get(ask=f"/api/v1/day/{date.today() + timedelta(days=2)}/news")["why"] == "no story" and not sources.asked
    sources.get(ask="/api/v1/day/2015-06-13/news")
    assert not sources.asked and len(sources.fetched) == 7                                            # the search begins in 2017, the files in 2013
    sources.fetched.clear()
    sources.get(ask=f"/api/v1/day/{date.today()}/news")
    assert len(sources.fetched) <= 1 and sources.asked[0]["enddatetime"][:8] <= f"{date.today() + timedelta(days=1):%Y%m%d}"


def test_a_broken_file_is_no_error(sources):
    sources.files = {"20260612": b"not a zip", "20260613": daily(("https://a.example/forest-fire-odisha", "Odd"))[:80]}
    sources.search = None
    assert sources.get()["available"] is False


def test_what_was_read_once_is_kept_over_a_restart(sources, monkeypatch):
    sources.search = [article("Massive forest fire in Odisha")]
    sources.files["20260613"] = daily(("https://b.example/forest-fire-in-odisha-hills-grows.html", "Orissa, India"))
    assert len(sources.get()["items"]) == 2
    asked, fetched = len(sources.asked), len(sources.fetched)
    for name in ("_days", "_listed", "_chosen", "_pages"):
        monkeypatch.setattr(news, name, asking.Remembered(50, 1))
    monkeypatch.setattr(news, "_questions", {})
    assert len(sources.get()["items"]) == 2 and len(sources.asked) == asked
    assert not any("20260613" in address for address in sources.fetched[fetched:])


def test_a_page_that_cannot_be_read_does_not_hide_its_story(sources):
    sources.search = []
    sources.files["20260613"] = daily(("https://b.example/india/forest-fire-spreads-in-odisha-hills-20260613.html", "Orissa, India"), ("https://c.example/odisha/fire", "Orissa, India"))
    items = sources.get()["items"]
    assert [(item["title"], item["from_address"], item["outlet"]) for item in items] == [("Forest fire spreads in odisha hills", True, "b.example")]


def test_a_slow_file_does_not_hold_the_page(sources, monkeypatch):
    slow = news.get_file

    def get_file(address, seconds=0):
        time.sleep(.1)
        return slow(address)
    monkeypatch.setattr(news, "get_file", get_file)
    monkeypatch.setattr(news, "FILES_WAIT", .05)
    sources.files["20260613"] = daily(("https://b.example/forest-fire-spreads-in-odisha-hills", "Orissa, India"))
    first = sources.get()
    assert first["unfinished"] and first["why"] == "busy"
    time.sleep(1.2)
    assert sources.get()["available"] and not sources.get()["unfinished"]


def test_six_stories_that_were_shown_for_india_in_march_2026(sources):
    """Restaurants that cook with wood, two small fires, protests and money are no large fires. The fire in East Siang is one."""
    titles = ["Wood fires are replacing gas stoves in Indian restaurants due to the LPG crisis. But how conducive is it?", "2 forest fire incidents reported in Pune hills; authorities suspect man-made fire in Bopdev",
              "Maharashtra Environment Crisis | SGNP Forest Fire, Thane Metro Tree Cutting & Tadoba Protest", "Govt released Rs 4,237 crore to curb stubble burning; Punjab, Haryana record over 90% drop in farm fires", "Govt Funds Cut Stubble Burning 90 % in Punjab , Haryana",
              "IAF drops 1.62 lakh litres of water to douse forest fire in East Siang district of Arunachal Pradesh"]
    sources.search = [article(title, n + 1) for n, title in enumerate(titles)]
    assert [item["title"] for item in sources.get("India", None)["items"]] == titles[5:]


@pytest.mark.parametrize(("address", "words"), [
    ("iaf-drops-1-62-lakh-litres-of-water-to-douse-forest-fire/articleshow/129481.cms", "Iaf drops litres of water to douse forest fire"),
    ("iaf-drops-1-2l-litres-of-water-to-douse-forest-fire", "Iaf drops litres of water to douse forest fire"),
    ("iaf-drops-1-litres-of-water-to-douse-forest-fire", "Iaf drops litres of water to douse forest fire"),
    ("forest-fire-kills-12-in-odisha-village-123456", "Forest fire kills 12 in odisha village")])
def test_a_number_that_an_address_broke_is_left_out(address, words):
    assert news._spelled(f"https://paper.example/india/{address}") == words
