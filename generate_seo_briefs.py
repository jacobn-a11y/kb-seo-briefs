#!/usr/bin/env python3
"""
Generate SEO content briefs from a knowledge base manifest.

Reads a manifest JSON (from scraped KB pages, help docs, learning hubs, etc.),
filters by relevance, scores by priority, and outputs a CSV of content briefs
for SEO content production.

Manifest format: { "resources": [ { "url", "title", "product?", "intent?", "contentFilePath?" } ] }

Usage:
  python generate_seo_briefs.py --manifest path/to/manifest.json
  python generate_seo_briefs.py --manifest manifest.json --config config.json --limit 200
"""

import json
import re
import csv
import argparse
from pathlib import Path
from collections import Counter


def slugify(title: str, max_len: int = 80) -> str:
    """Convert title to URL slug."""
    s = re.sub(r"[^\w\s-]", "", title.lower())
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return s[:max_len]


def load_config(config_path: Path) -> dict:
    """Load config JSON. Returns defaults if file missing."""
    defaults = {
        "relevant_keywords": [],
        "exclude_patterns": [],
        "priority_weights": {},
        "keyword_suffix": None,
        "manifest_schema": {
            "resources_key": "resources",
            "title_key": "title",
            "product_key": "product",
            "intent_key": "intent",
            "url_key": "url",
            "content_path_key": "contentFilePath",
        },
    }
    if config_path and config_path.exists():
        with open(config_path) as f:
            loaded = json.load(f)
        for k, v in loaded.items():
            if k in defaults and v is not None:
                defaults[k] = v
    return defaults


def is_relevant(resource: dict, config: dict) -> bool:
    """Check if resource matches relevant keywords and not excluded."""
    schema = config["manifest_schema"]
    title = (resource.get(schema["title_key"]) or "").lower()
    intent = (resource.get(schema["intent_key"]) or "").lower()
    text = title + " " + intent

    keywords = config.get("relevant_keywords") or []
    if keywords and not any(kw in text for kw in keywords):
        return False

    exclude = config.get("exclude_patterns") or []
    if any(ex in text for ex in exclude):
        return False

    return True


def priority_score(resource: dict, config: dict) -> int:
    """Score resource by priority weights. Higher = more important."""
    schema = config["manifest_schema"]
    title = (resource.get(schema["title_key"]) or "").lower()
    intent = (resource.get(schema["intent_key"]) or "").lower()
    text = title + " " + intent

    weights = config.get("priority_weights") or {}
    score = 0
    for pattern, weight in weights.items():
        if pattern in text:
            score += weight
    return score


def target_keyword(
    title: str,
    product: str,
    config: dict,
    schema: dict,
) -> str:
    """Suggest target keyword from title and product."""
    suffix = config.get("keyword_suffix")
    if product:
        base = f"{title} {product}"
    else:
        base = title
    if suffix:
        return f"{base} {suffix}"
    return base


def main():
    parser = argparse.ArgumentParser(
        description="Generate SEO content briefs from a knowledge base manifest."
    )
    parser.add_argument(
        "--manifest",
        "-m",
        required=True,
        help="Path to manifest JSON file",
    )
    parser.add_argument(
        "--config",
        "-c",
        default=None,
        help="Path to config JSON (keywords, excludes, priority). Optional.",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="seo-content-briefs.csv",
        help="Output CSV path",
    )
    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=0,
        help="Limit output rows (0 = all)",
    )
    parser.add_argument(
        "--no-filter",
        action="store_true",
        help="Skip relevance filter; include all resources (still sorted by priority)",
    )
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        print(f"Error: manifest not found at {manifest_path}")
        return 1

    config_path = Path(args.config) if args.config else None
    config = load_config(config_path)

    with open(manifest_path) as f:
        manifest = json.load(f)

    schema = config["manifest_schema"]
    resources_key = schema["resources_key"]
    resources = manifest.get(resources_key, manifest.get("resources", []))

    if not args.no_filter:
        resources = [r for r in resources if is_relevant(r, config)]

    resources.sort(
        key=lambda r: (-priority_score(r, config), r.get(schema["title_key"], ""))
    )

    if args.limit:
        resources = resources[: args.limit]

    rows = []
    seen_slugs = set()
    for r in resources:
        title = r.get(schema["title_key"], "")
        product = r.get(schema["product_key"], "")
        slug = slugify(title)
        if slug in seen_slugs:
            slug = slugify(f"{title} {product}")
        seen_slugs.add(slug)

        rows.append({
            "product": product,
            "title": title,
            "suggested_slug": slug,
            "target_keyword": target_keyword(title, product, config, schema),
            "content_source": r.get(schema["content_path_key"], ""),
            "source_url": (r.get(schema["url_key"], "") or "")[:150],
            "priority_score": priority_score(r, config),
        })

    out_path = Path(args.output)
    if not rows:
        print("No resources matched. Try --no-filter or adjust config keywords.")
        return 1
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    print(f"Wrote {len(rows)} content briefs to {out_path}")
    if rows:
        by_product = Counter(r["product"] for r in rows if r["product"])
        for prod, count in by_product.most_common():
            print(f"  {prod}: {count}")
    return 0


if __name__ == "__main__":
    exit(main())
