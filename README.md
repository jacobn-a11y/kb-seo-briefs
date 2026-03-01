# KB SEO Briefs

Scrape knowledge bases, build a manifest, and generate SEO content briefs. Turn help docs, learning hubs, and documentation into a prioritized production queue for content teams.

Useful when you integrate with a third-party product and want to attract organic traffic from their users by publishing helpful, complementary content that ranks for the exact queries they search.

---

## Workflow

```
1. Discover URLs     →  2. Scrape KB       →  3. Generate briefs
   (sitemap/file)         (extract content)      (prioritized CSV)
        ↓                        ↓                      ↓
   urls.txt              content/manifest.json    seo-content-briefs.csv
```

---

## Quick Start

```bash
# Install
pip install -r requirements.txt
playwright install chromium

# 1. Initialize folder structure
python init_db.py

# 2. Add URLs (or discover from sitemap)
python discover_urls.py --sitemap https://example.com/sitemap.xml -o urls.txt

# 3. Scrape
cp scraper_config.example.json scraper_config.json
# Edit scraper_config.json: set urls.file to "urls.txt", adjust product_from_url if needed
python scraper.py --config scraper_config.json --limit 10

# 4. Generate briefs
cp config.example.json config.json
# Edit config.json: set relevant_keywords, exclude_patterns, priority_weights
python generate_seo_briefs.py --manifest content/manifest.json --config config.json
```

---

## 1. Initialize the Database / Folder Structure

Creates the output directory layout and empty manifest.

```bash
python init_db.py
python init_db.py --config scraper_config.json
python init_db.py --with-db    # Also create SQLite kb.db
```

**Creates:**
- `content/` — Extracted pages, videos, downloadables
- `content/{product}/pages/` — Page text
- `content/{product}/videos/transcripts/` — Video transcripts
- `content/manifest.json` — Empty manifest
- `kb.db` — Optional SQLite database (with `--with-db`)

---

## 2. Discover URLs

Fetch URLs from a sitemap and write to a file for the scraper.

```bash
python discover_urls.py --sitemap https://example.com/sitemap.xml
python discover_urls.py --sitemap https://example.com/sitemap_index.xml --filter "docs" -o urls.txt
```

| Flag | Description |
|------|-------------|
| `--sitemap`, `-s` | Sitemap URL (required) |
| `--filter`, `-f` | Only keep URLs containing this string |
| `--output`, `-o` | Output file (default: `urls.txt`) |

**Or** create `urls.txt` manually — one URL per line. Lines starting with `#` are ignored.

---

## 3. Scrape the Knowledge Base

Crawls URLs, extracts content using configurable selectors, and builds the manifest.

```bash
pip install playwright httpx
playwright install chromium

cp scraper_config.example.json scraper_config.json
# Edit scraper_config.json

python scraper.py --config scraper_config.json
python scraper.py -c scraper_config.json --urls urls.txt --limit 50
python scraper.py -c scraper_config.json --resume
```

| Flag | Description |
|------|-------------|
| `--config`, `-c` | Scraper config (default: `scraper_config.json`) |
| `--urls`, `-u` | Override URLs file path |
| `--limit`, `-l` | Max URLs to process |
| `--resume` | Skip URLs already in manifest |

### Scraper Config (`scraper_config.json`)

| Section | Key | Description |
|---------|-----|-------------|
| `urls` | `source` | `"file"` or `"sitemap"` |
| `urls` | `file` | Path to URLs file |
| `urls` | `sitemap_url` | Sitemap URL (when source=sitemap) |
| `urls` | `product_from_url` | Regex to infer product from URL |
| `scraper` | `content_selectors` | CSS selectors for main content |
| `scraper` | `wait_after_load_ms` | Wait after page load |
| `output` | `content_dir` | Output directory |
| `video` | `extract_transcripts` | Extract video captions/transcripts |

**Product from URL:** Use a regex to map URL paths to product names. Example:
```json
"product_from_url": {
  "pattern": "/(help|docs)/([^/]+)/",
  "capture_group": 2,
  "default": "default"
}
```

---

## 4. Generate SEO Briefs

Reads the manifest, filters by relevance, scores by priority, and outputs a CSV.

```bash
cp config.example.json config.json
# Edit config.json: relevant_keywords, exclude_patterns, priority_weights

python generate_seo_briefs.py --manifest content/manifest.json --config config.json
python generate_seo_briefs.py -m content/manifest.json -c config.json -l 200 -o briefs.csv
```

| Flag | Description |
|------|-------------|
| `--manifest`, `-m` | Path to manifest JSON (required) |
| `--config`, `-c` | Briefs config (keywords, excludes, priority) |
| `--output`, `-o` | Output CSV (default: `seo-content-briefs.csv`) |
| `--limit`, `-l` | Limit output rows |
| `--no-filter` | Include all resources (skip keyword filter) |

---

## Manifest Format

The scraper produces a manifest with this structure:

```json
{
  "version": "1.0",
  "generatedAt": "2026-02-27T12:00:00Z",
  "resources": [
    {
      "url": "https://example.com/docs/how-to-x",
      "title": "How to Do X",
      "product": "docs",
      "intent": "How to Do X",
      "contentFilePath": "docs/pages/how-to-x.txt",
      "transcriptPath": null,
      "hasTranscript": false,
      "scrapeStatus": "success"
    }
  ]
}
```

See `manifest-schema.json` for the full schema.

---

## Briefs Config

Copy `config.example.json` to `config.json` and customize.

### `relevant_keywords`

Strings that must appear in `title` or `intent` for a resource to be included. Empty = no filter.

```json
"relevant_keywords": ["timesheet", "approval", "resource planning"]
```

### `exclude_patterns`

Strings that cause exclusion when found in title/intent.

```json
"exclude_patterns": ["login", "register", "api.", "changelog"]
```

### `priority_weights`

Phrases and scores. Resources sorted by total score (highest first).

```json
"priority_weights": {
  "resource planning": 50,
  "timesheet": 45,
  "utilization": 40,
  "schedule": 35
}
```

### `keyword_suffix`

Optional string appended to every target keyword.

```json
"keyword_suffix": "Example Product"
```

---

## Output CSV

| Column | Description |
|--------|-------------|
| `product` | From manifest |
| `title` | From manifest |
| `suggested_slug` | URL-safe slug |
| `target_keyword` | Suggested SEO target |
| `content_source` | Path to extracted content |
| `source_url` | Original KB URL |
| `priority_score` | Sum of matching priority weights |

---

## Project Structure

```
kb-seo-briefs/
├── discover_urls.py      # Fetch URLs from sitemap
├── init_db.py            # Create folder structure + manifest
├── scraper.py            # Scrape KB pages
├── generate_seo_briefs.py # Generate briefs CSV
├── scraper_config.example.json
├── config.example.json
├── manifest-schema.json
├── requirements.txt
├── urls.txt              # Input URLs (create or from discover_urls)
├── content/              # Scraper output
│   ├── manifest.json
│   └── {product}/
│       ├── pages/
│       └── videos/transcripts/
└── seo-content-briefs.csv  # Briefs output
```

---

## Requirements

- Python 3.10+
- Playwright (Chromium) for JS-rendered sites
- httpx for HTTP requests

---

## License

MIT
