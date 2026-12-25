"""Extractive summaries: pick an article's most representative sentences.

Sentences are ranked by how much they share with the rest of the article
(TextRank over TF-IDF similarity), with a small preference for the opening,
where news stories put the main facts. Nothing is reworded, so a summary can't
state anything the article doesn't.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

MAX_CHARS = 50_000
MAX_SENTENCES = 400
MIN_SENTENCES = 3
LENGTHS = {"short": 2, "medium": 4, "long": 7}

_ABBREVIATION = re.compile(
    r"(?:\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|Gen|Col|Lt|Sgt|Capt|Rep|Sen|Gov|Hon|Rs|No|vs|etc|Inc|Ltd|"
    r"Corp|Co|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)|\b[A-Z]|\b[a-z]\.[a-z])\.$"
)
_STOPWORDS = frozenset(
    """a about after all also am an and any are as at be because been before being but by can could
    did do does during each for from further had has have he her here him his how i if in into is it
    its just may me more most my new no nor not now of off on once one only or other our out over own
    said same say says she should so some such than that the their them then there these they this
    those through to too under until up very was we were what when where which while who whom why
    will with would you your""".split()
)


class SummaryError(ValueError):
    """The text can't be summarized. The message is safe to show to users."""


@dataclass(frozen=True)
class Summary:
    sentences: tuple[str, ...]  # The whole article, split up
    chosen: tuple[int, ...]  # Indexes of the summary sentences, in order

    @property
    def text(self) -> str:
        return " ".join(self.sentences[i] for i in self.chosen)


def split_sentences(text: str) -> list[str]:
    sentences = []
    for paragraph in re.split(r"\n\s*\n|\r?\n", text):
        pending = ""
        for part in re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"”’'])\s+", paragraph.strip()):
            pending = f"{pending} {part}".strip()
            if not _ABBREVIATION.search(pending):
                sentences.append(pending)
                pending = ""
        if pending:
            sentences.append(pending)
    return [s for s in sentences if s]


def _terms(sentence: str) -> Counter:
    words = re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", sentence.lower())
    return Counter(re.sub(r"['’]s$", "", w) for w in words if w not in _STOPWORDS and len(w) > 1)


def _vectors(sentences: list[str]) -> list[dict[str, float]]:
    counts = [_terms(s) for s in sentences]
    frequency = Counter(term for c in counts for term in c)
    vectors = []
    for count in counts:
        vector = {t: n * math.log(1 + len(sentences) / frequency[t]) for t, n in count.items()}
        norm = math.sqrt(sum(v * v for v in vector.values())) or 1
        vectors.append({t: v / norm for t, v in vector.items()})
    return vectors


def _similarity(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(value * b[term] for term, value in a.items() if term in b)


def _rank(vectors: list[dict[str, float]], damping: float = 0.85) -> list[float]:
    size = len(vectors)
    links = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i):
            links[i][j] = links[j][i] = _similarity(vectors[i], vectors[j])
    totals = [sum(row) for row in links]
    scores = [1 / size] * size
    for _ in range(40):
        shares = [s / t if t else 0 for s, t in zip(scores, totals)]
        updated = [
            (1 - damping) / size + damping * sum(link * share for link, share in zip(row, shares))
            for row in links
        ]
        settled = max(abs(a - b) for a, b in zip(scores, updated)) < 1e-6
        scores = updated
        if settled:
            break
    return scores


def summarize(text: str, length: str = "medium") -> Summary:
    """Summarize an article, or raise SummaryError."""
    if not text.strip():
        raise SummaryError("Paste an article first.")
    if len(text) > MAX_CHARS:
        raise SummaryError(f"This text is too long. The limit is {MAX_CHARS:,} characters.")
    sentences = split_sentences(text)
    # Headings, captions and button labels don't belong in a summary.
    usable = [
        i for i, s in enumerate(sentences)
        if len(s.split()) >= 5 and s.rstrip("\"”’')")[-1:] in {".", "!", "?"}
    ][:MAX_SENTENCES]  # fmt: skip
    if len(usable) < MIN_SENTENCES:
        raise SummaryError("This is too short to summarize. Paste at least three full sentences.")

    vectors = _vectors([sentences[i] for i in usable])
    scores = _rank(vectors)
    scores = [score * (1 + 0.5 / (1 + position)) for position, score in enumerate(scores)]

    wanted = min(LENGTHS[length], max(1, len(usable) // 2))
    chosen: list[int] = []
    for i in sorted(range(len(usable)), key=lambda i: -scores[i]):
        # Skip sentences that repeat one already picked.
        if all(_similarity(vectors[i], vectors[j]) < 0.6 for j in chosen):
            chosen.append(i)
        if len(chosen) == wanted:
            break
    return Summary(tuple(sentences), tuple(sorted(usable[i] for i in chosen)))
