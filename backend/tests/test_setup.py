"""The setup command makes the database and its user on a fresh PostgreSQL."""
import psycopg

from fireatlas import cli, config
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


def test_makes_up_a_password_of_its_own(server, monkeypatch, tmp_path, capsys):
    name = "fireatlas_newcomer_test"
    target = psycopg.conninfo.conninfo_to_dict(server)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("DATABASE_URL", f"postgresql://{name}@{target['host']}:{target['port']}/{name}")
    monkeypatch.delenv("DATABASE_PASSWORD", raising=False)
    monkeypatch.setattr(cli, "getpass", lambda _: target.get("password") or "none")
    try:
        cli.set_up()
        word = config.get_settings().database_password
        assert len(word) > 30 and word not in capsys.readouterr().out
        with session() as db:
            assert db.execute("SELECT current_user").fetchone()[0] == name
    finally:
        with psycopg.connect(server, autocommit=True) as db:
            db.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            db.execute(f"DROP ROLE IF EXISTS {name}")
