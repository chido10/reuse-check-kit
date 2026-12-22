#!/usr/bin/env python3
"""reuse-check-kit: count how many saved drafts repeat a run of words from a list of reference lines.

Standard library only. Two inputs: a file of reference lines (one per line) and a file of
drafts (one per line, or a JSONL file with a text field). A draft counts as a hit when it
repeats N or more words in a row (default 5) from any single reference line.

Drafts are deduplicated on exact text before counting, and the number removed is printed,
so the same draft saved in two places is never counted twice.

Exit codes: 0 the count ran, 2 the input could not be read.
"""

import argparse
import json
import re
import sys
from pathlib import Path

WORD = re.compile(r"[a-z']+")


def words(text):
    return WORD.findall((text or "").lower())


def grams(tokens, n):
    return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def read_lines_file(path):
    """Return (lines, blank_count). Blank lines are counted, never silently dropped."""
    lines, blank = [], 0
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.strip():
            lines.append(raw.strip())
        else:
            blank += 1
    return lines, blank


def read_drafts_file(path, fmt, field):
    """Return (drafts, blank_count, unreadable_count)."""
    drafts, blank, unreadable = [], 0, 0
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            blank += 1
            continue
        if fmt == "jsonl":
            try:
                value = json.loads(raw)[field]
            except (ValueError, KeyError, TypeError):
                unreadable += 1
                continue
            if not isinstance(value, str) or not value.strip():
                blank += 1
                continue
            drafts.append(value)
        else:
            drafts.append(raw)
    return drafts, blank, unreadable


def build_index(lines, n):
    """Map every n-word run in the reference lines to the first line index that holds it.

    Also returns how many lines are shorter than n words, which can never match.
    """
    index, short = {}, 0
    for i, line in enumerate(lines):
        tokens = words(line)
        if len(tokens) < n:
            short += 1
            continue
        for gram in grams(tokens, n):
            index.setdefault(gram, i)
    return index, short


def find_hit(draft, index, n):
    """Return the index of the first reference line this draft repeats, or None."""
    for gram in grams(words(draft), n):
        if gram in index:
            return index[gram]
    return None


def dedupe(drafts):
    """Drop exact-text duplicates, keeping first-seen order. Return (distinct, removed)."""
    seen, distinct = set(), []
    for d in drafts:
        if d in seen:
            continue
        seen.add(d)
        distinct.append(d)
    return distinct, len(drafts) - len(distinct)


def count_reuse(drafts, lines, n=5, do_dedupe=True):
    """Pure function behind the CLI. Returns a dict of every number the report prints."""
    index, short = build_index(lines, n)
    removed = 0
    if do_dedupe:
        drafts, removed = dedupe(drafts)
    hits = []
    for pos, d in enumerate(drafts):
        line_no = find_hit(d, index, n)
        if line_no is not None:
            hits.append((pos, line_no))
    return {
        "lines": len(lines),
        "short_lines": short,
        "drafts": len(drafts),
        "removed": removed,
        "hits": len(hits),
        "hit_detail": hits,
        "evaluated": drafts,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--lines", required=True, help="file of reference lines, one per line")
    p.add_argument("--drafts", required=True, help="file of drafts")
    p.add_argument("--format", choices=["lines", "jsonl"], default="lines",
                   help="drafts file format: one draft per line, or JSONL (default: lines)")
    p.add_argument("--field", default="text", help="JSONL field holding the draft (default: text)")
    p.add_argument("--n", type=int, default=5, help="words in a row that count as reuse (default: 5)")
    p.add_argument("--no-dedupe", action="store_true", help="count repeated drafts each time")
    p.add_argument("--list", action="store_true", help="print each hit and the line it repeats")
    args = p.parse_args(argv)

    if args.n < 1:
        print("error: --n must be 1 or more", file=sys.stderr)
        return 2
    try:
        lines, blank_lines = read_lines_file(args.lines)
        drafts, blank_drafts, unreadable = read_drafts_file(args.drafts, args.format, args.field)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not lines:
        print("error: no reference lines found", file=sys.stderr)
        return 2

    r = count_reuse(drafts, lines, n=args.n, do_dedupe=not args.no_dedupe)
    total = r["drafts"]
    rate = f" ({100 * r['hits'] / total:.1f}%)" if total else ""
    read = len(drafts)

    print(f"reuse check: {args.drafts} against {args.lines} (n = {args.n})")
    print(f"lines   {r['lines']} read, {blank_lines} blank, "
          f"{r['short_lines']} shorter than {args.n} words (can never match)")
    bad = f", {unreadable} unreadable" if args.format == "jsonl" else ""
    dup = "dedupe off" if args.no_dedupe else f"{r['removed']} exact duplicates removed"
    print(f"drafts  {read} read, {blank_drafts} blank{bad}, {dup}, {total} counted")
    print(f"hits    {r['hits']} of {total} drafts repeat {args.n}+ words in a row from one line{rate}")
    if args.list:
        for pos, line_no in r["hit_detail"]:
            snippet = r["evaluated"][pos].replace("\n", " ")
            print(f"  draft {pos + 1}: repeats line {line_no + 1}: {snippet[:80]}")
    print("note    a reworded line does not count, and a match can come from the model "
          "instead of the lookup. A rough signal, not a quality score.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
