# Choose your feeds

WeeklyDigest starts with fictional sample articles. Choose live reading to request feeds for the selected language. The [bundled list](../weeklydigest/sources.json) contains public feed URLs. Publishers can change or withdraw a feed at any time.

## Use a local list

Save this example as `my-feeds.json` in your working directory. It selects one English science feed from the bundled list.

```json
[
  {
    "name": "NASA",
    "language": "en",
    "category": "science",
    "url": "https://www.nasa.gov/feed/"
  }
]
```

Start the installed reader from the same directory.

```sh
weeklydigest --sources my-feeds.json
```

Open [the reader](http://127.0.0.1:8765), choose English and select **Read live feeds**. Open **Sources** to check the NASA row. Arabic and Russian still have samples. A custom file replaces the whole bundled list. Restart after editing it. To use the bundled list again, launch without `--sources`.

Use `weeklydigest --offline` to disable feed requests entirely. The CLI accepts either `--offline` or `--sources` in a single launch.

## File format

Use a UTF-8 JSON array of 1–24 objects, up to 64 KiB in total. A UTF-8 byte order mark is accepted. Each object needs exactly four fields. Use printable strings without line breaks.

| Field | Accepted values |
| --- | --- |
| `name` | Display name of 1–60 characters after trimming outer whitespace |
| `language` | `en`, `ar` or `ru` |
| `category` | `technology`, `economy`, `science` or `sports` |
| `url` | Absolute public HTTPS feed URL on port 443, at most 4,096 characters before and after normalization |

Each language permits up to eight feeds. Within one language, names must be unique ignoring case, and URLs must be unique after normalization. The reader normalizes the host and default port and removes fragments and common tracking parameters such as `utm_source`. The chosen language assigns the feed to an edition. The reader does not translate or detect the language of individual articles.

Use direct RSS 2.0 or Atom feed URLs. Avoid credentials, private feeds and URL tokens. The local cache stores the normalized feed URL. Use feeds for personal reading and respect each publisher's terms. Keep cached articles and exports private. The project license covers the software and grants no right to redistribute publisher content.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The launch fails on an entry number | Count from one. Check the four keys, exact spellings, duplicate names and URLs, and the per-language limit. A malformed file stops startup. |
| Live reading is unavailable | Check that the selected language has at least one configured feed and that the app started without `--offline`. |
| A source shows **Unavailable** (`error`) | Check its direct feed URL. It must return HTTP 200 without redirects or compression. Private network destinations, invalid certificates, timeouts and responses over 2 MiB are rejected. |
| A source shows **Older copy** (`stale`) | A request failed. The reader kept the last successful snapshot, at most 24 hours old. Check its update time before relying on it. |
| A source has zero articles | Check the computer clock and the feed's dates. Entries need a title, an absolute HTTP or HTTPS link and a date with a time zone within the last seven days. The reader examines the first 500 entries per feed. |
| Refresh is busy or rate limited | Let the current read finish. Wait at least 30 seconds from the previous live request for that language. |
| The cache never seems to work | Choose a writable local file with `--cache my-cache.sqlite3`. A successful feed read can still appear when saving the cache fails. |

See [how the reader works](architecture.md) for cache timing, source counts and local data locations.
