"""Engine tests use only local files and injected fetchers."""

import json
import re
import threading
from datetime import UTC, datetime, timedelta, timezone

import pytest

from weeklydigest.engine import build_digest
from weeklydigest.feeds import FeedError

NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
FEED = {"name": "Field", "url": "https://example.org/a", "category": "science", "language": "en"}
OTHER = {**FEED, "name": "Pace", "url": "https://example.org/b", "category": "sports"}


def article(slug, published=NOW, source="Field"):
    return {
        "title": slug,
        "url": f"https://example.org/{slug}",
        "source": source,
        "published_at": published.isoformat(),
        "summary": "A test story.",
    }


def good(url, *, source):
    return [article("story", source=source)]


def failed(url, *, source):
    raise FeedError("private diagnostic detail")


def forbidden(url, *, source):
    pytest.fail("No network work was expected")


def digest(path, feeds=None, *, now=NOW, fetcher=good, language="en", **options):
    return build_digest(
        [FEED] if feeds is None else feeds,
        db_path=path,
        now=now,
        fetcher=fetcher,
        language=language,
        **options,
    )


def statuses(output):
    return [source["status"] for source in output["sources"]]


def test_sample_bypasses_network_and_cache_even_when_empty_or_refreshing(tmp_path):
    path = tmp_path / "offline" / "digest.sqlite"
    samples = [
        {**article("story"), "language": "en", "category": "sports"},
        {**article("wrong-language"), "language": "ar", "category": "sports"},
        {**article("unlisted"), "language": "en", "category": "other"},
    ]
    result = digest(path, [], samples=samples, fetcher=forbidden, refresh=True)
    assert result["mode"] == "sample"
    assert result["language"] == "en"
    assert [row["title"] for row in result["articles"]] == ["story"]
    assert result["sources"] == [
        {
            "name": "Field",
            "category": "sports",
            "status": "sample",
            "count": 1,
            "updated_at": None,
        }
    ]
    empty = digest(path, samples=[], fetcher=forbidden)
    assert empty["mode"] == "sample" and not empty["articles"] and not empty["sources"]
    assert not path.parent.exists()


def test_utc_window_is_inclusive_and_rechecked_on_cache_hit(tmp_path):
    path = tmp_path / "digest.sqlite"
    start = NOW - timedelta(days=7)
    offset = timezone(timedelta(hours=5))

    def dated(url, *, source):
        return [
            article("expired", start - timedelta(microseconds=1)),
            article("begin", start.astimezone(offset)),
            article("future", NOW + timedelta(microseconds=1)),
            article("end"),
            article("missing-zone", NOW.replace(tzinfo=None)),
            {**article("invalid"), "published_at": "yesterday"},
            {**article("invalid-url"), "url": "javascript:void(0)"},
        ]

    first = digest(path, now=NOW.astimezone(offset), fetcher=dated)
    assert first["generated_at"] == "2026-12-31T12:00:00Z"
    assert [row["title"] for row in first["articles"]] == ["end", "begin"]
    later = digest(path, now=NOW + timedelta(minutes=5), fetcher=forbidden)
    assert [row["title"] for row in later["articles"]] == ["end"]
    assert later["sources"][0]["count"] == 1
    with pytest.raises(ValueError):
        digest(path, now=NOW.replace(tzinfo=None), fetcher=forbidden)


def test_normalized_duplicates_keep_newest_copy_and_stable_id(tmp_path):
    path = tmp_path / "digest.sqlite"

    def overlap(url, *, source):
        if source == "Field":
            return [article("story?a=1", NOW - timedelta(hours=1))]
        return [
            {
                **article("updated", source=source),
                "url": "https://EXAMPLE.org:443/story?utm_source=weekly&a=1#headline",
            },
            article("story?a=2", NOW - timedelta(hours=2), source),
        ]

    result = digest(path, [FEED, OTHER], fetcher=overlap)
    assert result["duplicates"] == 1
    assert [s["count"] for s in result["sources"]] == [1, 2]
    top, second = result["articles"]
    assert top["url"] == "https://example.org/story?a=1"
    assert (top["title"], top["source"], top["category"]) == ("updated", "Pace", "sports")
    assert re.fullmatch("[a-f0-9]{16,64}", top["id"])
    assert top["id"] != second["id"]
    single = digest(path, fetcher=forbidden)
    assert single["articles"][0]["id"] == top["id"]
    assert single["articles"][0]["source"] == "Field"


def test_cache_boundaries_and_errors_never_extend_the_last_success(tmp_path):
    path = tmp_path / "cache" / "digest.sqlite"
    live = digest(path)
    assert live["mode"] == "live" and statuses(live) == ["fresh"]
    valid = digest(path, now=NOW + timedelta(seconds=3599), fetcher=forbidden)
    assert statuses(valid) == ["cached"]
    assert valid["articles"] == live["articles"]
    forced = digest(path, refresh=True, fetcher=failed)
    assert statuses(forced) == ["stale"]
    for hours in (1, 24):
        fallback = digest(path, now=NOW + timedelta(hours=hours), fetcher=failed)
        assert statuses(fallback) == ["stale"]
        assert fallback["sources"][0]["updated_at"] == live["generated_at"]
        assert fallback["articles"] == live["articles"]
    for instant in (NOW - timedelta(seconds=1), NOW + timedelta(days=1, seconds=1)):
        unavailable = digest(path, now=instant, fetcher=failed)
        assert statuses(unavailable) == ["error"]
        assert unavailable["sources"][0]["updated_at"] is None
        assert not unavailable["articles"]


def test_explicit_refresh_saves_even_a_successful_empty_feed(tmp_path):
    path = tmp_path / "digest.sqlite"
    digest(path)
    later = NOW + timedelta(minutes=1)
    fresh = digest(path, now=later, refresh=True, fetcher=lambda url, *, source: [])
    assert statuses(fresh) == ["fresh"]
    cached = digest(path, now=later, fetcher=forbidden)
    assert statuses(cached) == ["cached"]
    assert cached["sources"][0]["updated_at"] == fresh["generated_at"]
    assert not cached["articles"]


@pytest.mark.parametrize(
    "change",
    [
        {"url": "https://example.org/renamed"},
        {"name": "Another"},
        {"category": "sports"},
        {"language": "ru"},
    ],
)
def test_cache_key_includes_every_source_dimension(tmp_path, change):
    path = tmp_path / "digest.sqlite"
    digest(path)
    new = {**FEED, **change}
    result = digest(path, [new], language=new["language"], fetcher=failed)
    assert statuses(result) == ["error"] and not result["articles"]


def test_live_selection_partial_results_and_redacted_failures(tmp_path):
    path = tmp_path / "digest.sqlite"
    ignored = [{**FEED, "language": "ru"}, {**FEED, "category": "anything"}]
    all_failed = digest(path, [FEED, OTHER, *ignored], fetcher=failed)
    assert not all_failed["articles"]
    assert statuses(all_failed) == ["error", "error"]
    assert "private diagnostic" not in json.dumps(all_failed)
    assert not path.exists()
    digest(path)
    partial = digest(path, [FEED, OTHER, FEED, *ignored], fetcher=failed)
    assert statuses(partial) == ["cached", "error"]
    assert len(partial["articles"]) == 1
    retry = digest(path, [FEED, OTHER])
    assert statuses(retry) == ["cached", "fresh"]


def test_broken_cache_is_not_fatal_or_overwritten(tmp_path):
    path = tmp_path / "digest.sqlite"
    path.write_bytes(b"not a database")
    assert statuses(digest(path)) == ["fresh"]
    assert path.read_bytes() == b"not a database"


def test_network_work_is_concurrent_and_bounded(tmp_path):
    path = tmp_path / "digest.sqlite"
    feeds = [{**FEED, "name": str(i), "url": FEED["url"] + str(i)} for i in range(8)]
    wave = threading.Barrier(4, timeout=5)
    workers = set()
    lock = threading.Lock()

    def synchronized(url, *, source):
        with lock:
            workers.add(threading.get_ident())
        wave.wait()
        return [article(source, source=source)]

    output = digest(path, feeds, fetcher=synchronized)
    assert len(workers) == 4
    assert statuses(output) == ["fresh"] * 8
    assert [item["name"] for item in output["sources"]] == [str(i) for i in range(8)]
    with pytest.raises(ValueError):
        digest(path, [*feeds, OTHER], fetcher=forbidden)
