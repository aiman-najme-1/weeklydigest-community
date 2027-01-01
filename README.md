# WeeklyDigest Community

[العربية](docs/ar.md) · [Русский](docs/ru.md) · [Choose your feeds](docs/sources.md) · [Contribute](CONTRIBUTING.md)

A local RSS and Atom reader for people who catch up once a week. Bring together seven days of science, technology, economy and sports coverage. Search across publishers, save articles across languages, and take a Markdown reading list to class.

<img src="weeklydigest/static/observatory.svg" width="420" alt="The observatory in Lantern Vale, the fictional town in the sample edition">

**English, Arabic and Russian** each have their own feeds and a complete sample edition. The Arabic layout reads right to left. Use the same browser to keep bookmarks and preferences. There is no sign-in, API key, AI subscription or JavaScript build step.

## Run locally

Download the [source ZIP](https://github.com/aiman-najme-1/weeklydigest-community/archive/refs/heads/main.zip) and extract it, or clone this repository. Open a terminal in the folder containing `pyproject.toml`. Use Python 3.11 or newer and a modern browser. Installation needs access to Python packages.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m weeklydigest
```

**Linux and macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -m weeklydigest
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Keep the terminal open while reading. Press Ctrl+C to stop. After installation, only the last command is needed. Add `--offline` to disable feed requests entirely or `--port 9000` if the default port is busy.

## Try it in a minute

1. **Explore the sample.** Each edition has twelve fictional stories. Choose English, press `/` and search for `observatory`. Open the story and save it with the bookmark button.
2. **Change languages.** Switch to العربية and open **المحفوظات**. Your saved English story still has a sample label. Changing language always returns the main view to sample mode.
3. **Choose live reading.** Return to **هذا الأسبوع** and click **جلب الأخبار**. Open **المصادر** to see how many articles each source returned, its update time and any failures.
4. **Take a reading list with you.** Select a topic or enter search terms. **Export** downloads all matching results as Markdown, including matches beyond the visible cards. Live stories link back to the publisher.

## What makes the digest useful

- **One week, one result per normalized link.** The reader drops undated, future and older entries and removes common tracking parameters. A publisher may supply fewer than seven days of articles.
- **Visible source health.** You can distinguish fresh articles from cached copies. After a failed fetch, a previous snapshot may be used for up to 24 hours with a warning. A missing feed leaves the other sources readable.
- **Your choice of publishers.** Use the [source guide](docs/sources.md) to replace the bundled feeds using a local JSON file. Excerpts come from the feeds. The app does not translate or generate summaries.
- **Local by default.** The sample requires no publisher connection. Live requests go from your machine to the selected publishers. Saved snapshots remain in this browser profile. Feed data lives in a separate SQLite cache. See [data flow and retention](docs/architecture.md).

## Project and maintenance

This is a new implementation of the idea behind my [university WeeklyDigest prototype](https://github.com/aiman-najme-1/WeeklyDigest). The two projects have separate code, histories and release processes. The Community edition is designed for individual readers and for contributors who want to work on multilingual feed parsing and accessible local software. I used Codex to help implement and test this edition.

**Primary maintainer** · [Aiman Najme](https://github.com/aiman-najme-1)

Read the [contribution guide](CONTRIBUTING.md) to run tests or suggest a change. See the [security policy](SECURITY.md) for private reporting and the [changelog](CHANGELOG.md) for release notes.

The software is available under the [MIT license](LICENSE). Publishers retain rights to their content. Respect feed terms and keep personal exports private.
