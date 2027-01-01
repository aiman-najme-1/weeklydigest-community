# How WeeklyDigest works

WeeklyDigest runs as one Python process on your computer. The CLI starts Uvicorn on `127.0.0.1` with port `8765` by default. FastAPI serves the browser interface and a small JSON API. There are no user accounts or scheduled background updates.

## Request flow

| Route | Result |
| --- | --- |
| `GET /api/health` | Application version, status and offline flag |
| `GET /api/digest/{language}` | Fictional sample stories and an indication of whether live reading is available. This skips the feed cache and network. |
| `POST /api/digest/{language}` | Live edition from configured feeds, using the cache when eligible |
| `POST /api/digest/{language}?refresh=true` | Live edition with a new fetch attempt even for a recent cache entry |

The supported languages are `en`, `ru` and `ar`. A live request needs the `X-WeeklyDigest: reader` header. The app checks browser origin and fetch metadata when supplied. Browser requests cannot add feed URLs. The server loads the [source configuration](sources.md) at startup.

Only one live digest can run at a time in the process. A competing request receives HTTP 409. Each language also has a 30-second cooldown measured from the start of an accepted request, including cache hits and failed reads. An early repeat receives HTTP 429. A disabled edition receives HTTP 403. The sample route remains available.

## From feed to article

1. The engine selects up to eight configured feeds for the requested language. It looks up each feed separately in SQLite. Up to four workers fetch missing or expired feeds concurrently.
2. The downloader gives each feed a 10-second network budget covering DNS, connection, TLS and response reading. It checks all resolved addresses and connects directly to the first approved address. It uses the original hostname for certificate verification. There are no automatic retries, redirects or proxy requests. The budget applies per download. Queuing, parsing and storage can add time to a digest.
3. The parser accepts up to 2 MiB of uncompressed RSS or Atom XML. It rejects DTDs, entity declarations and external references. Limits include 64 nested levels, 25,000 elements and attributes combined, and the first 500 entries. Publisher titles and descriptions become plain text limited to 250 and 2,000 characters respectively. The server never downloads the linked article pages.
4. The engine uses one UTC reference time per digest. It includes both ends of the interval from exactly seven days earlier through that reference time. It skips missing, ambiguous or future dates. Each source count reflects qualifying entries before duplicate removal.
5. The engine sorts by publication time, newest first. It keeps the newest copy of each normalized URL and derives a stable article ID from that URL. Distinct URLs for the same story can survive. The duplicate count records the rows removed. A feed may expose only part of the week.

## Cache behavior

The default SQLite file is `~/.weeklydigest/cache.sqlite3`, under the current user's home directory. Change it with `--cache PATH`. The cache key combines source name, normalized URL, category and language. A successful response replaces that source's snapshot, even when it contains zero qualifying articles. Failed requests leave the last stored success unchanged.

| Source status | Meaning |
| --- | --- |
| `sample` | Generated example data without a publisher update time |
| `fresh` | The current request successfully fetched and parsed this feed |
| `cached` | A successful snapshot less than one hour old was reused |
| `stale` | A fetch failed and a stored success no more than 24 hours old was available. This can happen during a forced refresh within the first hour. |
| `error` | The request failed and there was no usable fallback. This source contributes no articles. |

`generated_at` is the digest reference time. Each live source's `updated_at` identifies the last successful snapshot used. It is empty when there is no usable snapshot. Future cache timestamps are ignored. The seven-day window is checked again on every cache read. A failed source can coexist with successful ones. If all fail without usable snapshots, the API returns an empty live digest with source statuses.

A locked, missing or unreadable cache can cause a new download. A write failure still allows the current results to display. The reuse limits govern eligibility only. Older rows may remain on disk until replaced or the file is removed.

## Browser and disk

The browser uses `localStorage` for language, theme and saved article snapshots. Snapshots include the title, summary, source, URL, publication time, category, language, mode and article ID. The saved list distinguishes sample and live articles and can outlive the seven-day feed window.

Storage belongs to the browser profile and origin. Changing the port or switching between `localhost` and `127.0.0.1` can make a saved list appear empty. Search and topic filters run in the browser. **Export** downloads the filtered articles as a local Markdown file with links for live stories.

To clear saved articles and preferences, clear site data for the reader's origin. To clear the feed cache, stop the reader and remove its SQLite file. Manage downloaded exports separately. See the [security policy](../SECURITY.md) for the trust boundary and private reporting guidance.
