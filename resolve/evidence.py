"""Combine field-level evidence into a match probability.

Fellegi-Sunter record linkage: for each field,

    m = P(field agrees | same company)
    u = P(field agrees | different company, agreement by coincidence)

Agreement contributes log(m/u); disagreement (both fields present and
clearly different, not just one missing) contributes log((1-m)/(1-u)),
usually negative. Fields add up independently (naive Bayes in log-odds
form), and a missing field adds nothing -- no observation, no update --
so it drops out of the sum instead of needing the weight-renormalization
a plain average would require.

m and u below are reasoned estimates, not fitted (fitting them, e.g. via
EM, needs far more records than we have -- see the write-up). What I can
defend is the ordering: websites are closer to a primary key than
addresses, addresses are more stable than names, and generic name words
are weaker evidence than rare ones. We also assume prior odds of 1 (a
pair is equally likely to match or not before any field is checked) --
wrong at scale, where most pairs aren't matches, but a reasonable
starting point at this size. See the write-up for both caveats.
"""
import math
from difflib import SequenceMatcher

from .idf import token_rarity
from .normalize import normalize_address, normalize_name, normalize_website

# Reasoned priors -- see module docstring. Ordering matters more than
# the exact values.
M_NAME = 0.93       # true dupes almost always share a core name token
M_ADDRESS = 0.90    # true dupes usually share an address, allowing for
                    # incomplete/outdated entries
M_WEBSITE = 0.97    # a domain is close to a primary key for a company

U_ADDRESS_EXACT = 0.02   # two unrelated companies sharing an exact
                         # address by coincidence: uncommon, not negligible
U_WEBSITE_EXACT = 0.01   # two unrelated companies sharing an exact
                         # domain: rare, domains are globally unique

# Below this token-pair similarity, two name tokens aren't treated as
# "the same word, possibly misspelled" (more than half the characters differ).
FUZZY_TOKEN_FLOOR = 0.5

# A same-root-different-TLD website match (initech.com / initech.co):
# less confident than an exact host match, far more than an unrelated domain.
WEBSITE_SAME_ROOT_RATIO = 0.75


def _char_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _weight(m: float, u: float, r: float) -> float:
    """Log-odds evidence for agreement strength r in [0, 1]. r=1.0 gives
    log(m/u), r=0.0 gives log((1-m)/(1-u)), and values between are
    linearly interpolated -- a stated approximation, since we don't have
    a real model of partial agreement probability.
    """
    agree = math.log(m / u)
    disagree = math.log((1 - m) / (1 - u))
    return disagree + r * (agree - disagree)


def name_evidence(name_a: str, name_b: str, doc_freq: dict, n_records: int) -> float:
    """Soft-TF-IDF: greedily pair up similar tokens between the two
    names, weight each pair by the rarer matched word, and sum. An
    unmatched token (an extra descriptive word on one side) contributes
    nothing -- a more verbose name isn't evidence of a different company.
    """
    tokens_a, tokens_b = normalize_name(name_a), normalize_name(name_b)
    candidates = sorted(
        ((_char_ratio(a, b), a, b) for a in tokens_a for b in tokens_b),
        key=lambda c: -c[0],
    )
    used_a, used_b = set(), set()
    total = 0.0
    for ratio, a, b in candidates:
        if ratio < FUZZY_TOKEN_FLOOR:
            break
        if a in used_a or b in used_b:
            continue
        used_a.add(a)
        used_b.add(b)
        rarity = min(token_rarity(a, doc_freq, n_records), token_rarity(b, doc_freq, n_records))
        total += _weight(M_NAME, rarity, ratio)
    return total


def address_evidence(address_a: str, address_b: str) -> float | None:
    core_a, core_b = normalize_address(address_a), normalize_address(address_b)
    if not core_a or not core_b:
        return None
    ratio = 1.0 if core_a == core_b else _char_ratio(core_a, core_b)
    return _weight(M_ADDRESS, U_ADDRESS_EXACT, ratio)


def website_evidence(website_a: str, website_b: str) -> float | None:
    """Domains don't have a meaningful typo middle ground -- a domain
    either is the registered one or it isn't. Three fixed tiers instead
    of raw character similarity, which a shared TLD like ".com" would
    otherwise inflate.
    """
    site_a, site_b = normalize_website(website_a), normalize_website(website_b)
    if not site_a["root"] or not site_b["root"]:
        return None
    if site_a["host"] == site_b["host"]:
        ratio = 1.0
    elif site_a["root"] == site_b["root"]:
        ratio = WEBSITE_SAME_ROOT_RATIO
    else:
        ratio = 0.0
    return _weight(M_WEBSITE, U_WEBSITE_EXACT, ratio)


def pair_log_odds(record_a: dict, record_b: dict, doc_freq: dict, n_records: int) -> dict:
    components = {
        "name": name_evidence(record_a["name"], record_b["name"], doc_freq, n_records),
        "address": address_evidence(record_a["address"], record_b["address"]),
        "website": website_evidence(record_a["website"], record_b["website"]),
    }
    total = sum(v for v in components.values() if v is not None)
    return {"log_odds": total, "probability": 1 / (1 + math.exp(-total)), "components": components}
