"""The web API under /api/v1. Every address is listed on /docs."""
from fastapi import APIRouter

from fireatlas.routes import analysis, state

router = APIRouter()
for part in (state, analysis):
    router.include_router(part.router)
