"""What the server compresses, and what it leaves alone."""

import gzip
import json

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

import app.main as main_module
from app.compression import CompressJSON, accepted
from app.main import app

GZIP = {"Accept-Encoding": "gzip, deflate"}
PLAIN = {"Accept-Encoding": "identity"}


@pytest.fixture()
def spa(tmp_path, monkeypatch):
    """A build as frontend/scripts/compress.mjs leaves it. The compressed
    files hold a text of their own, which tells which one was sent."""
    (tmp_path / "index.html").write_text("<!doctype html><title>Loopback</title>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('plain')")
    (tmp_path / "assets" / "app.js.gz").write_bytes(gzip.compress(b"console.log('gzip')"))
    (tmp_path / "assets" / "app.js.br").write_bytes(b"brotli bytes")
    (tmp_path / "assets" / "font.woff2").write_bytes(b"font")
    monkeypatch.setattr(main_module, "SPA_DIST", tmp_path)
    monkeypatch.setattr(main_module, "SPA_INDEX", tmp_path / "index.html")
    return tmp_path


def raw(client, path, headers):
    """The answer and its bytes as they were sent, before the client undoes the
    compression."""
    with client.stream("GET", path, headers=headers) as r:
        return r, b"".join(r.iter_raw())


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("", set()),
        ("gzip, deflate, br", {"gzip", "deflate", "br"}),
        ("GZIP;q=0.5,br; q=0", {"gzip"}),
        ("gzip;q=0.000", set()),
        ("gzip;q=oops", set()),
    ],
)
def test_accept_encoding(header, expected):
    assert accepted(header) == expected


@pytest.mark.parametrize(
    ("accept", "coding", "file"),
    [
        ("gzip, deflate, br, zstd", "br", "app.js.br"),
        ("gzip, deflate", "gzip", "app.js.gz"),
        ("br;q=0, gzip", "gzip", "app.js.gz"),
        ("identity", None, "app.js"),
    ],
)
def test_the_dashboards_files_go_out_compressed(spa, accept, coding, file):
    r, body = raw(TestClient(app), "/assets/app.js", {"Accept-Encoding": accept})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == coding
    assert body == (spa / "assets" / file).read_bytes()
    assert r.headers["content-length"] == str(len(body))
    # The type of the script, not of the .gz, and the same headers as before.
    assert r.headers["content-type"].startswith("text/javascript")
    assert "immutable" in r.headers["cache-control"]
    assert r.headers["vary"] == "Accept-Encoding"


def test_each_form_of_a_file_has_its_own_etag(spa):
    client = TestClient(app)
    etags = {raw(client, "/assets/app.js", {"Accept-Encoding": a})[0].headers["etag"] for a in ("br", "gzip", "identity")}
    assert len(etags) == 3


def test_a_range_is_a_part_of_the_form_that_is_sent(spa):
    r, body = raw(TestClient(app), "/assets/app.js", {"Accept-Encoding": "br", "Range": "bytes=0-5"})
    assert (r.status_code, body) == (206, b"brotli")
    assert r.headers["content-encoding"] == "br"
    assert r.headers["content-range"] == "bytes 0-5/12"


def test_a_file_without_a_compressed_form_is_sent_as_it_is(spa):
    r, body = raw(TestClient(app), "/assets/font.woff2", {"Accept-Encoding": "gzip, br"})
    assert body == b"font"
    assert "content-encoding" not in r.headers
    assert "vary" not in r.headers


BIG = {"values": list(range(5000))}


@pytest.fixture()
def api():
    """The middleware around a few routes that show each case."""
    small = FastAPI()
    small.add_middleware(CompressJSON)
    for path in ("/api/big", "/api/auth/me", "/api/oauth/request", "/api/admin/invites", "/mcp", "/elsewhere"):
        small.add_api_route(path, lambda: BIG)
    small.add_api_route("/api/big", lambda: BIG, methods=["POST"])
    small.add_api_route("/api/small", lambda: {"a": 1})
    small.add_api_route("/api/zip", lambda: Response(b"z" * 5000, media_type="application/zip"))
    small.add_api_route("/api/error", lambda: Response(json.dumps(BIG), 500, media_type="application/json"))
    return TestClient(small)


def test_json_is_compressed(api):
    r, body = raw(api, "/api/big", GZIP)
    assert r.headers["content-encoding"] == "gzip"
    assert r.headers["content-length"] == str(len(body))
    assert r.headers["vary"] == "Accept-Encoding"
    assert json.loads(gzip.decompress(body)) == BIG


@pytest.mark.parametrize("headers", [PLAIN, {"Accept-Encoding": "gzip;q=0"}])
def test_a_client_that_does_not_take_gzip_gets_plain_json(api, headers):
    r, body = raw(api, "/api/big", headers)
    assert "content-encoding" not in r.headers
    assert r.headers["vary"] == "Accept-Encoding"
    assert json.loads(body) == BIG


# The coach's endpoint, answers that hold a token or a code, and answers with
# nothing to gain.
@pytest.mark.parametrize(
    "path",
    [
        "/mcp",
        "/elsewhere",
        "/api/auth/me",
        "/api/oauth/request",
        "/api/admin/invites",
        "/api/small",
        "/api/zip",
        "/api/error",
    ],
)
def test_left_alone(api, path):
    r, _ = raw(api, path, GZIP)
    assert "content-encoding" not in r.headers


def test_an_answer_to_a_post_is_left_alone(api):
    assert "content-encoding" not in api.post("/api/big", headers=GZIP).headers


def test_the_middleware_is_on_the_real_app(monkeypatch):
    monkeypatch.setattr("app.compression._MIN_BYTES", 10)
    r = TestClient(app).get("/api/health", headers=GZIP)
    assert r.headers["content-encoding"] == "gzip"
    assert r.json()["service"] == "training-api"
