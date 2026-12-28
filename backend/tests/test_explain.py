"""The optional language model, against a stand-in server."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fireatlas.analysis.summary import explain

LINES = ["Area: India. Period: 2020-01-01 to 2020-12-31.", "The most active month was November 2020."]


@pytest.fixture
def model(monkeypatch):
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers["Authorization"], body))
            answer = json.dumps({"choices": [{"message": {"content": " November was the busiest month. "}}]}).encode()
            self.send_response(200 if len(received) == 1 else 500)
            self.end_headers()
            self.wfile.write(answer if len(received) == 1 else b"")

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1/")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    yield received
    server.shutdown()


def test_the_model_only_gets_the_summary_and_the_question(model):
    assert explain(LINES, "Which month was worst?") == ("November was the busiest month.", "test-model")
    path, key, body = model[0]
    assert path == "/v1/chat/completions" and key == "Bearer test-key"
    assert json.loads(body["messages"][1]["content"]) == {"question": "Which month was worst?", "summary": LINES}


def test_a_model_that_fails_is_not_an_error(model):
    explain(LINES, "First")
    assert explain(LINES, "Second") == (None, "unavailable")


def test_without_a_key_nothing_is_sent(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")
    assert explain(LINES) == (None, "not_configured")
