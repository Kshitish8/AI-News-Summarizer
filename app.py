"""NewsPulse: live headlines with sentiment, outlet lean, names and summaries."""

import os

from flask import Flask, jsonify, render_template, request

from newspulse import entities
from newspulse.feed import CATEGORIES, COVERAGE, EDITIONS, REGIONS, FeedError, NewsFeed, Story
from newspulse.sentiment import analyze_sentiment
from newspulse.sources import source_lean
from newspulse.summarizer import LENGTHS, SummaryError, summarize

RELATED_LIMITS = {"short": 1, "medium": 2, "long": None}
MAX_QUERY_CHARS = 100


def _error(message: str, status: int):
    return jsonify(error=message), status


def _sentiment_json(text: str, category: str = "general") -> dict:
    result = analyze_sentiment(text, category)
    return {"label": result.label, "score": result.score, "because": result.because}


def _story_json(story: Story, category: str, names: dict, related_limit: int | None) -> dict:
    return {
        "title": story.title,
        "url": story.url,
        "source": story.source,
        "publishedAt": story.published,
        # Only the headline is scored; related headlines come from other outlets.
        "sentiment": _sentiment_json(story.title, category),
        "lean": source_lean(story.source),
        "entities": names,
        "related": [vars(item) for item in story.related[:related_limit]],
    }


def create_app(feed: NewsFeed | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 512 * 1024
    app.json.sort_keys = False
    feed = feed or NewsFeed()

    @app.after_request
    def add_security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.errorhandler(413)
    def too_large(_):
        return _error("This text is too long.", 413)

    @app.get("/")
    def index():
        return render_template(
            "index.html", categories=CATEGORIES, editions=EDITIONS, coverage=COVERAGE
        )

    @app.get("/api/news")
    def news():
        category = request.args.get("category", "general").lower()
        region = request.args.get("country", "in").lower()
        length = request.args.get("summary_length", "medium").lower()
        query = " ".join(request.args.get("q", "").split())
        if category not in CATEGORIES:
            return _error("Unknown category.", 400)
        if region not in REGIONS:
            return _error("Unknown country.", 400)
        if length not in RELATED_LIMITS:
            return _error("Unknown summary length.", 400)
        if len(query) > MAX_QUERY_CHARS:
            return _error(f"Keep the search under {MAX_QUERY_CHARS} characters.", 400)

        try:
            stories, stale = feed.load(category, region, query)
        except FeedError as error:
            return _error(str(error), 502)

        names = entities.extract_entities(
            [story.title, *(item.title for item in story.related)] for story in stories
        )
        # A search can return anything, so it gets the general word list.
        scoring = "general" if query else category
        limit = RELATED_LIMITS[length]
        return jsonify(
            articles=[_story_json(s, scoring, n, limit) for s, n in zip(stories, names)],
            category=category,
            country=region,
            query=query,
            stale=stale,
            namesAvailable=entities.available(),
        )

    @app.post("/api/summarize")
    def summarize_article():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("text"), str):
            return _error('Send JSON with a "text" field.', 400)
        length = data.get("length", "medium")
        if length not in list(LENGTHS):
            return _error("Unknown summary length.", 400)
        try:
            result = summarize(data["text"], length)
        except SummaryError as error:
            return _error(str(error), 422)
        return jsonify(
            summary=result.text,
            sentences=result.sentences,
            chosen=result.chosen,
            wordsBefore=len(data["text"].split()),
            wordsAfter=len(result.text.split()),
            entities=entities.extract_entities([result.sentences])[0],
            namesAvailable=entities.available(),
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
