"""The web API under /api/v1. Every address is listed on /docs."""
from fastapi import APIRouter

from fireatlas.routes import analysis, downloads, maps, state

router = APIRouter()
for part in (state, analysis, maps, downloads):
    router.include_router(part.router)
