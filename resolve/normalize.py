"""Turn messy free-text fields into comparable forms.

Regex and lookup tables only, no fuzzy logic -- that part lives in
evidence.py, kept separate so normalization stays simple to unit test.
"""
import re

# Legal boilerplate, never part of a brand. Safe to strip unconditionally:
# "Acme Corp." and "Acme Corporation" are the same brand either way. We
# don't hand-list descriptive words like "Solutions"/"Systems"/"Group"
# here, since those sometimes ARE the brand (a subsidiary could be named
# "Initech Solutions") -- evidence.py measures how common each word is
# instead of guessing.
NAME_SUFFIXES = {
    "inc", "incorporated", "corp", "corporation", "llc", "ltd", "co",
    "company", "plc",
}

STREET_ABBREVIATIONS = {
    "st": "street", "ave": "avenue", "rd": "road", "dr": "drive",
    "blvd": "boulevard", "ln": "lane", "plz": "plaza", "pl": "place",
    "ct": "court", "pkwy": "parkway", "hwy": "highway",
}

# Trailing "Suite 200" / "Ste. 4" / "Unit 3" / "#12". Real information,
# but not evidence of company identity, so we drop it before comparing.
_SUITE_RE = re.compile(r",?\s*(suite|ste|unit|#)\.?\s*\w+\s*$")


def _tokenize(text: str) -> list[str]:
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return [t for t in text.split() if t]


def normalize_name(name: str) -> list[str]:
    """Tokenize and drop legal boilerplate.

    Returns a token list, not a string, so evidence.py can match tokens
    regardless of order ("Jones & Smith Law" == "Smith & Jones Law").
    """
    tokens = _tokenize(name)
    core = [t for t in tokens if t not in NAME_SUFFIXES]
    return core or tokens  # don't let normalization empty out a name


def normalize_address(address: str) -> str:
    """Suite-stripped, abbreviation-expanded address. Empty if missing,
    so callers can treat that as "no evidence" rather than "different"."""
    if not address or not address.strip():
        return ""
    address = _SUITE_RE.sub("", address)
    tokens = _tokenize(address)
    return " ".join(STREET_ABBREVIATIONS.get(t, t) for t in tokens)


def normalize_website(website: str) -> dict:
    """Host and domain root for a URL/bare domain.

    "https://www.acme.com/about" -> host "acme.com", root "acme".
    Missing website normalizes to empty strings (no evidence).
    """
    if not website or not website.strip():
        return {"host": "", "root": ""}
    host = website.strip().lower()
    host = re.sub(r"^https?://", "", host)
    host = re.sub(r"^www\.", "", host)
    host = host.split("/")[0]
    labels = host.split(".")
    root = labels[-2] if len(labels) >= 2 else host
    return {"host": host, "root": root}
