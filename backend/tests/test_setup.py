"""The setup command makes the database and its user on a fresh PostgreSQL."""
import psycopg
import pytest

from fireatlas import cli
from fireatlas.database import session


def test_makes_the_database_once_and_can_be_repeated(server, monkeypatch, capsys):
    name = "fireatlas_setup_test"
    target = psycopg.conninfo.conninfo_to_dict(server)
    monkeypatch.setenv("DATABASE_URL", f"postgresql://{name}@{target['host']}:{target['port']}/{name}")
    monkeypatch.setenv("DATABASE_PASSWORD", "it's a \"test\" word")
    asked = []
    monkeypatch.setattr(cli, "getpass", lambda text: asked.append(text) or target.get("password") or "none")
    try:
        cli.set_up()
        cli.set_up()
        assert len(asked) == 1 and capsys.readouterr().out.count("The database is ready.") == 2
        with session() as db:
            assert db.execute("SELECT count(*) FROM calendar").fetchone()[0] > 14_000
    finally:
        with psycopg.connect(server, autocommit=True) as db:
            db.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            db.execute(f"DROP ROLE IF EXISTS {name}")


def test_asks_for_a_password_of_its_own_first(server, monkeypatch):
    target = psycopg.conninfo.conninfo_to_dict(server)
    monkeypatch.setenv("DATABASE_URL", f"postgresql://nobody@{target['host']}:{target['port']}/nothing")
    monkeypatch.setenv("DATABASE_PASSWORD", "")
    with pytest.raises(SystemExit, match="DATABASE_PASSWORD"):
        cli.set_up()
