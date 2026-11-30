"""server.json, the coach's record in the MCP Registry, against what it must agree with.

The registry refuses a record whose name is not on the image it points at,
whose description is too long, or whose address uses a variable nobody
declared. It says so only when a release tries to publish, which is too late
to be useful, so the same rules are checked here.

The release workflow writes the version in from the git tag, so the version in
the file is allowed to lag behind the server's own.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "server.json"
DOCKERFILE = ROOT / "backend" / "Dockerfile"
WORKFLOW = ROOT / ".github" / "workflows" / "docker-publish.yml"

IMAGE = "ghcr.io/aderaaij/loopback-training-server"

# The image holds only backend/, so there the record is not around to check.
pytestmark = pytest.mark.skipif(not MANIFEST.exists(), reason="server.json is only in a checkout")


@pytest.fixture(scope="module")
def record() -> dict:
    return json.loads(MANIFEST.read_text())


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


def test_the_image_carries_the_records_name(record):
    label = re.search(r'^LABEL io\.modelcontextprotocol\.server\.name="([^"]+)"$', DOCKERFILE.read_text(), re.M)
    assert label, "the image has no io.modelcontextprotocol.server.name label"
    assert label.group(1) == record["name"]
    # The last stage is the image that ships; a label in an earlier one is lost.
    assert DOCKERFILE.read_text().rindex("LABEL io.modelcontextprotocol") > DOCKERFILE.read_text().rindex("\nFROM ")


def test_the_name_is_one_this_repository_may_publish(record):
    # Signing in from the workflow grants io.github.<owner>/ and nothing else.
    assert record["name"].startswith("io.github.aderaaij/")
    assert record["repository"] == {"url": "https://github.com/aderaaij/loopback-training-server", "source": "github"}


def test_the_description_fits(record):
    assert 1 <= len(record["description"]) <= 100


def test_the_package_is_this_image_at_the_records_version(record):
    (package,) = record["packages"]
    assert package["registryType"] == "oci"
    assert package["identifier"] == f"{IMAGE}:{record['version']}"
    assert re.fullmatch(r"\d+\.\d+\.\d+", record["version"])
    assert package["transport"] == {**package["transport"], "type": "streamable-http", "url": "http://localhost:8001/mcp"}


def test_the_remote_is_the_users_own_address(record):
    (remote,) = record["remotes"]
    assert remote["type"] == "streamable-http"
    # There is no hosted Loopback, so the whole host is the user's to fill in.
    assert remote["url"] == "https://{host}/mcp"
    assert remote["variables"]["host"]["isRequired"] is True


def test_every_placeholder_is_declared(record):
    transports = [record["remotes"][0], record["packages"][0]["transport"]]
    for transport in transports:
        assert _placeholders(transport["url"]) <= set(transport.get("variables", {}))
        for header in transport.get("headers", []):
            assert _placeholders(header.get("value", "")) <= set(header.get("variables", {}))


def test_the_token_is_marked_secret_and_optional(record):
    for transport in (record["remotes"][0], record["packages"][0]["transport"]):
        (header,) = transport["headers"]
        assert header["name"] == "Authorization"
        assert header["isSecret"] is True
        # Claude and ChatGPT sign in with OAuth and send no token of their own.
        assert header.get("isRequired", False) is False
        assert header["variables"]["token"]["isSecret"] is True


def test_the_release_workflow_points_the_record_at_the_same_image():
    workflow = WORKFLOW.read_text()
    assert f'.packages[0].identifier = "{IMAGE}:" + $v' in workflow
    assert "mcp-publisher login github-oidc" in workflow
