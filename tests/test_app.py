import pytest
from test_summarizer import ARTICLE

from newspulse.feed import FeedError


def test_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"English news about" in response.data
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_news(client):
    data = client.get("/api/news?category=business&country=us").get_json()
    first, second = data["articles"]
    assert first["lean"] == "Left-Center" and second["lean"] is None
    assert second["sentiment"]["label"] == "Positive"
    assert second["sentiment"]["because"] == ["breakthrough"]
    assert not data["stale"]


@pytest.mark.parametrize("length, count", [("short", 1), ("medium", 2), ("long", 3)])
def test_related_length_uses_one_download(client, google, length, count):
    client.get("/api/news")
    data = client.get(f"/api/news?summary_length={length}").get_json()
    assert len(data["articles"][0]["related"]) == count
    assert len(google.urls) == 1


@pytest.mark.parametrize("query", ["category=x", "country=zz", "summary_length=x", "q=" + "a" * 101])
def test_bad_parameters(client, google, query):
    assert client.get(f"/api/news?{query}").status_code == 400
    assert not google.urls


def test_feed_error(client, google):
    google.content = FeedError("Couldn't reach Google News.")
    response = client.get("/api/news")
    assert response.status_code == 502 and "Google News" in response.get_json()["error"]


def test_summarize(client):
    data = client.post("/api/summarize", json={"text": ARTICLE, "length": "short"}).get_json()
    assert len(data["chosen"]) == 2 and data["wordsAfter"] < data["wordsBefore"]


@pytest.mark.parametrize(
    "body, status",
    [({}, 400), ([], 400), ({"text": 5}, 400), ({"text": "x", "length": []}, 400), ({"text": "Hi."}, 422),
     ({"text": "a" * 600_000}, 413)],
)  # fmt: skip
def test_summarize_errors(client, body, status):
    response = client.post("/api/summarize", json=body)
    assert response.status_code == status and response.get_json()["error"]
