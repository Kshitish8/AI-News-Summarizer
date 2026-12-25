import time

import pytest

from newspulse.summarizer import SummaryError, split_sentences, summarize

ARTICLE = """City council approves new metro line

The city council approved a new metro line on Tuesday after a six-hour debate. The metro line will \
connect the airport to the old city and cost Rs. 4,200 crore. Dr. Meera Shah, who leads the project, \
said construction of the metro line would begin in March.

Advertisement

Several residents brought tea and snacks to the meeting. Opponents argued that the metro line would \
cost too much and displace shops in the old city. The council promised to pay shop owners before \
construction begins. A dog wandered into the hall and was led out.

Officials expect the airport metro line to carry 200,000 passengers a day by 2031."""


def test_sentences_survive_abbreviations():
    assert split_sentences("Dr. Shah paid Rs. 500 to J. K. Rao. He left at 5 p.m. on Monday. Why?") == [
        "Dr. Shah paid Rs. 500 to J. K. Rao.",
        "He left at 5 p.m. on Monday.",
        "Why?",
    ]


@pytest.mark.parametrize("length, count", [("short", 2), ("medium", 4), ("long", 4)])
def test_summary_uses_the_articles_own_sentences_in_order(length, count):
    result = summarize(ARTICLE, length)
    assert len(result.chosen) == count  # Never more than half of the article.
    assert list(result.chosen) == sorted(result.chosen)
    assert all(result.sentences[i] in ARTICLE for i in result.chosen)


def test_summary_keeps_the_story_and_drops_the_noise():
    text = summarize(ARTICLE).text
    assert "approved a new metro line" in text
    for noise in ("dog", "tea and snacks", "Advertisement"):
        assert noise not in text


def test_repeated_sentences_are_used_once():
    text = "The river flooded the town today. " * 6 + "Crews rescued forty people by boat. Schools stay shut on Friday."
    assert summarize(text).text.count("flooded") == 1


@pytest.mark.parametrize("text", ["", "   ", "Too short.", "Menu\nHome\nSports\nLogin", "a" * 50_001])
def test_unusable_text(text):
    with pytest.raises(SummaryError):
        summarize(text)


def test_long_articles_are_fast():
    text = " ".join(f"Sentence number {i} talks about topic {i % 17} and item {i % 29}." for i in range(800))
    start = time.perf_counter()
    summarize(text)
    assert time.perf_counter() - start < 5
