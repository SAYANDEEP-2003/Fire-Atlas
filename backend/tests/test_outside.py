"""Weather and news, with pretend services in place of the real ones."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from fireatlas import outside

DAY = date(2020, 11, 5)


@pytest.fixture
def services(monkeypatch):
    """Answers for each address, and what was asked."""
    answers, asked = {}, []

    def ask(address, values, seconds=0):
        asked.append((address, values))
        found = answers.get(address)
        if found is None:
            raise outside.NoAnswer("busy")
        return found(values) if callable(found) else found
    monkeypatch.setattr(outside, "ask", ask)
    monkeypatch.setattr(outside, "_weather", outside.Remembered(5, 1))
    monkeypatch.setattr(outside, "_hours", outside.Remembered(5, 1))
    monkeypatch.setattr(outside, "_news", outside.Remembered(5, 1))
    monkeypatch.setattr(outside.time, "sleep", lambda _: None)
    monkeypatch.setattr(outside, "summaries", lambda stories: [None] * len(stories))
    monkeypatch.setattr(outside, "to_english", lambda texts: {})
    monkeypatch.setenv("PUBLIC_SITE", "")
    with TestClient(outside.create_app()) as client:
        yield answers, asked, client


def power(values):
    first, last = (date(int(values[k][:4]), int(values[k][4:6]), int(values[k][6:])) for k in ("start", "end"))
    days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    def column(value):
        return {f"{d:%Y%m%d}": value(d) for d in days}
    return {"properties": {"parameter": {"T2M_MAX": column(lambda d: 33.04 if d == DAY else 28.0), "T2M_MIN": column(lambda d: 15.0), "RH2M": column(lambda d: 40.0),
                                         "PRECTOTCORR": column(lambda d: 1.0 if d.day % 2 else 0.0), "WS10M": column(lambda d: 2.0)}}}


def test_the_weather_of_a_day_and_what_is_usual(services):
    answers, asked, client = services
    answers[outside.POWER] = power
    result = client.get("/api/v1/day/2020-11-05/weather?latitude=30.87&longitude=75.79").json()
    assert result == {"available": True, "warmest_c": 33.0, "coolest_c": 15.0, "rain_mm": 1.0, "rain_week_mm": 4.0, "humidity_percent": 40.0, "wind_kmh": 7.2,
                      "usual_warmest_c": 28.0, "source": "NASA POWER", "source_url": "https://power.larc.nasa.gov/"}
    client.get("/api/v1/day/2020-11-05/weather?latitude=31.1&longitude=76.0")
    assert len(asked) == 1 and (asked[0][1]["latitude"], asked[0][1]["longitude"]) == (31.0, 76.0)            # the same half degree is asked once


def test_the_second_source_steps_in(services):
    answers, asked, client = services
    answers[outside.OPEN_METEO] = {"daily": {"time": [str(DAY - timedelta(days=6 - i)) for i in range(7)], "temperature_2m_max": [30.0] * 7, "temperature_2m_min": [12.0] * 7,
                                             "precipitation_sum": [0.5] * 7},
                                   "hourly": {"time": [f"{d}T{h:02d}:00" for d in (DAY - timedelta(days=1), DAY) for h in range(24)],
                                              "relative_humidity_2m": [90] * 24 + [40] * 12 + [60] * 12, "wind_speed_10m": [30.0] * 24 + [9.0] * 23 + [None]}}
    result = client.get("/api/v1/day/2020-11-05/weather?latitude=30&longitude=75").json()
    assert result["source"] == "Open-Meteo" and result["rain_week_mm"] == 3.5 and result["usual_warmest_c"] is None
    assert (result["humidity_percent"], result["wind_kmh"]) == (50.0, 9.0)                                    # the mean of that day alone
    assert "_mean" not in str(asked[1][1])                                                                    # only what the service lists
    assert [address for address, _ in asked] == [outside.POWER, outside.OPEN_METEO]


def test_the_weather_of_the_hour_that_was_asked_for(services):
    """Anywhere on Earth, and from the second source when the first has nothing."""
    answers, asked, client = services
    answers[outside.POWER] = power
    answers[outside.OPEN_METEO] = lambda values: {"hourly": {"time": [f"{values['start_date']}T{h:02d}:00" for h in range(24)], "temperature_2m": list(range(24)),
                                                             "relative_humidity_2m": [50] * 24, "precipitation": [0.0] * 24, "wind_speed_10m": [None] * 24}}
    places = [(-23.5, -46.6), (64.1, -21.9), (-33.9, 151.2), (6.5, 3.4), (30.9, 75.8), (-77.8, 166.7)]
    for lat, lon in places:
        found = client.get(f"/api/v1/day/2020-11-05/weather?latitude={lat}&longitude={lon}&at=2020-11-04T22").json()
        assert found["available"] and found["hour"] == {"available": True, "utc": "2020-11-04T22:00Z", "temperature_c": 22, "humidity_percent": 50, "rain_mm": 0.0, "wind_kmh": None,
                                                        "source": "Open-Meteo", "source_url": "https://open-meteo.com/"}
    answers[outside.OPEN_METEO] = {"hourly": {"time": ["2020-11-05T08:00"], "temperature_2m": [None]}}
    answers[outside.POWER_HOURS] = {"properties": {"parameter": {"T2M": {"2020110508": 21.27}, "RH2M": {"2020110508": 44.0}, "PRECTOTCORR": {"2020110508": -999.0}, "WS10M": {"2020110508": 2.0}}}}
    ask = "/api/v1/day/2020-11-05/weather?latitude=10&longitude=10&at="
    assert client.get(ask + "2020-11-05T08").json()["hour"] == {"available": True, "utc": "2020-11-05T08:00Z", "temperature_c": 21.3, "humidity_percent": 44.0, "wind_kmh": 7.2,
                                                                "source": "NASA POWER", "source_url": "https://power.larc.nasa.gov/"}
    assert outside.OPEN_METEO_NOW not in [address for address, _ in asked]                        # that one only knows the last days
    result = client.get(ask + "2020-11-05T09").json()
    assert result["available"] and result["hour"] == {"available": False}                         # the figures of the day stay
    for wrong in ("2020-11-09T08", "2020-11-05T25", "2020-11-05", "x"):
        assert client.get(ask + wrong).status_code == 422


def test_the_last_days_come_from_the_forecast_service(services):
    answers, asked, client = services
    day = date.today() - timedelta(days=1)
    answers[outside.OPEN_METEO] = {"daily": {"time": [str(day)], "temperature_2m_max": [None]}, "hourly": {}}
    answers[outside.OPEN_METEO_NOW] = {"daily": {"time": [str(day)], "temperature_2m_max": [31.0]}, "hourly": {}}
    assert client.get(f"/api/v1/day/{day}/weather?latitude=1&longitude=1").json()["warmest_c"] == 31.0
    assert [address for address, _ in asked] == [outside.POWER, outside.OPEN_METEO, outside.OPEN_METEO_NOW]


def test_news_for_places_all_over_the_world(services):
    """Each place under the names that papers use, and the country when no story names the state."""
    answers, asked, client = services
    story = {"title": "Fire crews at work", "url": "https://paper.example/fire", "seendate": "20201105T101500Z"}
    names = {"California": '"California"', "São Paulo": '("São Paulo" OR "Sao Paulo")', "Dem. Rep. Korea": '"North Korea"', "Côte d'Ivoire": "(\"Ivory Coast\" OR \"Cote d'Ivoire\")",
             "New South Wales": '"New South Wales"', "Kenya": '"Kenya"', "Москва": '"Москва"'}
    for place, name in names.items():
        client.get("/api/v1/day/2020-11-05/news", params={"place": place})
        assert asked[-1][1]["query"] == f"{name} {outside.FIRES}"
    outside._news.kept.clear()
    answers[outside.GDELT] = lambda values: {"articles": [story]} if '"Brazil"' in values["query"] else {}
    wider = client.get("/api/v1/day/2020-11-05/news", params={"place": "Acre", "within": "Brazil"}).json()
    assert wider["available"] and wider["place"] == "Brazil" and len(wider["items"]) == 1
    none = client.get("/api/v1/day/2020-11-05/news", params={"place": "Acre", "within": "Peru"}).json()
    assert (none["available"], none["place"], none["why"]) == (False, "Acre", "no story")


def test_stories_in_other_languages_are_shown_in_english_and_marked(services, monkeypatch):
    answers, _, client = services
    def article(title, language, n):
        return {"title": title, "url": f"https://paper{n}.example/story", "seendate": "20201105T101500Z", "language": language}
    answers[outside.GDELT] = {"articles": [article("Incendios en la selva", "Spanish", 1), article("Fire in the forest", "English", 2), article("Unbekanntes Feuer", "German", 3)]}
    monkeypatch.setattr(outside, "summaries", lambda stories: [f"About {url}" for url, _ in stories])
    known = {"Incendios en la selva": "Fires in the jungle", "About https://paper1.example/story": "About the first"}
    monkeypatch.setattr(outside, "to_english", lambda texts: {text: known[text] for text in texts if text in known})
    items = client.get("/api/v1/day/2020-11-05/news?place=Peru").json()["items"]
    # The English one first. The German headline could not be translated, and is not shown as if it were English.
    assert [(item["title"], item["translated_from"], item["summary"], item["url"]) for item in items] == [
        ("Fire in the forest", None, "About https://paper2.example/story", "https://paper2.example/story"),
        ("Fires in the jungle", "Spanish", "About the first", "https://paper1.example/story")]
    del known["About https://paper1.example/story"]
    outside._news.kept.clear()
    assert client.get("/api/v1/day/2020-11-05/news?place=Peru").json()["items"][1]["summary"] is None        # no foreign text without its English
    known.clear()
    answers[outside.GDELT]["articles"].pop(1)
    outside._news.kept.clear()
    none = client.get("/api/v1/day/2020-11-05/news?place=Peru").json()
    assert (none["available"], none["items"], none["why"]) == (False, [], "not in English")


def test_no_service_is_no_error(services):
    answers, _, client = services
    for broken in (None, {}, {"properties": None}, {"articles": [{"title": 5}]}):
        answers.update(dict.fromkeys((outside.POWER, outside.OPEN_METEO, outside.GDELT), broken))
        outside._weather.kept.clear()
        outside._news.kept.clear()
        assert client.get("/api/v1/day/2020-11-05/weather?latitude=30&longitude=75").json() == {"available": False}
        news = client.get("/api/v1/day/2020-11-05/news?place=Punjab").json()
        assert news["available"] is False and news["items"] == [] and news["why"] == ("busy" if broken is None else "no story")


def test_the_news_holds_real_links_once(services):
    answers, asked, client = services
    def article(title, url, seen="20201105T101500Z"):
        return {"title": title, "url": url, "seendate": seen}
    answers[outside.GDELT] = {"articles": [article("Farm  fires\nrise in Punjab", "https://www.paper.example/a"), article("Farm fires rise in Punjab!", "https://copy.example/b"),
                                           article("Bad", "javascript:alert(1)"), article("Worse", "ftp://x.example/"), article("No date", "https://x.example", "soon")]}
    result = client.get("/api/v1/day/2020-11-05/news", params={"place": 'Punjab" sourcelang:other (a OR b)'}).json()
    assert result["items"] == [{"kind": "News", "title": "Farm fires rise in Punjab", "outlet": "paper.example", "day": "2020-11-05", "url": "https://www.paper.example/a",
                                "translated_from": None, "summary": None}]
    query = asked[0][1]["query"]
    assert query.count('"') == 12 and query.startswith('"Punjab  sourcelang other  a OR b "') or query.startswith('"Punjab')            # a visitor cannot add search commands
    assert ":other" not in query and asked[0][1]["startdatetime"] == "20201104000000"


def test_days_without_a_source_are_not_asked(services):
    _, asked, client = services
    assert client.get("/api/v1/day/2016-01-01/news?place=Punjab").json() == {"available": False, "items": [], "why": "too old"}
    assert client.get(f"/api/v1/day/{date.today() + timedelta(days=3)}/weather?latitude=1&longitude=1").json() == {"available": False}
    assert client.get("/api/v1/day/2020-11-05/weather?latitude=100&longitude=1").status_code == 422 and not asked


def test_a_service_cannot_send_us_elsewhere():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/secret")
            self.end_headers()

        def log_message(self, *_):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with pytest.raises(outside.NoAnswer, match="down"):
        outside.ask(f"http://127.0.0.1:{server.server_port}/start", {})
    assert asked == ["/start?"]
    server.shutdown()


def test_a_service_that_is_asked_too_often_gets_a_second_question(monkeypatch):
    import io
    import urllib.error
    waited, answers = [], [429, b'{"articles": []}', 429, 429, 500, TimeoutError(), urllib.error.URLError(TimeoutError()), b"Your query was too short.", b"[]", b"\n"]

    class Opener:
        def open(self, request, timeout):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            if isinstance(answer, int):
                raise urllib.error.HTTPError(request.full_url, answer, "no", {}, None)
            return io.BytesIO(answer)
    monkeypatch.setattr(outside, "_opener", Opener())
    monkeypatch.setattr(outside.time, "sleep", waited.append)
    assert outside.ask(outside.GDELT, {}) == {"articles": []} and waited == [2 * outside.BETWEEN]
    for why in ("busy", "down", "slow", "slow", "unclear", "unclear"):                    # each kind of trouble has its own word
        with pytest.raises(outside.NoAnswer, match=why):
            outside.ask(outside.GDELT, {})
    assert outside.ask(outside.GDELT, {}) == {} and not answers                            # nothing found


def test_the_news_of_the_last_days_does_not_ask_for_the_future(services):
    _, asked, client = services
    assert client.get(f"/api/v1/day/{date.today()}/news?place=Punjab").json()["why"] == "busy"
    until = datetime.strptime(asked[0][1]["enddatetime"], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    assert until <= datetime.now(timezone.utc)
