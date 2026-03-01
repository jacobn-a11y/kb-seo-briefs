#!/usr/bin/env python3
"""
Generic knowledge base scraper.

Crawls URLs from a file or sitemap, extracts page content using configurable
selectors, and builds a manifest JSON. Supports JS-rendered sites via Playwright.

Usage:
  pip install playwright httpx
  playwright install chromium
  python scraper.py --config scraper_config.json
  python scraper.py --config scraper_config.json --urls urls.txt --limit 50
"""

import argparse
import asyncio
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("Install: pip install playwright && playwright install chromium")
    exit(1)


def slugify(s: str, max_len: int = 80) -> str:
    """Create filesystem-safe slug."""
    s = re.sub(r"[^\w\-]", "_", s)[:max_len].strip("_")
    return s or "unnamed"


def url_to_slug(url: str) -> str:
    """Derive slug from URL path."""
    path = urlparse(url).path
    name = path.split("/")[-1].replace(".html", "").replace(".pdf", "").replace(".zip", "")
    return slugify(name) or hashlib.md5(url.encode()).hexdigest()[:12]


def infer_product(url: str, config: dict) -> str:
    """Infer product/category from URL using config pattern."""
    url_config = config.get("urls", {})
    pattern = url_config.get("product_from_url", {}).get("pattern")
    if not pattern:
        return url_config.get("product_from_url", {}).get("default", "default")
    m = re.search(pattern, url)
    if m:
        group = url_config.get("product_from_url", {}).get("capture_group", 1)
        return m.group(group) if m.lastindex >= group else "default"
    return url_config.get("product_from_url", {}).get("default", "default")


def load_urls(cfg: dict, urls_file_override: Optional[str] = None) -> list[tuple[str, str]]:
    """Load (url, product) from config source (file or sitemap)."""
    urls_config = cfg.get("urls", {})
    if urls_file_override:
        urls_config = {**urls_config, "file": urls_file_override}
    source = urls_config.get("source", "file")

    result = []

    if source == "sitemap" and urls_config.get("sitemap_url"):
        try:
            r = httpx.get(urls_config["sitemap_url"], follow_redirects=True, timeout=15)
            r.raise_for_status()
            root = ET.fromstring(r.text)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in root.findall(".//sm:loc", ns) or root.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc") or root.findall(".//loc"):
                if loc is not None and loc.text:
                    url = loc.text.strip()
                    if url.startswith("http"):
                        result.append((url, infer_product(url, cfg)))
        except Exception as e:
            print(f"Sitemap error: {e}")

    else:
        file_path = Path(urls_config.get("file", "urls.txt"))
        if not file_path.is_absolute():
            file_path = Path.cwd() / file_path
        if not file_path.exists():
            print(f"URLs file not found: {file_path}")
            return []
        for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and line.startswith("http"):
                result.append((line, infer_product(line, cfg)))

    return result


async def extract_page_content(page, config: dict) -> dict:
    """Extract title, body text, and optional transcript from page."""
    title = await page.title()

    selectors = config.get("scraper", {}).get("content_selectors", ["main", "[role=\"main\"]", ".content", "article"])
    fallback = config.get("scraper", {}).get("fallback", "body")

    body_text = await page.evaluate(f"""
        () => {{
            const selectors = {json.dumps(selectors)};
            let main = null;
            for (const sel of selectors) {{
                main = document.querySelector(sel);
                if (main) break;
            }}
            if (!main) main = document.querySelector("{fallback}") || document.body;
            return main ? main.innerText : document.body.innerText;
        }}
    """)

    tracks = []
    transcript = None
    if config.get("video", {}).get("extract_transcripts"):
        tracks = await page.evaluate("""
            () => Array.from(document.querySelectorAll('video track, .video-js track')).map(t => ({ kind: t.kind, src: t.src, srclang: t.srclang }))
        """) or []
        cues = await page.evaluate("""
            () => {
                try {
                    const p = window.videojs?.getPlayers ? Object.values(window.videojs.getPlayers())[0] : null;
                    if (!p?.textTracks?.()?.[0]?.cues) return [];
                    return Array.from(p.textTracks()[0].cues).map(c => ({ text: c.text }));
                } catch { return []; }
            }
        """) or []
        if cues:
            transcript = "\n".join(c.get("text", "") for c in cues if isinstance(c, dict) and c.get("text"))
        elif tracks:
            for t in tracks:
                src = t.get("src") or ""
                if "vtt" in src.lower() or "caption" in src.lower():
                    try:
                        r = await page.request.get(src, timeout=10000)
                        if r.ok:
                            vtt = await r.text()
                            lines = [l.strip() for l in vtt.split("\n") if l.strip() and not l.startswith("WEBVTT") and not l.startswith("--") and not re.match(r"^\d+:\d+", l)]
                            transcript = "\n".join(lines)
                            break
                    except Exception:
                        pass

    return {
        "title": title,
        "body_text": (body_text or "")[:15000],
        "transcript": transcript,
    }


async def scrape_page(url: str, product: str, page, config: dict, output_dir: Path) -> dict:
    """Scrape one page, save content, return manifest entry."""
    scraper_cfg = config.get("scraper", {})
    output_cfg = config.get("output", {})

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=scraper_cfg.get("timeout_ms", 30000))
        await asyncio.sleep(scraper_cfg.get("wait_after_load_ms", 1500) / 1000)
    except Exception as e:
        return {"url": url, "product": product, "resourceType": "page", "error": str(e), "scrapeStatus": "failed"}

    content = await extract_page_content(page, config)
    slug = url_to_slug(url)
    title = content.get("title") or slug
    intent = title.replace("_", " ").replace("-", " ")

    content_path = None
    transcript_path = None
    product_subdirs = output_cfg.get("product_subdirs", True)
    base = output_dir / product if product_subdirs else output_dir

    if content.get("transcript") and len(content["transcript"]) > 50:
        transcript_dir = base / "videos" / "transcripts"
        transcript_dir.mkdir(parents=True, exist_ok=True)
        transcript_file = transcript_dir / f"{slug}.txt"
        transcript_file.write_text(f"URL: {url}\nTitle: {title}\n\n{content['transcript']}", encoding="utf-8")
        transcript_path = f"{product}/videos/transcripts/{slug}.txt" if product_subdirs else f"videos/transcripts/{slug}.txt"

    if content.get("body_text") and len(content["body_text"]) > 100:
        pages_dir = base / "pages"
        pages_dir.mkdir(parents=True, exist_ok=True)
        page_file = pages_dir / f"{slug}.txt"
        page_file.write_text(f"URL: {url}\nTitle: {title}\n\n{content['body_text']}", encoding="utf-8")
        content_path = f"{product}/pages/{slug}.txt" if product_subdirs else f"pages/{slug}.txt"

    summary = content.get("transcript") or content.get("body_text") or ""
    content_summary = summary[:500].strip() if summary else None

    return {
        "url": url,
        "product": product,
        "resourceType": "video" if transcript_path else "page",
        "title": title,
        "intent": intent,
        "contentSummary": content_summary,
        "contentFilePath": content_path,
        "transcriptPath": transcript_path,
        "hasTranscript": bool(content.get("transcript")),
        "scrapeStatus": "success",
    }


async def main():
    parser = argparse.ArgumentParser(description="Scrape knowledge base pages and build manifest.")
    parser.add_argument("--config", "-c", default="scraper_config.json", help="Scraper config JSON")
    parser.add_argument("--urls", "-u", default=None, help="Override URLs file path")
    parser.add_argument("--limit", "-l", type=int, default=None, help="Max URLs to process")
    parser.add_argument("--resume", action="store_true", help="Skip URLs already in manifest")
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Config not found: {config_path}")
        print("Copy scraper_config.example.json to scraper_config.json and edit.")
        return 1

    with open(config_path) as f:
        config = json.load(f)

    urls = load_urls(config, args.urls)
    if not urls:
        print("No URLs to scrape.")
        return 1

    output_cfg = config.get("output", {})
    content_dir = Path(output_cfg.get("content_dir", "content"))
    manifest_path = Path(output_cfg.get("manifest_path", "content/manifest.json"))

    manifest = {"version": "1.0", "generatedAt": datetime.utcnow().isoformat() + "Z", "resources": []}
    if args.resume and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        existing = {r["url"] for r in manifest.get("resources", []) if r.get("scrapeStatus") == "success"}
        urls = [(u, p) for u, p in urls if u not in existing]
        print(f"Resume: {len(urls)} URLs remaining")

    if args.limit:
        urls = urls[: args.limit]

    content_dir.mkdir(parents=True, exist_ok=True)

    user_agent = config.get("scraper", {}).get("user_agent", "Mozilla/5.0")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=user_agent)
        page = await context.new_page()

        for i, (url, product) in enumerate(urls):
            print(f"[{i+1}/{len(urls)}] {url[:70]}...")
            try:
                entry = await scrape_page(url, product, page, config, content_dir)
                manifest["resources"].append(entry)
            except Exception as e:
                manifest["resources"].append({
                    "url": url,
                    "product": product,
                    "resourceType": "page",
                    "error": str(e),
                    "scrapeStatus": "failed",
                })
            await asyncio.sleep(0.5)

        await browser.close()

    manifest["generatedAt"] = datetime.utcnow().isoformat() + "Z"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDone. Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    exit(asyncio.run(main()))
