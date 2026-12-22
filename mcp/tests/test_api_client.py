"""How the coach's client asks the API for its answers."""

import pytest

from training_mcp.services import api_client


@pytest.mark.parametrize(
    ("url", "expected"),
    [("http://localhost:8001", "identity"), ("https://training.example.com", None)],
)
def test_answers_are_only_compressed_when_they_travel(monkeypatch, url, expected):
    monkeypatch.setattr(api_client.settings, "training_api_url", url)
    client = api_client.TrainingClient()
    monkeypatch.setattr(client, "resolve_auth", lambda: "Bearer x")
    headers = client._headers()
    assert headers.get("Accept-Encoding") == expected
    assert headers["X-Consent-Scope"] == "coach"
