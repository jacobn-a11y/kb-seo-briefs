# KB SEO Briefs

Generate SEO content briefs from knowledge base manifests. Turn scraped help docs, learning hubs, and documentation into a prioritized production queue for content teams.

Useful when you integrate with a third-party product and want to attract organic traffic from their users by publishing helpful, complementary content that ranks for the exact queries they search.

---

## How It Works

1. **Scrape a knowledge base** — Help docs, learning portals, support articles. Extract titles, URLs, and content paths into a manifest JSON.
2. **Configure relevance** — Define which topics matter for your SEO strategy (keywords to include, patterns to exclude, priority weights).
3. **Run the generator** — Outputs a CSV of content briefs: target keyword, suggested slug, source path, priority score.
4. **Produce content** — Use the briefs as a production queue. Each row = one page to create.

---

## Manifest Format

Your manifest JSON should have a `resources` array. Each resource needs at least:

| Field | Required | Description |
|-------|----------|-------------|
| `url` | Yes | Canonical source URL |
| `title` | Yes | Page/resource title |
| `product` | No | Product, module, or category (e.g. "Help", "API", "Pro") |
| `intent` | No | What the resource teaches or solves |
| `contentFilePath` | No | Path to extracted content file |

Example:

```json
{
  "version": "1.0",
  "resources": [
    {
      "url": "https://example.com/docs/how-to-approve-timesheets",
      "title": "How to Approve Timesheets",
      "product": "Time & Expense",
      "intent": "Approve or reject timesheets",
      "contentFilePath": "time-expense/pages/approve-timesheets.txt"
    }
  ]
}
```

See `manifest-schema.json` for the full schema. Custom field names can be mapped via config.

---

## Installation

No dependencies. Python 3.7+ only.

```bash
git clone https://github.com/YOUR_USERNAME/kb-seo-briefs.git
cd kb-seo-briefs
```

---

## Usage

### Basic

```bash
python generate_seo_briefs.py --manifest path/to/manifest.json
```

Output: `seo-content-briefs.csv` in the current directory.

### With config

```bash
cp config.example.json config.json
# Edit config.json: set relevant_keywords, exclude_patterns, priority_weights
python generate_seo_briefs.py --manifest manifest.json --config config.json
```

### Options

| Flag | Description |
|------|-------------|
| `--manifest`, `-m` | Path to manifest JSON (required) |
| `--config`, `-c` | Path to config JSON (optional) |
| `--output`, `-o` | Output CSV path (default: `seo-content-briefs.csv`) |
| `--limit`, `-l` | Limit output rows (default: 0 = all) |
| `--no-filter` | Skip relevance filter; include all resources |

### Examples

```bash
# Top 200 by priority
python generate_seo_briefs.py -m manifest.json -c config.json -l 200

# Custom output path
python generate_seo_briefs.py -m manifest.json -o my-briefs.csv

# Include everything (no keyword filter)
python generate_seo_briefs.py -m manifest.json --no-filter
```

---

## Config

Copy `config.example.json` to `config.json` and customize.

### `relevant_keywords`

Strings that must appear in `title` or `intent` for a resource to be included. Empty array = no keyword filter (all pass, unless `--no-filter` is used with an empty config).

```json
"relevant_keywords": ["timesheet", "approval", "resource planning"]
```

### `exclude_patterns`

Strings that, if found in `title` or `intent`, cause the resource to be excluded.

```json
"exclude_patterns": ["login", "register", "api.", "changelog"]
```

### `priority_weights`

Phrases and their scores. Resources are sorted by total score (highest first).

```json
"priority_weights": {
  "resource planning": 50,
  "timesheet": 45,
  "utilization": 40,
  "schedule": 35
}
```

### `keyword_suffix`

Optional string appended to every target keyword (e.g. product or brand name).

```json
"keyword_suffix": "Example Product"
```

### `manifest_schema`

Map config to your manifest’s field names if they differ from the default.

```json
"manifest_schema": {
  "resources_key": "resources",
  "title_key": "title",
  "product_key": "product",
  "intent_key": "intent",
  "url_key": "url",
  "content_path_key": "contentFilePath"
}
```

---

## Output CSV

| Column | Description |
|--------|--------------|
| `product` | From manifest |
| `title` | From manifest |
| `suggested_slug` | URL-safe slug from title |
| `target_keyword` | Suggested SEO target (title + product + suffix) |
| `content_source` | Path to extracted content |
| `source_url` | Original KB URL |
| `priority_score` | Sum of matching priority weights |

---

## Scraping Knowledge Bases

This tool consumes a manifest; it does not scrape. To build a manifest, you typically:

1. Crawl the KB sitemap or index
2. For each URL: fetch page, extract title/body, save to file
3. Build a manifest JSON mapping URL → title, product, content path

Common approaches: Playwright/Puppeteer for JS-rendered sites, httpx/BeautifulSoup for static HTML, or the target’s API if available.

---

## License

MIT
