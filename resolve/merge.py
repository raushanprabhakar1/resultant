"""Collapse a cluster of raw records into one representative record."""
from collections import Counter


def _pick_best(values: list[str]) -> str:
    """Most frequent non-empty value; ties broken by length (longer
    strings tend to be more complete, e.g. "Acme Corporation" over "ACME";
    "500 Park Avenue, Suite 200" over "500 Park Ave").
    """
    present = [v for v in values if v and v.strip()]
    if not present:
        return ""
    counts = Counter(present)
    best_count = max(counts.values())
    candidates = [v for v, c in counts.items() if c == best_count]
    return max(candidates, key=len)


def merge_cluster(records: list[dict], cluster: list[int], confidence: float) -> dict:
    members = [records[i] for i in cluster]
    return {
        "name": _pick_best([m["name"] for m in members]),
        "address": _pick_best([m["address"] for m in members]),
        "website": _pick_best([m["website"] for m in members]),
        "source_ids": [m["id"] for m in members],
        "confidence": round(confidence, 3),
    }
