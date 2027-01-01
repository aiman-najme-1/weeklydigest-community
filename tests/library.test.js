import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  categories, filtered, keyFor, markdown, safeLink, validSaved
} from "../weeklydigest/static/library.js";
import { copy } from "../weeklydigest/static/strings.js";

const story = Object.freeze({
  id: "abcdef0123456789abcdef01", language: "en", mode: "live", category: "science",
  title: "Lunar mission", source: "Observatory", summary: "A new telescope",
  url: "https://example.org/moon", published_at: "2025-02-01T10:30:00Z"
});

test("search combines all terms across fields with the selected topic, preserving order", () => {
  const rows = [story, { ...story, category: "technology" }, { ...story, summary: "" }];
  assert.deepEqual(filtered(rows, "all", " \n "), rows);
  assert.deepEqual(filtered(rows, "all", "  Telescope\nLUNAR   observatory "), rows.slice(0, 2));
  assert.deepEqual(filtered(rows, "science", "scope"), [story]);
  assert.deepEqual(filtered(rows, "sports", "lunar"), []);
});

test("Russian search matches ё and е in both directions, including decomposed ё", () => {
  const rows = ["Полёт", "Полет", "Поле\u0308т"].map(title => ({ title }));
  for (const query of ["ПОЛЕТ", "полёт", "поле\u0308т"]) {
    assert.deepEqual(filtered(rows, "all", query), rows);
  }
  assert.deepEqual(filtered([{ title: "май" }], "all", "маи"), []);
});

test("Arabic search ignores vowel marks and tatweel in either the story or the query", () => {
  const rows = [{ title: "العِلْـمُ" }, { title: "العلم" }];
  assert.deepEqual(filtered(rows, "all", "العلم"), rows);
  assert.deepEqual(filtered(rows, "all", "العِـلْم"), rows);
});

test("stored stories round-trip, deduplicate and stay separate by language and mode", () => {
  const rows = [story, { ...story, mode: "sample" }, { ...story, language: "ru" }, story];
  const saved = JSON.parse(JSON.stringify(rows)).filter(validSaved);
  assert.deepEqual(saved, rows);
  assert.equal(new Set(saved.map(keyFor)).size, 3);
  assert.ok(validSaved({ ...story, language: "ar", summary: "" }));
});

test("malformed bookmarks are skipped without interrupting the rest of the list", () => {
  const bad = [
    { language: "fr" }, { category: "all" }, { mode: "other" }, { id: "short" },
    { id: [story.id] }, { id: { toString: null } }, { source: null }, { source: "" }, { title: "  " },
    { summary: "x".repeat(4097) }, { url: "data:text/plain,story" },
    { published_at: "bad date" }, { published_at: [story.published_at] }, { published_at: 1 }
  ].map(fields => ({ ...story, ...fields }));
  assert.deepEqual([null, {}, ...bad, story].filter(validSaved), [story]);
});

test("article links allow absolute HTTP(S) without credentials", () => {
  assert.equal(safeLink("HTTPS://EXAMPLE.ORG:443/news?id=2"), "https://example.org/news?id=2");
  assert.equal(safeLink("http://example.org"), "http://example.org/");
  for (const url of [
    "/relative", "//example.org", "javascript:void(0)", "data:text/plain,hello", "file:///a",
    "https://name@example.org", "https://:pass@example.org", "https://example.org:0/",
    "https:example.org", "https://example.org/one\ntwo", "https://example.org\\path", [story.url],
    "https://@example.org", "https:///example.org", "https://example.org:", story.url + "a".repeat(4096)
  ]) {
    assert.equal(safeLink(url), null, String(url));
  }
});

test("Markdown preserves labels and emits only valid live destinations", () => {
  const rows = [
    story, { ...story, mode: "sample", url: "https://example.org/sample" },
    { ...story, url: "javascript:void(0)" }
  ];
  const output = markdown(rows, copy.ar.savedHeading, copy.ar);
  assert.ok(output.startsWith("# " + copy.ar.savedHeading + "\n"));
  assert.ok(output.includes(copy.ar.sample) && output.includes(copy.ar.live));
  assert.deepEqual(output.match(/^<.*>$/gm), ["<https://example.org/moon>"]);
  assert.doesNotMatch(output, /example\.org\/sample|javascript:/);
});

test("Markdown escapes publisher formatting, HTML and extra headings", () => {
  const row = {
    ...story, title: "Start\n## Fake", source: "<b>source</b>",
    summary: "![image](path)\n\n---\n[link](path) *bold* &amp;"
  };
  const output = markdown([row], "News", copy.en);
  assert.ok(output.includes("## Start \\#\\# Fake"));
  assert.ok(output.includes("\\<b\\>source\\</b\\>"));
  assert.ok(output.includes("\\!\\[image\\](path) \\-\\-\\- \\[link\\](path) \\*bold\\* \\&amp;"));
});

test("all three editions cover the same labels, topics and static interface strings", () => {
  const html = readFileSync(new URL("../weeklydigest/static/index.html", import.meta.url), "utf8");
  const keys = [...html.matchAll(/data-t="([^"]+)"/g)].map(match => match[1]);
  assert.deepEqual(Object.keys(copy).sort(), ["ar", "en", "ru"]);
  for (const [language, labels] of Object.entries(copy)) {
    assert.deepEqual(Object.keys(labels).sort(), Object.keys(copy.en).sort());
    for (const key of [...keys, ...categories, ...Object.keys(labels)]) {
      assert.ok(typeof labels[key] === "string" && labels[key].trim(), language + "." + key);
    }
  }
});
