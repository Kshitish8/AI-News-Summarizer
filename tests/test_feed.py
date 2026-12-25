from urllib.parse import parse_qs, urlparse

import pytest
import requests
from conftest import feed, item

from newspulse.feed import COVERAGE, EDITIONS, FeedError, NewsFeed, _download, build_url, parse_feed


def params(url):
    return {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}


def test_urls_follow_the_region():
    assert params(build_url("general", "gb")) == {"hl": "en-GB", "gl": "GB", "ceid": "GB:en"}
    url = build_url("business", "us")
    assert "/topic/BUSINESS?" in url and params(url)["ceid"] == "US:en"


@pytest.mark.parametrize("region", COVERAGE)
def test_regions_without_an_english_edition_are_searched(region):
    url = build_url("business", region)
    assert "/search?" in url and params(url)["ceid"] == "US:en"
    assert params(url)["q"] == f'"{COVERAGE[region]}" business when:7d'


def test_search_text_is_encoded():
    url = build_url("sports", "in", "R&D #1")
    assert params(url)["q"] == "R&D #1 when:7d" and params(url)["ceid"] == "IN:en"


def test_every_old_region_is_still_offered():
    assert len(EDITIONS | COVERAGE) == 20


def test_story_fields():
    [story] = parse_feed(feed(item("A & B - a story", "TheWire.in", [("Other view", "NDTV")])))
    assert (story.title, story.source) == ("A & B - a story", "TheWire.in")
    assert story.published == "2026-12-24T08:34:28+00:00"
    assert [(r.title, r.source) for r in story.related] == [("Other view", "NDTV")]


def test_messy_items_are_tolerated():
    bad = "<item><title>No source tag - Mint</title><pubDate>soon</pubDate></item><item></item>"
    [story] = parse_feed(feed(bad))
    assert (story.title, story.source, story.published, story.url) == ("No source tag", "Mint", None, "")


def test_unsafe_links_are_dropped():
    assert parse_feed(feed(item("X", link="javascript:alert(1)")))[0].url == ""


def test_duplicates_and_limit():
    assert len(parse_feed(feed(item("Same"), item("same"), item("Other")))) == 2
    assert len(parse_feed(feed(*[item(f"Story {i}") for i in range(30)]), limit=5)) == 5


@pytest.mark.parametrize("content", [b"", b"<html><p>Before you continue"])
def test_unreadable_reply(content):
    with pytest.raises(FeedError, match="couldn't be read"):
        parse_feed(content)


def test_cache_then_stale_then_error(google):
    now = [0]
    news = NewsFeed(download=google, fresh_for=300, stale_for=3600, clock=lambda: now[0])
    first, stale = news.load()
    assert not stale and news.load() == (first, False) and len(google.urls) == 1
    news.load("sports")
    assert len(google.urls) == 2

    google.content, now[0] = FeedError("offline"), 301
    assert news.load() == (first, True)
    now[0] = 3601
    with pytest.raises(FeedError):
        news.load()


@pytest.mark.parametrize("status, message", [(429, "limiting"), (404, "status 404")])
def test_http_errors(monkeypatch, status, message):
    response = requests.Response()
    response.status_code = status
    monkeypatch.setattr(requests.Session, "get", lambda *a, **k: response)
    with pytest.raises(FeedError, match=message):
        _download("https://news.google.com/rss")


def test_offline(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("secret internal detail")

    monkeypatch.setattr(requests.Session, "get", fail)
    with pytest.raises(FeedError, match="Couldn't reach Google News") as error:
        _download("https://news.google.com/rss")
    assert "secret" not in str(error.value)
