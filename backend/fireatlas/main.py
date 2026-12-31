"""The Fire Atlas web app: the API and the pages on one address, for one computer or as a public website."""
from __future__ import annotations

import asyncio
import gzip
import logging
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from threading import Thread
from typing import Literal

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fireatlas import __version__
from fireatlas.areas import COUNTRY_FILE, AreaError
from fireatlas.config import get_settings
from fireatlas.database import StoreMissing, prepare, session
from fireatlas.kept import keep_fresh
from fireatlas.places import get_ready
from fireatlas.reading import close_readers
from fireatlas.routes import routes_for
from fireatlas.security import hide_secrets_in_logs, protect

log = logging.getLogger("fireatlas")
WEB = Path(__file__).parent / "web"
PAGES = Path(__file__).parent / "pages"
OWN = ["localhost", "127.0.0.1"]


@lru_cache
def packed_outlines() -> bytes:
    """The outlines of all countries, compressed once and not for every visitor."""
    return gzip.compress(COUNTRY_FILE.read_bytes())


@asynccontextmanager
async def lifespan(app: FastAPI):
    hide_secrets_in_logs()
    if not get_settings().public_site:      # the website's user may not make tables, the import does that
        with session() as db:
            prepare(db)
    Thread(target=get_ready, name="country grid", daemon=True).start()
    fresh = asyncio.create_task(keep_fresh(app))
    yield
    fresh.cancel()
    close_readers()


async def wrong_area(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 422)


async def store_problem(_: Request, error: Exception) -> JSONResponse:
    if isinstance(error, psycopg.errors.QueryCanceled):
        return JSONResponse({"detail": "That would take too long. Choose a smaller area or fewer days."}, 504)
    log.error("Store: %s", error)
    return JSONResponse({"detail": "The data store cannot be read right now. Try again in a moment."}, 503, {"Retry-After": "5"})


def create_app() -> FastAPI:
    settings = get_settings()
    hidden = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.public_site else {}
    app = FastAPI(title="Fire Atlas", version=__version__, lifespan=lifespan, description="MODIS and VIIRS fire hot spots on one scale.", **hidden)
    protect(app, settings)
    app.add_middleware(GZipMiddleware, minimum_size=2000)
    # Only our own name is answered, so that no other name can be pointed at this app.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[settings.public_site, *OWN] if settings.public_site else [*OWN, "testserver"])
    app.add_exception_handler(AreaError, wrong_area)
    for problem in (StoreMissing, psycopg.Error, PoolTimeout):
        app.add_exception_handler(problem, store_problem)
    app.include_router(routes_for(settings), prefix="/api/v1")

    @app.get("/reference/countries.geojson", include_in_schema=False)
    def country_outlines() -> Response:
        return Response(packed_outlines(), media_type="application/geo+json", headers={"Cache-Control": "max-age=86400", "Content-Encoding": "gzip"})

    @app.get("/progress", include_in_schema=False)
    def progress_page() -> FileResponse:
        return FileResponse(PAGES / "progress.html")

    @app.get("/progress.{kind}", include_in_schema=False)
    def progress_parts(kind: Literal["css", "js"]) -> FileResponse:
        return FileResponse(PAGES / f"progress.{kind}")

    if not WEB.is_dir():
        # Until the pages are built, the front door leads to the progress of the import.
        app.add_api_route("/", lambda: RedirectResponse("/progress"), include_in_schema=False)
    if WEB.is_dir():
        app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app


app = create_app()
