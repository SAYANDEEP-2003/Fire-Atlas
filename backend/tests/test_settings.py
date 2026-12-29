"""Settings come from .env, which may be older than the app or written by Windows tools."""
import pytest

from fireatlas import cli, config
from fireatlas.database import StoreMissing, connect


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    for name in ("FIRMS_API_KEY", "FIREATLAS_DATA_DIR", "DATABASE_URL", "DATABASE_PASSWORD", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / ".env"


def test_settings_of_the_old_docker_version_do_no_harm(env_file):
    env_file.write_text("DATABASE_URL=postgresql+psycopg://a:b@db:5432/fire\nPOSTGRES_USER=a\n"
                        "# a comment\nFIRMS_API_KEY = my-key \nVITE_API=http://localhost\n", encoding="utf-8")
    settings = config.get_settings()
    assert settings.firms_api_key == "my-key"
    assert settings.database_url == config.LOCAL_DATABASE


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_reads_files_from_notepad_and_powershell(env_file, encoding):
    env_file.write_bytes('FIRMS_API_KEY="my-key"\r\n'.encode(encoding))
    assert config.get_settings().firms_api_key == "my-key"


def test_no_secret_is_shown_when_settings_are_printed(env_file):
    env_file.write_text("FIRMS_API_KEY=my-key\nDATABASE_PASSWORD=my-word\nDATABASE_URL=postgresql://a:other-word@host/x", encoding="utf-8")
    settings = config.get_settings()
    assert settings.database_password == "my-word" and settings.database_url.endswith("@host/x")
    assert not any(word in repr(settings) for word in ("my-key", "my-word", "other-word"))


def test_a_wrong_password_is_never_part_of_the_message(env_file):
    env_file.write_text("DATABASE_PASSWORD=my-word\nDATABASE_URL=postgresql://fireatlas@127.0.0.1:1/x", encoding="utf-8")
    with pytest.raises(StoreMissing, match="PostgreSQL could not be opened") as error:
        connect()
    assert "my-word" not in str(error.value)


def test_no_file_is_fine(env_file):
    assert config.get_settings().firms_api_key == ""


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_a_line_is_added_to_the_file_and_the_rest_stays(env_file, encoding):
    env_file.write_bytes("FIRMS_API_KEY=my-key".encode(encoding))
    config.add_to_env_file("DATABASE_PASSWORD", "my-word", env_file)
    settings = config.get_settings()
    assert (settings.firms_api_key, settings.database_password) == ("my-key", "my-word")


def test_the_set_up_says_when_postgresql_is_not_there(env_file):
    env_file.write_text("DATABASE_URL=postgresql://fireatlas@127.0.0.1:1/x", encoding="utf-8")
    with pytest.raises(SystemExit, match="not running on this computer"):
        cli.set_up()
    assert "DATABASE_PASSWORD" not in env_file.read_text(encoding="utf-8")
