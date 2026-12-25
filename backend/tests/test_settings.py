"""Settings come from .env, which may be older than the app or written by Windows tools."""
import pytest

from fireatlas import config


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    for name in ("FIRMS_API_KEY", "FIREATLAS_DATA_DIR", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / ".env"


def test_settings_of_the_old_docker_version_do_no_harm(env_file):
    env_file.write_text("DATABASE_URL=postgresql+psycopg://a:b@db:5432/fire\nPOSTGRES_USER=a\n"
                        "# a comment\nFIRMS_API_KEY = my-key \nVITE_API=http://localhost\n", encoding="utf-8")
    settings = config.get_settings()
    assert settings.firms_api_key == "my-key"
    assert settings.database == env_file.parent.resolve() / "data" / "fireatlas.db"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_reads_files_from_notepad_and_powershell(env_file, encoding):
    env_file.write_bytes('FIRMS_API_KEY="my-key"\r\n'.encode(encoding))
    assert config.get_settings().firms_api_key == "my-key"


def test_the_key_is_not_shown_when_settings_are_printed(env_file):
    env_file.write_text("FIRMS_API_KEY=my-key", encoding="utf-8")
    assert "my-key" not in repr(config.get_settings())


def test_no_file_is_fine(env_file):
    assert config.get_settings().firms_api_key == ""
