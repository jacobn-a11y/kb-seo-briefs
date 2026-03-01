#!/usr/bin/env python3
"""
Initialize the knowledge base folder structure and optional SQLite database.

Creates:
  - content/           (extracted pages, videos, downloadables)
  - content/{product}/  (per-product subdirs when product_subdirs=true)
  - content/manifest.json (empty manifest)
  - kb.db               (optional SQLite database)

Usage:
  python init_db.py
  python init_db.py --config scraper_config.json
  python init_db.py --with-db
"""

import argparse
import json
import sqlite3
from datetime import datetime
from pathlib import Path


def create_folder_structure(config: dict) -> Path:
    """Create content dirs from config. Returns content dir path."""
    output = config.get("output", {})
    content_dir = Path(output.get("content_dir", "content"))
    content_dir.mkdir(parents=True, exist_ok=True)

    product_subdirs = output.get("product_subdirs", True)
    if product_subdirs:
        for sub in ["pages", "videos/transcripts", "downloadables"]:
            (content_dir / "default" / sub).mkdir(parents=True, exist_ok=True)
    else:
        for sub in ["pages", "videos/transcripts", "downloadables"]:
            (content_dir / sub).mkdir(parents=True, exist_ok=True)

    return content_dir


def create_manifest(content_dir: Path) -> Path:
    """Create empty manifest.json."""
    manifest = {
        "version": "1.0",
        "generatedAt": datetime.utcnow().isoformat() + "Z",
        "resources": [],
    }
    manifest_path = content_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


def create_sqlite_db(db_path: Path) -> None:
    """Create SQLite database with generic KB schema."""
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS product (
            id TEXT PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS resource (
            id TEXT PRIMARY KEY,
            url TEXT UNIQUE NOT NULL,
            title TEXT,
            product_id TEXT,
            resource_type TEXT,
            intent TEXT,
            content_summary TEXT,
            content_file_path TEXT,
            transcript_path TEXT,
            has_transcript INTEGER DEFAULT 0,
            scrape_status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES product(id)
        );

        CREATE INDEX IF NOT EXISTS idx_resource_product ON resource(product_id);
        CREATE INDEX IF NOT EXISTS idx_resource_status ON resource(scrape_status);
        CREATE INDEX IF NOT EXISTS idx_resource_url ON resource(url);
    """)
    conn.commit()
    conn.close()


def main():
    parser = argparse.ArgumentParser(description="Initialize KB folder structure and optional database.")
    parser.add_argument("--config", "-c", default="scraper_config.json")
    parser.add_argument("--with-db", action="store_true", help="Create SQLite database (kb.db)")
    args = parser.parse_args()

    config = {}
    config_path = Path(args.config)
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
    else:
        config = {"output": {"content_dir": "content", "product_subdirs": True}}

    content_dir = create_folder_structure(config)
    manifest_path = create_manifest(content_dir)

    print(f"Created: {content_dir}/")
    print(f"Manifest: {manifest_path}")

    if args.with_db:
        db_path = Path("kb.db")
        create_sqlite_db(db_path)
        print(f"Database: {db_path}")

    print("Done. Add URLs to urls.txt, then run: python scraper.py --config scraper_config.json")
    return 0


if __name__ == "__main__":
    exit(main())
