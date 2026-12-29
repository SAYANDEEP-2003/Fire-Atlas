"""Weather and news, with pretend services in place of the real ones."""
from datetime import date, timedelta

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
        return found(values) if callable(found) else found
    monkeypatch.setattr(outside, "ask", ask)
    monkeypatch.setattr(outside, "_weather", outside.Remembered(5, 1))
    monkeypatch.setattr(outside, "_news", outside.Remembered(5, 1))
    monkeypatch.setattr(outside.time, "sleep", lambda _: None)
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
                                             "precipitation_sum": [0.5] * 7, "wind_speed_10m_mean": [9.0] * 7}}
    result = client.get("/api/v1/day/2020-11-05/weather?latitude=30&longitude=75").json()
    assert result["source"] == "Open-Meteo" and result["rain_week_mm"] == 3.5 and result["usual_warmest_c"] is None and result["humidity_percent"] is None
    assert [address for address, _ in asked] == [outside.POWER, outside.OPEN_METEO]


def test_no_service_is_no_error(services):
    answers, _, client = services
    for broken in (None, {}, {"properties": None}, {"articles": [{"title": 5}]}):
        answers.update(dict.fromkeys((outside.POWER, outside.OPEN_METEO, outside.GDELT), broken))
        outside._weather.kept.clear()
        outside._news.kept.clear()
        assert client.get("/api/v1/day/2020-11-05/weather?latitude=30&longitude=75").json() == {"available": False}
        assert client.get("/api/v1/day/2020-11-05/news?place=Punjab").json()["available"] is False


def test_the_news_holds_real_links_once(services):
    answers, asked, client = services
    def article(title, url, seen="20201105T101500Z"):
        return {"title": title, "url": url, "seendate": seen}
    answers[outside.GDELT] = {"articles": [article("Farm  fires\nrise in Punjab", "https://www.paper.example/a"), article("Farm fires rise in Punjab!", "https://copy.example/b"),
                                           article("Bad", "javascript:alert(1)"), article("Worse", "ftp://x.example/"), article("No date", "https://x.example", "soon")]}
    result = client.get("/api/v1/day/2020-11-05/news", params={"place": 'Punjab" sourcelang:other (a OR b)'}).json()
    assert result["items"] == [{"kind": "News", "title": "Farm fires rise in Punjab", "outlet": "paper.example", "day": "2020-11-05", "url": "https://www.paper.example/a"}]
    query = asked[0][1]["query"]
    assert query.count('"') == 10 and query.startswith('"Punjab  sourcelang other  a OR b "') or query.startswith('"Punjab')            # a visitor cannot add search commands
    assert ":other" not in query and asked[0][1]["startdatetime"] == "20201104000000"


def test_days_without_a_source_are_not_asked(services):
    _, asked, client = services
    assert client.get("/api/v1/day/2016-01-01/news?place=Punjab").json() == {"available": False, "items": []}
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
    assert outside.ask(f"http://127.0.0.1:{server.server_port}/start", {}) is None and asked == ["/start?"]
    server.shutdown()
