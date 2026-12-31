"""What protects the public website.

PUBLIC_SITE holds the name of the website. With it, the app only reads: the addresses
that import, make demo data or ask about the key do not exist,
and neither does the list of all addresses. Without it, the app is for one computer.

- One address takes a question for the assistant. It is in the part that knows no database, and only our own pages may use it.
- Each visitor has an allowance that fills up again by itself, and big downloads use more of it.
- The pages may stand on Vercel and ask from there. Every other website cannot read or frame anything, and the browser loads nothing from places that are not listed here.
- Keys and passwords are blanked out of every line of the log, whatever wrote it.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from fireatlas.config import Settings, get_settings

# The street map, the pictures of NASA and Sentinel-2, and MapTiler's when the server has a key for them. The app's own files and answers come from its own address.
PICTURES = "https://tiles.openfreemap.org https://gibs.earthdata.nasa.gov https://tiles.maps.eox.at https://api.maptiler.com"
HEADERS = {
    "Content-Security-Policy": f"default-src 'self'; script-src 'self'; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
                               f"img-src 'self' data: blob: {PICTURES}; connect-src 'self' {PICTURES}; font-src 'self'; object-src 'none'; "
                               "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=(self), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
# Where the pages stand: on Vercel, or at another address that PAGES_ORIGIN names. It is this one address and no pattern, because anybody can open a project with a similar name there.
ON_VERCEL = "https://fire-atlas-chi.vercel.app"
LONGEST_QUESTION = 40_000          # bytes, with the facts of the page. Some alphabets need three or four for a letter
DOCS_HEADERS = {name: value for name, value in HEADERS.items() if name != "Content-Security-Policy"}


class Allowance:
    """``size`` requests at once and ``refill`` more every second, for each visitor."""

    def __init__(self, size: float = 240, refill: float = 4, visitors: int = 20_000, clock: Callable[[], float] = time.monotonic) -> None:
        self.size, self.refill, self.visitors, self.clock = size, refill, visitors, clock
        self.left: OrderedDict[str, tuple[float, float]] = OrderedDict()
        self.lock = Lock()

    def take(self, visitor: str, cost: float = 1) -> float:
        """0 when the request may go on, or else the seconds to wait."""
        with self.lock:
            now = self.clock()
            left, since = self.left.pop(visitor, (self.size, now))
            left = min(self.size, left + (now - since) * self.refill)
            allowed = left >= cost
            self.left[visitor] = (left - cost if allowed else left, now)
            while len(self.left) > self.visitors:
                self.left.popitem(last=False)
            return 0 if allowed else (cost - left) / self.refill


def visitor_of(request: Request) -> str:
    """The visitor's address. Only our own web server, on the same computer, may say it for somebody else."""
    direct = request.client.host if request.client else "unknown"
    if direct in {"127.0.0.1", "::1"}:
        direct = request.headers.get("x-forwarded-for", direct).split(",")[-1].strip()
    try:
        address = ipaddress.ip_address(direct)
    except ValueError:
        return "unknown"
    # One household or office has a whole /64 of the newer addresses, so it counts as one visitor.
    return str(ipaddress.ip_network(f"{address}/64", strict=False)) if address.version == 6 else str(address)


def cost_of(path: str, method: str = "GET") -> float:
    if not path.startswith("/api/"):
        return 0.2
    if "/reports/" in path:             # the page asks for all five files at once
        return 20 if path.endswith(("/hotspots.csv", "/summary.pdf")) else 5
    if path.endswith(("/news", "/weather")):
        return 12
    if path.endswith("/chat"):          # ``chat`` counts the questions once more
        return 20 if method == "POST" else 1
    if "/map/piece/" in path:           # a view of the globe is made of many small pieces
        return 0.5
    return 1 if path.endswith(("/health", "/progress")) else 3


class HideSecrets(logging.Filter):
    """Blank keys and passwords out of a line before anything writes it."""

    PATTERNS = (re.compile(r"(/api/(?:area|country|data_availability)/csv/)[^/\s]+"), re.compile(r"(MAP_KEY=)[^&\s]+", re.IGNORECASE),
                re.compile(r"(://[^:/\s]*:)[^@\s]+(?=@)"), re.compile(r"(password=)\S+", re.IGNORECASE))

    def clean(self, text: str) -> str:
        settings = get_settings()
        for secret in (settings.firms_api_key, settings.database_password, settings.translator_key, settings.groq_api_key):
            if secret:
                text = text.replace(secret, "[hidden]")
        for pattern in self.PATTERNS:
            text = pattern.sub(r"\1[hidden]", text)
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = self.clean(record.getMessage()), ()
        if record.exc_info:
            record.exc_text = self.clean(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        return True


def hide_secrets_in_logs() -> None:
    """For every logger of this program, the ones of libraries included."""
    hide = HideSecrets()
    for name in ("", "fireatlas", "uvicorn", "uvicorn.error", "uvicorn.access", "psycopg", "psycopg.pool"):
        logger = logging.getLogger(name)
        for holder in (logger, *logger.handlers):
            if not any(isinstance(f, HideSecrets) for f in holder.filters):
                holder.addFilter(hide)


def is_ours(origin: str, settings: Settings) -> bool:
    """Whether a request comes from our own pages, on the server itself or on Vercel."""
    return bool(origin) and origin in {ON_VERCEL, settings.pages_origin, f"https://{settings.public_site}"}


def refuse_question(request: Request, settings: Settings) -> JSONResponse | None:
    """A question to the assistant must come from our own pages and be short."""
    if not is_ours(request.headers.get("origin", ""), settings):
        return JSONResponse({"detail": "Requests from other sites are not accepted."}, 403)
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal():
            return JSONResponse({"detail": "The length of the question is missing."}, 411)
        if len(length) > 6 or int(length) > LONGEST_QUESTION:
            return JSONResponse({"detail": "That question is too long."}, 413)
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            return JSONResponse({"detail": "Questions come as JSON."}, 415)
    return None


def protect(app: FastAPI, settings: Settings, questions: re.Pattern | None = None) -> None:
    """Headers for everyone, and for the public website an allowance for each visitor and reading only.

    ``questions`` names the one address that also takes a question, in the part that knows no database.
    """
    allowance = Allowance()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        refused = None
        if settings.public_site:
            asks = questions is not None and request.method in {"POST", "OPTIONS"} and questions.fullmatch(request.url.path) is not None
            if request.method not in {"GET", "HEAD"} and not asks:
                refused = JSONResponse({"detail": "This website only answers questions."}, 405, {"Allow": "GET, HEAD"})
            elif wait := allowance.take(visitor_of(request), cost_of(request.url.path, request.method)):
                refused = JSONResponse({"detail": "Too many requests at once. Try again in a moment."}, 429, {"Retry-After": str(int(wait) + 1)})
            elif asks:
                refused = refuse_question(request, settings)
                if refused is None and request.method == "OPTIONS":      # a browser asks first whether it may send the question
                    refused = Response(status_code=204, headers={"Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type",
                                                                 "Access-Control-Max-Age": "86400"})
        else:
            origin = request.headers.get("origin")
            if request.method != "GET" and origin and origin.split("://")[-1].split(":")[0] not in {"localhost", "127.0.0.1"}:
                refused = JSONResponse({"detail": "Requests from other sites are not accepted."}, 403)
        response = refused or await call_next(request)
        for name, value in (DOCS_HEADERS if request.url.path in {"/docs", "/redoc"} else HEADERS).items():
            response.headers.setdefault(name, value)
        if settings.public_site:
            response.headers["Vary"] = ", ".join(filter(None, (response.headers.get("Vary"), "Origin")))
            origin = request.headers.get("origin", "")
            if is_ours(origin, settings):
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Expose-Headers"] = "Retry-After, X-Older, X-File-Size, Content-Disposition"
        return response
