"""Tests in the order the design argument was built, not grouped by which
CSV holds the data. Run with -v: naive string similarity fails (1-2) ->
normalize first -> order-independent names (3) -> missing != disagreeing
(4) -> fuzzy name matches alone are too weak to merge (5) -> why, via
token rarity (6) -> even an exact name match yields to real disagreement
(7) -> the mechanisms compose (8) -> the threshold is a real decision (9)
-> capstone: the assignment's own table produces the expected groups (10).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from resolve.cli import load_records
from resolve.cluster import build_pair_probabilities, cluster_records
from resolve.evidence import pair_log_odds
from resolve.idf import build_document_frequencies, token_rarity

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load(filename):
    records = load_records(os.path.join(DATA_DIR, filename))
    doc_freq, n_records = build_document_frequencies(records)
    return records, doc_freq, n_records


def clusters_at(records, doc_freq, n_records, threshold):
    probs = build_pair_probabilities(records, doc_freq, n_records)
    return cluster_records(records, threshold, probs)


def group_containing(clusters, by_id, record_id):
    idx = by_id[record_id]
    for cluster in clusters:
        if idx in cluster:
            return set(cluster)
    raise AssertionError(f"record {record_id} not found in any cluster")


class ResolveTests(unittest.TestCase):
    # data/companies.csv: the assignment's 9-row table, unmodified.
    # data/hard_cases.csv: those 9 rows plus 6 I constructed myself.
    @classmethod
    def setUpClass(cls):
        cls.a_records, cls.a_doc_freq, cls.a_n = load("companies.csv")
        cls.a_by_id = {r["id"]: i for i, r in enumerate(cls.a_records)}
        cls.a_clusters = clusters_at(cls.a_records, cls.a_doc_freq, cls.a_n, threshold=0.5)

        cls.h_records, cls.h_doc_freq, cls.h_n = load("hard_cases.csv")
        cls.h_by_id = {r["id"]: i for i, r in enumerate(cls.h_records)}
        cls.h_clusters = clusters_at(cls.h_records, cls.h_doc_freq, cls.h_n, threshold=0.5)

    # "Acme Corporation" -> "ACME" is edit distance 12; "Globex" ->
    # "Globed" is edit distance 1, and they're NOT the same company
    # (test 5). Raw string distance is backwards here, so we strip known
    # legal boilerplate before comparing anything.
    def test_01_legal_suffix_stripping_beats_raw_edit_distance(self):
        group = group_containing(self.a_clusters, self.a_by_id, "1")
        self.assertEqual(group, {self.a_by_id[i] for i in ("1", "2", "3")})

    # Same idea for addresses: "500 Park Ave" vs "500 Park Avenue, Suite
    # 200" needs abbreviation expansion and suite stripping before the
    # two can be compared at all.
    def test_02_address_abbreviation_and_suite_normalization_lets_globex_merge(self):
        group = group_containing(self.a_clusters, self.a_by_id, "4")
        self.assertEqual(group, {self.a_by_id[i] for i in ("4", "5")})

    # "Smith & Jones Law" vs "Jones & Smith Law" -- same firm, partners
    # listed in a different order. Needs token-set comparison, not a
    # substring match. (data/hard_cases.csv, my own case.)
    def test_03_name_token_order_does_not_matter(self):
        group = group_containing(self.h_clusters, self.h_by_id, "10")
        self.assertEqual(group, {self.h_by_id[i] for i in ("10", "11")})

    # "ACME" has no address at all. Missing must contribute nothing --
    # not treated as a mismatch -- so this checks the evidence directly,
    # not just the final cluster.
    def test_04_missing_field_contributes_no_evidence_either_way(self):
        detail = pair_log_odds(
            self.a_records[self.a_by_id["1"]], self.a_records[self.a_by_id["3"]],
            self.a_doc_freq, self.a_n,
        )
        self.assertIsNone(detail["components"]["address"])
        self.assertGreaterEqual(detail["probability"], 0.5)

    # The trap the dataset sets on purpose: "Innotech"/"Initech" (edit
    # distance 2) and "Globed"/"Globex" (edit distance 1) look close
    # enough that fuzzy name similarity alone would wrongly merge them
    # into their real neighbors. Neither address nor website corroborates
    # either pair, so both must stay singletons. The one behavior most
    # worth defending live, since it's what naive similarity gets wrong.
    def test_05_fuzzy_name_similarity_alone_is_not_enough_to_merge(self):
        self.assertEqual(group_containing(self.a_clusters, self.a_by_id, "8"), {self.a_by_id["8"]})
        self.assertEqual(group_containing(self.a_clusters, self.a_by_id, "9"), {self.a_by_id["9"]})

    # Why test 5 works: a token match is worth more when the token is
    # rare. "Globex" appears in 2 of 15 records; "Systems" appears in 3
    # (Globed Systems, both Delta Systems records in test 7). Tested
    # directly on the mechanism, not through clustering.
    def test_06_rare_name_tokens_carry_more_evidence_than_common_ones(self):
        self.assertLess(
            token_rarity("globex", self.h_doc_freq, self.h_n),
            token_rarity("systems", self.h_doc_freq, self.h_n),
        )

    # The hardest case. Two unrelated companies both named "Delta
    # Systems" match on name exactly, but their addresses and websites
    # are both present and both flatly different -- active
    # counter-evidence, not just "no support". A model that can only
    # water a score down (never push it negative) can't get this right;
    # this one can, since disagreement contributes log((1-m)/(1-u)).
    # (data/hard_cases.csv, constructed specifically to break "exact name
    # match implies same company".)
    def test_07_exact_name_match_is_not_enough_when_other_fields_actively_disagree(self):
        self.assertEqual(group_containing(self.h_clusters, self.h_by_id, "12"), {self.h_by_id["12"]})
        self.assertEqual(group_containing(self.h_clusters, self.h_by_id, "13"), {self.h_by_id["13"]})

    # Needs suffix stripping ("Inc"/"Incorporated") AND address
    # abbreviation expansion ("Pkwy"/"Parkway") to both fire on the same
    # pair. (data/hard_cases.csv, my own case.)
    def test_08_normalization_mechanisms_compose(self):
        group = group_containing(self.h_clusters, self.h_by_id, "14")
        self.assertEqual(group, {self.h_by_id[i] for i in ("14", "15")})

    # The threshold is a probability cutoff, so raising it can only
    # shrink or preserve a group, never grow one. Concrete proof it has
    # real teeth: the two unrelated "Delta Systems" records land at
    # P=0.496 at the default threshold and stay separate; drop the bar
    # slightly and they flip to merged -- exactly the boundary
    # --cost-ratio is meant to move.
    def test_09_threshold_is_a_real_cost_sensitive_decision(self):
        loose = clusters_at(self.h_records, self.h_doc_freq, self.h_n, threshold=0.3)
        strict = clusters_at(self.h_records, self.h_doc_freq, self.h_n, threshold=0.95)
        loose_group = group_containing(loose, self.h_by_id, "6")
        strict_group = group_containing(strict, self.h_by_id, "6")
        self.assertLessEqual(strict_group, loose_group)

        just_below = clusters_at(self.h_records, self.h_doc_freq, self.h_n, threshold=0.45)
        default = clusters_at(self.h_records, self.h_doc_freq, self.h_n, threshold=0.5)
        self.assertEqual(
            group_containing(just_below, self.h_by_id, "12"),
            {self.h_by_id["12"], self.h_by_id["13"]},
        )
        self.assertEqual(group_containing(default, self.h_by_id, "12"), {self.h_by_id["12"]})

    # Capstone: every mechanism above was justified by a constructed edge
    # case. This checks they add up correctly on the assignment's own
    # unmodified table -- 5 groups, no more, no fewer.
    def test_10_assignment_table_produces_exactly_five_groups(self):
        self.assertEqual(len(self.a_clusters), 5)


if __name__ == "__main__":
    unittest.main()
