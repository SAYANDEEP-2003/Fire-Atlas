"""Attack a private copy of the public website, the way a stranger on the internet would."""
import json
import logging
import re
import subprocess
import urllib.error
from datetime import date
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from fireatlas import demo, roles, security
from fireatlas.config import get_settings
from fireatlas.database import connect
from fireatlas.ingest import firms
from fireatlas.main import create_app

SITE = "fire-atlas.example"
SECRETS = {"FIRMS_API_KEY": "nasa-key-0123456789", "DATABASE_PASSWORD": "import-word-xyz", "LLM_API_KEY": "language-key-777", "TRANSLATOR_KEY": "translator-key-555"}


@pytest.fixture(scope="module")
def two_users(server):
    """The live database: made by an administrator who is no superuser, as on Azure, with the two users of the website."""
    base = server.rsplit("/", 1)[0].split("@")[1]
    with psycopg.connect(server, autocommit=True) as db:
        db.execute("DROP DATABASE IF EXISTS fireatlas WITH (FORCE)")
        for name in (roles.IMPORTER, roles.WEBSITE, "cloud_admin"):
            db.execute(f"DROP ROLE IF EXISTS {name}")
        db.execute("CREATE ROLE cloud_admin LOGIN CREATEDB CREATEROLE PASSWORD 'a'")
    for _ in range(2):                                      # running the set-up again must do no harm
        roles.make_users(f"postgresql://cloud_admin:a@{base}/postgres", "import-word-xyz", "web-word-abc")
        roles.make_tables(f"postgresql://{roles.IMPORTER}:import-word-xyz@{base}/fireatlas")
    writer = f"postgresql://{roles.IMPORTER}:import-word-xyz@{base}/fireatlas"
    with connect(writer) as db:
        demo.fill(db, first=date(2021, 1, 1), last=date(2022, 12, 31), yearly=3000)
    yield writer, f"postgresql://{roles.WEBSITE}:web-word-abc@{base}/fireatlas"


@pytest.fixture
def site(two_users, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", two_users[1])
    monkeypatch.setenv("PUBLIC_SITE", SITE)
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("LLM_MODEL", "some-model")
    with TestClient(create_app(), base_url=f"https://{SITE}", raise_server_exceptions=False) as client:
        yield client


def test_the_website_answers_and_says_nothing_secret(site):
    texts = [site.get("/api/v1" + path) for path in ("/health", "/status", "/progress", "/countries", "/series?region=IND", "/map/piece/far/3/8",
                                                    "/map/brightest", "/sensors?region=IND", "/harmonization", "/reports/series.csv")]
    assert all(answer.status_code == 200 for answer in texts)
    everything = "".join(answer.text + str(answer.headers) for answer in texts)
    assert not [value for value in [*SECRETS.values(), "web-word-abc", "postgresql://", "key_configured"] if value in everything]
    assert "import" not in texts[1].json() and texts[2].json() == {"progress": None}


@pytest.mark.parametrize("path", ["/import", "/import/stop", "/demo", "/key", "/explain"])
def test_nothing_can_be_changed_from_outside(site, path):
    assert site.get("/api/v1" + path).status_code == 404
    for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
        answer = site.request(method, "/api/v1" + path, json={"country": "India"}, headers={"Origin": "http://localhost"})
        assert answer.status_code == 405, (method, path)


def test_there_is_no_list_of_addresses_and_no_admin_page(site):
    for path in ("/docs", "/redoc", "/openapi.json", "/api/v1/openapi.json", "/admin", "/api/v1/admin", "/login", "/.env", "/api/v1/../../.env",
                 "/..%2f..%2f.env", "/%2e%2e/%2e%2e/.env", "/static/..%2f..%2fconfig.py", "/.git/config", "/fireatlas/config.py", "//etc/passwd"):
        assert site.get(path).status_code in {400, 404}, path


@pytest.mark.parametrize("attack", ["' OR 1=1 --", "IND'; DROP TABLE region; --", "IND' UNION SELECT rolpassword FROM pg_authid --", "%00", "\\", "$1"])
def test_text_cannot_become_sql(site, two_users, attack):
    for address, name in (("/series", "region"), ("/series", "start"), ("/map/grid", "polygon"), ("/map/months", "year"), ("/compare", "measure"),
                          ("/series", "period"), ("/map/hotspots", "sensor"), ("/reports/hotspots.csv", "region")):
        answer = site.get("/api/v1" + address, params={name: attack})
        assert answer.status_code == 422, (address, name, answer.text[:200])
    for level in ("far", attack):
        assert site.get(f"/api/v1/map/piece/{level}/{attack}/1").status_code in {404, 422}
    with connect(two_users[0]) as db:
        assert db.execute("SELECT count(*) FROM region").fetchone()[0] == 1


def test_the_website_user_can_only_read(two_users):
    with psycopg.connect(two_users[1], autocommit=True) as db:
        assert db.execute("SELECT count(*) FROM region").fetchone()[0] == 1
        db.execute("SET default_transaction_read_only = off")            # a thief of the password would try this first
        for attempt in ("DELETE FROM region", "UPDATE region SET name = 'x'", "INSERT INTO changed_year VALUES (1)", "CREATE TABLE mine (a int)",
                        "DROP TABLE region", "TRUNCATE seen", "CREATE ROLE friend", "ALTER ROLE fireatlas_web SUPERUSER", "SET ROLE fireatlas_import",
                        "GRANT fireatlas_import TO fireatlas_web", "CREATE DATABASE other", "SELECT * FROM pg_authid",
                        "SELECT pg_read_file('/etc/passwd')", "COPY region TO PROGRAM 'id'", "CREATE SCHEMA mine"):
            with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.UndefinedObject)):
                db.execute(attempt)


def test_neither_user_is_an_administrator(two_users):
    for url in two_users:
        with psycopg.connect(url) as db:
            assert db.execute("SELECT rolsuper, rolcreaterole, rolcreatedb, rolreplication, rolbypassrls FROM pg_roles WHERE rolname = current_user"
                              ).fetchone() == (False,) * 5


def test_a_slow_question_is_given_up(two_users):
    with psycopg.connect(two_users[1]) as db:
        assert db.execute("SHOW statement_timeout").fetchone()[0] == "15s"


def test_a_visitor_who_asks_too_much_has_to_wait(site):
    answers = [site.get("/api/v1/countries", headers={"X-Forwarded-For": "203.0.113.9"}).status_code for _ in range(90)]
    assert answers[0] == 200 and answers[-1] == 429


def test_the_allowance_is_for_each_visitor_and_fills_up_again():
    now = [0.0]
    allowance = security.Allowance(size=10, refill=1, visitors=3, clock=lambda: now[0])
    assert [allowance.take("a") for _ in range(10)] == [0] * 10 and allowance.take("a") == 1 and allowance.take("b") == 0
    now[0] = 5
    assert [allowance.take("a") > 0 for _ in range(6)] == [False] * 5 + [True]
    for name in "cdefg":
        allowance.take(name)
    assert len(allowance.left) == 3                                     # many visitors do not fill the memory


def test_nobody_can_pretend_to_be_another_visitor():
    class Asked:
        def __init__(self, host, forwarded):
            self.client = type("C", (), {"host": host})()
            self.headers = {"x-forwarded-for": forwarded} if forwarded else {}
    assert security.visitor_of(Asked("198.51.100.7", "1.1.1.1")) == "198.51.100.7"                       # not through our web server
    assert security.visitor_of(Asked("127.0.0.1", "1.1.1.1, 198.51.100.7")) == "198.51.100.7"            # the last one is what our server saw
    assert security.visitor_of(Asked("127.0.0.1", "2001:db8:1:2:3::4")) == security.visitor_of(Asked("127.0.0.1", "2001:db8:1:2:9::9"))


def test_only_our_own_name_is_answered(site):
    assert site.get("/api/v1/health", headers={"Host": "evil.example"}).status_code == 400


def test_other_websites_get_nothing(site):
    answer = site.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in answer.headers
    assert answer.headers["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in answer.headers["content-security-policy"]
    assert answer.headers["cross-origin-resource-policy"] == "same-origin" and answer.headers["x-content-type-options"] == "nosniff"
    assert "tiles.maps.eox.at" in answer.headers["content-security-policy"] and "http:" not in answer.headers["content-security-policy"]
    assert "'unsafe-eval'" not in answer.headers["content-security-policy"]


def test_the_pages_on_vercel_may_read_and_nothing_more(site, monkeypatch):
    ours = ["https://fire-atlas.vercel.app", "https://fire-atlas-sayandeep.vercel.app", "https://fire-atlas-git-main-someone.vercel.app"]
    for origin in ours:
        answer = site.get("/api/v1/health", headers={"Origin": origin})
        assert answer.headers["access-control-allow-origin"] == origin and "Origin" in answer.headers["vary"]
        assert "access-control-allow-credentials" not in answer.headers
        assert site.post("/api/v1/import", headers={"Origin": origin}).status_code == 405 and site.options("/api/v1/health", headers={"Origin": origin}).status_code == 405
    for origin in ("http://fire-atlas.vercel.app", "https://fire-atlas.vercel.app.evil.example", "https://evil-fire-atlas.vercel.app", "https://fire-atlas.vercel.app:444", "https://evil.vercel.app",
                   "https://fire-atlas-x.y.vercel.app", "null", "https://firexatlas.vercel.app", "https://fire-atlas.vercel.app/"):
        assert "access-control-allow-origin" not in site.get("/api/v1/health", headers={"Origin": origin}).headers, origin


def test_vercel_protects_the_pages_like_our_own_server():
    root = Path(__file__).resolve().parents[2]
    facts = json.loads((root / "vercel.json").read_text(encoding="utf-8"))
    given = {item["key"]: item["value"] for item in facts["headers"][-1]["headers"]}
    server = facts["redirects"][0]["destination"].removesuffix("/progress")
    assert server.startswith("https://fire-atlas.") and server.endswith(".cloudapp.azure.com")
    assert given.pop("Content-Security-Policy").replace(f" {server}", "") == security.HEADERS["Content-Security-Policy"]
    assert given == {name: value for name, value in security.HEADERS.items() if name != "Content-Security-Policy"}


def test_a_question_that_is_too_large_is_refused(site, monkeypatch):
    from fireatlas import database
    monkeypatch.setitem(database.MOST_SPOTS, True, 100)
    for path in ("/map/hotspots?region=IND", "/sensors?west=60&south=0&east=100&north=40", "/map/hotspots?polygon=60,0;100,0;100,40"):
        answer = site.get("/api/v1" + path)
        assert answer.status_code == 422 and "smaller area" in answer.json()["detail"], path
    assert site.get("/api/v1/map/hotspots?limit=999999999").status_code == 422
    assert site.get("/api/v1/map/grid", params={"polygon": ";".join(["1,1"] * 6000)}).status_code == 422


def test_an_unexpected_error_tells_nothing(site, monkeypatch, caplog):
    from fireatlas.analysis import view

    def broken(*_):
        raise RuntimeError(f"password={SECRETS['DATABASE_PASSWORD']} at postgresql://a:{SECRETS['DATABASE_PASSWORD']}@host/db")
    monkeypatch.setitem(view.LEVELS, "far", broken)
    answer = site.get("/api/v1/map/piece/far/3/8")
    assert answer.status_code == 500 and answer.text == "Internal Server Error"


def test_secrets_are_blanked_out_of_every_log(monkeypatch, capsys):
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    log = logging.getLogger("fireatlas.test-of-secrets")
    handler = logging.StreamHandler()
    handler.addFilter(security.HideSecrets())
    log.addHandler(handler)
    log.error("GET %s", f"{firms.SITE}/api/area/csv/{SECRETS['FIRMS_API_KEY']}/MODIS_NRT/world/1")
    log.error("GET /api/area/csv/another-key/MODIS_NRT/world/1 and mapkey_status/?MAP_KEY=another-key")
    log.error("postgresql://a:import-word-xyz@h/db and redis://:other-word@h password=other-word")
    try:
        raise urllib.error.URLError(f"cannot open /api/area/csv/{SECRETS['FIRMS_API_KEY']}/x")
    except urllib.error.URLError:
        log.exception("failed")
    shown = capsys.readouterr().err
    assert "failed" in shown and shown.count("[hidden]") >= 6
    assert not [word for word in (*SECRETS.values(), "another-key", "other-word") if word in shown]


def test_settings_do_not_show_their_secrets(monkeypatch):
    for name, value in {**SECRETS, "REDIS_URL": "redis://:redis-word@h", "DATABASE_URL": "postgresql://a:url-word@h/d"}.items():
        monkeypatch.setenv(name, value)
    assert not [word for word in (*SECRETS.values(), "redis-word", "url-word") if word in repr(get_settings())]


def test_no_secret_is_in_the_project():
    """Look through every file that Git knows, and its whole history, for anything that looks like a key or a password."""
    root = Path(__file__).resolve().parents[2]
    if not (root / ".git").exists():
        pytest.skip("not a Git folder")
    looks_like = re.compile(r"(?:FIRMS_API_KEY|MAP_KEY|LLM_API_KEY|MAPTILER_KEY|TRANSLATOR_KEY|DATABASE_PASSWORD)\s*=\s*['\"]?((?!your)[0-9a-zA-Z_\-]{16,})|AIza[0-9A-Za-z_\-]{30,}"
                            r"|-----BEGIN [A-Z ]*PRIVATE KEY|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])")
    text = subprocess.run(["git", "log", "-p", "--all", "--no-color", "--text", "--", ".", ":!*lock*", ":!*.geojson", ":!*.svg", ":!*.png"], cwd=root,
                          capture_output=True, check=True).stdout.decode("utf-8", "replace")
    found = {match.group(0)[:12] + "..." for match in looks_like.finditer(text)}
    assert not found, json.dumps(sorted(found))
    assert not subprocess.run(["git", "ls-files", ".env", "*.pem", "*.key", "data"], cwd=root, capture_output=True, check=True).stdout
