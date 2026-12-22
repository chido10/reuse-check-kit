# reuse-check-kit

One script that counts how many saved drafts repeat a run of words from a list of reference lines. Use it to find out whether text your system looks up and hands to a model is actually showing up in what the model writes. One file, standard library only.

## Why it exists

If your service retrieves reference text and offers it to a model as optional material, nothing tells you whether the model ever uses it. A missing or ignored line raises no error. This script counts the drafts that repeat five or more words in a row from one of your lines, so you have a number to look at.

Two things in the counting went wrong on a real pipeline, and the script is built around them:

- **The same draft was saved in two tables.** Counted raw, the totals were doubled. The script removes exact-text duplicates before counting and prints how many it removed, so a doubled total cannot go unnoticed.
- **A low count was read as a verdict.** The lines were not reaching most of the drafts at all, so the low number said more about delivery than about the lines. The script prints a note with its limits on every run, and it counts the lines too short to ever match, so nothing is dropped without showing up in the output.

## What you need

- Python 3.12. The script itself uses only the standard library.
- `pip install -r requirements-dev.txt`, only to run the tests.

## Run it

```
python reuse_check.py --lines sample/lines.txt --drafts sample/drafts.txt --list
```

`sample/lines.txt` holds three reference lines. `sample/drafts.txt` holds four drafts and a blank line. Two drafts repeat a line, one does not, and one is a copy of an earlier draft.

## Result

```
reuse check: sample/drafts.txt against sample/lines.txt (n = 5)
lines   3 read, 0 blank, 0 shorter than 5 words (can never match)
drafts  4 read, 1 blank, 1 exact duplicates removed, 3 counted
hits    2 of 3 drafts repeat 5+ words in a row from one line (66.7%)
  draft 1: repeats line 1: It dropped again. Restart the router before you call support, it fixes most of t
  draft 2: repeats line 2: The page looks broken. Clear the cache and try the page again.
note    a reworded line does not count, and a match can come from the model instead of the lookup. A rough signal, not a quality score.
```

## Use it on your data

```
python reuse_check.py --lines <reference lines> --drafts <drafts> [--format lines|jsonl] [--field text] [--n 5] [--no-dedupe] [--list]
```

- **Reference lines:** a text file, one line per row. Blank lines are counted and skipped.
- **Drafts:** one draft per row, or `--format jsonl` with the draft in the field named by `--field` (default `text`). Rows that are not valid JSON, or lack the field, are counted as unreadable.
- **`--n`:** the run length that counts as reuse. Lower it if your lines are short. Lines shorter than `n` words can never match, and the output says how many there are.
- **`--no-dedupe`:** count every copy of a repeated draft. The default removes exact-text duplicates.
- **Exit codes:** 0 when the count ran, 2 when an input could not be read.

## What it does not tell you

- A reworded line does not count, so real influence can be higher than the number.
- A match can come from the model's own training instead of the lookup.
- It does not say whether the lines were offered to a draft. If most drafts were never offered one, the count measures delivery, not usefulness.
- It is a count, not a quality score.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest -q
```

20 tests cover the match, the length limits, the dedupe, input reading and the exit codes. CI also runs the sample and checks it counts 2 hits in 3 distinct drafts, and that a missing file exits 2.

## Licence

MIT.
