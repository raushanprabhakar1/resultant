"""Group records into companies using complete-linkage clustering.

Rejected the simpler union-find approach (merge A+B the moment their
pairwise probability clears the threshold, transitively): a middling A-B
and a middling B-C can chain A and C together even though they look
nothing alike -- the exact wrong-merge failure mode this problem is
about avoiding.

Complete linkage requires every cross-pair between two candidate
clusters to clear the threshold before they merge, and always merges the
strongest-scoring pair first. O(n^4) worst case, fine for tens to
hundreds of records (see the write-up for what changes at scale).

The threshold is a probability cutoff with a principled reading: by
Bayes decision theory, the cost-minimizing cutoff is

    p* = cost(false merge) / (cost(false merge) + cost(missed merge))

which is what cli.py's --cost-ratio flag computes. threshold=0.5 is the
special case where a wrong merge and a missed merge are equally costly.
"""
from .evidence import pair_log_odds


def build_pair_probabilities(records: list[dict], doc_freq: dict, n_records: int) -> dict:
    probs = {}
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            probs[(i, j)] = pair_log_odds(records[i], records[j], doc_freq, n_records)["probability"]
    return probs


def cluster_records(records: list[dict], threshold: float, pair_probabilities: dict) -> list[list[int]]:
    clusters = [[i] for i in range(len(records))]

    def cross_scores(c1: list[int], c2: list[int]) -> list[float]:
        out = []
        for i in c1:
            for j in c2:
                key = (i, j) if i < j else (j, i)
                out.append(pair_probabilities[key])
        return out

    while True:
        best = None  # (avg_probability, cluster_index_a, cluster_index_b)
        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                cross = cross_scores(clusters[a], clusters[b])
                if min(cross) >= threshold:
                    avg = sum(cross) / len(cross)
                    if best is None or avg > best[0]:
                        best = (avg, a, b)
        if best is None:
            break
        _, a, b = best
        clusters[a] = clusters[a] + clusters[b]
        del clusters[b]

    return clusters


def cluster_confidence(cluster: list[int], pair_probabilities: dict) -> float:
    """Confidence is the group's weakest link, not its average: a group
    is only as trustworthy as its shakiest pairwise connection.
    """
    if len(cluster) == 1:
        return 1.0
    cross = []
    for i in cluster:
        for j in cluster:
            if i < j:
                cross.append(pair_probabilities[(i, j)])
    return min(cross)
