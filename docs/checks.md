# Reader verification

Use a fresh browser profile or a separate port such as `python -m weeklydigest --offline --port 8766`. Open [the local reader](http://127.0.0.1:8766/) at that port. The checks work with fictional stories. No publisher connection is required.

| Action | Expected result |
| --- | --- |
| Select English and search for `observatory` | The lead story about the night sky matches. The title opens a summary. |
| Bookmark it, reload and open Saved | The sample is still available and marked as a sample. |
| Open a second tab at the same address and save another story | Both tabs show both entries under Saved. Remove the test bookmarks when done. |
| Choose العربية and narrow the window to 375 pixels | The page reads right to left. The header, search and topic controls remain reachable. |
| Choose Русский and press `/` | The field Поиск новостей receives focus. A query with no matches shows a localized empty state. |
| Open a story with the keyboard and press Esc | The dialog closes and focus returns to its trigger. |
| Select a topic and export | The Markdown file contains matching stories, including hidden matches beyond the first page. Samples have no outbound article link. |
| Look for a feed request control in offline mode | It is absent. The sample and saved list remain usable. |

## Optional publisher check

Stop the offline process, start `python -m weeklydigest` and open [port 8765](http://127.0.0.1:8765/). Choose a language and request live feeds. Check the source status and timestamp for each row. Failed sources should be visible. Results vary with network access and publication dates. Leave at least 30 seconds between requests for the same edition.

For reproducible tests of expired caches, failed downloads, malformed documents or denied origins, run the [automated suite](../CONTRIBUTING.md#local-setup).
