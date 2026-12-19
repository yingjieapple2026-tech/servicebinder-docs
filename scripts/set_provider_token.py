#!/usr/bin/env python3
"""Stamp or update Apple App Analytics Provider Token (pt=) across all [data-campaign] CTAs and Smart App Banners.

Usage:
  python3 scripts/set_provider_token.py 123456789
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
APP_ID = "id6844773832"
ANCHOR_RE = re.compile(r'(<a\b[^>]*\bdata-campaign="([^"]+)"[^>]*\bhref=")([^"]+)(")', re.IGNORECASE)
BANNER_RE = re.compile(
    r'(<meta\b[^>]*\bname="apple-itunes-app"[^>]*\bdata-campaign="([^"]+)"[^>]*\bcontent=")([^"]+)(")',
    re.IGNORECASE,
)


def stamp_anchor(match: re.Match[str], pt: str) -> str:
    prefix, campaign, raw_href, suffix = match.groups()
    unescaped = html.unescape(raw_href)
    parts = urlsplit(unescaped)
    if parts.hostname != "apps.apple.com" or not parts.path.rstrip("/").endswith("/" + APP_ID):
        raise ValueError(f"Unexpected App Store URL on data-campaign={campaign}: {unescaped}")
    existing = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k not in ("pt", "ct", "mt")]
    new_query = urlencode([("pt", pt), ("ct", campaign), ("mt", "8"), *existing])
    rebuilt = urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))
    return f"{prefix}{html.escape(rebuilt, quote=True)}{suffix}"


def stamp_banner(match: re.Match[str], pt: str) -> str:
    prefix, campaign, _raw_content, suffix = match.groups()
    new_content = f"app-id=6844773832, affiliate-data=pt={pt}&amp;ct={html.escape(campaign, quote=True)}"
    return f"{prefix}{new_content}{suffix}"


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"[0-9]{1,15}", sys.argv[1].strip()):
        print("Usage: python3 scripts/set_provider_token.py <ASCII_NUMERIC_PROVIDER_TOKEN>", file=sys.stderr)
        return 2
    pt = sys.argv[1].strip()
    updated = 0
    all_html = sorted([*ROOT.glob("*.html"), *ROOT.glob("tools/*/index.html")])
    for html_path in all_html:
        raw = html_path.read_text(encoding="utf-8")
        step1 = ANCHOR_RE.sub(lambda m: stamp_anchor(m, pt), raw)
        step2 = BANNER_RE.sub(lambda m: stamp_banner(m, pt), step1)
        if step2 != raw:
            html_path.write_text(step2, encoding="utf-8")
            updated += 1
            print(f"Updated pt={pt} in {html_path.relative_to(ROOT)}")
    print(f"Done: updated {updated} HTML file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
