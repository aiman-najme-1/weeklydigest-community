"""Source lists are local operator files. URLs never come from the web API."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from .feeds import FeedError, normalize_url

ROOT = Path(__file__).parent
LANGUAGES = ("ar", "en", "ru")
CATEGORIES = ("science", "technology", "economy", "sports")


def load_sources(path: Path | None = None) -> list[dict]:
    path = path or ROOT / "sources.json"
    try:
        if path.stat().st_size > 65536:
            raise ValueError
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        raise ValueError("Check your local source file (UTF-8 JSON, maximum 64 KiB).") from None
    if not isinstance(data, list) or not 1 <= len(data) <= 24:
        raise ValueError("Provide 1 to 24 feed entries.")
    entries = []
    for index, item in enumerate(data, 1):
        try:
            if not isinstance(item, dict) or set(item) != {"name", "language", "category", "url"}:
                raise ValueError
            if any(
                not isinstance(value, str) or not value.isprintable() for value in item.values()
            ):
                raise ValueError
            lang, name = item["language"], item["name"].strip()
            if (
                lang not in LANGUAGES
                or not 1 <= len(name) <= 60
                or item["category"] not in CATEGORIES
            ):
                raise ValueError
            url = normalize_url(item["url"])
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.port is not None:
                raise ValueError
            siblings = [entry for entry in entries if entry["language"] == lang]
            if len(siblings) >= 8 or any(
                other["name"].casefold() == name.casefold() or other["url"] == url
                for other in siblings
            ):
                raise ValueError
            entries.append(dict(item, name=name, url=url))
        except (FeedError, ValueError, UnicodeError):
            raise ValueError(
                f"Invalid or duplicate feed at entry {index}. See docs/sources.md."
            ) from None
    return entries
