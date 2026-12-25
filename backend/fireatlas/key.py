"""Does NASA accept the map key in .env? Says so without ever showing the key.

    python -m fireatlas.key
"""
from __future__ import annotations

from fireatlas.config import get_settings
from fireatlas.ingest.firms import FirmsError, KeyRefused, availability


def check_key() -> dict:
    """``works`` is True, False, or None when that cannot be told."""
    key = get_settings().firms_api_key
    if not key:
        return {"configured": False, "works": None, "message":
                "No NASA key was found. Put the line FIRMS_API_KEY=your-key in the .env file of the project folder. "
                "The history works without a key."}
    try:
        newest = max(last for _, last in availability(key).values())
    except KeyRefused:
        return {"configured": True, "works": False, "message":
                "NASA did not accept the key in .env. Copy it again from NASA's e-mail, without spaces, and save the file."}
    except FirmsError as error:
        return {"configured": True, "works": None, "message": f"A key was found, but it could not be checked. {error}"}
    return {"configured": True, "works": True, "message": f"NASA accepts your key. Its newest data is from {newest:%d %B %Y}."}


if __name__ == "__main__":
    print(check_key()["message"])
