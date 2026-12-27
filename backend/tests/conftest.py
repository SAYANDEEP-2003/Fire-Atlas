from datetime import date

import pytest

from fireatlas import demo
from fireatlas.database import connect, prepare


@pytest.fixture
def db(tmp_path):
    connection = connect(tmp_path / "fireatlas.db")
    prepare(connection)
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def world(tmp_path_factory):
    """A small invented world with known sensor ratios, merged like real data."""
    folder = tmp_path_factory.mktemp("world")
    connection = connect(folder / "fireatlas.db")
    prepare(connection)
    details = demo.fill(connection, first=date(2016, 1, 1), last=date(2024, 3, 17), yearly=5000)
    yield connection, details, folder
    connection.close()
