#!/usr/bin/env python3
"""
Discover URLs from sitemaps and write to a file.

Fetches sitemap XML (and sitemap indexes), extracts <loc> URLs, optionally
filters by keyword, and writes to urls.txt for the scraper.

Usage:
  python discover_urls.py --sitemap https://example.com/sitemap.xml
  python discover_urls.py --sitemap https://example.com/sitemap.xml --filter "docs"
  python discover_urls.py --sitemap https://example.com/sitemap.xml -o my_urls.txt
"""

import argparse
import re
from pathlib import Path

import httpx


def fetch_sitemap(url: str, max_depth: int = 2) -> list[str]:
    """Fetch sitemap and extract URLs. Follows sitemap indexes."""
    urls = []
    seen = set()

    def _fetch(u: str, depth: int) -> list[str]:
        if depth > max_depth or u in seen:
            return []
        seen.add(u)
        try:
            r = httpx.get(u, follow_redirects=True, timeout=15)
            r.raise_for_status()
            locs = re.findall(r"<loc>([^<]+)</loc>", r.text, re.I)
            out = []
            for loc in locs:
                loc = loc.strip()
                if not loc or not loc.startswith("http"):
                    continue
                if "sitemap" in loc.lower() and depth < max_depth:
                    out.extend(_fetch(loc, depth + 1))
                else:
                    out.append(loc)
            return out
        except Exception as e:
            print(f"  Error {u}: {e}")
            return []

    return _fetch(url, 0)


def main():
    parser = argparse.ArgumentParser(description="Discover URLs from sitemap.")
    parser.add_argument("--sitemap", "-s", required=True, help="Sitemap URL")
    parser.add_argument("--filter", "-f", default=None, help="Only keep URLs containing this string (case-insensitive)")
    parser.add_argument("--output", "-o", default="urls.txt", help="Output file")
    args = parser.parse_args()

    print(f"Fetching {args.sitemap}...")
    urls = fetch_sitemap(args.sitemap)

    if args.filter:
        kw = args.filter.lower()
        urls = [u for u in urls if kw in u.lower()]
        print(f"Filtered to {len(urls)} URLs containing '{args.filter}'")

    urls = list(dict.fromkeys(urls))
    out_path = Path(args.output)
    out_path.write_text("\n".join(urls), encoding="utf-8")
    print(f"Wrote {len(urls)} URLs to {out_path}")
    return 0


if __name__ == "__main__":
    exit(main())
