# A8 Ethical Scraper

Flyrank assignment: fetch pages from a practice site, parse and clean useful fields, and save structured records while behaving like an allowed bot.

## Practice Site

Default target:

```text
https://quotes.toscrape.com/
```

This is a public practice site designed for scraping exercises.

## Professional Bot Behavior

The scraper:

- reads `robots.txt` before fetching pages
- stops if a page is disallowed
- sends a clear `User-Agent`
- rate-limits requests with a configurable delay
- crawls only pagination from the practice site
- stores structured artifacts instead of printing messy HTML

## Output

The scraper extracts:

- quote text
- author
- tags
- source URL
- position on the page

Outputs are saved to:

```text
data/quotes.json
data/quotes.csv
```

The JSON file includes metadata: target site, robots URL, user-agent, delay, page list, scrape time, and record count.

For the default practice site, `robots.txt` currently returns 404, so the scraper records `robots_status: "missing"` and proceeds because there are no explicit disallow rules.

## Run

```bash
python scraper.py
```

With options:

```bash
python scraper.py --max-pages 5 --delay 1.0
```

Custom target:

```bash
python scraper.py --start-url https://quotes.toscrape.com/ --max-pages 3
```

## Configuration

Copy the example environment file if you want to document your settings:

```bash
cp .env.example .env
```

Variables:

```text
SCRAPER_START_URL=https://quotes.toscrape.com/
SCRAPER_MAX_PAGES=5
SCRAPER_DELAY_SECONDS=1.0
SCRAPER_USER_AGENT=FlyrankStudentScraper/1.0 (+https://github.com/kiyapianist/a8-ethical-scraper)
```

## Verification

I ran the scraper against the practice site with:

```bash
python scraper.py --max-pages 5 --delay 1.0
```

It produced structured JSON and CSV files in `data/`, including cleaned quote text, authors, tags, source URLs, and scrape metadata.

## Why This Matters

The output is ready to become a small RAG corpus: clean records, source URLs, consistent fields, and metadata about how the data was collected.
