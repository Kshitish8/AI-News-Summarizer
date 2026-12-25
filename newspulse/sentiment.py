"""Sentiment for news headlines: VADER plus rules for news wording."""

import re
from dataclasses import dataclass

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# Words VADER scores as emotional but that are routine in these sections.
_SPORTS_NEUTRAL = """
    battle clash crush crushed strike fight fighting fought dominate dominated beat beaten
    defeat defeated war rival rivals slam slammed blast hit shot kick punch knockout
    eliminated attack attacking edge stun stunned stunning hammer hammered rout routed
    thrash thrashed thrashes chase chasing aggressive struggle struggled fire fired crisis
    threat shock shocked shocking upset penalty foul dead loss lose lost comeback duel bruising
    controversial
""".split()
_MARKET_NEUTRAL = """
    surge surges surged surging plunge plunges plunged plunging soar soars soared soaring
    crash crashes crashed crashing collapse collapses collapsed collapsing spike spikes
    spiked spiking rally rallies rallied rallying drop drops dropped dropping rise rises
    rose risen rising fall falls fell fallen falling slide slides slid sliding jump jumps
    jumped jumping slump slumps slumped slumping volatile volatility turbulence cut cuts
    hike hikes fired layoffs restructuring fears fear worry worried concern concerns
    uncertainty pressure pressures tension tensions
""".split()


def _analyzer(neutral_words=()) -> SentimentIntensityAnalyzer:
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(dict.fromkeys(neutral_words, 0.0))
    return analyzer


_DEFAULT = _analyzer()
_BY_CATEGORY = {
    "sports": _analyzer(_SPORTS_NEUTRAL),
    "business": _analyzer(_MARKET_NEUTRAL),
    "technology": _analyzer(_MARKET_NEUTRAL),
}


def _phrases(pattern: str) -> re.Pattern:
    # The lookahead stops "won" from matching inside "won't".
    return re.compile(rf"\b(?:{pattern})\b(?!['’]t\b)", re.IGNORECASE)


# Loss of life outweighs anything else in a headline.
_HARM = _phrases(
    r"mass shooting|terrorists?|terrorism|genocide|massacres?|killed|kills|dies|died|"
    r"death of|death toll|dead|fatal|casualties|flood kills|suicide (?:bomb\w*|blast|attack)"
)
_SPORTS_HARM = _phrases(r"mass shooting|terrorists?|terrorism|massacre|killed|dies|died|death of|found dead|shot dead")

_GOOD = _phrases(
    r"record high|all[- ]time high|hits new high|highest ever|peace deal|ceasefire|"
    r"breakthrough|cure found|cure for|discovers cure|declares victory|acquitted|acquits|"
    r"cleared of|not guilty|exonerated|wins|won|victory|champions?|gold medal|award|"
    r"recovers|recovery|rescued|rescues|(?:raises|secures) .{0,25}(?:million|billion)|"
    r"funding round|merger approved|deal signed|price (?:drops?|cuts?|slash)|"
    r"best deal|great deal|at discount"
)
_BAD = _phrases(
    r"record low|all[- ]time low|lowest ever|explosion|convicted|sentenced|found guilty|"
    r"jailed|arrested|indicted|impeached|no deal|deal collapses|collapses|fails to|falls short|"
    r"disaster|catastrophe|earthquake|drought|famine|scandal|fraud|corruption|bribery|"
    r"bankrupt|bankruptcy|insolvency"
)
_SPORTS_GOOD = _phrases(r"wins|won|victory|champions?|gold medal|award|record high")
_NEGATED = re.compile(r"\b(?:no|not|never|without|denies|denied|loses|ends|breaks)\s+(?:\w+\s+)?$", re.I)

# Plain reporting. Mild scores on these headlines are usually noise.
_REPORTING = _phrases(
    r"says|said|reports|reported|announces|announced|reveals|revealed|confirms|confirmed|"
    r"unveils|unveiled|launches|launched|releases|released|urges|urged|calls for|sets|set to|"
    r"plans to|expected to|scheduled to|to hold|holds|held|awaits|awaiting|marks|notes|noted|"
    r"signals|signaled|pledges|pledged|offers|offered|seeks|sought|proposes|proposed|"
    r"in talks|talks about|discusses|discussed"
)

_THRESHOLD = 0.25


@dataclass(frozen=True)
class Sentiment:
    label: str  # Positive, Neutral or Negative
    score: float  # -1 to 1, always on the same side as the label
    because: tuple[str, ...] = ()  # The words that decided it


def _find(pattern: re.Pattern, text: str) -> str:
    """Return the first match that isn't negated ("no breakthrough")."""
    for match in pattern.finditer(text):
        if match[0].lower().startswith(("no ", "not ")) or not _NEGATED.search(text[: match.start()]):
            return match[0].lower()
    return ""


def _scored_words(text: str, analyzer: SentimentIntensityAnalyzer, sign: int) -> tuple[str, ...]:
    words = dict.fromkeys(re.findall(r"[a-z]+(?:['-][a-z]+)*", text.lower()))
    scored = [w for w in words if analyzer.lexicon.get(w, 0) * sign > 0]
    return tuple(sorted(scored, key=lambda w: -abs(analyzer.lexicon[w]))[:3])


def analyze_sentiment(text: str, category: str = "general") -> Sentiment:
    """Classify a headline and say which words decided it."""
    if not text.strip():
        return Sentiment("Neutral", 0.0)
    analyzer = _BY_CATEGORY.get(category, _DEFAULT)
    score = round(analyzer.polarity_scores(text)["compound"], 3)
    sports = category == "sports"

    if harm := _find(_SPORTS_HARM if sports else _HARM, text):
        return Sentiment("Negative", min(score, -_THRESHOLD), (harm,))

    good = _find(_SPORTS_GOOD if sports else _GOOD, text)
    bad = "" if sports else _find(_BAD, text)
    if good and not bad and (not sports or score >= 0):
        return Sentiment("Positive", max(score, _THRESHOLD), (good,))
    if bad and not good:
        return Sentiment("Negative", min(score, -_THRESHOLD), (bad,))

    mild = 0.5 if _REPORTING.search(text) else _THRESHOLD
    if abs(score) < mild:
        return Sentiment("Neutral", score)
    sign = 1 if score > 0 else -1
    phrase = good if sign > 0 else bad
    because = (phrase,) if phrase else _scored_words(text, analyzer, sign)
    return Sentiment("Positive" if sign > 0 else "Negative", score, because)
