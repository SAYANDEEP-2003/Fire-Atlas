"""Downloading, against a small stand-in for the NASA site."""
import io
import threading
import zipfile
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fireatlas.database import to_day
from fireatlas.ingest import firms, importer
from fireatlas.key import check_key
from fireatlas.spots import STEPS, read

HEAD = "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_t31,frp,daynight"


def csv_text(*rows):
    return "\n".join([HEAD, *rows]) + "\n"


def line(lat, lon, day, satellite="Terra", confidence="80"):
    return f"{lat},{lon},320,1,1,{day},0512,{satellite},X,{confidence},6.1,290,5,D"


@pytest.fixture
def nasa(monkeypatch, tmp_path):
    files, seen = {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Range")))
            body = files.get(self.path)
            if callable(body):
                body = body()
            if body is None:
                self.send_error(404)
                return
            wanted = self.headers.get("Range")
            if wanted and files.get("ranges", True):
                first, last = (int(x) for x in wanted[6:].split("-"))
                part = body[first:last + 1]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {first}-{first + len(part) - 1}/{len(body)}")
            else:
                part = body
                self.send_response(200)
            self.send_header("Content-Length", str(len(part)))
            self.end_headers()
            self.wfile.write(part)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(firms, "SITE", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(firms.time, "sleep", lambda _: None)
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FIRMS_API_KEY", "")
    yield files, seen
    server.shutdown()


def zipped(year, **countries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"modis/{year}/filler.bin", bytes(range(256)) * 6000, zipfile.ZIP_STORED)
        for name, text in countries.items():
            archive.writestr(f"modis/{year}/modis_{year}_{name}.csv", text)
    return buffer.getvalue()


def test_takes_one_country_out_of_a_large_zip(nasa):
    files, seen = nasa
    body = zipped(2019, India=csv_text(line(20, 78, "2019-03-01")), United_States=csv_text(line(40, -100, "2019-03-01")))
    files["/data/country/zips/modis_2019_all_countries.zip"] = body
    text = firms.fetch_country_year("MODIS", 2019, "United States").decode()
    assert "40,-100" in text and "20,78" not in text
    assert firms.fetch_country_year("MODIS", 2019, "Iceland") is None
    assert all(wanted for _, wanted in seen)  # never the whole file


def test_works_when_the_server_has_no_ranges(nasa):
    files, _ = nasa
    files["ranges"] = False
    files["/data/country/zips/modis_2019_all_countries.zip"] = zipped(2019, India=csv_text(line(20, 78, "2019-03-01")))
    assert b"20,78" in firms.fetch_country_year("MODIS", 2019, "India")


def test_history_is_imported_once(nasa, db):
    files, seen = nasa
    for year in (2003, 2004):
        files[f"/data/country/zips/modis_{year}_all_countries.zip"] = zipped(
            year, India=csv_text(line(20, 78, f"{year}-03-01"), line(21, 78, f"{year}-12-31")))
    say = lambda *_: None  # noqa: E731
    assert importer.import_history(db, "India", 2003, 2004, say) == 4
    before = len(seen)
    assert importer.import_history(db, "India", 2003, 2004, say) == 0
    assert len(seen) == before  # nothing is downloaded again
    assert db.execute("SELECT count(*) FROM coverage").fetchone()[0] == 365 + 366


def test_a_missing_file_is_reported_plainly(nasa, db):
    with pytest.raises(firms.FirmsError, match="HTTP 404"):
        importer.import_history(db, "India", 2005, 2005, lambda *_: None)


def test_latest_months_use_the_key_and_keep_only_the_country(nasa, db, monkeypatch):
    files, seen = nasa
    monkeypatch.setenv("FIRMS_API_KEY", "secret-key")
    monkeypatch.setattr(importer, "RECENT_DAYS", 20)
    yesterday = date.today() - timedelta(days=1)
    split = yesterday - timedelta(days=9)
    files["/api/data_availability/csv/secret-key/all"] = (
        f"data_id,min_date,max_date\nMODIS_SP,2000-11-01,{split}\nMODIS_NRT,{split - timedelta(days=3)},{yesterday}\n").encode()

    for back in range(0, 25):
        day = yesterday - timedelta(days=back)
        for product in ("MODIS_SP", "MODIS_NRT"):
            for days in range(1, 6):
                files[f"/api/area/csv/secret-key/{product}/68.143,6.746,97.362,37.054/{days}/{day}"] = csv_text(
                    line(22, 79, day), line(30.0, 70.0, day)).encode()  # the second is in Pakistan
    importer.import_with_key(db, "India", lambda *_: None)
    qualities = dict(db.execute("SELECT quality, count(*) FROM coverage GROUP BY quality").fetchall())
    assert qualities == {"standard": 12, "near-real-time": 9}
    assert all((part.lat / STEPS - 90 <= 25).all() for part in read(db, 0, 10 ** 6))
    requests = len(seen)
    importer.import_with_key(db, "India", lambda *_: None)
    assert len(seen) - requests <= 3  # only the unfinished last week is read again


def test_the_last_half_day_of_suomi_npp_is_not_a_whole_day(nasa, db, monkeypatch):
    files, _ = nasa
    monkeypatch.setenv("FIRMS_API_KEY", "secret-key")
    monkeypatch.setattr(firms, "FIRST_DAY", {**firms.FIRST_DAY, "SNPP": date(2026, 10, 30)})
    files["/api/data_availability/csv/secret-key/all"] = b"data_id,min_date,max_date\nVIIRS_SNPP_NRT,2026-10-01,2026-11-02\n"
    files["/api/area/csv/secret-key/VIIRS_SNPP_NRT/68.143,6.746,97.362,37.054/3/2026-10-30"] = csv_text(line(22, 79, "2026-10-30")).encode()
    importer.import_with_key(db, "India", lambda *_: None, recent=False, suomi=True)
    assert db.execute("SELECT count(*), max(day) FROM coverage").fetchone()[:] == (3, to_day(date(2026, 11, 1)))


def test_the_key_never_appears_in_an_error(nasa, monkeypatch):
    for call in (lambda: firms.availability("secret-key"),
                 lambda: firms.fetch_area("secret-key", "MODIS_NRT", (1, 2, 3, 4), date(2026, 1, 1), 1)):
        with pytest.raises(firms.FirmsError) as caught:
            call()
        assert "secret" not in str(caught.value)


def test_a_wrong_key_is_explained(nasa):
    files, _ = nasa
    files["/api/data_availability/csv/bad/all"] = b"Invalid MAP_KEY."
    with pytest.raises(firms.FirmsError, match="did not accept"):
        firms.availability("bad")


def test_the_key_can_be_checked_without_showing_it(nasa, monkeypatch):
    files, _ = nasa
    assert check_key()["configured"] is False
    monkeypatch.setenv("FIRMS_API_KEY", "secret-key")
    files["/api/data_availability/csv/secret-key/all"] = b"Invalid MAP_KEY."
    assert check_key()["works"] is False
    files["/api/data_availability/csv/secret-key/all"] = b"data_id,min_date,max_date\nMODIS_NRT,2026-01-01,2026-12-25\n"
    result = check_key()
    assert result["works"] is True and "25 December 2026" in result["message"]
    monkeypatch.setattr(firms, "SITE", "http://127.0.0.1:9")  # nothing answers there
    unknown = check_key()
    assert unknown["works"] is None and "secret" not in str(result) + str(unknown)


def test_the_key_is_needed_only_where_it_is_used(nasa, db):
    with pytest.raises(firms.FirmsError, match=".env"):
        importer.import_with_key(db, "India", lambda *_: None)
