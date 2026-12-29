"""What is stored, and importing more."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from fireatlas import jobs
from fireatlas.areas import countries, find_country
from fireatlas.config import get_settings
from fireatlas.database import from_day
from fireatlas.ingest.firms import RECORDS
from fireatlas.key import check_key
from fireatlas.routes.common import Db, is_synthetic

router = APIRouter()


@router.get("/health", tags=["App"])
def health() -> dict:
    return {"status": "ok", "service": "fire-atlas"}


@router.get("/status", tags=["App"])
def status(db: Db) -> dict:
    """What is stored, whether it is made-up demo data, and any import that is running."""
    regions, settings = [], get_settings()
    for row in db.execute("SELECT * FROM region ORDER BY name").fetchall():
        sensors = {r["source"]: {"first": from_day(r["first"]).isoformat(), "last": from_day(r["last"]).isoformat(),
                                 "days": r["days"], "near_real_time_days": r["nrt"]}
                   for r in db.execute("""SELECT source, min(day) AS first, max(day) AS last, count(*) AS days,
                                          count(*) FILTER (WHERE quality = 'near-real-time') AS nrt
                                          FROM coverage WHERE region_id = %s GROUP BY source""", (row["id"],))}
        regions.append({"code": row["code"], "name": row["name"], "synthetic": bool(row["synthetic"]),
                        "bbox": [row["west"], row["south"], row["east"], row["north"]], "sensors": sensors})
    return {"regions": regions, "synthetic": is_synthetic(db), "key_configured": bool(settings.firms_api_key),
            "explain_configured": bool(settings.llm_api_key and settings.llm_model), "records": RECORDS, "import": jobs.state(), "today": date.today().isoformat()}


@router.get("/key", tags=["App"])
def key() -> dict:
    """Whether NASA accepts the map key. The key itself is never part of an answer."""
    return check_key()


@router.get("/countries", tags=["App"])
def country_names() -> list[dict]:
    return [{"code": c["code"], "name": c["name"]} for c in countries().values()]


class ImportRequest(BaseModel):
    country: str = Field(min_length=2, max_length=80)
    first_year: int = Field(default=2000, ge=2000, le=2100)
    last_year: int | None = Field(default=None, ge=2000, le=2100)
    history: bool = True
    recent: bool = False
    suomi: bool = False


@router.post("/import", status_code=202, tags=["App"])
def start_import(request: ImportRequest) -> dict:
    """Download NASA data for one country in the background. History needs no key; the latest months and Suomi NPP do."""
    find_country(request.country)
    if (request.recent or request.suomi) and not get_settings().firms_api_key:
        raise HTTPException(409, "This part needs the free NASA key. Put it in the .env file as FIRMS_API_KEY.")
    if not jobs.start_import(request.country, request.first_year, request.last_year, request.history, request.recent,
                             request.suomi):
        raise HTTPException(409, "Another import is running.")
    return jobs.state()


@router.post("/import/stop", tags=["App"])
def stop_import() -> dict:
    jobs.stop()
    return jobs.state()


@router.post("/demo", status_code=202, tags=["App"])
def start_demo(db: Db) -> dict:
    """Fill an empty store with made-up data for trying the app."""
    if db.execute("SELECT 1 FROM region WHERE NOT synthetic LIMIT 1").fetchone():
        raise HTTPException(409, "Real data is stored here already, so the demo data is not added.")
    if not jobs.start_demo():
        raise HTTPException(409, "Another import is running.")
    return jobs.state()
