"""
News Summarizer & Sentiment Analysis
=====================================
A Flask-based web app that fetches live daily news via Google News RSS,
performs sentiment analysis (VADER), source-based bias detection,
and named entity extraction (spaCy). No API key required!
"""

import re
import xml.etree.ElementTree as ET
import requests
from flask import Flask, render_template, request, jsonify
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ---------------------------------------------------------------------------
# App Configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = "news-summarizer-secret-key-change-in-production"

# Google News RSS base URL
GNEWS_RSS_BASE = "https://news.google.com/rss"

# ---------------------------------------------------------------------------
# Lazy-load spaCy model
# ---------------------------------------------------------------------------
_nlp = None
_spacy_unavailable = False


def get_nlp():
    """Load spaCy English model on first use."""
    global _nlp, _spacy_unavailable
    if _spacy_unavailable:
        return None
    if _nlp is None:
        try:
            import spacy
            _nlp = spacy.load("en_core_web_sm")
        except ImportError:
            _spacy_unavailable = True
            return None
        except OSError:
            try:
                from spacy.cli import download
                download("en_core_web_sm")
                _nlp = spacy.load("en_core_web_sm")
            except Exception:
                _spacy_unavailable = True
                return None
    return _nlp


def _fallback_entities(text: str) -> dict:
    """Lightweight fallback when spaCy is unavailable in the environment."""
    if not text:
        return {"persons": [], "locations": [], "organizations": []}

    org_pattern = re.compile(r"\b([A-Z][\w&.-]*(?:\s+[A-Z][\w&.-]*)*)\s+(Inc|Ltd|Corp|Company|University|Bank|Ministry|Agency|Council|Committee)\b")
    loc_pattern = re.compile(r"\b(in|at|from|to)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b")
    person_pattern = re.compile(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+)\b")

    organizations = [m[0] + " " + m[1] for m in org_pattern.findall(text)]
    locations = [m[1] for m in loc_pattern.findall(text)]

    known_org_terms = {"Inc", "Ltd", "Corp", "Company", "University", "Bank", "Ministry", "Agency", "Council", "Committee"}
    persons = []
    for full_name in person_pattern.findall(text):
        parts = full_name.split()
        if len(parts) == 2 and parts[-1] not in known_org_terms:
            persons.append(full_name)

    def unique_limited(items):
        seen = set()
        out = []
        for item in items:
            cleaned = item.strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                out.append(cleaned)
            if len(out) >= 10:
                break
        return out

    return {
        "persons": unique_limited(persons),
        "locations": unique_limited(locations),
        "organizations": unique_limited(organizations),
    }


# ---------------------------------------------------------------------------
# Google News RSS Fetcher
# ---------------------------------------------------------------------------

# Category topic IDs used by Google News RSS
CATEGORY_TOPICS = {
    "general":       "",
    "business":      "CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pKVGlnQVAB",
    "technology":    "CAAqJggKIiBDQkFTRWdvSUwyMHZNRGRqTVhZU0FtVnVHZ0pKVGlnQVAB",
    "sports":        "CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtVnVHZ0pKVGlnQVAB",
    "science":       "CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp0Y1RjU0FtVnVHZ0pKVGlnQVAB",
    "health":        "CAAqIQgKIhtDQkFTRGdvSUwyMHZNR3QwTlRFU0FtVnVLQUFQAQ",
    "entertainment": "CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtVnVHZ0pKVGlnQVAB",
}

# Country codes to Google News region codes
COUNTRY_REGIONS = {
    "in": {"gl": "IN", "hl": "en-IN", "ceid": "IN:en"},
    "us": {"gl": "US", "hl": "en-US", "ceid": "US:en"},
    "gb": {"gl": "GB", "hl": "en-GB", "ceid": "GB:en"},
    "ca": {"gl": "CA", "hl": "en-CA", "ceid": "CA:en"},
    "au": {"gl": "AU", "hl": "en-AU", "ceid": "AU:en"},
    "de": {"gl": "DE", "hl": "en-DE", "ceid": "DE:en"},
    "fr": {"gl": "FR", "hl": "en-FR", "ceid": "FR:en"},
    "jp": {"gl": "JP", "hl": "en-JP", "ceid": "JP:en"},
    "br": {"gl": "BR", "hl": "en-BR", "ceid": "BR:en"},
    "za": {"gl": "ZA", "hl": "en-ZA", "ceid": "ZA:en"},
    "ae": {"gl": "AE", "hl": "en-AE", "ceid": "AE:en"},
    "sg": {"gl": "SG", "hl": "en-SG", "ceid": "SG:en"},
    "cn": {"gl": "CN", "hl": "en-CN", "ceid": "CN:en"},
    "kr": {"gl": "KR", "hl": "en-KR", "ceid": "KR:en"},
    "it": {"gl": "IT", "hl": "en-IT", "ceid": "IT:en"},
    "es": {"gl": "ES", "hl": "en-ES", "ceid": "ES:en"},
    "mx": {"gl": "MX", "hl": "en-MX", "ceid": "MX:en"},
    "ru": {"gl": "RU", "hl": "en-RU", "ceid": "RU:en"},
    "ng": {"gl": "NG", "hl": "en-NG", "ceid": "NG:en"},
    "eg": {"gl": "EG", "hl": "en-EG", "ceid": "EG:en"},
}


def fetch_google_news(category: str = "general", country: str = "in", max_articles: int = 10) -> list:
    """
    Fetch news articles from Google News RSS feed.
    No API key required!
    """
    region = COUNTRY_REGIONS.get(country, COUNTRY_REGIONS["in"])
    ceid = region["ceid"]
    hl = region["hl"]
    gl = region["gl"]

    # Build RSS URL
    topic_token = CATEGORY_TOPICS.get(category, "")
    if topic_token:
        url = f"{GNEWS_RSS_BASE}/topics/{topic_token}?hl={hl}&gl={gl}&ceid={ceid}"
    else:
        url = f"{GNEWS_RSS_BASE}?hl={hl}&gl={gl}&ceid={ceid}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()

    # Parse XML
    root = ET.fromstring(response.content)
    channel = root.find("channel")
    if channel is None:
        return []

    articles = []
    for item in channel.findall("item")[:max_articles]:
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        pub_date = item.findtext("pubDate", "")
        description = item.findtext("description", "")

        # Extract source from title (Google News format: "Title - SourceName")
        source = ""
        if " - " in title:
            parts = title.rsplit(" - ", 1)
            title = parts[0].strip()
            source = parts[1].strip()

        # Clean HTML from description
        # Google News RSS descriptions list related articles from different sources.
        # We extract ALL headlines, skip the first (same as title), and use the
        # rest as "related coverage" to give a unique summary.
        import html as html_module

        # Extract all <a> tag texts (related headlines)
        all_headlines = re.findall(r'<a[^>]*>([^<]+)</a>', description)
        all_headlines = [html_module.unescape(h).replace('\xa0', ' ').strip() for h in all_headlines]

        # Skip the first headline (it's the same as the title)
        related = [h for h in all_headlines[1:] if h and h != title]

        if related:
            clean_desc = " · ".join(related[:3])  # up to 3 related headlines
        elif all_headlines:
            clean_desc = all_headlines[0]
        else:
            clean_desc = re.sub(r'<[^>]+>', '', description).strip()
            clean_desc = html_module.unescape(clean_desc).replace('\xa0', ' ')
            clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()

        if not clean_desc or clean_desc == title:
            clean_desc = title

        articles.append({
            "title": title,
            "description": clean_desc,
            "url": link,
            "publishedAt": pub_date,
            "source": source,
        })

    return articles


# ---------------------------------------------------------------------------
# NLP Analysis Functions
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Three VADER Analyzers:
#   _vader_default  → General, Health, Science (war/kill/dead stay negative)
#   _vader_sports   → Sports only (dramatic movement words neutralised)
#   _vader_finance  → Business, Technology (market-movement words neutralised)
# Entertainment uses _vader_default so genuine negative stories score correctly.
# ---------------------------------------------------------------------------

_vader_default = SentimentIntensityAnalyzer()

# --- Sports analyzer ---
_vader_sports = SentimentIntensityAnalyzer()
_SPORTS_LEXICON_OVERRIDES = {
    # Dramatic sports language that is neutral in a match context
    "battle": 0.0, "clash": 0.0, "crush": 0.0, "crushed": 0.0,
    "strike": 0.0, "fight": 0.0, "fighting": 0.0, "fought": 0.0,
    "dominate": 0.0, "dominated": 0.0, "beat": 0.0, "beaten": 0.0,
    "defeat": 0.0, "defeated": 0.0, "war": 0.0, "rival": 0.0,
    "rivals": 0.0, "slam": 0.0, "slammed": 0.0, "blast": 0.0,
    "hit": 0.0, "shot": 0.0, "kick": 0.0, "punch": 0.0,
    "knockout": 0.0, "eliminated": 0.0, "attack": 0.0, "attacking": 0.0,
    "edge": 0.0, "stun": 0.0, "stunned": 0.0, "stunning": 0.0,
    "hammer": 0.0, "hammered": 0.0, "rout": 0.0, "routed": 0.0,
    "thrash": 0.0, "thrashed": 0.0, "thrashes": 0.0,
    "chase": 0.0, "chasing": 0.0,
    "aggressive": 0.0, "struggle": 0.0, "struggled": 0.0,
    "fire": 0.0, "fired": 0.0, "crisis": 0.0, "threat": 0.0,
    "shock": 0.0, "shocked": 0.0, "shocking": 0.0,
    "upset": 0.0, "penalty": 0.0,
    "foul": 0.0, "loss": 0.0, "lose": 0.0, "lost": 0.0,
    "comeback": 0.0, "duel": 0.0, "bruising": 0.0, "controversial": 0.0,
}
_vader_sports.lexicon.update(_SPORTS_LEXICON_OVERRIDES)

# --- Finance / Tech analyzer ---
_vader_finance = SentimentIntensityAnalyzer()
_FINANCE_LEXICON_OVERRIDES = {
    # Market-movement terms: they describe magnitude, not positive/negative value
    "surge": 0.0, "surges": 0.0, "surged": 0.0, "surging": 0.0,
    "plunge": 0.0, "plunges": 0.0, "plunged": 0.0, "plunging": 0.0,
    "soar": 0.0, "soars": 0.0, "soared": 0.0, "soaring": 0.0,
    "crash": 0.0, "crashes": 0.0, "crashed": 0.0, "crashing": 0.0,
    "collapse": 0.0, "collapses": 0.0, "collapsed": 0.0, "collapsing": 0.0,
    "spike": 0.0, "spikes": 0.0, "spiked": 0.0, "spiking": 0.0,
    "rally": 0.0, "rallies": 0.0, "rallied": 0.0, "rallying": 0.0,
    "drop": 0.0, "drops": 0.0, "dropped": 0.0, "dropping": 0.0,
    "rise": 0.0, "rises": 0.0, "rose": 0.0, "risen": 0.0, "rising": 0.0,
    "fall": 0.0, "falls": 0.0, "fell": 0.0, "fallen": 0.0, "falling": 0.0,
    "slide": 0.0, "slides": 0.0, "slid": 0.0, "sliding": 0.0,
    "jump": 0.0, "jumps": 0.0, "jumped": 0.0, "jumping": 0.0,
    "slump": 0.0, "slumps": 0.0, "slumped": 0.0, "slumping": 0.0,
    "volatile": 0.0, "volatility": 0.0, "turbulence": 0.0,
    "cut": 0.0, "cuts": 0.0, "hike": 0.0, "hikes": 0.0,
    "fired": 0.0, "layoffs": 0.0, "restructuring": 0.0,
    # Sentiment words that are neutral in financial headline context
    "fears": 0.0, "fear": 0.0, "worry": 0.0, "worried": 0.0,
    "concern": 0.0, "concerns": 0.0, "uncertainty": 0.0,
    "pressure": 0.0, "pressures": 0.0, "tension": 0.0, "tensions": 0.0,
}
_vader_finance.lexicon.update(_FINANCE_LEXICON_OVERRIDES)

# Category → analyzer mapping
_CATEGORY_ANALYZER = {
    "sports":        _vader_sports,
    "business":      _vader_finance,
    "technology":    _vader_finance,
    # All others use _vader_default (general, health, science, entertainment)
}

# ---------------------------------------------------------------------------
# Reporting-verb patterns: headlines that are purely factual should be Neutral
# unless the VADER compound is very strong (> ±0.5).
# ---------------------------------------------------------------------------
_REPORTING_PATTERNS = re.compile(
    r'\b(says|said|reports|reported|announces|announced|reveals|revealed|'
    r'confirms|confirmed|unveils|unveiled|launches|launched|releases|released|'
    r'urges|urged|calls for|sets|set to|plans to|expected to|scheduled to|'
    r'to hold|holds|held|awaits|awaiting|marks|notes|noted|signals|signaled|'
    r'pledges|pledged|offers|offered|seeks|sought|proposes|proposed|'
    r'in talks|talks about|discusses|discussed)\b',
    re.IGNORECASE,
)

# Phrases that are strong enough to SKIP the reporting-verb neutraliser.
# Even if the headline contains a reporting verb, these patterns should
# still proceed to the context-rule override.
_OVERRIDE_REPORTING = re.compile(
    r'\b(mass shooting|terrorist|terrorism|genocide|massacre|killed|dead|'
    r'explosion|blast killed|disaster|catastrophe|earthquake|flood kills|'
    r'bankrupt|convicted|sentenced|jailed|dismissed|acquit|cure found|'
    r'breakthrough|record high|record low|all.time high|all.time low)\b',
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Context-phrase overrides: hard rules for unambiguous headline patterns.
# Each entry: (compiled regex, forced_label or None, compound_adjustment)
# If forced_label is set, it overrides VADER entirely.
# If compound_adjustment is set, it shifts the compound before thresholding.
# ---------------------------------------------------------------------------
_CONTEXT_RULES = [
    # Strong Positive overrides
    (re.compile(r'\b(record high|all[- ]time high|hits new high|highest ever|'
                r'peace deal|ceasefire|breakthrough|cure found|cure for|discovers cure|'
                r'declares victory|acquitted|acquits|cleared of|not guilty|exonerated|'
                r'wins|won|victory|champion|gold medal|award|'
                r'recovers|recovery|rescued|rescues|'
                r'raises .{0,25}million|secures .{0,25}million|raises .{0,25}billion|'
                r'secures .{0,25}billion|funding round|ipo|merger approved|deal signed|'
                r'price drop[s]?|price cut[s]?|price slash|'
                r'check deal|best deal|great deal|at discount|'
                r'below rs |below \$|under rs |under \$)\b',
                re.IGNORECASE), "Positive", None),

    # Strong Negative overrides
    (re.compile(r'\b(record low|all[- ]time low|lowest ever|'
                r'mass shooting|terrorist|terrorism|genocide|massacre|'
                r'explosion|blast killed|'
                r'dies|dead|death of|killed|fatal|casualties|'
                r'convicted|sentenced|found guilty|jailed|arrested|indicted|impeached|'
                r'no deal|deal collapses|fails to|falls short|'
                r'disaster|catastrophe|earthquake|flood kills|drought|famine|'
                r'scandal|fraud|corruption|bribery|bankrupt|insolvency)\b',
                re.IGNORECASE), "Negative", None),
]

# Patterns that should NOT be overridden by context rules (e.g., sports context)
_SPORTS_SAFE_WORDS = re.compile(
    r'\b(match|game|tournament|league|cup|series|innings|over|quarter|'
    r'final|semifinal|playoff|championship|squad|team|player|coach|'
    r'fc|xi|vs|versus|cricket|football|soccer|tennis|badminton|hockey|'
    r'basketball|formula one|f1|golf|wrestling|boxing|mma|ufc)\b',
    re.IGNORECASE,
)


def analyze_sentiment(text: str, category: str = "") -> dict:
    """
    Multi-layered sentiment analysis for news headlines:
      1. Pick the right VADER analyzer for the category.
      2. Score the text with VADER.
      3. Apply reporting-verb neutralisation (force Neutral for dry factual
         headlines unless the compound is very strong).
      4. Apply context-phrase hard overrides (record high → Positive, etc.).
      5. Classify with a wider ±0.25 threshold to reduce false labels on
         short, low-magnitude news sentences.
    """
    if not text:
        return {"label": "Neutral", "polarity": 0.0}

    text_lower = text.lower()
    analyzer = _CATEGORY_ANALYZER.get(category, _vader_default)

    scores = analyzer.polarity_scores(text)
    compound = scores["compound"]

    # --- Step 1: Context-phrase hard overrides (highest priority) ---
    # Check critical context patterns FIRST before any other logic,
    # so that phrases like "mass shooting" can't be neutralised by reporting verbs.
    is_sports_context = (category == "sports") or (
        category != "sports" and _SPORTS_SAFE_WORDS.search(text)
    )

    if not is_sports_context:
        for pattern, forced_label, _ in _CONTEXT_RULES:
            if pattern.search(text):
                return {"label": forced_label, "polarity": round(compound, 3)}
    else:
        # In sports context, only allow the Positive override (wins/champion etc.)
        pos_pattern = _CONTEXT_RULES[0][0]
        if pos_pattern.search(text) and compound >= 0.0:
            return {"label": "Positive", "polarity": round(compound, 3)}

    # --- Step 2: Reporting-verb neutralisation ---
    # If the headline is a pure factual report AND the score is mild,
    # treat it as Neutral to avoid incidental word noise.
    if _REPORTING_PATTERNS.search(text) and abs(compound) < 0.5:
        return {"label": "Neutral", "polarity": round(compound, 3)}

    # --- Step 3: Standard VADER threshold (widened to ±0.25) ---
    if compound >= 0.25:
        label = "Positive"
    elif compound <= -0.25:
        label = "Negative"
    else:
        label = "Neutral"

    return {"label": label, "polarity": round(compound, 3)}


# Known source bias mapping (based on AllSides / Media Bias Fact Check)
SOURCE_BIAS = {
    # Left-leaning
    "cnn": "Left-Leaning", "msnbc": "Left-Leaning", "the guardian": "Left-Leaning",
    "huffpost": "Left-Leaning", "bbc": "Left-Center", "the new york times": "Left-Leaning",
    "washington post": "Left-Leaning", "nbc news": "Left-Leaning",
    "the independent": "Left-Leaning", "vox": "Left-Leaning",
    "ndtv": "Left-Center", "the wire": "Left-Leaning", "the hindu": "Left-Center",
    "scroll.in": "Left-Leaning", "the quint": "Left-Leaning",
    # Center
    "reuters": "Center", "ap news": "Center", "associated press": "Center",
    "abc news": "Center", "usa today": "Center", "pbs": "Center",
    "the wall street journal": "Center", "bloomberg": "Center",
    "the economic times": "Center", "hindustan times": "Center",
    "india today": "Center", "the indian express": "Center",
    "mint": "Center", "business standard": "Center",
    # Right-leaning
    "fox news": "Right-Leaning", "new york post": "Right-Leaning",
    "daily mail": "Right-Leaning", "the daily telegraph": "Right-Leaning",
    "breitbart": "Right-Leaning", "the washington times": "Right-Leaning",
    "times now": "Right-Leaning", "republic world": "Right-Leaning",
    "republic tv": "Right-Leaning", "zee news": "Right-Leaning",
    "opindia": "Right-Leaning", "swarajya": "Right-Leaning",
}


def detect_bias(text: str, source_name: str = "") -> str:
    """
    Detect political bias based on the news source name.
    Uses a curated mapping from AllSides / Media Bias Fact Check ratings.
    Falls back to 'Center' for unknown sources.
    """
    source_lower = source_name.lower().strip()

    # Check exact and partial matches against known sources
    for known_source, bias in SOURCE_BIAS.items():
        if known_source in source_lower or source_lower in known_source:
            return bias

    return "Center"


def extract_entities(text: str) -> dict:
    """
    Extract named entities using spaCy.
    Returns dict with persons, locations, organizations.
    """
    if not text:
        return {"persons": [], "locations": [], "organizations": []}

    nlp = get_nlp()
    if nlp is None:
        return _fallback_entities(text)
    doc = nlp(text[:5000])

    persons = list(set(ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"))
    locations = list(set(ent.text.strip() for ent in doc.ents if ent.label_ in ("GPE", "LOC")))
    organizations = list(set(ent.text.strip() for ent in doc.ents if ent.label_ == "ORG"))

    return {
        "persons": persons[:10],
        "locations": locations[:10],
        "organizations": organizations[:10],
    }


def adjust_summary(text: str, length: str = "medium") -> str:
    """Adjust summary length based on user preference.

    Google News RSS descriptions are related headlines joined by ' · '.
    - short  → first headline only
    - medium → up to 2 headlines
    - long   → all headlines (original text)
    """
    if not text:
        return ""

    # Google News descriptions use ' · ' separator between related headlines
    parts = [p.strip() for p in text.split(" · ") if p.strip()]

    # Fallback: if no ' · ' separator found, try splitting on '. '
    if len(parts) <= 1:
        parts = [p.strip() for p in text.replace("...", ".").split(". ") if p.strip()]

    if length == "short":
        return parts[0] if parts else text
    elif length == "long":
        return text
    else:  # medium
        result = " · ".join(parts[:2]) if " · " in text else ". ".join(parts[:2])
        return result if len(parts) > 1 else text


# ---------------------------------------------------------------------------
# Country names for the dropdown
# ---------------------------------------------------------------------------
COUNTRIES = {
    "in": "India",
    "us": "United States",
    "gb": "United Kingdom",
    "ca": "Canada",
    "au": "Australia",
    "de": "Germany",
    "fr": "France",
    "jp": "Japan",
    "br": "Brazil",
    "za": "South Africa",
    "ae": "UAE",
    "sg": "Singapore",
    "cn": "China",
    "kr": "South Korea",
    "it": "Italy",
    "es": "Spain",
    "mx": "Mexico",
    "ru": "Russia",
    "ng": "Nigeria",
    "eg": "Egypt",
}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Serve the main page."""
    return render_template("index.html", countries=COUNTRIES)


@app.route("/api/news")
def get_news():
    """
    Fetch live news from Google News RSS, enrich with NLP analysis.
    Query params: category, country, summary_length
    """
    category = request.args.get("category", "general").lower()
    country = request.args.get("country", "in").lower()
    summary_length = request.args.get("summary_length", "medium").lower()

    valid_categories = list(CATEGORY_TOPICS.keys())
    if category not in valid_categories:
        category = "general"

    # --- Fetch from Google News RSS ---
    try:
        raw_articles = fetch_google_news(category, country, max_articles=10)
    except Exception as e:
        return jsonify({"error": f"Failed to fetch news: {str(e)}"}), 502

    if not raw_articles:
        return jsonify({"error": "No articles found. Try a different category or country."}), 404

    # --- Enrich each article with NLP analysis ---
    enriched_articles = []
    for article in raw_articles:
        title = article["title"]
        description = article["description"]
        source_name = article["source"]

        # Use only the title for sentiment — descriptions aggregate unrelated
        # related-article headlines that pollute the score.
        combined_text = f"{title}. {description}"
        sentiment = analyze_sentiment(title, category)
        bias = detect_bias(combined_text, source_name)
        entities = extract_entities(combined_text)
        summary = adjust_summary(description, summary_length)

        enriched_articles.append({
            "title": title,
            "description": summary,
            "url": article["url"],
            "publishedAt": article["publishedAt"],
            "source": source_name,
            "sentiment": sentiment,
            "bias": bias,
            "entities": entities,
        })

    return jsonify({
        "articles": enriched_articles,
        "category": category,
        "country": country.upper(),
        "totalArticles": len(enriched_articles),
    })


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
