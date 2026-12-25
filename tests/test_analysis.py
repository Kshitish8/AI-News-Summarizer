import pytest

from newspulse import entities
from newspulse.sentiment import analyze_sentiment
from newspulse.sources import source_lean


@pytest.mark.parametrize(
    "headline, label",
    [
        ("Parliament won't pass the bill this week", "Neutral"),  # not "won"
        ("Award-winning journalist killed in Gaza", "Negative"),
        ("Ceasefire collapses as 40 killed in strikes", "Negative"),
        ("Team of doctors reports 12 dead after outbreak", "Negative"),
        ("No breakthrough in talks", "Neutral"),
        ("Scientists announce malaria breakthrough", "Positive"),
        ("Man found not guilty of fraud", "Positive"),
        ("RBI holds repo rate", "Neutral"),
        ("Deadline extended for tax returns", "Neutral"),
        ("", "Neutral"),
    ],
)
def test_general_headlines(headline, label):
    assert analyze_sentiment(headline).label == label


@pytest.mark.parametrize(
    "category, headline, label",
    [
        ("sports", "India thrash Australia to win by 8 wickets", "Positive"),
        ("sports", "Dead rubber ends in draw", "Neutral"),
        ("sports", "Former captain dies at 80", "Negative"),
        ("business", "Sensex crashes 900 points", "Neutral"),
    ],
)
def test_section_wording(category, headline, label):
    assert analyze_sentiment(headline, category).label == label


@pytest.mark.parametrize(
    "headline",
    ["Award-winning journalist killed", "Record high for index amid crisis", "Star arrested", "Joy at festival"],
)
def test_score_agrees_with_label_and_is_explained(headline):
    result = analyze_sentiment(headline)
    assert (result.score > 0) == (result.label == "Positive")
    assert result.because and all(word in headline.lower() for word in result.because)


@pytest.mark.parametrize(
    "source, lean",
    [
        ("The Hindu", "Left-Center"),
        ("TheWire.in", "Left-Leaning"),
        ("Bloomberg.com", "Center"),
        ("", None),
        ("Times", None),
        ("CNN-News18", None),
        ("The Mint Museum", None),
        ("Telegraph India", None),
        ("Unlisted Gazette", None),
    ],
)
def test_source_lean_needs_an_exact_outlet(source, lean):
    assert source_lean(source) == lean


def test_entities():
    if not entities.available():
        pytest.skip("spaCy model not installed")
    groups = [["Narendra Modi meets Emmanuel Macron in Paris", "Modi's visit to Paris"], []]
    first, second = entities.extract_entities(groups)
    assert first["places"] == ["Paris"]
    assert first["people"] == ["Narendra Modi", "Emmanuel Macron"]  # "Modi" is merged.
    assert second == {"people": [], "places": [], "organizations": []}


def test_entities_without_the_model(monkeypatch):
    monkeypatch.setattr(entities, "_load", lambda: None)
    assert entities.extract_entities([["Modi in Paris"]]) == [
        {"people": [], "places": [], "organizations": []}
    ]
