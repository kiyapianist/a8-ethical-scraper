import argparse
import csv
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib import robotparser
from urllib.error import HTTPError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DEFAULT_START_URL = os.getenv("SCRAPER_START_URL", "https://quotes.toscrape.com/")
DEFAULT_MAX_PAGES = int(os.getenv("SCRAPER_MAX_PAGES", "5"))
DEFAULT_DELAY = float(os.getenv("SCRAPER_DELAY_SECONDS", "1.0"))
DEFAULT_USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "FlyrankStudentScraper/1.0 (+https://github.com/kiyapianist/a8-ethical-scraper)",
)


@dataclass
class QuoteRecord:
    text: str
    author: str
    tags: list[str]
    source_url: str
    position: int


class QuotesParser(HTMLParser):
    def __init__(self, page_url: str):
        super().__init__()
        self.page_url = page_url
        self.records: list[QuoteRecord] = []
        self.next_href: Optional[str] = None
        self._in_quote = False
        self._in_text = False
        self._in_author = False
        self._in_tag = False
        self._in_next = False
        self._current = None
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set(attrs.get("class", "").split())

        if tag == "div" and "quote" in classes:
            self._in_quote = True
            self._current = {"text": "", "author": "", "tags": []}

        if self._in_quote and tag == "span" and "text" in classes:
            self._in_text = True
            self._buffer = []

        if self._in_quote and tag == "small" and "author" in classes:
            self._in_author = True
            self._buffer = []

        if self._in_quote and tag == "a" and "tag" in classes:
            self._in_tag = True
            self._buffer = []

        if tag == "li" and "next" in classes:
            self._in_next = True

        if self._in_next and tag == "a" and attrs.get("href"):
            self.next_href = attrs["href"]

    def handle_endtag(self, tag):
        if self._in_text and tag == "span":
            self._current["text"] = clean_text("".join(self._buffer))
            self._in_text = False

        if self._in_author and tag == "small":
            self._current["author"] = clean_text("".join(self._buffer))
            self._in_author = False

        if self._in_tag and tag == "a":
            tag_text = clean_text("".join(self._buffer))
            if tag_text:
                self._current["tags"].append(tag_text)
            self._in_tag = False

        if self._in_quote and tag == "div":
            if self._current and self._current["text"] and self._current["author"]:
                self.records.append(
                    QuoteRecord(
                        text=self._current["text"],
                        author=self._current["author"],
                        tags=sorted(set(self._current["tags"])),
                        source_url=self.page_url,
                        position=len(self.records) + 1,
                    )
                )
            self._in_quote = False
            self._current = None

        if self._in_next and tag == "li":
            self._in_next = False

    def handle_data(self, data):
        if self._in_text or self._in_author or self._in_tag:
            self._buffer.append(data)


def clean_text(value: str) -> str:
    value = value.replace("\u201c", "").replace("\u201d", "")
    value = value.replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"\s+", " ", value).strip()


def fetch(url: str, user_agent: str, timeout: float = 15.0) -> str:
    request = Request(url, headers={"User-Agent": user_agent})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def robots_for(start_url: str, user_agent: str):
    parsed = urlparse(start_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = robotparser.RobotFileParser(robots_url)
    try:
        parser.parse(fetch(robots_url, user_agent).splitlines())
        status = "found"
    except HTTPError as error:
        if error.code != 404:
            raise
        parser.parse([])
        status = "missing"
    return parser, robots_url, status


def scrape(start_url: str, max_pages: int, delay: float, user_agent: str):
    parser, robots_url, robots_status = robots_for(start_url, user_agent)
    current_url = start_url
    all_records = []
    pages = []

    for page_number in range(1, max_pages + 1):
        if not parser.can_fetch(user_agent, current_url):
            raise PermissionError(f"robots.txt disallows fetching {current_url}")

        print(f"fetch page={page_number} url={current_url}")
        html = fetch(current_url, user_agent)
        quote_parser = QuotesParser(current_url)
        quote_parser.feed(html)

        all_records.extend(quote_parser.records)
        pages.append(
            {
                "page_number": page_number,
                "url": current_url,
                "records": len(quote_parser.records),
            }
        )

        if not quote_parser.next_href:
            break

        current_url = urljoin(current_url, quote_parser.next_href)
        time.sleep(delay)

    return {
        "metadata": {
            "site": start_url,
            "robots_txt": robots_url,
            "robots_status": robots_status,
            "user_agent": user_agent,
            "delay_seconds": delay,
            "max_pages": max_pages,
            "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "record_count": len(all_records),
            "pages": pages,
        },
        "records": [asdict(record) for record in all_records],
    }


def write_outputs(result, json_path: Path, csv_path: Path):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file, fieldnames=["text", "author", "tags", "source_url", "position"]
        )
        writer.writeheader()
        for record in result["records"]:
            writer.writerow({**record, "tags": "|".join(record["tags"])})


def main():
    args = parse_args()
    result = scrape(
        start_url=args.start_url,
        max_pages=args.max_pages,
        delay=args.delay,
        user_agent=args.user_agent,
    )
    write_outputs(result, args.json_out, args.csv_out)
    print(f"saved_json={args.json_out}")
    print(f"saved_csv={args.csv_out}")
    print(f"records={result['metadata']['record_count']}")


def parse_args():
    parser = argparse.ArgumentParser(description="Ethical practice-site scraper")
    parser.add_argument("--start-url", default=DEFAULT_START_URL)
    parser.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES)
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    parser.add_argument("--json-out", type=Path, default=DATA_DIR / "quotes.json")
    parser.add_argument("--csv-out", type=Path, default=DATA_DIR / "quotes.csv")
    return parser.parse_args()


if __name__ == "__main__":
    main()
