#!/usr/bin/env python3
"""Unit tests for parse_catechism.py, preprocess_text.py and build_index.py helpers.

These tests exercise the parser/preprocessor logic against small in-memory or
temporary fixtures. They do NOT touch the real full-repo index — the full
integration test remains test_index.py.

Usage: python3 test_parse_catechism.py
"""

import importlib
import os
import sys
import tempfile

import parse_catechism
import preprocess_text

PASS = 0
FAIL = 0


def test(name, condition, details=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}")
        if details:
            print(f"         {details}")


def suite(name):
    print(f"\n=== {name} ===")


# ----------------------------------------------------------------------
# Suite 1: preprocessing
# ----------------------------------------------------------------------
suite("preprocess_text")

# Trailing whitespace and CR are stripped; line structure preserved.
out = preprocess_text.preprocess("line one\r\nline two   \n\nline four\t\n")
test("preprocess strips trailing whitespace and CR",
     out == "line one\nline two\n\nline four\n",
     repr(out))

test("preprocess preserves empty lines and line count",
     out.split("\n") == ["line one", "line two", "", "line four", ""],
     repr(out.split("\n")))


# ----------------------------------------------------------------------
# Suite 2: paragraph-number detection (is_candidate_paragraph)
# ----------------------------------------------------------------------
suite("Paragraph-number detection")

# Valid candidate: number + body >= MIN_TEXT_LEN
body = "This is a sufficiently long body of prose for a paragraph start."
num, text = parse_catechism.is_candidate_paragraph(f"42 {body}")
test("valid paragraph line is detected", num == 42 and text == body, f"got ({num}, {text!r})")

# Regex requires digits + whitespace + body
num, text = parse_catechism.is_candidate_paragraph("no number here at all")
test("line without leading number is rejected", num is None and text is None)

num, _ = parse_catechism.is_candidate_paragraph("42")
test("bare number line is rejected", num is None)

# Number out of plausible range (> MAX_PARA / < 1)
num, _ = parse_catechism.is_candidate_paragraph(f"9999 {body}")
test("number above MAX_PARA is rejected", num is None)

num, _ = parse_catechism.is_candidate_paragraph(f"0 {body}")
test("number 0 is rejected", num is None)

# Short-line heuristic: body shorter than MIN_TEXT_LEN rejected
num, _ = parse_catechism.is_candidate_paragraph("7 too short")
test("short body (< MIN_TEXT_LEN) is rejected", num is None)

# Exactly MIN_TEXT_LEN characters is accepted
min_body = "x" * parse_catechism.MIN_TEXT_LEN
num, text = parse_catechism.is_candidate_paragraph(f"10 {min_body}")
test("body of exactly MIN_TEXT_LEN characters is accepted",
     num == 10 and text == min_body, f"got {num}")

# [FOOTNOTE] exclusion: even a well-formed line is rejected
num, _ = parse_catechism.is_candidate_paragraph(f"[FOOTNOTE] 12 {body}")
test("[FOOTNOTE]-prefixed line is rejected", num is None)

# is_citation_line heuristic
num, _ = parse_catechism.is_candidate_paragraph(
    "15 cf. the references cited in the notes and in the following sections")
test("citation-like 'cf.' line is rejected", num is None)

num, _ = parse_catechism.is_candidate_paragraph(
    "16 A deliberately short final remark.")  # < 6 words + ends with '.' -> citation-like
test("short line ending with '.' is treated as citation and rejected", num is None)

# SHORT_CITATION_RE with DS citation (needs >= MIN_TEXT_LEN to get past length check)
long_citation = "Aquinas Summa I q. 1 a. 1 ad 2 DS 45"
num, _ = parse_catechism.is_candidate_paragraph(f"20 {long_citation} lorem ipsum dolor sit amet")
test("citation line (DS reference) is rejected", num is None)

# is_citation_line direct checks
test("is_citation_line: 'cf.' prefix",
     parse_catechism.is_citation_line("cf. Romans 5:1"))
test("is_citation_line: short sentence ending with '.'",
     parse_catechism.is_citation_line("Aquinas asked."))
test("is_citation_line: prose is not a citation",
     not parse_catechism.is_citation_line("This is a long prose sentence about faith."))


# ----------------------------------------------------------------------
# Suite 3: structural helpers
# ----------------------------------------------------------------------
suite("Structural markers and numbering")

test("parse_part_number: PART ONE", parse_catechism.parse_part_number("PART ONE") == 1)
test("parse_part_number: PART FOUR", parse_catechism.parse_part_number("part four") == 4)
test("parse_part_number: unknown -> 0", parse_catechism.parse_part_number("APPENDIX") == 0)

test("roman_to_int: 1", parse_catechism.roman_to_int("1") == 1)
test("roman_to_int: ONE -> 1", parse_catechism.roman_to_int("ONE") == 1)
test("roman_to_int: IV -> 4 (subtractive)", parse_catechism.roman_to_int("IV") == 4)
test("roman_to_int: IX -> 9", parse_catechism.roman_to_int("IX") == 9)
test("roman_to_int: XII -> 12", parse_catechism.roman_to_int("XII") == 12)
test("roman_to_int: number word TEN -> 10", parse_catechism.roman_to_int("TEN") == 10)


# ----------------------------------------------------------------------
# Suite 4: metadata header parsing (build_index.parse_article_metadata)
# ----------------------------------------------------------------------
suite("Metadata header parsing")

build_index = importlib.import_module("build_index")

with tempfile.TemporaryDirectory() as tmpdir:
    meta_path = os.path.join(tmpdir, "meta.txt")
    with open(meta_path, "w", encoding="utf-8") as f:
        f.write(
            "PART: Two\n"
            "SECTION: The Sacraments\n"
            "CHAPTER: Baptism\n"
            "ARTICLE: The Sacraments of the Living\n"
            "PARAGRAPH_START: 1210\n"
            "PARAGRAPH_END: 1214\n"
            "\n"
            + "-" * 70 + "\n"
            "\n"
            "1210 This is content of paragraph 1210.\n"
        )
    meta = build_index.parse_article_metadata(meta_path)
    test("parse_article_metadata: part", meta["part"] == "Two", repr(meta))
    test("parse_article_metadata: section", meta["section"] == "The Sacraments")
    test("parse_article_metadata: chapter", meta["chapter"] == "Baptism")
    test("parse_article_metadata: article", meta["article"] == "The Sacraments of the Living")
    test("parse_article_metadata: start/end ints",
         meta["paragraph_start"] == 1210 and meta["paragraph_end"] == 1214, repr(meta))

    # Incomplete header -> None values, not a crash
    bad_path = os.path.join(tmpdir, "bad.txt")
    with open(bad_path, "w", encoding="utf-8") as f:
        f.write("PART: Two\n")
    meta = build_index.parse_article_metadata(bad_path)
    test("parse_article_metadata: incomplete header leaves Nones",
         meta["part"] == "Two" and meta["section"] is None and meta["paragraph_start"] is None)


# ----------------------------------------------------------------------
# Suite 5: end-to-end parser on a tiny fixture (naming + headers + gaps)
# ----------------------------------------------------------------------
suite("Parser end-to-end on fixture")

PARAGRAPH_BODY = "A sufficiently long body of prose for a real paragraph of the Catechism."

FIXTURE = "\n".join([
    "SOME OLD TITLE PAGE",
    "PROLOGUE",
    "PROLOGUE",  # second PROLOGUE ends front matter
    "PART ONE",
    "",
    "SECTION 1",
    "The Profession of Faith",
    "CHAPTER 1",
    "The Creed",
    "ARTICLE 1",
    "The Father",
    f"1 {PARAGRAPH_BODY}",
    f"2 {PARAGRAPH_BODY}",
    "INDEX",  # content ends here
    "1 this should be ignored because it appears after the INDEX marker",
])

with tempfile.TemporaryDirectory() as tmpdir:
    src = os.path.join(tmpdir, "input.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write(FIXTURE)

    out_root = os.path.join(tmpdir, "out")
    os.makedirs(out_root)

    orig_input = parse_catechism.INPUT_FILE
    orig_root = parse_catechism.OUTPUT_ROOT
    parse_catechism.INPUT_FILE = src
    parse_catechism.OUTPUT_ROOT = out_root
    try:
        parse_catechism.main()
    finally:
        parse_catechism.INPUT_FILE = orig_input
        parse_catechism.OUTPUT_ROOT = orig_root

    part_one = os.path.join(out_root, "Part_One")
    files = os.listdir(part_one) if os.path.isdir(part_one) else []
    test("parser writes one article file for the fixture", len(files) == 1, repr(files))

    if files:
        out_file = os.path.join(part_one, files[0])
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        test("file naming rule: Article{n}-{start}-{end}.txt",
             files[0] == "Article1-1-2.txt", files[0])
        test("fixture article has PART/ARTICLE headers",
             "PART: One" in content and "ARTICLE: The Father" in content)
        test("fixture article has correct paragraph range",
             "PARAGRAPH_START: 1" in content and "PARAGRAPH_END: 2" in content)
        test("fixture article body contains both paragraphs",
             "1 A sufficiently" in content and "2 A sufficiently" in content)


# Gap handling: paragraph 10 with last accepted 2 (gap 8 > MAX_GAP) must be dropped.
FIXTURE_GAP = "\n".join([
    "PROLOGUE",
    "PROLOGUE",
    "PART TWO",
    "SECTION 2",
    "The Sacraments",
    "ARTICLE 1",
    "Baptism",
    "1 " + PARAGRAPH_BODY,
    "2 " + PARAGRAPH_BODY,
    "10 " + PARAGRAPH_BODY,
    "INDEX",
])

with tempfile.TemporaryDirectory() as tmpdir:
    src = os.path.join(tmpdir, "input.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write(FIXTURE_GAP)
    out_root = os.path.join(tmpdir, "out")
    os.makedirs(out_root)

    orig_input = parse_catechism.INPUT_FILE
    orig_root = parse_catechism.OUTPUT_ROOT
    parse_catechism.INPUT_FILE = src
    parse_catechism.OUTPUT_ROOT = out_root
    try:
        parse_catechism.main()
    finally:
        parse_catechism.INPUT_FILE = orig_input
        parse_catechism.OUTPUT_ROOT = orig_root

    part_two = os.path.join(out_root, "Part_Two")
    files = os.listdir(part_two) if os.path.isdir(part_two) else []
    test("gap > MAX_GAP drops the out-of-sequence paragraph (file range 1-2)",
         len(files) == 1 and files[0] == "Article1-1-2.txt", repr(files))


# Gap within tolerance (gap 2, MAX_GAP=5): tolerated with a logged gap.
FIXTURE_TOL_GAP = "\n".join([
    "PROLOGUE",
    "PROLOGUE",
    "PART THREE",
    "SECTION 3",
    "Life in Christ",
    "ARTICLE 1",
    "The Commandments",
    "1 " + PARAGRAPH_BODY,
    "2 " + PARAGRAPH_BODY,
    "4 " + PARAGRAPH_BODY,
    "INDEX",
])

with tempfile.TemporaryDirectory() as tmpdir:
    src = os.path.join(tmpdir, "input.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write(FIXTURE_TOL_GAP)
    out_root = os.path.join(tmpdir, "out")
    os.makedirs(out_root)

    orig_input = parse_catechism.INPUT_FILE
    orig_root = parse_catechism.OUTPUT_ROOT
    parse_catechism.INPUT_FILE = src
    parse_catechism.OUTPUT_ROOT = out_root
    try:
        parse_catechism.main()
    finally:
        parse_catechism.INPUT_FILE = orig_input
        parse_catechism.OUTPUT_ROOT = orig_root

    part_three = os.path.join(out_root, "Part_Three")
    files = os.listdir(part_three) if os.path.isdir(part_three) else []
    if files:
        with open(os.path.join(part_three, files[0]), encoding="utf-8") as f:
            content = f.read()
        test("small gap tolerated: paragraph 4 kept, file range 1-4",
             "PARAGRAPH_END: 4" in content, content[:300])
    else:
        test("small gap tolerated: paragraph 4 kept, file range 1-4", False,
             f"no files in {part_three}")


# Strict sequence: number <= last accepted is dropped even inside an article.
FIXTURE_DUP = "\n".join([
    "PROLOGUE",
    "PROLOGUE",
    "PART FOUR",
    "SECTION 4",
    "Prayer",
    "ARTICLE 1",
    "The Lord's Prayer",
    "1 " + PARAGRAPH_BODY,
    "1 " + PARAGRAPH_BODY,  # duplicate number
    "INDEX",
])

with tempfile.TemporaryDirectory() as tmpdir:
    src = os.path.join(tmpdir, "input.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write(FIXTURE_DUP)
    out_root = os.path.join(tmpdir, "out")
    os.makedirs(out_root)

    orig_input = parse_catechism.INPUT_FILE
    orig_root = parse_catechism.OUTPUT_ROOT
    parse_catechism.INPUT_FILE = src
    parse_catechism.OUTPUT_ROOT = out_root
    try:
        parse_catechism.main()
    finally:
        parse_catechism.INPUT_FILE = orig_input
        parse_catechism.OUTPUT_ROOT = orig_root

    part_four = os.path.join(out_root, "Part_Four")
    files = os.listdir(part_four) if os.path.isdir(part_four) else []
    test("duplicate paragraph number dropped (file range 1-1)", len(files) == 1, repr(files))
    if files:
        with open(os.path.join(part_four, files[0]), encoding="utf-8") as f:
            content = f.read()
        test("duplicate paragraph not duplicated in body",
             content.count("A sufficiently") == 1, content[:300])


# ----------------------------------------------------------------------
print("\n" + "=" * 70)
print(f"TEST RESULTS: {PASS}/{PASS + FAIL} passed, {FAIL} failed")
print("=" * 70)

sys.exit(0 if FAIL == 0 else 1)
