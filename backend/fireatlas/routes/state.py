"""What is stored, and how far the import of the whole world is."""
from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from fireatlas import jobs
from fireatlas.areas import countries
from fireatlas.config import get_settings
from fireatlas.database import WORLD, from_day
from fireatlas.ingest import world
from fireatlas.ingest.firms import RECORDS
from fireatlas.routes.common import Db, is_synthetic
from fireatlas.states import outlines

router = APIRouter()


@router.get("/health", tags=["App"])
def health() -> dict:
    return {"status": "ok", "service": "fire-atlas"}


@router.get("/status", tags=["App"])
def status(db: Db) -> dict:
    """What is stored, and whether it is made-up demo data. On a computer of one's own, also what is set up and which import runs."""
    settings = get_settings()
    known: dict[str, dict] = {}        # days that are stored but not merged yet are left out, as on every page
    for code, source, first, last, days, early in db.execute("""SELECT code, source, min(day), max(day), count(*),
                                                                       count(*) FILTER (WHERE quality = 'near-real-time')
                                                                FROM coverage JOIN region ON region.id = region_id JOIN seen USING (region_id)
                                                                WHERE day BETWEEN first_day AND first_day + length(flags) - 1 GROUP BY 1, 2"""):
        known.setdefault(code, {})[source] = {"first": from_day(first).isoformat(), "last": from_day(last).isoformat(), "days": days,
                                              "near_real_time_days": early}
    everywhere = known.pop(WORLD, {})        # an import of the whole world counts for every country
    regions = [{"code": row["code"], "name": row["name"], "synthetic": bool(row["synthetic"]),
                "bbox": [row["west"], row["south"], row["east"], row["north"]], "sensors": {**everywhere, **known.get(row["code"], {})}}
               for row in db.execute("SELECT * FROM region WHERE code <> %s ORDER BY name", (WORLD,)).fetchall()]
    answer = {"regions": regions, "whole_world": bool(everywhere), "synthetic": is_synthetic(db), "records": RECORDS, "today": date.today().isoformat(),
              "maptiler_key": settings.maptiler_key or None}
    if settings.public_site:
        return {**answer, "public": True}
    return {**answer, "public": False, "key_configured": bool(settings.firms_api_key),
            "explain_configured": bool(settings.llm_api_key and settings.llm_model), "import": jobs.state()}


@router.get("/progress", tags=["App"])
def progress(db: Db) -> dict:
    """How far the import of the whole world is: numbers and dates."""
    return {"progress": world.progress(db)}


@router.get("/shapes", tags=["App"])
def shapes(region: Annotated[str, Query(pattern="^[A-Z0-9]{3}$")]) -> JSONResponse:
    """The outlines of a country's states or provinces."""
    states = [{"name": name, "rings": rings} for name, rings in outlines(region).items()]
    return JSONResponse({"states": states}, headers={"Cache-Control": "max-age=86400"})


@router.get("/countries", tags=["App"])
def country_names() -> list[dict]:
    return [{"code": c["code"], "name": c["name"]} for c in countries().values()]
