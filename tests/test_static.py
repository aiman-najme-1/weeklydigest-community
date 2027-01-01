"""Check the assets a browser needs, including when served from a wheel."""

import pytest
from fastapi.testclient import TestClient

from weeklydigest import __version__
from weeklydigest.app import create_app


@pytest.mark.parametrize(
    ("path", "types"),
    [
        ("/", {"text/html"}),
        ("/static/reader.css", {"text/css"}),
        ("/static/reader.js", {"application/javascript", "text/javascript"}),
        ("/static/strings.js", {"application/javascript", "text/javascript"}),
        ("/static/library.js", {"application/javascript", "text/javascript"}),
        ("/static/observatory.svg", {"image/svg+xml"}),
        ("/static/logo.svg", {"image/svg+xml"}),
    ],
)
def test_browser_assets(path, types):
    with TestClient(create_app(offline=True), base_url="http://127.0.0.1") as client:
        response = client.get(path)
        assert response.status_code == 200 and response.content
        assert response.headers["content-type"].split(";")[0] in types
        assert response.headers["x-content-type-options"] == "nosniff"


def test_shell_and_version():
    with TestClient(create_app(offline=True), base_url="http://127.0.0.1") as client:
        assert client.get("/api/health").json()["version"] == __version__
        page = client.get("/").text
        assert 'type="module" src="/static/reader.js"' in page
        for language in ("ar", "ru", "en"):
            assert f'value="{language}"' in page
        assert client.get("/static/sources.json").status_code == 404
