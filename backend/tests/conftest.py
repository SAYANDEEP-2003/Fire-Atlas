
import pytest

from fireatlas.database import connect, prepare


@pytest.fixture
def db(tmp_path):
    connection = connect(tmp_path / "fireatlas.db")
    prepare(connection)
    yield connection
    connection.close()
