"""The Fire Atlas web app: the API and the pages, on one local address."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fireatlas import __version__
from fireatlas.areas import COUNTRY_FILE, AreaError
from fireatlas.database import StoreMissing, prepare, session
from fireatlas.routes import router

log = logging.getLogger("fireatlas")
WEB = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    with session() as db:
        prepare(db)
    yield


app = FastAPI(title="Fire Atlas", version=__version__, lifespan=lifespan,
              description="MODIS and VIIRS fire hot spots on one scale.")
app.add_middleware(GZipMiddleware, minimum_size=2000)
# The app is for this computer only, so other sites must not be able to reach it through the browser.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def same_site_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method != "GET" and origin and origin.split("://")[-1].split(":")[0] not in {"localhost", "127.0.0.1"}:
        return JSONResponse({"detail": "Requests from other sites are not accepted."}, 403)
    return await call_next(request)


@app.exception_handler(AreaError)
async def wrong_area(_: Request, error: AreaError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(StoreMissing)
@app.exception_handler(psycopg.Error)
async def store_problem(_: Request, error: Exception) -> JSONResponse:
    log.error("Store: %s", error)
    return JSONResponse({"detail": "The data store cannot be read right now. Try again in a moment."}, 503)


app.include_router(router, prefix="/api/v1")


@app.get("/reference/countries.geojson", include_in_schema=False)
def country_outlines():
    from fastapi.responses import FileResponse
    return FileResponse(COUNTRY_FILE, media_type="application/geo+json", headers={"Cache-Control": "max-age=86400"})


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
