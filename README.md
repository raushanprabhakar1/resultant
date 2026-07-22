# Company record resolution

Groups messy company records into one merged record per real company, with a
confidence score per group. Stdlib-only, no dependencies to install.
Requires Python 3.10+ (uses `float | None` union type hints).

## Run it

```
python3 -m resolve.cli data/companies.csv           # the assignment's 9 records, as it's
python3 -m resolve.cli data/hard_cases.csv           # + 6 additional records I built myself
```

Useful flags:

```
python3 -m resolve.cli data/companies.csv --explain              # show pairwise evidence breakdown
python3 -m resolve.cli data/companies.csv --json                 # machine-readable output
python3 -m resolve.cli data/companies.csv --cost-ratio 10         # false merges 10x costlier than missed ones
python3 -m resolve.cli data/companies.csv --threshold 0.9         # set the probability cutoff directly
```

## Run the tests

```
python3 -m unittest tests.test_resolve -v
```

The tests are numbered and ordered as an argument, not grouped by data
source: each one is a checkpoint in the reasoning, in the order the
reasoning was built (naive string similarity fails -> normalize known
noise -> token-order independence -> missing != disagreeing -> fuzzy
name matches alone are too weak to merge -> why, mechanically (rarity
weighting) -> even an exact name match isn't enough against active
disagreement -> the mechanisms compose -> the threshold is a real
cost-sensitive decision -> capstone: the assignment's own table produces
exactly 5 groups). Run with `-v` and it reads top to bottom as the
design's justification, not just its test coverage.

## Layout

- `resolve/normalize.py` — turns raw text into comparable forms (strip legal
  suffixes, expand street abbreviations, extract domain roots).
- `resolve/idf.py` — measures how common each name token is across the
  input, so a rare word counts as stronger evidence than a common one.
- `resolve/evidence.py` — Fellegi-Sunter-style log-odds combiner: turns
  field-level agreement/disagreement into a match probability.
- `resolve/cluster.py` — complete-linkage clustering from pairwise
  probabilities.
- `resolve/merge.py` — collapses a cluster into one merged record.
- `resolve/cli.py` — CLI entry point.
- `data/companies.csv` — exactly the 9-row table from the assignment PDF,
  unmodified.
- `data/hard_cases.csv` — those same 9 rows plus 6 more I constructed
  myself (name-token reordering, two unrelated companies sharing a
  generic name, a legal-suffix + abbreviation combo) 
- `tests/test_resolve.py` — one test per reasoning step, numbered in the
  order the argument was built (see "Run the tests" above).

See `WRITEUP.md` for design decisions and known failure modes.
