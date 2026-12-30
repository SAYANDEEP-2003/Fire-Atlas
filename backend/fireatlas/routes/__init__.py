"""The web API under /api/v1. On a computer of one's own, every address is listed on /docs."""
from fastapi import APIRouter

from fireatlas import chat, news, outside
from fireatlas.config import Settings
from fireatlas.routes import analysis, downloads, manage, maps, state


def routes_for(settings: Settings) -> APIRouter:
    """The addresses that only read, and on a computer of one's own also those that import or ask other services."""
    router = APIRouter()
    for part in (state, analysis, maps, downloads, *(() if settings.public_site else (manage, outside, news, chat))):
        router.include_router(part.router)
    return router
