"""Opening news pages without letting them in: every address is checked, and only plain text comes back."""
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fireatlas import summaries

TITLE = "Farm fires rise in Punjab"
TEXT = "Farm fires in the state have doubled within a week, officials said on Thursday."


@pytest.fixture
def web(monkeypatch):
    """A small pretend internet: names, their addresses, and the pages behind the public ones."""
    names, pages, opened = {}, {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            opened.append((self.headers["Host"], self.path, dict(self.headers)))
            page = pages.get(self.headers["Host"].split(":")[0])
            page(self) if page else self.send_error(404)

        def log_message(self, *_):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    connected = []

    def look_up(host, port, **_):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in names[host]]

    def connect(address, timeout=None):
        connected.append(address)
        here = socket.socket()
        here.settimeout(timeout)
        here.connect(("127.0.0.1", server.server_port))
        return here
    monkeypatch.setattr(summaries.socket, "getaddrinfo", look_up)
    monkeypatch.setattr(summaries.socket, "create_connection", connect)
    yield names, pages, opened, connected
    server.shutdown()


def html(body, code="utf-8", kind="text/html; charset=utf-8", status=200, **headers):
    def answer(handler):
        handler.send_response(status)
        handler.send_header("Content-Type", kind)
        for name, value in headers.items():
            handler.send_header(name, value)
        handler.end_headers()
        handler.wfile.write(body.encode(code) if isinstance(body, str) else body)
    return answer


@pytest.mark.parametrize("address", [
    "127.0.0.1", "0.0.0.0", "10.20.0.4", "172.16.0.1", "192.168.1.1", "100.64.0.1", "169.254.169.254", "168.63.129.16", "224.0.0.1", "255.255.255.255", "192.0.2.1",
    "::1", "::", "fe80::1", "fc00::1", "ff02::1", "::ffff:127.0.0.1", "::ffff:8.8.8.8", "64:ff9b::7f00:1", "2002:7f00:1::1", "2001:0:4136:e378:8000:63bf:3fff:fdd2", "fe80::1%eth0", "words"])
def test_no_way_to_our_own_network(address):
    assert not summaries.is_public(address)


def test_public_addresses_are_opened():
    assert summaries.is_public("8.8.8.8") and summaries.is_public("2606:4700:4700::1111")


def test_the_summary_is_the_publishers_own(web):
    names, pages, opened, connected = web
    names["paper.example"] = ["93.184.216.34"]
    pages["paper.example"] = html(f'<html><head><meta property="og:description" content="{TEXT}"></head><body>Everything else</body></html>')
    assert summaries.stories([("http://paper.example/story?id=1&x=ü", TITLE), ("http://nowhere.example/", TITLE), ("http://nowhere.example/", None)]) == [(TITLE, TEXT), (TITLE, None), (None, None)]
    assert connected == [("93.184.216.34", 80)] and opened[0][1] == "/story?id=1&x=%C3%BC"
    assert not {"Cookie", "Referer", "Authorization", "X-Forwarded-For"} & set(opened[0][2])


def test_a_forwarding_cannot_lead_inside(web):
    names, pages, opened, connected = web
    names.update({"paper.example": ["93.184.216.34"], "www.paper.example": ["93.184.216.35"], "inside.example": ["10.20.0.4"], "azure.example": ["169.254.169.254"],
                  "both.example": ["93.184.216.34", "127.0.0.1"]})
    pages["www.paper.example"] = html(f'<meta name="description" content="{TEXT}">')
    pages["paper.example"] = html("", status=301, Location="http://www.paper.example/story")
    assert summaries.story_of("http://paper.example/", TITLE)[1] == TEXT and len(opened) == 2
    for there in ("http://inside.example/", "http://azure.example/metadata/instance", "http://both.example/", "http://paper.example:5432/", "http://paper.example:22/",
                  "file:///etc/passwd", "ftp://paper.example/", "gopher://paper.example/", "http://me@paper.example/"):
        connected.clear()
        pages["paper.example"] = html("", status=302, Location=there)
        with pytest.raises((ValueError, OSError)):
            summaries.fetch("http://paper.example/")
        assert len(connected) == 1, there                                    # the first page alone
        with pytest.raises((ValueError, OSError)):
            summaries.fetch(there)
        assert len(connected) == 1, there
    pages["paper.example"] = html("", status=302, Location="/again")
    assert summaries.story_of("http://paper.example/", TITLE)[1] is None and len(connected) == 1 + summaries.FORWARDINGS + 1


def test_large_and_slow_pages_are_left(web, monkeypatch):
    names, pages, *_ = web
    names["paper.example"] = ["93.184.216.34"]
    monkeypatch.setattr(summaries, "LARGEST", 100_000)
    pages["paper.example"] = html(b"x" * 3_000_000)
    assert len(summaries.fetch("http://paper.example/")[0]) == 100_000
    pages["paper.example"] = html(b"%PDF", kind="application/pdf")
    assert summaries.story_of("http://paper.example/", TITLE)[1] is None

    def drip(handler):
        handler.wfile.write(b"HTTP/1.0 200 OK\r\nX: ")
        for _ in range(40):
            handler.wfile.write(b"a")
            handler.wfile.flush()
            time.sleep(.1)
    monkeypatch.setattr(summaries, "SECONDS", .6)
    pages["paper.example"] = drip
    began = time.monotonic()
    assert summaries.story_of("http://paper.example/", TITLE)[1] is None and time.monotonic() - began < 2


def test_only_plain_text_that_belongs_to_the_story():
    def of(content, title=TITLE, code="", letters="utf-8", name="og:description"):
        return summaries.description_of(f'<head><meta name="{name}" content="{content}"></head>'.encode(letters), code, title)
    assert of("&lt;script&gt;alert(1)&lt;/script&gt; Farm fires\n rise\u202e again across the whole of the state") == "alert(1) Farm fires rise again across the whole of the state"
    assert of("Breaking news, sports, business and weather from around the world") is None      # a slogan of the paper
    assert of(TITLE) is None and of("Punjab fires") is None and of("") is None
    assert of("Incêndios na Amazônia aumentaram muito este ano, dizem especialistas", "Incêndios aumentam", "iso-8859-1", "iso-8859-1").startswith("Incêndios")
    assert of("北海道の森林火災は三日目に入り、消防隊が消火活動を続けていると当局が発表しました。住民は避難しています。", "北海道で森林火災").startswith("北海道")
    long = of("Farm fires rose. " + "The number of fires grew each day of the week. " * 9)
    assert 80 < len(long) <= summaries.LONGEST and long.endswith("week.")
    assert of("farmfires " * 60, "farmfires").endswith("farmfires…")


def test_the_headline_comes_without_the_name_of_the_paper():
    def headline(head, host="www.dailypaper.example"):
        return summaries._headline(summaries._head(f"<html><head>{head}</head><body><svg><title>Menu</title></svg></body>".encode(), "utf-8"), host)
    assert headline("<title>Forest fire near Cuttack | Daily Paper</title>") == "Forest fire near Cuttack"
    assert headline('<title>x</title><meta property="og:title" content="Fire &amp; smoke - in the hills"><meta property="og:site_name" content="Other">') == "Fire & smoke - in the hills"
    assert headline("<title>Home</title>") is None and headline("") is None
