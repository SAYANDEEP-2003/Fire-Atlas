"""Importing, demo data, the key and the optional language model. The public website does not have these addresses."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from fireatlas import jobs
from fireatlas.analysis.summary import explain
from fireatlas.areas import find_country
from fireatlas.config import get_settings
from fireatlas.key import check_key
from fireatlas.routes.common import AreaQuery, Db, Range, written_summary

router = APIRouter()


@router.get("/key", tags=["App"])
def key() -> dict:
    """Whether NASA accepts the map key. The key itself is never part of an answer."""
    return check_key()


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


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/explain", tags=["Analysis"])
def explain_selection(request: Question, db: Db, area: AreaQuery, dates: Range) -> dict:
    """Optional: a language model answers from the summary. Needs LLM_API_KEY and LLM_MODEL."""
    lines = written_summary(db, area, dates)
    answer, source = explain(lines, request.question.strip())
    return {"answer": answer, "source": source, "lines": lines}
