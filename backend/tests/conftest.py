"""Every test gets an empty database of its own.

DATABASE_URL may name a PostgreSQL server on which new databases may be made. Without
it, the tests start a private server in a temporary folder, when PostgreSQL is
installed on this computer, and remove it afterwards.
"""
import os
import shutil
import socket
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import psycopg
import pytest

from fireatlas import demo
from fireatlas.database import connect, prepare

os.environ.setdefault("FIREATLAS_DATA_DIR", str(Path(tempfile.gettempdir()) / "fire-atlas-tests"))


def _programs() -> Path | None:
    found = shutil.which("initdb")
    if found:
        return Path(found).parent
    places = [*Path("/usr/lib/postgresql").glob("*/bin"), *Path("C:/Program Files/PostgreSQL").glob("*/bin"),
              *Path("/opt/homebrew/opt").glob("postgresql*/bin")]
    return max(places, key=lambda place: int("".join(ch for ch in place.parent.name if ch.isdigit()) or 0), default=None)


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    given = os.environ.get("TEST_DATABASE_URL")
    if given:
        yield given
        return
    programs = _programs()
    if not programs:
        pytest.exit("The tests need PostgreSQL. Install it, or set TEST_DATABASE_URL.", 1)
    folder = tmp_path_factory.mktemp("postgresql")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    # PostgreSQL refuses to run as root, so there the tests hand it to the user that its package made.
    prefix = ["runuser", "-u", "postgres", "--"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    if prefix:
        shutil.chown(folder, "postgres")
        for parent in folder.parents[:3]:
            parent.chmod(0o755)
    run = {"check": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "cwd": folder}
    subprocess.run([*prefix, str(programs / "initdb"), "-D", str(folder / "data"), "-U", "postgres", "-A", "trust", "-E", "UTF8"], **run)
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c fsync=off -c full_page_writes=off"
    if os.name != "nt":
        options += f" -k {folder}"
    control = [*prefix, str(programs / "pg_ctl"), "-D", str(folder / "data"), "-w"]
    subprocess.run([*control, "-o", options, "-l", str(folder / "log.txt"), "start"], **run)
    yield f"postgresql://postgres@127.0.0.1:{port}/postgres"
    subprocess.run([*control, "-m", "immediate", "stop"], **run)


class NewDatabase:
    """Makes empty databases on the test server."""

    def __init__(self, server: str) -> None:
        self.server, self.made = server, 0

    def __call__(self) -> str:
        self.made += 1
        name = f"fireatlas_test_{os.getpid()}_{self.made}"
        with psycopg.connect(self.server, autocommit=True) as db:
            db.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            db.execute(f"CREATE DATABASE {name}")
        url = f"{self.server.rsplit('/', 1)[0]}/{name}"
        with connect(url) as db:
            prepare(db)
        return url


@pytest.fixture(scope="session")
def new_database(server):
    return NewDatabase(server)


@pytest.fixture
def db(new_database):
    connection = connect(new_database())
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def world(new_database):
    """A small invented world with known sensor ratios, merged like real data."""
    url = new_database()
    connection = connect(url)
    details = demo.fill(connection, first=date(2016, 1, 1), last=date(2024, 3, 17), yearly=5000)
    yield connection, details, url
    connection.close()
