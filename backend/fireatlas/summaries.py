"""The headline and the short description that a publisher gives of its own story.

News pages carry one or two sentences about themselves for search engines and link previews.
Fire Atlas shows them under the headline, shortened, with the link to the story. Nothing is made
up: a page without a description gets no summary.

Opening pages that somebody else wrote is the most dangerous thing this program does, so:

- A visitor cannot name an address. They all come from the news archive.
- The name of a page is looked up once, every address behind it has to be on the public internet, and
  the connection goes to exactly that address. The name cannot lead to this server or its network,
  not even by changing its answer in between. The same is checked again after each forwarding.
- Only ports 80 and 443, a few seconds, and the first part of an HTML page. No cookies, no scripts,
  and nothing about the visitor.
- Only plain text leaves this file.
"""
from __future__ import annotations

import http.client
import ipaddress
import logging
import re
import socket
import ssl
import threading
import time
import urllib.parse
import zlib
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

log = logging.getLogger("fireatlas")
SECONDS = 7                         # for one page with all of its forwardings
LARGEST = 400_000                   # bytes that are read of one page
FORWARDINGS = 3
SHORTEST, LONGEST = 40, 240         # characters of a summary
AT_ONCE = 3                         # pages that are opened at the same time
# Azure answers every server about itself at this address, which looks like a public one.
NEVER = {ipaddress.ip_address("168.63.129.16")}
_context = ssl.create_default_context()


class NotAllowed(ValueError):
    """An address that Fire Atlas does not open."""


def is_public(text: str) -> bool:
    """Whether an address is on the public internet. An address that hides another one inside is not."""
    try:
        address = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return False
    if address.version == 6 and (address.ipv4_mapped or address.sixtofour or address.teredo or not address.exploded.startswith(("2", "3"))):
        return False
    return address.is_global and not address.is_multicast and not address.is_reserved and address not in NEVER


def look_up(host: str, port: int) -> str:
    """The address of a name, if every address behind the name is a public one."""
    found = [entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    if not found or not all(is_public(address) for address in found):
        raise NotAllowed("not on the public internet")
    return min(found, key=lambda address: ":" in address)


def _hang_up(connection: http.client.HTTPConnection) -> None:
    """The end of the time for a page. It also ends an answer that comes one letter at a time."""
    try:
        if connection.sock:
            connection.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


class _Plain(http.client.HTTPConnection):
    """A connection to an address that was checked before, and not to whatever the name gives by now."""

    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self) -> None:
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class _Safe(_Plain):
    def connect(self) -> None:
        super().connect()
        self.sock = _context.wrap_socket(self.sock, server_hostname=self.host)


def fetch(url: str) -> tuple[bytes, str]:
    """The beginning of an HTML page and its letters' code."""
    until = time.monotonic() + SECONDS
    for _ in range(FORWARDINGS + 1):
        parts = urllib.parse.urlsplit(url)
        secure, left = parts.scheme == "https", until - time.monotonic()
        port = parts.port or (443 if secure else 80)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None or port not in {80, 443} or left <= 0:
            raise NotAllowed("not a web address that is opened")
        host = parts.hostname.encode("idna").decode()
        connection = (_Safe if secure else _Plain)(host, port, look_up(host, port), min(left, 5))
        clock = threading.Timer(left, _hang_up, [connection])
        clock.daemon = True
        clock.start()
        try:
            path = urllib.parse.quote(urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, "")), safe="/?&=%:;,+@!$'()*~-._")
            connection.request("GET", path, headers={"User-Agent": "Mozilla/5.0 (compatible; fire-atlas/1.0)", "Accept": "text/html", "Accept-Encoding": "identity"})
            answer = connection.getresponse()
            if answer.status in {301, 302, 303, 307, 308}:
                url = urllib.parse.urljoin(url, answer.getheader("Location") or "")
                continue
            kind = answer.headers
            if answer.status != 200 or kind.get_content_type() not in {"text/html", "application/xhtml+xml"} or (packing := answer.getheader("Content-Encoding", "identity").lower()) not in {"identity", "gzip", "deflate"}:
                raise NotAllowed(f"no page: {answer.status}")
            body = b""
            # Some papers pack every page, also when nobody asked for it. No more is unpacked than is read.
            unpack = zlib.decompressobj(47) if packing != "identity" else None
            while len(body) < LARGEST and time.monotonic() < until and b"</head" not in body[-70_000:]:
                if not (more := answer.read1(65_536)):
                    break
                body += unpack.decompress(more, LARGEST) if unpack else more
            return body[:LARGEST], kind.get_content_charset() or ""
        finally:
            clock.cancel()
            connection.close()
    raise NotAllowed("forwarded too often")


class _Head(HTMLParser):
    """Finds the headline, the descriptions and the name of the paper in the head of a page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: dict[str, str] = {}
        self.in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.in_title = tag == "title" and "title" not in self.found
        if tag == "meta":
            facts = dict(attrs)
            name = (facts.get("property") or facts.get("name") or "").lower()
            if name in {"og:description", "description", "twitter:description", "og:title", "twitter:title", "og:site_name"} and facts.get("content"):
                self.found.setdefault(name, facts["content"] or "")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.found["title"] = (self.found.get("title", "") + data)[:1000]

    def handle_endtag(self, tag: str) -> None:
        self.in_title = False


def _decoded(body: bytes, code: str) -> str:
    named = re.search(rb"""<meta[^>]{0,200}charset\s*=\s*["']?([\w-]{2,30})""", body[:4096], re.I)
    for name in (code, named[1].decode() if named else "", "utf-8"):
        try:
            return body.decode(name, errors="replace") if name else body.decode("utf-8")
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("latin-1")


def shorten(text: str) -> str:
    """At most ``LONGEST`` characters: whole sentences if they fit, and else whole words."""
    if len(text) <= LONGEST:
        return text
    ends = [found.end() for found in re.finditer(r"[.!?。！？](?=\s|$)|[。！？]", text[:LONGEST])]
    if ends and ends[-1] >= SHORTEST * 2:
        return text[:ends[-1]]
    cut = text[:LONGEST - 1]
    return (cut.rsplit(" ", 1)[0] if " " in cut[-40:] else cut).rstrip(" ,;:-") + "…"


def _about(text: str, title: str) -> bool:
    """Whether a description belongs to the story: a slogan of the paper has no word of the headline in it."""
    def pieces(words: str, length: int) -> set[str]:
        return {word[i:i + length] for word in re.findall(r"\w+", words.casefold()) for i in range(len(word) - length + 1)}
    length = 2 if re.search(r"[\u0e00-\u0eff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", title) else 5
    return bool(pieces(text, length) & pieces(title, length))


def _line(text: str) -> str:
    text = re.sub(r"<[^>]*>", " ", text)
    return " ".join("".join(letter if letter.isprintable() else " " for letter in text).split())


def _description(found: dict[str, str], title: str) -> str | None:
    for name in ("og:description", "description", "twitter:description"):
        text = _line(found.get(name, ""))
        if len(text) >= SHORTEST and text.casefold() != title.casefold() and _about(text, title):
            return shorten(text)
    return None


def _headline(found: dict[str, str], host: str) -> str | None:
    """The headline without the name of the paper, which many pages put behind it."""
    text = _line(found.get("og:title") or found.get("twitter:title") or found.get("title", ""))
    begin, mark, end = max((text.rpartition(mark) for mark in (" | ", " - ", " – ", " — ", " :: ")), key=lambda parts: len(parts[0]))
    paper = re.sub(r"\W", "", end).casefold()
    if mark and len(begin) >= 15 and paper and (paper in re.sub(r"\W", "", host).casefold() or paper == re.sub(r"\W", "", found.get("og:site_name", "")).casefold()):
        text = begin.strip()
    # A whole headline in Chinese, Japanese or Korean takes few signs.
    return text[:240] if len(text) >= (6 if re.search(r"[\u0e00-\u0eff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", text) else 15) else None


def _head(body: bytes, code: str) -> dict[str, str]:
    page = _Head()
    page.feed(_decoded(body, code))
    return page.found


def description_of(body: bytes, code: str, title: str) -> str | None:
    return _description(_head(body, code), title)


def story_of(url: str, title: str | None = None) -> tuple[str | None, str | None]:
    """The headline and the description of the page behind an address. A headline that is known already is kept."""
    try:
        found = _head(*fetch(url))
        title = title or _headline(found, urllib.parse.urlsplit(url).hostname or "")
        return title, _description(found, title) if title else None
    except Exception as error:      # any page may be broken in its own way, and none of them matters
        log.info("A news page gave nothing: %s", type(error).__name__)
        return title, None


def stories(addresses: list[tuple[str, str | None]]) -> list[tuple[str | None, str | None]]:
    """The headline and the description of each (address, headline if known), or None."""
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return list(pool.map(lambda story: story_of(*story), addresses))
