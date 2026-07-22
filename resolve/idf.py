"""How common is this name token across the input records?

Replaces a hand-picked stoplist of "generic" words with a measured one:
a word in many records ("Systems", "Group") is weak evidence when it
matches, since two unrelated companies could plausibly share it by
chance. A word in almost no records ("Globex") is strong evidence. This
is inverse document frequency, applied to name tokens instead of search
terms.

With only a handful of records this is noisy -- a word can look "rare"
just because the sample happens not to repeat it, even if it's actually
generic (see the write-up). NAME_SUFFIXES in normalize.py covers the
small set of words that are always generic regardless of sample size;
this module covers everything else and gets more reliable as the record
count grows.
"""
from .normalize import normalize_name

# Clamp bounds for u (the coincidence rate for a token match). Never
# treat a token as impossible to coincide (log(0) breaks the evidence
# score) or as a certainty (a repeated token is still some evidence).
MIN_RARITY = 0.02
MAX_RARITY = 0.9


def build_document_frequencies(records: list[dict]) -> tuple[dict, int]:
    """Return ({token: number of records containing it}, total records)."""
    doc_freq: dict[str, int] = {}
    for record in records:
        for token in set(normalize_name(record["name"])):
            doc_freq[token] = doc_freq.get(token, 0) + 1
    return doc_freq, len(records)


def token_rarity(token: str, doc_freq: dict, n_records: int) -> float:
    """P(a random unrelated record's name would also contain this token)."""
    df = doc_freq.get(token, 1)
    raw = df / n_records
    return min(max(raw, MIN_RARITY), MAX_RARITY)
