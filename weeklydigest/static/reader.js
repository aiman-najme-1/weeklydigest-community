import { copy } from "./strings.js";
import { categories, filtered, keyFor, markdown, safeLink, validSaved } from "./library.js";

const $ = id => document.getElementById(id);
const node = (tag, cls, text) => {
  const item = document.createElement(tag);
  if (cls) item.className = cls;
  if (text !== undefined) item.textContent = text;
  return item;
};
const paths = {
  home: "M4 4h16v16H4zM8 8h4v4H8zM15 8h2m-2 4h2M8 16h9",
  bookmark: "M6 4q0-1 1-1h10q1 0 1 1v17l-6-4-6 4Z",
  rss: "M4 5a15 15 0 0 1 15 15M4 11a9 9 0 0 1 9 9M6 19a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
  globe: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18",
  moon: "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2",
  export: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  refresh: "M4 11a8 8 0 0 1 14-4l2 3m0-6v6h-6M20 14a8 8 0 0 1-14 3l-2-3m0 6v-6h6",
  close: "M6 6l12 12m0-12L6 18",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  help: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3v.1"
};
function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  for (const [k,v] of Object.entries({ viewBox:"0 0 24 24", fill:"none", stroke:"currentColor",
    "stroke-linecap":"round", "stroke-linejoin":"round", "stroke-width":"1.8", "aria-hidden":"true" })) {
    svg.setAttribute(k, v);
  }
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  return svg;
}

const storage = {
  read(key, fallback) {
    try { return JSON.parse(localStorage.getItem("wd." + key)) ?? fallback; }
    catch { return fallback; }
  },
  save(key, value) {
    try { localStorage.setItem("wd." + key, JSON.stringify(value)); return true; }
    catch { return false; }
  }
};
const preference = storage.read("language", navigator.language.slice(0, 2));
let lang = Object.hasOwn(copy, preference) ? preference : "en";
let text = copy[lang];
let dark = storage.read("dark", false) === true;
let edition = null;
let topic = "all";
let tab = "week";
let loading = false;
let failure = "";
let limit = 10;
function readLibrary() {
  const rows = storage.read("bookmarks", []);
  return new Map((Array.isArray(rows) ? rows : []).filter(validSaved).map(r => [keyFor(r), r]));
}
let saved = readLibrary();
const dateText = (date, time=false) => new Date(date).toLocaleString(lang, {
  day:"numeric", month:"short", ...(time ? {hour:"2-digit", minute:"2-digit"} : {})
});
const label = (el, name) => {
  el.title = name;
  el.setAttribute("aria-label", name);
};
function button(caption, cls, action) {
  const b = node("button", cls, caption);
  b.addEventListener("click", action);
  return b;
}
function applyTheme() {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").replaceChildren(icon(dark ? "sun" : "moon"));
  label($("theme"), dark ? text.light : text.dark);
}
function localize() {
  text = copy[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  $("lang").value = lang;
  document.querySelectorAll("[data-t]").forEach(el => {el.textContent = text[el.dataset.t];});
  document.querySelectorAll("[data-i]").forEach(el => {
    if (!el.dataset.t) el.replaceChildren();
    el.prepend(icon(el.dataset.i));
  });
  label($("close"), text.close);
  label($("refresh"), text.refresh);
  label($("topics"), text.all);
  $("query").placeholder = text.query;
  $("query").setAttribute("aria-label", text.query);
  applyTheme();
}
let toastId;
function toast(message) {
  clearTimeout(toastId);
  $("toast").textContent = message;
  $("toast").hidden = false;
  toastId = setTimeout(() => { $("toast").hidden = true; }, 2500);
}
function inspect(title, ...children) {
  const h = node("h2", "", title);
  h.id = "modalHeading";
  $("content").replaceChildren(h, ...children);
  $("panel").showModal();
}
function showSources() {
  if (!edition) return;
  const lines = edition.sources.map(source => {
    const row = node("div", "sourceLine");
    const detail = node("div");
    const title = node("strong", "", source.name);
    title.dir = "auto";
    detail.append(title, node("small", "", [text[source.category],source.count,
      source.updated_at && dateText(source.updated_at, true)].filter(v => v != null).join(" · ")));
    const state = ["fresh","cached"].includes(source.status) ? "badge live" : "badge";
    row.append(detail, node("span",state,text[source.status]));
    return row;
  });
  inspect(text.sources, node("p","description", text.sourceHint), ...lines,
    node("small","description",text.duplicate + " · " + edition.duplicates));
}
function meta(row, compact=false) {
  const m = node("div","meta");
  const category = node("span","eyebrow",text[row.category]);
  category.dataset.category = row.category;
  const stamp = node("time", "", dateText(row.published_at));
  stamp.dateTime = row.published_at;
  stamp.title = dateText(row.published_at,true);
  m.append(category);
  if (!compact) m.append(node("span","sep","·"),node("bdi","",row.source));
  m.append(node("span","sep","·"),stamp);
  if (tab === "saved" && row.mode === "sample") m.append(node("span","badge",text.sample));
  return m;
}
function toggle(row, btn) {
  const wantSaved = btn.getAttribute("aria-pressed") !== "true";
  const apply = () => writeBookmark(row, btn, wantSaved);
  // Serialize edits across tabs where supported. Always merge against the latest snapshot.
  if (navigator.locks) navigator.locks.request("wd.bookmarks", apply).catch(() => toast(text.storage));
  else apply();
}
function writeBookmark(row, btn, wantSaved) {
  const key = keyFor(row);
  const next = readLibrary();
  if (wantSaved) next.set(key, row);
  else next.delete(key);
  if (!storage.save("bookmarks", [...next.values()])) {
    if ($("panel").open) $("panel").close();
    toast(text.storage);
    return;
  }
  saved = next;
  const active = saved.has(key);
  if (tab === "saved" && !active && $("panel").open) $("panel").close();
  if (tab === "saved" && !active) {
    render();
    $("stories").focus({preventScroll:true});
  } else {
    document.querySelectorAll("[data-bookmark]").forEach(el => {
      if (el.dataset.bookmark === key) updateBookmark(el,row);
    });
    btn.focus({preventScroll:true});
  }
  toast(active ? text.added : text.removed);
}
function updateBookmark(btn,row) {
  const on = saved.has(keyFor(row));
  label(btn,(on ? text.remove : text.save) + " · " + row.title);
  btn.setAttribute("aria-pressed", String(on));
}
function bookmark(row) {
  const btn = button("", "icon", () => toggle(row,btn));
  btn.addEventListener("sync-bookmark", () => updateBookmark(btn,row));
  btn.dataset.bookmark = keyFor(row);
  btn.append(icon("bookmark"));
  updateBookmark(btn,row);
  return btn;
}
function openStory(row) {
  const info = node("p","description",row.summary || text.noSummary);
  info.dir = "auto";
  const actions = node("div","bottom");
  const link = safeLink(row.url);
  if (row.mode === "live" && link) {
    const a = node("a","primary",text.original + " ↗");
    a.href = link;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    actions.append(a);
  } else actions.append(node("span","badge",text.sample));
  actions.append(bookmark(row));
  inspect(row.title, meta(row),info,actions);
  $("modalHeading").dir = "auto";
}
function story(row, lead) {
  const art = node("article",lead ? "lead" : "card");
  const copyBox = lead ? node("div","copy") : art;
  if (lead) {
    const visual = node("div","visual");
    const image = node("img");
    image.src = "/static/observatory.svg";
    image.alt = "";
    visual.append(image);
    art.append(visual,copyBox);
  }
  const title = node(lead ? "h2" : "h3");
  const open = () => openStory(row);
  const link = button(row.title, "linkTitle clamp", open);
  link.dir = "auto";
  title.append(link);
  const desc = node("p","summary", row.summary || text.noSummary);
  desc.dir = "auto";
  const footer = node("div","bottom");
  const read = button(lead ? text.read : row.source,"read",open);
  read.append(icon("arrow"));
  label(read,text.peek+" · "+row.title);
  footer.append(read,bookmark(row));
  copyBox.append(meta(row,!lead),title,desc,footer);
  return art;
}
function viewRows() {
  const rows = tab === "saved" ? [...saved.values()].reverse() : edition?.articles || [];
  return filtered(rows,topic,$("query").value);
}
function renderResults() {
  const target = $("stories");
  const rows = viewRows();
  $("export").disabled = loading || !rows.length;
  $("more").hidden = rows.length <= limit;
  target.replaceChildren();
  if (!rows.length) {
    let title = text.empty;
    if (tab === "saved" && !saved.size) title = text.noSaved;
    else if (tab === "week" && !edition?.articles.length) title = loading ? text.wait : failure || text.noFeed;
    target.append(node("p","empty",title));
    return;
  }
  const lead = tab === "week" && edition?.mode === "sample" && topic === "all" && !$("query").value;
  if (lead) target.append(story(rows[0],true));
  const top = node("div","storyTop");
  const rest = rows.slice(lead ? 1 : 0, limit);
  const grid = node("div","grid");
  if (rest.length) {
    top.append(node("h2","",lead ? text.others : text[topic]),
      node("span","number",text.count + " · " + (rows.length - Number(lead))));
    for (const row of rest) grid.append(story(row,false));
    target.append(top,grid);
  }
}
function render() {
  const live = edition?.mode === "live";
  const library = tab === "saved";
  const date = edition?.generated_at ? new Date(edition.generated_at) : new Date();
  $("dates").textContent = library ? text.local :
    dateText(date.getTime() - 7*86400000) + " — " + dateText(date) + " " + date.getFullYear();
  $("heading").textContent = library ? text.savedHeading : text.heading;
  for (const id of ["week","saved"]) $(id).setAttribute("aria-pressed",String(tab === id));
  $("mode").className = "badge" + (live && !library ? " live" : "");
  $("mode").textContent = library ? text.saved : live ? text.live : text.sample;
  $("status").textContent = loading ? text.wait : library ? text.savedNote :
    live ? text.liveNote + " · " + dateText(date,true) : !edition ? "" :
      text.sampleNote + (edition.live_available ? "" : " " + text.offlineNote);
  const warning = failure || (live && edition.sources.some(s=>["stale","error"].includes(s.status)) ? text.partial : "");
  $("warning").textContent = warning;
  $("warning").hidden = !warning || library || loading;
  $("sources").disabled = !edition || loading;
  $("switch").hidden = library || (edition?.live_available === false);
  $("switch").replaceChildren(icon(live ? "home" : "rss"),!edition ? text.retry : live ? text.example : text.fetch);
  $("refresh").hidden = library || !live;
  for (const id of ["lang","refresh","switch","week","saved"]) $(id).disabled = loading;
  $("stories").setAttribute("aria-busy", String(loading));
  $("topics").replaceChildren(...categories.map(category => {
    const item = button(text[category],"",() => {
      topic = category;
      limit = 10;
      $("topics").querySelectorAll("button").forEach(el=>el.setAttribute("aria-pressed",String(el===item)));
      renderResults();
    });
    item.setAttribute("aria-pressed", String(topic === category));
    return item;
  }));
  renderResults();
}
function reset() {
  topic = "all";
  limit = 10;
  $("query").value = "";
}
async function load(live=false, refresh=false) {
  if (loading) return;
  loading = true;
  failure = "";
  render();
  try {
    const response = await fetch("/api/digest/" + lang + (refresh ? "?refresh=true" : ""), {
      method: live ? "POST" : "GET",
      headers: {"X-WeeklyDigest":"reader"},
      signal: AbortSignal.timeout(30000)
    });
    if (!response.ok) {
      failure = ({403:text.offlineNote,409:text.busy,429:text.cooldown})[response.status] || text.timeout;
      return;
    }
    const result = await response.json();
    if (result.mode !== (live ? "live" : "sample") || result.language !== lang) throw Error();
    result.articles = result.articles.map(row => ({...row, mode:result.mode}));
    edition = result;
    if (!refresh) reset();
  } catch {
    failure = text.timeout;
  } finally {
    loading = false;
    render();
  }
}
window.addEventListener("storage", event => {
  if (event.key !== "wd.bookmarks" && event.key !== null) return;
  saved = readLibrary();
  if (tab === "saved") renderResults();
  document.querySelectorAll("[data-bookmark]").forEach(el => el.dispatchEvent(new Event("sync-bookmark")));
});
$("theme").onclick = () => { dark = !dark; storage.save("dark",dark);applyTheme(); };
$("lang").onchange = e => {
  lang = e.target.value;
  storage.save("language",lang);
  edition = null;
  tab = "week";
  reset();
  localize();
  load();
};
for (const id of ["week","saved"]) $(id).onclick = () => {tab=id;reset();render();};
$("query").oninput = () => {limit=10;renderResults();};
$("more").onclick = () => {
  const before = $("stories").querySelectorAll("article").length;
  limit += 12;
  renderResults();
  $("stories").querySelectorAll(".linkTitle")[before]?.focus({preventScroll:true});
};
$("switch").onclick = () => load(edition?.mode === "sample");
$("refresh").onclick = () => load(true,true);
$("sources").onclick = showSources;
$("help").onclick = () => inspect(text.help,...[text.choose,text.privacy,text.how,text.retention].map(p=>node("p","description",p)));
$("close").onclick = () => $("panel").close();
$("export").onclick = () => {
  const output = markdown(viewRows(),$("heading").textContent,text);
  const file = URL.createObjectURL(new Blob([output], {type:"text/markdown;charset=utf-8"}));
  const a = node("a");
  a.href = file;
  a.download = "weeklydigest-" + (tab === "saved" ? "saved" : edition.mode + "-" + lang) + ".md";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(file),1000);
};
document.addEventListener("keydown",event => {
  if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey &&
      event.target !== $("query") && !$("panel").open) {
    event.preventDefault();
    $("query").focus();
  }
});
localize();
load();
