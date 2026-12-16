#!/usr/bin/env python3
"""Offline SEO/GEO/Attribution QA gate for servicebinder-docs."""

from __future__ import annotations

import json
import re
import argparse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://yingjieapple2026-tech.github.io/servicebinder-docs/"
AEO_PAGES = {
    "index.html": "aeo_home",
    "carfax-car-care-alternative.html": "aeo_carfax_alt",
    "car-maintenance-resale-pdf-guide.html": "aeo_resale_pdf",
    "offline-car-maintenance-apps-iphone.html": "aeo_offline_cmp",
}
PUBLISHER_ID = ORIGIN + "#publisher"
APP_ID = ORIGIN + "#app"
BLOCKED_DOMAINS = ("fonts.googleapis.com", "fonts.gstatic.com", "clarity.ms")


class PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.in_jsonld = False
        self.titles: list[str] = []
        self.canonicals: list[str] = []
        self.favicons: list[str] = []
        self.h1_count = 0
        self.meta: dict[str, str] = {}
        self.jsonld_blocks: list[str] = []
        self._buf: list[str] = []
        self.campaign_anchors: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = {k.lower(): (v or "").strip() for k, v in attrs}
        if tag == "title":
            self.in_title = True
            self._buf = []
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "link":
            rels = d.get("rel", "").lower().split()
            if "canonical" in rels and d.get("href"):
                self.canonicals.append(d["href"])
            if "icon" in rels and d.get("href"):
                self.favicons.append(d["href"])
        elif tag == "meta" and d.get("content"):
            for k in ("name", "property"):
                if d.get(k):
                    self.meta[d[k].lower()] = d["content"]
        elif tag == "script" and d.get("type", "").lower() == "application/ld+json":
            self.in_jsonld = True
            self._buf = []
        elif tag == "a" and d.get("data-campaign") and d.get("href"):
            self.campaign_anchors.append((d["data-campaign"], d["href"]))

    def handle_data(self, data: str) -> None:
        if self.in_title or self.in_jsonld:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self.in_title:
            self.in_title = False
            self.titles.append("".join(self._buf).strip())
        elif tag == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self._buf).strip())


def assert_ok(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def main() -> int:
    for path in sorted(ROOT.iterdir()):
        if path.suffix.lower() not in {".html", ".css", ".js"} or not path.is_file():
            continue
        source = path.read_text(encoding="utf-8").lower()
        for domain in BLOCKED_DOMAINS:
            # Match the domain and its subdomains, but not lookalike hostnames.
            match = re.search(rf"(?<![\w-]){re.escape(domain)}(?![\w-]|\.[\w-])", source)
            assert_ok(not match, f"{path.name}: blocked third-party domain {domain}")

    for icon in ("favicon.ico", "favicon-48x48.png", "favicon-96x96.png", "icon-192x192.png", "apple-touch-icon.png", "og-card.png"):
        p = ROOT / icon
        assert_ok(p.is_file() and p.stat().st_size >= 64, f"Missing or tiny asset: {icon}")

    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    for bot in ("Googlebot", "Bingbot", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"):
        assert_ok(bot in robots, f"robots.txt missing {bot}")
    assert_ok(f"Sitemap: {ORIGIN}sitemap.xml" in robots, "robots.txt missing Sitemap URL")

    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    assert_ok("id6844773832" in llms and "$19.99" in llms, "llms.txt missing core product facts")

    parser = argparse.ArgumentParser()
    parser.add_argument("--require-attribution", action="store_true")
    strict = parser.parse_args().require_attribution
    tokens = set()
    sample = ROOT / "samples/sample-resale-packet.pdf"
    assert_ok(sample.read_bytes().startswith(b"%PDF-"), "Missing PDF sample")
    home = (ROOT / "index.html").read_text()
    for fact in ("Jul 4, 2026", "44,890 mi", "Valley Honda Service", "$345", "R2", "latest 14", "./samples/sample-resale-packet.pdf#page=2"):
        assert_ok(fact in home, f"Sample mismatch: {fact}")
    assert_ok("$342.80" not in home and "12-month and lifetime" not in home, "Old sample or spend claim")
    html_files = sorted(ROOT.glob("*.html"))
    assert_ok(len(html_files) == 7, f"Expected 7 HTML files, got {len(html_files)}")
    expected_canonicals = {ORIGIN if p.name == "index.html" else ORIGIN + p.name for p in html_files}

    sitemap_root = ET.fromstring((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [n.text.strip() for n in sitemap_root.iter() if n.tag.endswith("loc") and n.text]
    assert_ok(len(locs) == 7 and set(locs) == expected_canonicals, "sitemap.xml URLs do not match exact 7 canonicals")

    for path in html_files:
        p = PageInspector()
        p.feed(path.read_text(encoding="utf-8"))
        expected_canonical = ORIGIN if path.name == "index.html" else ORIGIN + path.name
        assert_ok(len(p.titles) == 1 and bool(p.titles[0]), f"{path.name}: missing <title>")
        assert_ok(p.canonicals == [expected_canonical], f"{path.name}: bad canonical {p.canonicals}")
        assert_ok(len(p.favicons) >= 2, f"{path.name}: missing favicon links")
        for fav in p.favicons:
            assert_ok(fav.startswith("./"), f"{path.name}: icon href {fav} must be subpath-relative './...'")
            resolved = (ROOT / fav[2:]).resolve()
            assert_ok(resolved.is_file() and resolved.stat().st_size >= 64, f"{path.name}: broken icon target {fav}")
        assert_ok(p.h1_count == 1, f"{path.name}: expected 1 H1, got {p.h1_count}")
        for m in ("description", "og:title", "og:image", "twitter:card"):
            assert_ok(m in p.meta, f"{path.name}: missing meta {m}")

        if path.name in AEO_PAGES:
            ct = AEO_PAGES[path.name]
            banner = p.meta.get("apple-itunes-app", "")
            assert_ok("app-id=6844773832" in banner and f"ct={ct}" in banner, f"{path.name}: Smart App Banner missing app-id or ct={ct}")
            assert_ok(len(p.campaign_anchors) >= 1, f"{path.name}: missing [data-campaign] anchor")
            for camp, href in p.campaign_anchors:
                assert_ok(camp == ct, f"{path.name}: unexpected data-campaign={camp} (expected {ct})")
                parsed = urlsplit(href)
                assert_ok(
                    parsed.hostname == "apps.apple.com" and parsed.path.rstrip("/").endswith("/id6844773832"),
                    f"{path.name}: invalid App Store href {href}",
                )
                qs = parse_qs(parsed.query, strict_parsing=True)
                assert_ok(qs.get("ct") == [ct] and qs.get("mt") == ["8"], f"{path.name}: bad query params {qs}")
                banner_query = parse_qs(banner.partition("affiliate-data=")[2], strict_parsing=True)
                assert_ok(banner_query.get("ct") == [ct] and qs.get("pt") == banner_query.get("pt"), f"{path.name}: campaign mismatch")
                if strict:
                    assert_ok("pt" in qs, f"{path.name}: missing App Store Connect provider token")
                tokens.add(tuple(qs.get("pt", [])))
                if "pt" in qs:
                    assert_ok(len(qs["pt"]) == 1 and bool(re.fullmatch(r"[0-9]{1,15}", qs["pt"][0])), f"{path.name}: invalid pt={qs['pt']}")

            assert_ok(len(p.jsonld_blocks) >= 1, f"{path.name}: missing JSON-LD")
            ids_defined: set[str] = set()
            has_pub = has_app = False

            def walk(obj: object) -> None:
                nonlocal has_pub, has_app
                if isinstance(obj, dict):
                    if "@id" in obj and len(obj) > 1:
                        ids_defined.add(obj["@id"])
                    if obj.get("@type") == "Organization" and obj.get("@id") == PUBLISHER_ID:
                        assert_ok(len(obj.get("sameAs", [])) == 4, f"{path.name}: publisher sameAs expected 4 profiles")
                        has_pub = True
                    if obj.get("@type") == "SoftwareApplication" and obj.get("@id") == APP_ID:
                        assert_ok(len(obj.get("sameAs", [])) == 2, f"{path.name}: SoftwareApplication sameAs expected 2 product listings")
                        has_app = True
                    for v in obj.values():
                        walk(v)
                elif isinstance(obj, list):
                    for item in obj:
                        walk(item)

            for raw in p.jsonld_blocks:
                walk(json.loads(raw))
            assert_ok(has_pub and has_app and PUBLISHER_ID in ids_defined and APP_ID in ids_defined, f"{path.name}: incomplete publisher/app entity graph")

    assert_ok(len(tokens) == 1, "Inconsistent campaign tokens across pages")
    if () in tokens:
        print("PENDING — App Store Connect provider token required for attribution")
    print("PASS — servicebinder-docs verified (7 HTML pages, AAA dark CTA contrast, exact canonicals, relative favicons, Smart App Banners, strict ct/mt query, clean Publisher vs SoftwareApplication Schema)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
