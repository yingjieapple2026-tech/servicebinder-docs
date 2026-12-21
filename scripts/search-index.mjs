// Finalize the public export, after the router has written actual HTML.
// Commit page-dates.json with content changes. A clean rebuild keeps its dates.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const read = file => readFileSync(file, "utf8");
const ledger = fileURLToPath(new URL("./page-dates.json", import.meta.url));
const xml = text => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const header = '<?xml version="1.0" encoding="UTF-8"?>\n';
const ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"';
const privatePaths = ["api", "admin", "login", "account", "dashboard", "user", "auth"];

export function maps(rows, base) {
  const opening = header + "<urlset " + ns + ">\n";
  const closing = "</urlset>\n";
  const chunks = [];
  let lines = [], size = 0;
  const flush = () => {
    chunks.push(opening + lines.join("") + closing);
    lines = []; size = 0;
  };
  for (const { loc, lastmod } of rows) {
    const row = "  <url><loc>" + xml(loc) + "</loc><lastmod>" + lastmod + "</lastmod></url>\n";
    const bytes = Buffer.byteLength(row);
    if (lines.length === 50000 || size + bytes + Buffer.byteLength(opening + closing) > 50 * 1024 ** 2) flush();
    lines.push(row);
    size += bytes;
  }
  flush();
  if (chunks.length === 1) return { "sitemap.xml": chunks[0] };
  const files = {};
  let index = header + "<sitemapindex " + ns + ">\n";
  chunks.forEach((body, i) => {
    const name = "sitemap-" + (i + 1) + ".xml";
    files[name] = body;
    index += "  <sitemap><loc>" + xml(base + name) + "</loc></sitemap>\n";
  });
  files["sitemap.xml"] = files["sitemap-index.xml"] = index + "</sitemapindex>\n";
  return files;
}

function robots(base) {
  const prefix = new URL(base).pathname;
  // Consecutive agent lines share one group, so named crawlers inherit exclusions.
  const bots = ["*", "Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ClaudeBot", "Claude-SearchBot", "PerplexityBot", "CCBot"];
  return [
    ...bots.map(bot => "User-Agent: " + bot),
    "Allow: /",
    ...["_next/static/", "assets/", "images/", "fonts/", "samples/", "favicon", "icon-", "apple-touch-icon", "og-card.png", "og-image.png"]
      .map(dir => "Allow: " + prefix + dir),
    ...privatePaths.flatMap(path => ["Disallow: " + prefix + path + "$", "Disallow: " + prefix + path + "/"]),
    "Disallow: " + prefix + "*?*", "", "Sitemap: " + base + "sitemap.xml", "",
  ].join("\n");
}

function attrs(tag) {
  return Object.fromEntries([...tag.matchAll(/([\w:-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))/g)]
    .map(([, key, , a, b, c]) => [key.toLowerCase(), a ?? b ?? c]));
}

function inspect(file, loc) {
  const html = read(file);
  const head = html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1] || "";
  const tags = [...head.matchAll(/<meta\s[^>]*>/gi)].map(([tag]) => attrs(tag));
  const get = key => tags.filter(t => (t.name || t.property)?.toLowerCase() === key).map(t => t.content?.trim());
  if (tags.some(t => t["http-equiv"]?.toLowerCase() === "refresh" ||
      /^(robots|googlebot|bingbot)$/i.test(t.name) && /\b(noindex|none)\b/i.test(t.content))) return;
  const links = [...head.matchAll(/<link\s[^>]*>/gi)].map(([tag]) => attrs(tag));
  const canonical = links.filter(t => t.rel === "canonical").map(t => new URL(t.href).href);
  assert.deepEqual(canonical, [loc], "Invalid self-canonical " + loc);
  const titles = [...head.matchAll(/<title>([^<]+)<\/title>/gi)].map(m => m[1].trim());
  assert(titles.length === 1 && titles[0], "Invalid title " + loc);
  for (const key of ["description", "og:title", "og:description", "og:url", "og:image", "twitter:card"]) {
    assert(get(key).length === 1 && get(key)[0], "Invalid " + key + " " + loc);
  }
  assert.equal(new URL(get("og:url")[0]).href, loc);
  assert.equal(new URL(get("og:image")[0]).protocol, "https:");
  // Ignore build identifiers, navigation, styles, script bundles and analytics.
  const content = (html.split(/<body\b[^>]*>/i)[1] || "")
    .replace(/<(script|style|nav|footer|svg)\b[^>]*>[\s\S]*?<\/\1>/gi, " ")
    .replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
  const description = get("description")[0];
  const sha = createHash("sha256").update(JSON.stringify([titles[0], description, content])).digest("hex");
  return { title: titles[0], description, sha };
}

export function writeIndex(dir, base, eligible, { keepExtension = false } = {}) {
  base = base.replace(/\/?$/, "/");
  const url = new URL(base);
  assert(url.protocol === "https:" && !url.search && !url.hash);
  if (url.hostname.endsWith(".example")) return; // Keep the preview's Disallow: /.
  const dates = JSON.parse(read(ledger));
  const updates = {}, rows = [], titles = new Set(), descriptions = new Set();
  const redirects = join(dir, "_redirects");
  const rules = existsSync(redirects) ? read(redirects).split(/\r?\n/).map(l => l.trim().split(/\s+/))
    .filter(([src, dst, code]) => src.startsWith("/") && dst && (!code || /^[34]/.test(code))) : [];
  const files = readdirSync(dir, { recursive: true }).filter(f => f.endsWith(".html")).sort();
  const publicSet = eligible && new Set(eligible);
  for (const file of files) {
    if (/^(?:404(?:\/|\.html)|500(?:\/|\.html)|_next\/|_not-found|node_modules\/|scripts\/|\.git\/)/.test(file)) continue;
    const route = file.replace(/(^|\/)index\.html$/, "$1").replace(/\.html$/, keepExtension ? ".html" : "");
    if (privatePaths.includes(route.split("/")[0])) {
      assert(/<meta\s+name="robots"\s+content="noindex,\s*nofollow"/i.test(read(join(dir, file))), "Missing private page noindex,nofollow: " + file);
      continue;
    }
    const loc = new URL(route, base).href;
    assert(loc.startsWith(base) && !/[?#]/.test(loc));
    if (publicSet && !publicSet.has(loc)) continue;
    if (rules.some(([path]) => path.endsWith("*") ? new URL(loc).pathname.startsWith(path.slice(0,-1)) : path === new URL(loc).pathname)) continue;
    const page = inspect(join(dir, file), loc);
    if (!page) continue;
    assert(!titles.has(page.title) && !descriptions.has(page.description), "Duplicate metadata: " + loc);
    titles.add(page.title); descriptions.add(page.description);
    const key = "/" + route;
    const old = dates[key];
    const lastmod = old?.sha === page.sha ? old.lastmod : new Date().toISOString().slice(0,10);
    assert(/^\d{4}-\d{2}-\d{2}$/.test(lastmod) && new Date(lastmod).toISOString().startsWith(lastmod) && Date.parse(lastmod) <= Date.now());
    updates[key] = { lastmod, sha: page.sha };
    rows.push({ loc, lastmod });
  }
  assert(rows.length && new Set(rows.map(r => r.loc)).size === rows.length, "Empty or duplicate sitemap");
  if (publicSet) assert.deepEqual(new Set(rows.map(r => r.loc)), publicSet, "Check the public route list against HTML, redirects and noindex");
  for (const [name, body] of Object.entries(maps(rows, base))) writeFileSync(join(dir, name), body);
  writeFileSync(join(dir, "robots.txt"), robots(base));
  writeFileSync(ledger, JSON.stringify(updates, null, 2) + "\n");
  console.log("Validated " + rows.length + " public pages for " + base);
}

writeIndex(".", "https://yingjieapple2026-tech.github.io/servicebinder-docs/", null, { keepExtension: true });
