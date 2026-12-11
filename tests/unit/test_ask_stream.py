"""/ask/stream sends the steps, then the answer; both doors need login when it is on."""
import json

import pytest
from fastapi.testclient import TestClient

from legal_rag.api import main

client = TestClient(main.app)   # no "with": the real models are not loaded


def read_events(text: str) -> list[tuple[str, object]]:
    """Turn the raw SSE text into [(event, data), ...]."""
    events = []
    for block in text.replace("\r\n", "\n").strip().split("\n\n"):
        fields = dict(line.split(": ", 1)
                      for line in block.splitlines() if ": " in line)
        if "event" in fields:
            events.append((fields["event"], json.loads(fields["data"])))
    return events


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "false")
    main._recent.clear()          # empty the rate-limit counter before each test


def fake_run_ask(request, progress=None):
    """Stand-in cook: rings the bell 3 times, returns a fixed answer. No models, no Claude."""
    for step in ("rewrite", "rerank", "answer"):
        progress(step)
    return main.AskResponse(conversation_id="00000000-0000-0000-0000-000000000001",
                            answer="Yes.", cited=["BNSS-35"], sources=[], cache=None,
                            timings_ms={})


def test_stream_sends_steps_then_answer(monkeypatch):
    monkeypatch.setattr(main, "run_ask", fake_run_ask)
    response = client.post(
        "/ask/stream", json={"question": "Can police arrest without warrant?"})
    events = read_events(response.text)
    assert [e for e in events if e[0] == "step"] == [
        ("step", "rewrite"), ("step", "rerank"), ("step", "answer")]
    assert events[-1][0] == "answer"
    assert events[-1][1]["cited"] == ["BNSS-35"]


@pytest.mark.parametrize("path", ["/ask", "/ask/stream"])
def test_both_doors_need_login(monkeypatch, path):
    monkeypatch.setenv("AUTH_ENABLED", "true")
    response = client.post(
        path, json={"question": "Can police arrest without warrant?"})
    assert response.status_code == 401
