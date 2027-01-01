"""Exercise the CLI and ASGI boundary without opening a socket."""

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from weeklydigest import __main__ as cli
from weeklydigest.app import create_app
from weeklydigest.config import load_sources
from weeklydigest.feeds import FeedError

BASE = "http://127.0.0.1"
READER = {"X-WeeklyDigest": "reader", "Origin": BASE}
FEED = {"language": "en", "name": "Field", "category": "science", "url": "https://example.org/a"}


def config(tmp_path, rows):
    path = tmp_path / "sources.json"
    path.write_text(json.dumps(rows), encoding="utf-8-sig")
    return path


def forbidden(url, *, source):
    pytest.fail("A blocked or offline request must never fetch feeds")


def test_cli_honors_local_configuration_and_loopback(monkeypatch, tmp_path):
    path = config(tmp_path, [FEED])
    cache = tmp_path / "cache.sqlite"
    params = ["--sources", str(path), "--cache", str(cache), "--port", "9876"]
    monkeypatch.setattr(sys, "argv", ["weeklydigest", *params])
    launch = {}
    monkeypatch.setattr(cli.uvicorn, "run", lambda app, **kw: launch.update(app=app, **kw))
    cli.main()
    assert (launch["host"], launch["port"]) == ("127.0.0.1", 9876)
    assert launch["proxy_headers"] is False and launch["access_log"] is False
    with TestClient(launch["app"], base_url=BASE) as client:
        assert client.get("/api/digest/en").json()["live_available"] is True
        assert client.get("/api/digest/ar").json()["live_available"] is False
    assert not cache.exists()


@pytest.mark.parametrize(
    "args", [["--port", "0"], ["--port", "65536"], ["--offline", "--sources", "feeds.json"]]
)
def test_cli_rejects_bad_options(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["weeklydigest", *args])
    monkeypatch.setattr(cli.uvicorn, "run", lambda *a, **kw: pytest.fail("Unexpected launch"))
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2


def test_source_config_validates_and_redacts(tmp_path):
    assert {s["language"] for s in load_sources()} == {"ar", "en", "ru"}
    for bad in [
        {"url": "https://name:hidden@example.org/feed"},
        {"url": "http://example.org/hidden"},
        {"url": "https://127.0.0.1/hidden"},
        {"name": "hidden\nunsafe"},
        {"category": "hidden"},
        {"language": "hidden"},
        {"unrecognized": "hidden"},
    ]:
        with pytest.raises(ValueError) as exc:
            load_sources(config(tmp_path, [{**FEED, **bad}]))
        assert "hidden" not in repr(exc.value)
    for duplicate in [
        {"name": " FIELD ", "url": "https://example.org/b"},
        {"name": "Another", "url": "https://EXAMPLE.org/a#section"},
    ]:
        with pytest.raises(ValueError, match="entry 2"):
            load_sources(config(tmp_path, [FEED, {**FEED, **duplicate}]))


def test_offline_never_loads_config_or_touches_cache(tmp_path):
    db = tmp_path / "unused.sqlite"
    app = create_app(offline=True, sources=tmp_path / "missing", db_path=db, fetcher=forbidden)
    with TestClient(app, base_url=BASE) as client:
        assert client.get("/api/health").json()["offline"] is True
        for language in ("ar", "en", "ru"):
            path = f"/api/digest/{language}"
            data = client.get(path).json()
            assert data["mode"] == "sample" and not data["live_available"]
            assert {row["language"] for row in data["articles"]} == {language}
            assert client.post(path, headers=READER).status_code == 403
        assert client.get("/api/digest/fr").status_code == 422
        assert client.post("/api/digest/fr", headers=READER).status_code == 422
    assert not db.exists()


def test_host_headers_and_same_origin_requirement(tmp_path):
    app = create_app(db_path=tmp_path / "cache", fetcher=forbidden)
    with TestClient(app, base_url=BASE) as client:
        headers = client.get("/api/digest/en").headers
        assert "frame-ancestors 'none'" in headers["content-security-policy"]
        assert "connect-src 'self'" in headers["content-security-policy"]
        assert headers["referrer-policy"] == "no-referrer"
        assert headers["cache-control"] == "no-store"
        assert headers["x-content-type-options"] == "nosniff"
        assert client.get("/api/health", headers={"Host": "example.org"}).status_code == 400
        for request_headers in [
            {},
            {**READER, "Origin": "https://example.org"},
            {**READER, "Origin": "null"},
            {**READER, "Sec-Fetch-Site": "cross-site"},
        ]:
            denied = client.post("/api/digest/en", headers=request_headers)
            assert denied.status_code == 403
            assert "access-control-allow-origin" not in denied.headers


def test_partial_results_cooldown_cache_and_refresh(tmp_path):
    path = config(
        tmp_path,
        [
            FEED,
            {**FEED, "name": "Pace", "url": "https://example.org/b"},
            {**FEED, "language": "ru", "name": "Other"},
        ],
    )
    now = 100
    calls = []
    published = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()

    def fetch(url, *, source):
        calls.append(source)
        if source == "Pace" or now >= 160:
            raise FeedError("private diagnostic")
        return [
            {
                "title": "Latest",
                "url": url,
                "source": source,
                "summary": "",
                "published_at": published,
            }
        ]

    app = create_app(sources=path, db_path=tmp_path / "cache", fetcher=fetch, clock=lambda: now)
    with TestClient(app, base_url=BASE) as client:
        assert client.post("/api/digest/ar", headers=READER).status_code == 403
        live = client.post("/api/digest/en", headers=READER)
        assert live.status_code == 200 and live.json()["mode"] == "live"
        assert "private diagnostic" not in live.text
        assert [s["status"] for s in live.json()["sources"]] == ["fresh", "error"]
        now = 129
        blocked = client.post("/api/digest/en?refresh=true", headers=READER)
        assert blocked.status_code == 429 and "retry-after" in blocked.headers
        now = 130
        cached = client.post("/api/digest/en", headers=READER).json()
        assert [s["status"] for s in cached["sources"]] == ["cached", "error"]
        assert sorted(calls) == ["Field", "Pace", "Pace"]
        now = 160
        refresh = client.post("/api/digest/en?refresh=true", headers=READER).json()
        assert [s["status"] for s in refresh["sources"]] == ["stale", "error"]
        assert refresh["articles"] == cached["articles"] == live.json()["articles"]
        assert client.get("/api/digest/en").json()["mode"] == "sample"


def test_concurrent_reads_are_refused_without_waiting(tmp_path):
    started, release = threading.Event(), threading.Event()

    def waiting(url, *, source):
        started.set()
        assert release.wait(5)
        return []

    path = config(tmp_path, [FEED, {**FEED, "language": "ar"}])
    app = create_app(sources=path, db_path=tmp_path / "cache", fetcher=waiting)
    with TestClient(app, base_url=BASE) as client, ThreadPoolExecutor(1) as pool:
        busy = pool.submit(client.post, "/api/digest/en", headers=READER)
        try:
            assert started.wait(5)
            conflict = client.post("/api/digest/ar", headers=READER)
            assert conflict.status_code == 409 and conflict.json()["detail"] == "reader_busy"
        finally:
            release.set()
        assert busy.result(timeout=5).status_code == 200
        assert client.post("/api/digest/ar", headers=READER).status_code == 200
