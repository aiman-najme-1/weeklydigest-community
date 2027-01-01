from collections import Counter
from datetime import UTC, datetime, timedelta, timezone

from weeklydigest.examples import sample_articles

NOW = datetime(2026, 1, 1, 0, 15, 41, 987654, tzinfo=UTC)
LANGUAGES = ("en", "ru", "ar")
SOURCES = {
    "science": "Field Notes",
    "technology": "Circuit",
    "economy": "Ledger",
    "sports": "Pace",
}


def test_complete_editions_and_sources():
    articles = sample_articles(NOW)
    assert Counter(row["language"] for row in articles) == dict.fromkeys(LANGUAGES, 12)
    for language in LANGUAGES:
        edition = [row for row in articles if row["language"] == language]
        assert [row["category"] for row in edition] == list(SOURCES) * 3
        assert len({row["title"] for row in edition}) == 12
        for row in edition:
            assert set(row) == {
                "title",
                "url",
                "summary",
                "published_at",
                "source",
                "category",
                "language",
            }
            assert row["source"] == SOURCES[row["category"]]
            assert row["title"].strip() and row["summary"].strip()

    leads = {
        lang: next(a["title"] for a in articles if a["language"] == lang) for lang in LANGUAGES
    }
    assert "night sky" in leads["en"] and 40 <= len(leads["en"]) <= 58
    assert "неба" in leads["ru"]
    assert "السماء" in leads["ar"]


def test_editions_share_recent_publication_times_in_utc():
    articles = sample_articles(NOW)
    reference = NOW.replace(microsecond=0)
    expected_times = [row["published_at"] for row in articles if row["language"] == "en"]
    for language in LANGUAGES:
        times = [row["published_at"] for row in articles if row["language"] == language]
        assert times == expected_times
        assert all(t.endswith("Z") and "." not in t for t in times)
        ages = [reference - datetime.fromisoformat(t) for t in times]
        assert ages[:2] == [timedelta(hours=1), timedelta(hours=3)]
        assert ages == sorted(set(ages))
        assert timedelta(days=5) < ages[-1] < timedelta(days=6)


def test_same_instant_gives_same_examples_across_time_zones():
    expected = sample_articles(NOW)
    assert sample_articles(NOW.astimezone(timezone(timedelta(hours=-7)))) == expected
    assert sample_articles(NOW.replace(tzinfo=None)) == expected


def test_unique_example_links_stay_stable_and_results_are_independent():
    first = sample_articles(NOW)
    later = sample_articles(NOW + timedelta(days=90))
    assert len({row["url"] for row in first}) == len(first)
    for a, b in zip(first, later, strict=True):
        assert a["url"].startswith(f"https://example.org/{a['language']}/")
        assert a["url"] == b["url"]
        assert a["published_at"] != b["published_at"]
    first[0]["title"] = "modified locally"
    assert sample_articles(NOW)[0]["title"] == later[0]["title"]
