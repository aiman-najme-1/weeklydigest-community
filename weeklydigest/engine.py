"""Build a seven-day digest from local samples or configured feeds."""

import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from .feeds import FeedError, fetch_feed, normalize_url

_CATEGORIES = frozenset({"technology", "economy", "science", "sports"})
_WINDOW = timedelta(days=7)
_TTL = timedelta(hours=1)
_MAX_AGE = timedelta(hours=24)
_MAX_ITEMS = 500
_MAX_SOURCES = 8
_WORKERS = 4


class _Source(NamedTuple):
    name: str
    url: str
    category: str
    language: str


class _Snapshot(NamedTuple):
    status: str
    updated: datetime | None
    articles: list[dict]


def _utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("A publication or cache time must include a time zone")
    return parsed.astimezone(UTC)


def _iso(instant: datetime) -> str:
    return instant.isoformat().replace("+00:00", "Z")


def _articles(rows: list[dict], source: _Source, now: datetime) -> list[dict]:
    """Apply the same window and URL rules to samples, cache hits and fresh rows."""
    start = now - _WINDOW
    articles = []
    for row in rows[:_MAX_ITEMS]:
        if not isinstance(row, dict):
            continue
        title, url = row.get("title"), row.get("url")
        if not isinstance(title, str) or not title.strip() or not isinstance(url, str):
            continue
        try:
            published = _utc(row.get("published_at"))
            if not start <= published <= now:
                continue
            url = normalize_url(url)
        except (FeedError, TypeError, ValueError, OverflowError):
            continue
        summary = row.get("summary")
        articles.append(
            {
                "id": hashlib.sha256(url.encode("utf-8")).hexdigest()[:24],
                "title": title.strip()[:500],
                "url": url,
                "summary": summary.strip()[:2000] if isinstance(summary, str) else "",
                "published_at": _iso(published),
                "source": source.name,
                "category": source.category,
                "language": source.language,
            }
        )
    return articles


def _read_cache(path: Path, sources: list[_Source], now: datetime) -> dict:
    cached = {}
    try:
        if not path.is_file():
            return cached
        with closing(sqlite3.connect(path, timeout=1)) as db:
            for source in sources:
                row = db.execute(
                    """SELECT updated, items FROM feed_cache
                       WHERE name=? AND url=? AND category=? AND language=?""",
                    source,
                ).fetchone()
                if row is None:
                    continue
                try:
                    updated = _utc(row[0])
                    if not now - _MAX_AGE <= updated <= now:
                        continue
                    items = json.loads(row[1])
                    if not isinstance(items, list) or not all(
                        isinstance(item, dict)
                        and item.get("source") == source.name
                        and item.get("category") == source.category
                        and item.get("language") == source.language
                        for item in items
                    ):
                        continue
                except (TypeError, ValueError, OverflowError, RecursionError):
                    continue
                cached[source] = _Snapshot("cached", updated, _articles(items, source, now))
    except (OSError, sqlite3.Error):
        # A missing table, locked database or corrupt file is a cache miss.
        pass
    return cached


def _save_cache(path: Path, fresh: dict[_Source, _Snapshot]) -> None:
    if not fresh:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=1)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS feed_cache (
                    name TEXT NOT NULL, url TEXT NOT NULL, category TEXT NOT NULL,
                    language TEXT NOT NULL, updated TEXT NOT NULL, items TEXT NOT NULL,
                    PRIMARY KEY (name, url, category, language)
                )
            """)
            db.executemany(
                """INSERT OR REPLACE INTO feed_cache
                   (name, url, category, language, updated, items) VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (*source, _iso(result.updated), json.dumps(result.articles, ensure_ascii=False))
                    for source, result in fresh.items()
                ],
            )
    except (OSError, sqlite3.Error):
        # The fetched results are still usable without persistent storage.
        pass


def _live(sources: list[_Source], now: datetime, path: Path, refresh: bool, fetcher) -> dict:
    cached = _read_cache(path, sources, now)
    pending = [
        source
        for source in sources
        if refresh or source not in cached or now - cached[source].updated >= _TTL
    ]
    if not pending:
        return cached

    def request(source: _Source) -> _Snapshot:
        try:
            rows = fetcher(source.url, source=source.name)
        except (FeedError, OSError):
            rows = None
        if isinstance(rows, list):
            return _Snapshot("fresh", now, _articles(rows, source, now))
        if source in cached:
            return cached[source]._replace(status="stale")
        return _Snapshot("error", None, [])

    # Only network work is concurrent. SQLite stays on the calling thread.
    with ThreadPoolExecutor(max_workers=min(len(pending), _WORKERS)) as pool:
        results = dict(zip(pending, pool.map(request, pending)))
    _save_cache(path, {key: value for key, value in results.items() if value.status == "fresh"})
    return {source: results[source] if source in results else cached[source] for source in sources}


def build_digest(
    feeds: list[dict],
    *,
    language: str,
    now: datetime,
    db_path: Path,
    refresh: bool = False,
    samples: list[dict] | None = None,
    fetcher=fetch_feed,
) -> dict:
    """Count in-window rows per source before keeping the newest copy of each URL."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(UTC)
    if samples is not None:
        groups = {}
        for row in samples:
            if row.get("language") == language and row.get("category") in _CATEGORIES:
                source = _Source(row["source"], "", row["category"], language)
                groups.setdefault(source, []).append(row)
        snapshots = {
            source: _Snapshot("sample", None, _articles(rows, source, now))
            for source, rows in groups.items()
        }
    else:
        sources = list(
            dict.fromkeys(
                _Source(feed["name"], feed["url"], feed["category"], language)
                for feed in feeds
                if feed.get("language") == language and feed.get("category") in _CATEGORIES
            )
        )
        if len(sources) > _MAX_SOURCES:
            raise ValueError("At most eight feeds per language are supported")
        snapshots = _live(sources, now, db_path, refresh, fetcher)

    articles = [row for result in snapshots.values() for row in result.articles]
    articles.sort(key=lambda row: (_utc(row["published_at"]), row["url"]), reverse=True)
    unique = {}
    for article in articles:
        unique.setdefault(article["url"], article)
    return {
        "language": language,
        "mode": "sample" if samples is not None else "live",
        "generated_at": _iso(now),
        "articles": list(unique.values()),
        "sources": [
            {
                "name": source.name,
                "category": source.category,
                "status": result.status,
                "count": len(result.articles),
                "updated_at": _iso(result.updated) if result.updated else None,
            }
            for source, result in snapshots.items()
        ],
        "duplicates": len(articles) - len(unique),
    }
