import argparse
import csv
import json
import sys

from .cluster import build_pair_probabilities, cluster_confidence, cluster_records
from .evidence import pair_log_odds
from .idf import build_document_frequencies
from .merge import merge_cluster


def load_records(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [
            {
                "id": row["id"],
                "name": row.get("name", ""),
                "address": row.get("address", ""),
                "website": row.get("website", ""),
            }
            for row in reader
        ]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Group messy company records into entities.")
    parser.add_argument("csv_path", help="Path to a CSV with columns: id,name,address,website")
    threshold_group = parser.add_mutually_exclusive_group()
    threshold_group.add_argument(
        "--threshold", type=float, default=None,
        help="Merge two records only if their match probability clears this cutoff "
             "(0-1). Overrides --cost-ratio if both are given.",
    )
    threshold_group.add_argument(
        "--cost-ratio", type=float, default=1.0,
        help="How many times more expensive a wrong merge is than a missed one "
             "(default: 1, i.e. equally costly). Sets the threshold to "
             "cost_ratio / (cost_ratio + 1), the Bayes-optimal cutoff. "
             "--cost-ratio 10 means a bad merge costs 10x a missed one, "
             "raising the bar to ~0.91.",
    )
    parser.add_argument(
        "--explain", action="store_true",
        help="Also print the pairwise evidence breakdown used to reach each grouping decision.",
    )
    parser.add_argument("--json", action="store_true", help="Print merged records as JSON.")
    args = parser.parse_args(argv)

    threshold = args.threshold if args.threshold is not None else args.cost_ratio / (args.cost_ratio + 1)

    records = load_records(args.csv_path)
    doc_freq, n_records = build_document_frequencies(records)

    pair_details = {
        (i, j): pair_log_odds(records[i], records[j], doc_freq, n_records)
        for i in range(len(records)) for j in range(i + 1, len(records))
    }
    pair_probabilities = {k: v["probability"] for k, v in pair_details.items()}
    clusters = cluster_records(records, threshold, pair_probabilities)

    results = []
    for cluster in clusters:
        confidence = cluster_confidence(cluster, pair_probabilities)
        results.append(merge_cluster(records, cluster, confidence))

    results.sort(key=lambda r: -r["confidence"])

    if args.json:
        print(json.dumps(results, indent=2))
        return

    print(f"(merge threshold: probability >= {threshold:.3f})")
    id_to_name = {r["id"]: r["name"] for r in records}
    for group in results:
        members = ", ".join(f"#{i} {id_to_name[i]!r}" for i in group["source_ids"])
        print(f"\n=== {group['name']}  (confidence {group['confidence']}) ===")
        print(f"  address: {group['address'] or '(none)'}")
        print(f"  website: {group['website'] or '(none)'}")
        print(f"  members: {members}")

    if args.explain:
        print("\n--- pairwise evidence (log-odds) ---")
        for (i, j), detail in sorted(pair_details.items(), key=lambda kv: -kv[1]["probability"]):
            print(
                f"  #{i} vs #{j}: P(match)={detail['probability']:.3f} log_odds={detail['log_odds']:.2f} "
                f"(name={_fmt(detail['components']['name'])}, "
                f"address={_fmt(detail['components']['address'])}, "
                f"website={_fmt(detail['components']['website'])})"
            )


def _fmt(v):
    return "n/a" if v is None else f"{v:+.2f}"


if __name__ == "__main__":
    sys.exit(main())
