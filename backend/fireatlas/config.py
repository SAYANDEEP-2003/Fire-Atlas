"""Settings, read from the environment or from the .env file in the project folder."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCAL_DATABASE = "postgresql://fireatlas@localhost:5432/fireatlas"


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    raw = path.read_bytes()
    # Windows PowerShell may write the file as UTF-16.
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig", errors="replace")
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def add_to_env_file(name: str, value: str, path: Path | None = None) -> None:
    """Add a line to the .env file and leave everything that is in it as it is."""
    path = path or PROJECT_ROOT / ".env"
    raw = path.read_bytes() if path.is_file() else b""
    code = "utf-16-le" if raw.startswith(b"\xff\xfe") else "utf-16-be" if raw.startswith(b"\xfe\xff") else "utf-8"
    gap = "" if not raw or raw.decode(code, errors="replace").endswith("\n") else "\n"
    with path.open("ab") as file:
        file.write(f"{gap}{name}={value}\n".encode(code))


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    database_url: str = field(default="", repr=False)
    database_password: str = field(default="", repr=False)
    firms_api_key: str = field(default="", repr=False)
    redis_url: str = field(default="", repr=False)
    public_site: str = ""          # the name of the public website; empty on a computer of one's own
    pages_origin: str = ""         # where the pages stand when it is not the project fire-atlas on Vercel, like https://example.org
    maptiler_key: str = ""         # goes to every visitor's browser, so MapTiler must limit it to this website
    translator_key: str = field(default="", repr=False)
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = ""

    @property
    def downloads(self) -> Path:
        return self.data_dir / "downloads"


def get_settings() -> Settings:
    """Read on every call, so a key added to .env works without a restart."""
    values = {**_read_env_file(PROJECT_ROOT / ".env"), **os.environ}
    address = values.get("DATABASE_URL", "")  # an address of the old Docker version begins differently and is not used
    return Settings(
        data_dir=Path(values.get("FIREATLAS_DATA_DIR") or PROJECT_ROOT / "data").resolve(),
        database_url=address if address.startswith(("postgresql://", "postgres://")) else LOCAL_DATABASE,
        database_password=values.get("DATABASE_PASSWORD", ""),
        firms_api_key=values.get("FIRMS_API_KEY", ""),
        redis_url=values.get("REDIS_URL", ""),
        public_site=values.get("PUBLIC_SITE", "").strip().lower(),
        pages_origin=values.get("PAGES_ORIGIN", "").strip().rstrip("/").lower(),
        maptiler_key=values.get("MAPTILER_KEY", "").strip(),
        translator_key=values.get("TRANSLATOR_KEY", "").strip(),
        llm_base_url=values.get("LLM_BASE_URL") or "https://api.openai.com/v1",
        llm_api_key=values.get("LLM_API_KEY", ""),
        llm_model=values.get("LLM_MODEL", ""),
    )
