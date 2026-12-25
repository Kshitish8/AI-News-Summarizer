# NewsPulse: AI News Summarizer

A Flask app that shows live Google News headlines with their sentiment, the outlet's political lean and the names involved, and summarizes any article you paste in. No API key needed.

![Headlines with a sentiment bar for each story](docs/headlines.png)

## Features

- **Live headlines** by category, region or search, with how other outlets covered the same story.
- **Explained sentiment.** VADER scoring with rules for news wording ("won't" isn't "won", "crushed" is normal in sports). Each label shows the words behind it.
- **Article summarizer.** Picks the most representative sentences with TextRank and highlights them in the original. It never rewords, so it can't invent facts.
- **People, places and organizations** found with spaCy. Select a name to search for it.
- **Outlet lean** for about 40 well-known outlets. Unlisted outlets get no label.
- **Dependable loading.** Feeds are cached for five minutes, and earlier headlines are shown if Google can't be reached.

![A summary beside the highlighted original](docs/summary.png)

## Tech stack

Python 3.11+, Flask, spaCy, VADER, Requests, plain JavaScript and CSS, pytest.

## Setup

```bash
git clone https://github.com/Kshitish8/AI-News-Summarizer.git
cd AI-News-Summarizer
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. The spaCy language model installs with the other requirements.

Tests (no internet needed):

```bash
pip install -r requirements-dev.txt
pytest
```

## Structure

```
app.py               Routes and JSON
newspulse/
  feed.py            Google News RSS, parsing and cache
  sentiment.py       Headline sentiment
  summarizer.py      Article summaries
  entities.py        Names
  sources.py         Outlet lean
templates/, static/  Interface
tests/
```

## Limitations

- Sentiment is judged from the headline alone. It misses sarcasm and context.
- Outlet lean is a small hand-made list, not an official rating, and says nothing about a single story.
- English only. Germany, France, Japan and nine other countries have no English Google News edition, so the app searches English news about them.
- Feeds contain headlines only, so articles must be pasted in to be summarized.
- Google provides these feeds for personal, non-commercial use.

## Author

Kshitish Bhatt: [GitHub](https://github.com/Kshitish8), [LinkedIn](https://linkedin.com/in/kshitish-bhatt-678836272)

For educational and portfolio use. The bundled fonts are under the [SIL Open Font License](static/fonts/OFL.txt).
