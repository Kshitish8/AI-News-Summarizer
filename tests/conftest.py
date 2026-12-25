from html import escape

import pytest

import app as app_module
from newspulse.feed import NewsFeed


def item(title, source="The Hindu", related=(), link="https://news.google.com/rss/articles/abc?oc=5",
         date="Thu, 24 Dec 2026 08:34:28 GMT"):  # fmt: skip
    """Build one feed item the way Google News does."""
    entries = "".join(
        f'<li><a href="https://news.google.com/rss/articles/x?oc=5" target="_blank">{escape(t)}</a>'
        f'&nbsp;&nbsp;<font color="#6f6f6f">{escape(s)}</font></li>'
        for t, s in [(title, source), *related]
    )
    return (
        f"<item><title>{escape(title)} - {escape(source)}</title><link>{escape(link)}</link>"
        f"<pubDate>{date}</pubDate><description>{escape(f'<ol>{entries}</ol>')}</description>"
        f'<source url="https://example.com">{escape(source)}</source></item>'
    )


def feed(*items):
    return f"<rss version='2.0'><channel>{''.join(items)}</channel></rss>".encode()


class FakeGoogle:
    def __init__(self):
        self.urls = []
        self.content = feed(
            item("Lok Sabha passes three GST bills", related=[("GST bills clear House", "NDTV")] * 1
                 + [("Tax officers lose arrest powers", "Mint"), ("GST: what changes", "BBC")]),
            item("Scientists announce malaria breakthrough", "Unlisted Gazette"),
        )  # fmt: skip

    def __call__(self, url):
        self.urls.append(url)
        if isinstance(self.content, Exception):
            raise self.content
        return self.content


@pytest.fixture
def google():
    return FakeGoogle()


@pytest.fixture
def client(google):
    return app_module.create_app(NewsFeed(download=google)).test_client()
