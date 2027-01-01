export const categories = ["all", "science", "technology", "economy", "sports"];

function fold(text) {
  return text.toLowerCase().normalize("NFKD")
    .replace(/[\u064b-\u065f\u0670\u0640]/gu, "").normalize("NFC").replace(/ё/gu, "е");
}

export function filtered(rows, topic, query) {
  const words = fold(query).trim().split(/\s+/u).filter(Boolean);
  return rows.filter(row => {
    if (topic !== "all" && topic !== row.category) return false;
    const body = fold([row.title, row.source, row.summary].join(" "));
    return words.every(word => body.includes(word));
  });
}

export function safeLink(text) {
  // Match the server's article link rules before URL can silently repair malformed input.
  if (typeof text !== "string" || text.length > 4096 || /[\s\\\x00-\x1f\x7f]/u.test(text)) return null;
  const authority = /^https?:\/\/([^/?#]+)/i.exec(text)?.[1];
  if (!authority || authority.includes("@") || authority.endsWith(":")) return null;
  try {
    const url = new URL(text);
    if (url.port === "0") return null;
    return url.href;
  } catch {
    return null;
  }
}

export function validSaved(row) {
  return ["en", "ar", "ru"].includes(row?.language) &&
    ["sample", "live"].includes(row.mode) && categories.slice(1).includes(row.category) &&
    typeof row.id === "string" && /^[a-f0-9]{24}$/.test(row.id) &&
    ["title", "source", "summary", "published_at"].every(
      key => typeof row[key] === "string" && row[key].length <= 4096
    ) && row.title.trim() !== "" && row.source.trim() !== "" &&
    Boolean(safeLink(row.url)) && Number.isFinite(Date.parse(row.published_at));
}

export function keyFor(row) {
  return [row.mode, row.language, row.id].join("/");
}

// Escape publisher text in the Markdown file, including embedded HTML and links.
export function markdown(rows, caption, labels) {
  const plain = value => String(value).replace(/\s+/gu, " ").trim()
    .replace(/[!#*+\-.<>[\]\\_`|~&=]/gu, char => "\\" + char);
  const blocks = rows.map(row => {
    const url = safeLink(row.url);
    const link = row.mode === "live" && url ? "\n\n<" + url.replace(/[<>]/g,"") + ">" : "";
    const meta = [labels[row.mode], row.source, row.published_at].map(plain).join(" · ");
    return "## " + plain(row.title) + "\n\n" + meta + "\n\n" + plain(row.summary) + link;
  });
  return "# " + plain(caption) + "\n\n" + blocks.join("\n\n---\n\n") + "\n";
}
