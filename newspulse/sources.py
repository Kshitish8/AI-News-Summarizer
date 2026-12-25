"""Political lean of news outlets, from a small hand-made list.

These are approximate labels kept by this project, not official ratings, and
they describe the outlet rather than any one story. Outlets that aren't listed
have no label: guessing "Center" for them would be misleading.
"""

import re

_LEAN = {
    "Left-Leaning": [
        "CNN", "MSNBC", "The Guardian", "HuffPost", "The New York Times", "The Washington Post",
        "NBC News", "The Independent", "Vox", "The Wire", "Scroll.in", "The Quint",
    ],
    "Left-Center": ["BBC", "BBC News", "NDTV", "The Hindu"],
    "Center": [
        "Reuters", "AP News", "Associated Press", "ABC News", "USA Today", "PBS",
        "The Wall Street Journal", "WSJ", "Bloomberg", "The Economic Times", "Hindustan Times",
        "India Today", "The Indian Express", "Mint", "Business Standard",
    ],
    "Right-Leaning": [
        "Fox News", "New York Post", "Daily Mail", "The Daily Telegraph", "The Telegraph",
        "Breitbart", "The Washington Times", "Times Now", "Republic World", "Republic TV",
        "Zee News", "OpIndia", "Swarajya",
    ],
}  # fmt: skip


def _key(name: str) -> str:
    """Make "The Wire", "TheWire.in" and "thewire" compare equal."""
    name = re.sub(r"\.(?:com|in|org|net|co\.uk|co\.in)$", "", name.strip().lower())
    return re.sub(r"[^a-z0-9]", "", name).removeprefix("the")


_BY_KEY = {_key(name): lean for lean, names in _LEAN.items() for name in names}


def source_lean(source: str) -> str | None:
    """Return the outlet's label, or None when it isn't on the list."""
    return _BY_KEY.get(_key(source))
