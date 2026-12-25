"""People, places and organizations, found with spaCy's small English model."""

import logging
import re
import threading
from collections import Counter
from collections.abc import Iterable, Sequence

log = logging.getLogger(__name__)

MODEL = "en_core_web_sm"
_KINDS = {"PERSON": "people", "GPE": "places", "LOC": "places", "ORG": "organizations"}

# Capitalized headline words the model often mistakes for names.
_NOT_NAMES = {"act", "bill", "bills", "govt", "government", "live updates", "news", "updates"}

_lock = threading.Lock()
_nlp = None
_tried = False


def _load():
    """Load the model once. Returns None when it isn't installed."""
    global _nlp, _tried
    with _lock:
        if not _tried:
            _tried = True
            try:
                import spacy

                _nlp = spacy.load(MODEL, exclude=["tagger", "parser", "attribute_ruler", "lemmatizer"])
            except (ImportError, OSError) as error:
                log.warning("Names will not be detected: %s", error)
        return _nlp


def available() -> bool:
    return _load() is not None


def _clean(name: str) -> str:
    name = re.sub(r"^the\s+|['’]s?$", "", name.strip(" \"“”‘’'.,:;-|"), flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", name)


def extract_entities(groups: Iterable[Sequence[str]], limit: int = 5) -> list[dict[str, list[str]]]:
    """Return names for each group of texts, most mentioned first.

    Texts are analyzed separately because joining unrelated headlines makes the
    model find names across the join.
    """
    groups = [list(group) for group in groups]
    empty = lambda: {"people": [], "places": [], "organizations": []}
    nlp = _load()
    if nlp is None:
        return [empty() for _ in groups]

    counts = [Counter() for _ in groups]
    texts = ((text, index) for index, group in enumerate(groups) for text in group)
    for doc, index in nlp.pipe(texts, as_tuples=True):
        for entity in doc.ents:
            name = _clean(entity.text)
            if entity.label_ in _KINDS and len(name) > 1 and any(map(str.isalpha, name)) and name.lower() not in _NOT_NAMES:
                counts[index][name, _KINDS[entity.label_]] += 1

    results = []
    for counter in counts:
        result, seen = empty(), set()
        # "Sitharaman" adds nothing next to "Nirmala Sitharaman".
        people = [name for name, kind in counter if kind == "people"]
        parts = {word.casefold() for name in people if " " in name for word in name.split()}
        for (name, kind), _ in counter.most_common():
            if name.casefold() not in seen | parts and len(result[kind]) < limit:
                seen.add(name.casefold())
                result[kind].append(name)
        results.append(result)
    return results
