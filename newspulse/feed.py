"""Fetch and parse Google News RSS feeds."""

import re
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://news.google.com/rss"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

CATEGORIES = {
    "general": "General",
    "business": "Business",
    "technology": "Technology",
    "sports": "Sports",
    "science": "Science",
    "health": "Health",
    "entertainment": "Entertainment",
}

# Countries with an English Google News edition.
EDITIONS = {
    "in": "India",
    "us": "United States",
    "gb": "United Kingdom",
    "ca": "Canada",
    "au": "Australia",
    "sg": "Singapore",
    "za": "South Africa",
    "ng": "Nigeria",
}

# Google has no English edition for these, and the analysis only understands
# English, so they are served by searching English-language news about them.
COVERAGE = {
    "de": "Germany",
    "fr": "France",
    "jp": "Japan",
    "br": "Brazil",
    "ae": "UAE",
    "cn": "China",
    "kr": "South Korea",
    "it": "Italy",
    "es": "Spain",
    "mx": "Mexico",
    "ru": "Russia",
    "eg": "Egypt",
}
REGIONS = EDITIONS | COVERAGE


class FeedError(RuntimeError):
    """The feed could not be loaded. The message is safe to show to users."""


@dataclass(frozen=True)
class Coverage:
    title: str
    source: str
    url: str


@dataclass(frozen=True)
class Story:
    title: str
    source: str
    url: str
    published: str | None  # ISO 8601, UTC
    related: tuple[Coverage, ...] = field(default=())


def build_url(category: str = "general", region: str = "in", query: str = "") -> str:
    """Return the feed URL for a category, region and optional search."""
    terms = []
    if region in COVERAGE:
        edition = "US"
        terms.append(f'"{COVERAGE[region]}"')
        if query:
            terms.append(query)
        elif category != "general":
            terms.append(category)
    else:
        edition = region.upper()
        if query:
            terms.append(query)

    params = {"hl": f"en-{edition}", "gl": edition, "ceid": f"{edition}:en"}
    if terms:
        # Search results are not limited to recent news unless asked.
        return f"{BASE_URL}/search?{urlencode({'q': ' '.join(terms) + ' when:7d', **params})}"
    if category == "general":
        return f"{BASE_URL}?{urlencode(params)}"
    return f"{BASE_URL}/headlines/section/topic/{category.upper()}?{urlencode(params)}"


class _CoverageParser(HTMLParser):
    """Read the (headline, outlet) list Google puts in each item's description."""

    def __init__(self):
        super().__init__()
        self.items: list[dict[str, str]] = []
        self._field = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.items.append({"title": "", "source": "", "url": dict(attrs).get("href") or ""})
            self._field = "title"
        elif tag == "font" and self.items:
            self._field = "source"

    def handle_endtag(self, tag):
        if tag in ("a", "font"):
            self._field = None

    def handle_data(self, data):
        if self._field:
            self.items[-1][self._field] += data


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _web_url(url: str) -> str:
    return url if url.startswith(("https://", "http://")) else ""


def _iso_date(value: str) -> str | None:
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _split_title(title: str, source: str) -> tuple[str, str]:
    """Remove the " - Outlet" ending Google adds to every headline."""
    if source and title.endswith(f" - {source}"):
        return title[: -len(source) - 3].strip(), source
    if not source and " - " in title:
        title, source = title.rsplit(" - ", 1)
    return title.strip(), source.strip()


def parse_feed(content: bytes, limit: int = 20) -> list[Story]:
    """Parse RSS bytes into stories, or raise FeedError."""
    try:
        channel = ET.fromstring(content).find("channel")
    except ET.ParseError as error:
        raise FeedError("Google News sent a reply that couldn't be read. Try again shortly.") from error
    stories, seen = [], set()
    for item in channel.findall("item") if channel is not None else []:
        title, source = _split_title(
            _clean(item.findtext("title", "")), _clean(item.findtext("source", ""))
        )
        if not title or title.casefold() in seen:
            continue
        seen.add(title.casefold())

        parser = _CoverageParser()
        parser.feed(item.findtext("description", ""))
        related, titles = [], {title.casefold()}
        for entry in parser.items:
            headline = _clean(entry["title"])
            if headline and headline.casefold() not in titles:
                titles.add(headline.casefold())
                related.append(Coverage(headline, _clean(entry["source"]), _web_url(entry["url"])))

        stories.append(
            Story(
                title,
                source,
                _web_url(item.findtext("link", "").strip()),
                _iso_date(item.findtext("pubDate", "")),
                tuple(related),
            )
        )
        if len(stories) == limit:
            break
    return stories


def _download(url: str) -> bytes:
    retry = Retry(total=2, backoff_factor=0.5, status_forcelist=(500, 502, 503, 504))
    try:
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retry))
            response = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=10)
            response.raise_for_status()
            return response.content
    except requests.HTTPError as error:
        if error.response.status_code == 429:
            raise FeedError("Google News is limiting requests. Wait a few minutes and try again.") from error
        raise FeedError(
            f"Google News returned an error (status {error.response.status_code}). Try again shortly."
        ) from error
    except requests.RequestException as error:
        raise FeedError(
            "Couldn't reach Google News. Check the internet connection and try again."
        ) from error


class NewsFeed:
    """Loads feeds with a short cache, falling back to older news on failure."""

    def __init__(
        self,
        download: Callable[[str], bytes] = _download,
        fresh_for: float = 300,
        stale_for: float = 3600,
        max_entries: int = 64,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._download = download
        self._fresh_for = fresh_for
        self._stale_for = stale_for
        self._max_entries = max_entries
        self._clock = clock
        self._cache: dict[str, tuple[float, list[Story]]] = {}
        self._lock = threading.Lock()

    def load(
        self, category: str = "general", region: str = "in", query: str = ""
    ) -> tuple[list[Story], bool]:
        """Return (stories, is_stale), or raise FeedError."""
        url = build_url(category, region, query)
        with self._lock:
            cached = self._cache.get(url)
        age = self._clock() - cached[0] if cached else None
        if cached and age < self._fresh_for:
            return cached[1], False
        try:
            stories = parse_feed(self._download(url))
        except FeedError:
            if cached and age < self._stale_for:
                return cached[1], True
            raise
        with self._lock:
            self._cache.pop(url, None)
            self._cache[url] = (self._clock(), stories)
            while len(self._cache) > self._max_entries:
                del self._cache[next(iter(self._cache))]
        return stories, False
