import json
import subprocess
import sys
from pathlib import Path

import pytest

import reuse_check as rc

KIT = Path(__file__).resolve().parent.parent
SAMPLE = KIT / "sample"
LINES = SAMPLE / "lines.txt"
DRAFTS = SAMPLE / "drafts.txt"


def run(capsys, *argv):
    code = rc.main([str(a) for a in argv])
    return code, capsys.readouterr()


# --- the match -------------------------------------------------------------

def test_five_words_in_a_row_is_a_hit():
    lines = ["Restart the router before you call support"]
    r = rc.count_reuse(["please restart the router before you leave"], lines)
    assert r["hits"] == 1


def test_four_words_is_not_a_hit_at_default_n():
    lines = ["Restart the router before you call support"]
    r = rc.count_reuse(["restart the router before lunch"], lines)
    assert r["hits"] == 0


def test_case_and_punctuation_do_not_hide_a_match():
    lines = ["Clear the cache and try the page again"]
    r = rc.count_reuse(["CLEAR, the cache -- and try: the page!"], lines)
    assert r["hits"] == 1


def test_words_split_across_two_lines_do_not_match():
    lines = ["one two three four", "five six seven eight"]
    r = rc.count_reuse(["one two three four five six"], lines, n=5)
    assert r["hits"] == 0


def test_n_can_be_lowered():
    lines = ["Restart the router"]
    assert rc.count_reuse(["restart the router now"], lines, n=3)["hits"] == 1
    assert rc.count_reuse(["restart the router now"], lines, n=5)["hits"] == 0


def test_lines_shorter_than_n_are_counted_not_dropped():
    lines = ["too short", "this one is long enough to count"]
    r = rc.count_reuse(["nothing here"], lines)
    assert r["short_lines"] == 1
    assert r["lines"] == 2


def test_draft_shorter_than_n_is_never_a_hit():
    r = rc.count_reuse(["restart the"], ["Restart the router before you call support"])
    assert r["hits"] == 0


# --- the dedupe ------------------------------------------------------------

def test_same_draft_saved_twice_counts_once():
    lines = ["Clear the cache and try the page again"]
    d = "Clear the cache and try the page again please"
    r = rc.count_reuse([d, d], lines)
    assert (r["drafts"], r["removed"], r["hits"]) == (1, 1, 1)


def test_no_dedupe_counts_each_copy():
    lines = ["Clear the cache and try the page again"]
    d = "Clear the cache and try the page again please"
    r = rc.count_reuse([d, d], lines, do_dedupe=False)
    assert (r["drafts"], r["removed"], r["hits"]) == (2, 0, 2)


def test_dedupe_is_exact_text_only():
    lines = ["Clear the cache and try the page again"]
    r = rc.count_reuse(["clear the cache and try the page again", "Clear the cache and try the page again"], lines)
    assert r["drafts"] == 2


# --- reading input ---------------------------------------------------------

def test_blank_lines_are_counted_not_lost(tmp_path):
    f = tmp_path / "d.txt"
    f.write_text("one\n\n   \ntwo\n", encoding="utf-8")
    drafts, blank, unreadable = rc.read_drafts_file(f, "lines", "text")
    assert (drafts, blank, unreadable) == (["one", "two"], 2, 0)


def test_jsonl_reads_the_named_field(tmp_path):
    f = tmp_path / "d.jsonl"
    f.write_text(json.dumps({"id": 1, "body": "alpha"}) + "\n" + json.dumps({"id": 2, "body": "beta"}) + "\n", encoding="utf-8")
    drafts, blank, unreadable = rc.read_drafts_file(f, "jsonl", "body")
    assert drafts == ["alpha", "beta"]


def test_jsonl_bad_rows_are_counted_as_unreadable(tmp_path):
    f = tmp_path / "d.jsonl"
    f.write_text('{"text": "ok"}\nnot json\n{"other": "x"}\n', encoding="utf-8")
    drafts, blank, unreadable = rc.read_drafts_file(f, "jsonl", "text")
    assert (drafts, unreadable) == (["ok"], 2)


# --- the command line ------------------------------------------------------

def test_sample_counts_two_of_three_and_one_duplicate(capsys):
    code, out = run(capsys, "--lines", LINES, "--drafts", DRAFTS)
    assert code == 0
    assert "2 of 3 drafts repeat 5+ words" in out.out
    assert "1 exact duplicates removed" in out.out
    assert "1 blank" in out.out


def test_list_names_the_line_each_hit_repeats(capsys):
    code, out = run(capsys, "--lines", LINES, "--drafts", DRAFTS, "--list")
    assert "draft 1: repeats line 1" in out.out
    assert "draft 2: repeats line 2" in out.out


def test_missing_drafts_file_exits_2(capsys):
    code, out = run(capsys, "--lines", LINES, "--drafts", SAMPLE / "nope.txt")
    assert code == 2
    assert "error" in out.err


def test_empty_lines_file_exits_2(tmp_path, capsys):
    f = tmp_path / "empty.txt"
    f.write_text("\n\n", encoding="utf-8")
    code, out = run(capsys, "--lines", f, "--drafts", DRAFTS)
    assert code == 2


def test_n_below_one_exits_2(capsys):
    code, out = run(capsys, "--lines", LINES, "--drafts", DRAFTS, "--n", "0")
    assert code == 2


def test_no_drafts_reports_zero_of_zero_without_dividing(tmp_path, capsys):
    f = tmp_path / "d.txt"
    f.write_text("\n", encoding="utf-8")
    code, out = run(capsys, "--lines", LINES, "--drafts", f)
    assert code == 0
    assert "0 of 0 drafts" in out.out


def test_runs_as_a_script():
    r = subprocess.run([sys.executable, str(KIT / "reuse_check.py"), "--lines", str(LINES), "--drafts", str(DRAFTS)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert "2 of 3 drafts" in r.stdout
