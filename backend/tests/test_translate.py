"""Headlines in English, with a pretend translator."""
import io
import json
import urllib.error

import pytest

from fireatlas import translate
from fireatlas.config import get_settings


@pytest.fixture
def translator(monkeypatch, tmp_path):
    asked, trouble = [], []

    class Opener:
        def open(self, request, timeout):
            if trouble:
                raise trouble[0]
            texts = [item["Text"] for item in json.loads(request.data)]
            asked.append((request.full_url, dict(request.header_items()), texts))
            return io.BytesIO(json.dumps([{"translations": [{"text": f"English of {text}", "to": "en"}]} for text in texts]).encode())
    monkeypatch.setattr(translate, "_opener", Opener())
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path / "new"))
    monkeypatch.setenv("TRANSLATOR_KEY", "a-secret-key")
    return asked, trouble


def test_nothing_is_translated_twice(translator):
    asked, _ = translator
    assert translate.to_english(["uno", "dos", "uno"]) == {"uno": "English of uno", "dos": "English of dos"}
    assert translate.to_english(["dos", "tres"]) == {"dos": "English of dos", "tres": "English of tres"}
    assert [texts for *_, texts in asked] == [["uno", "dos"], ["tres"]]
    assert asked[0][0].startswith("https://api.cognitive.microsofttranslator.com/")


def test_without_a_key_or_an_answer_nothing_is_made_up(translator, monkeypatch, caplog):
    asked, trouble = translator
    translate.to_english(["uno"])
    trouble.append(urllib.error.HTTPError("https://x", 403, "the month is used up", {}, None))
    assert translate.to_english(["uno", "dos"]) == {"uno": "English of uno"}          # what is known stays
    assert "a-secret-key" not in caplog.text and "a-secret-key" not in repr(get_settings())
    monkeypatch.setenv("TRANSLATOR_KEY", "")
    trouble.clear()
    assert translate.to_english(["dos"]) == {} and translate.to_english([]) == {} and len(asked) == 1


def test_a_disk_that_cannot_be_written_does_not_stop_the_news(translator, monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path / "file"))
    assert translate.to_english(["uno"]) == {"uno": "English of uno"}


def test_the_model_translates_when_there_is_no_translator(monkeypatch, tmp_path, caplog):
    sent, answers = [], []

    class Opener:
        def open(self, request, timeout):
            sent.append((request.full_url, dict(request.header_items()), json.loads(request.data)))
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps({"english": answers.pop(0)})}}]}).encode())
    monkeypatch.setattr(translate, "_opener", Opener())
    monkeypatch.setenv("FIREATLAS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TRANSLATOR_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_secret")
    answers.append(["Forest fire", " Two\nlines "])
    assert translate.to_english(["Incendio forestal", "Dos"]) == {"Incendio forestal": "Forest fire", "Dos": "Two lines"}
    address, headers, body = sent[0]
    assert address == translate.GROQ and headers["Authorization"] == "Bearer gsk_secret" and json.loads(body["messages"][1]["content"]) == {"texts": ["Incendio forestal", "Dos"]}
    answers.append(["only one"])
    assert translate.to_english(["Tres", "Cuatro"]) == {} and "gsk_secret" not in caplog.text                 # a missing translation is not guessed
