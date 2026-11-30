#!/usr/bin/env python3
"""
Parse the USCCB Catechism of the Catholic Church text file into structured article files.

Input:  Original_Texts/catechism_preprocessed.txt
Output: Part_One/, Part_Two/, Part_Three/, Part_Four/, Prologue/ directories
        with Article{n}-{para_start}-{para_end}.txt

Each article file contains embedded metadata headers (PART, SECTION, CHAPTER,
ARTICLE, PARAGRAPH_START, PARAGRAPH_END) followed by the article content.

Paragraph detection and validation
----------------------------------
Paragraph numbers are global and strictly increasing (1 .. 2865) across the
whole catechism. A candidate paragraph-start line must:

- match ``^(\d{1,4})\s+(.+)$`` and be a plausible paragraph (1 <= num <= 2865),
- have a body of at least MIN_TEXT_LEN characters,
- not look like a citation/footnote line (see ``is_citation_line``),
- be in-sequence: strictly greater than the last accepted paragraph number, with
  a small gap tolerance (MAX_GAP) so that a genuinely missing number (e.g. 277,
  whose number was lost in the OCR source) is tolerated with a logged gap, not
  silently dropped.

Any candidate line that fails validation is logged with its exact source line
number and a reason, so every paragraph dropped is traceable. Footnote lines
are excluded structurally: preprocess_text.py marks every line inside a "Notes"
footnote block with the [FOOTNOTE] marker, and the parser also exits footnote
mode as soon as it sees a real paragraph candidate.
"""

import os
import re
import sys

INPUT_FILE = "Original_Texts/catechism_preprocessed.txt"
OUTPUT_ROOT = "."

PART_DIRS = ["Part_One", "Part_Two", "Part_Three", "Part_Four"]
PROLOGUE_DIR = "Prologue"
PART_DIR_NAMES = {1: "Part_One", 2: "Part_Two", 3: "Part_Three", 4: "Part_Four"}
PART_WORD = {1: "One", 2: "Two", 3: "Three", 4: "Four"}

MAX_PARA = 2865
MIN_TEXT_LEN = 30
MAX_GAP = 5  # tolerate small gaps (missing numbers) with a logged warning

PROLOGUE_RE = re.compile(r"^PROLOGUE\b", re.I)
PART_RE = re.compile(r"^PART\s+(ONE|TWO|THREE|FOUR)\s*$", re.I)
SECTION_RE = re.compile(r"^SECTION\s+(.+)$", re.I)
CHAPTER_RE = re.compile(r"^CHAPTER\s+(.+)$", re.I)
ARTICLE_RE = re.compile(r"^(?:ARTICLE|article)\s+(\d{1,2})\b", re.I)
IN_BRIEF_RE = re.compile(r"^IN\s+BRIEF\b", re.I)
SUBSECTION_RE = re.compile(r"^Paragraph\s+[0-9IVXLC]+\.?\s*", re.I)
NOTES_RE = re.compile(r"^Notes$", re.I)
INDEX_RE = re.compile(r"^(INDEX|GLOSSARY|Index)\b", re.I)

SHORT_CITATION_RE = re.compile(
    r"^[A-Z][a-z]+\s+.+\bDS\s+\d+"
)


def is_citation_line(text):
    """Heuristic: is this line citation/reference text rather than prose?"""
    low = text.lower()
    if low.startswith("cf.") or low.startswith("cf ") or low.startswith("cf."):
        return True
    if text.endswith(".") and len(text.split()) < 6:
        return True
    if SHORT_CITATION_RE.match(text) and len(text) < 130:
        return True
    return False


def parse_part_number(text):
    """Extract a part number (1-4) from a 'PART <word>' line."""
    text = text.strip().upper()
    for i, word in enumerate(["ONE", "TWO", "THREE", "FOUR"], start=1):
        if word in text:
            return i
    return 0


def roman_to_int(text):
    """Convert a Roman numeral or number word to an integer."""
    text = text.strip().upper().rstrip(":")
    words = {
        "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6,
        "SEVEN": 7, "EIGHT": 8, "NINE": 9, "TEN": 10,
    }
    for word, num in words.items():
        if word in text:
            return num
    m = re.search(r"\d+", text)
    if m:
        return int(m.group())
    # Roman numerals (including subtractive forms)
    cleaned = (
        text.replace("IV", "IIII").replace("IX", "VIIII")
            .replace("XL", "XXXX").replace("XC", "LXXXX").replace("CD", "CCCC").replace("CM", "DCCCC")
    )
    total = 0
    for ch in cleaned:
        total += {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}.get(ch, 0)
    return total


def is_candidate_paragraph(line):
    """Return (number, text) if the line is a candidate paragraph start, else (None, None)."""
    s = line.strip()
    if s.startswith("[FOOTNOTE]"):
        return None, None
    m = re.match(r"^(\d{1,4})\s+(.+)$", s)
    if not m:
        return None, None
    num = int(m.group(1))
    text = m.group(2).strip()
    if not (1 <= num <= MAX_PARA):
        return None, None
    if len(text) < MIN_TEXT_LEN:
        return None, None
    if is_citation_line(text):
        return None, None
    return num, text


def clean_output_dirs():
    """Remove stale article files so no broken files linger after a re-run."""
    for d in PART_DIRS + [PROLOGUE_DIR]:
        path = os.path.join(OUTPUT_ROOT, d)
        if not os.path.exists(path):
            continue
        removed = 0
        for f in os.listdir(path):
            if f.endswith(".txt"):
                os.remove(os.path.join(path, f))
                removed += 1
        if removed:
            print(f"  Removed {removed} stale file(s) from {d}/")


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: Input file not found: {INPUT_FILE}", file=sys.stderr)
        sys.exit(1)

    print(f"Reading: {INPUT_FILE}")
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()

    print(f"Total lines: {len(lines)}")

    clean_output_dirs()

    # ---- State ----------------------------------------------------------
    # Front matter (title pages, contents, apostolic letter) ends at the last
    # bare "PROLOGUE" line in the file and begins with the prologue content.
    prologue_idx = None
    for idx, line in enumerate(lines):
        if line.strip().upper() == "PROLOGUE":
            prologue_idx = idx
    if prologue_idx is None:
        print("Error: PROLOGUE marker not found in input", file=sys.stderr)
        sys.exit(1)
    content_started = False
    in_notes = False

    current_part = 0
    current_section_num = 0
    current_section_name = ""
    current_chapter_num = 0
    current_chapter_name = ""
    current_article_num = 0
    current_article_name = ""

    article_lines = []
    article_start_para = None
    article_end_para = None

    dropped_candidates = []
    gap_logs = []

    total_paras = 0
    total_articles = 0
    last_para = 0

    def part_dir_name(part_num):
        if part_num == 0:
            return PROLOGUE_DIR
        return PART_DIR_NAMES.get(part_num, f"Part_{part_num}")

    def section_title_line(idx):
        """Title is usually on the line after the marker."""
        for j in range(idx + 1, min(idx + 6, len(lines))):
            s = lines[j].strip()
            if s and not NOTES_RE.match(s) and not s.startswith("[FOOTNOTE]"):
                return s
        return ""

    def flush_article():
        nonlocal article_lines, article_start_para, article_end_para, total_articles
        if article_start_para is None or article_end_para is None:
            # No paragraphs were accepted for this article: skip writing a file.
            if article_lines:
                print(f"  Skipped empty article (no paragraphs): "
                      f"{current_article_name or 'section intro'} ({len(article_lines)} content line(s) dropped)")
            article_lines = []
            article_start_para = None
            article_end_para = None
            return

        part_dir = part_dir_name(current_part)
        dir_path = os.path.join(OUTPUT_ROOT, part_dir)
        if not os.path.exists(dir_path):
            os.makedirs(dir_path)

        art_num = current_article_num
        art_name = current_article_name
        if art_num == 0:
            art_name = art_name or ("PROLOGUE" if current_part == 0 else "Section intro")

        file_start = article_start_para
        file_end = article_end_para
        filename = f"Article{art_num}-{file_start}-{file_end}.txt"
        filepath = os.path.join(dir_path, filename)

        part_word = "Prologue" if current_part == 0 else PART_WORD.get(current_part, str(current_part))

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"PART: {part_word}\n")
            f.write(f"SECTION: {current_section_name}\n")
            f.write(f"CHAPTER: {current_chapter_name}\n")
            f.write(f"ARTICLE: {art_name}\n")
            f.write(f"PARAGRAPH_START: {file_start}\n")
            f.write(f"PARAGRAPH_END: {file_end}\n")
            f.write("\n")
            f.write("-" * 70 + "\n")
            f.write("\n")
            f.writelines(article_lines)

        total_articles += 1
        print(f"  {filepath} (paras {file_start}-{file_end})")

        article_lines = []
        article_start_para = None
        article_end_para = None

    # ---- Main loop ------------------------------------------------------
    for i in range(prologue_idx, len(lines)):
        line = lines[i]
        stripped = line.strip()
        n_raw_line = i + 1  # 1-based line number in the source file

        # Skip the PROLOGUE marker line itself
        if i == prologue_idx:
            content_started = True
            print("=== PROLOGUE ===")
            continue

        # Content ends at the index/glossary
        if INDEX_RE.match(stripped):
            print("  Reached index/glossary — stopping content processing")
            break

        # ---- Footnote mode ----------------------------------------------
        if in_notes:
            if NOTES_RE.match(stripped):
                # Still inside a footnote block
                continue
            if stripped.startswith("[FOOTNOTE]"):
                continue
            # Structural markers and "Paragraph N." / "IN BRIEF" headings end
            # the footnote block.
            if (PART_RE.match(stripped) or SECTION_RE.match(stripped) or CHAPTER_RE.match(stripped)
                    or ARTICLE_RE.match(stripped) or IN_BRIEF_RE.match(stripped) or SUBSECTION_RE.match(stripped)):
                in_notes = False
                # Fall through to structural handling below.
            else:
                num, _text = is_candidate_paragraph(stripped)
                if num is not None and num > last_para and num - last_para <= MAX_GAP:
                    # A real paragraph candidate: exit footnote mode, process normally.
                    in_notes = False
                else:
                    # Footnote line or continuation: skip.
                    continue

        # ---- Structural markers ------------------------------------------
        if PART_RE.match(stripped):
            flush_article()
            current_part = parse_part_number(stripped)
            current_section_num = 0
            current_section_name = ""
            current_chapter_num = 0
            current_chapter_name = ""
            current_article_num = 0
            current_article_name = ""
            print(f"PART {current_part}: {section_title_line(i)}")
            continue

        if SECTION_RE.match(stripped):
            flush_article()
            current_section_num = roman_to_int(SECTION_RE.match(stripped).group(1).split()[0])
            current_chapter_num = 0
            current_chapter_name = ""
            current_article_num = 0
            current_article_name = ""
            current_section_name = section_title_line(i)
            print(f"SECTION {current_section_num}: {current_section_name}")
            continue

        if CHAPTER_RE.match(stripped):
            flush_article()
            current_chapter_num = roman_to_int(CHAPTER_RE.match(stripped).group(1).split()[0])
            current_chapter_name = section_title_line(i)
            current_article_num = 0
            current_article_name = ""
            print(f"  CHAPTER {current_chapter_num}: {current_chapter_name}")
            continue

        if ARTICLE_RE.match(stripped):
            flush_article()
            m = ARTICLE_RE.match(stripped)
            current_article_num = int(m.group(1))
            current_article_name = section_title_line(i)
            print(f"    ARTICLE {current_article_num}: {current_article_name}")
            continue

        # ---- Notes marker --------------------------------------------------
        if NOTES_RE.match(stripped):
            in_notes = True
            continue

        # ---- IN BRIEF / subsection headings -------------------------------
        if IN_BRIEF_RE.match(stripped) or SUBSECTION_RE.match(stripped):
            continue

        # ---- Candidate paragraph ------------------------------------------
        num, text = is_candidate_paragraph(stripped)
        if num is not None:
            if num > last_para:
                gap = num - last_para
                if gap > MAX_GAP:
                    # Not in sequence: dropped. Log with exact source line.
                    print(f"  [DROP] line {n_raw_line}: paragraph {num} out of sequence "
                          f"(last accepted {last_para}, gap {gap}); skipped")
                    dropped_candidates.append((num, n_raw_line, f"gap {gap} > {MAX_GAP}"))
                    continue
                if gap > 1:
                    missing = list(range(last_para + 1, num))
                    msg = f"missing paragraph(s): {missing} (gap {gap})"
                    print(f"  [GAP] line {n_raw_line}: paragraph {num} ({msg})")
                    gap_logs.append((num, n_raw_line, missing))
                total_paras += 1
                last_para = num
                if article_start_para is None:
                    article_start_para = num
                article_end_para = num
                article_lines.append(line)
                continue
            # Not strictly greater than last accepted: out of sequence / duplicate.
            print(f"  [DROP] line {n_raw_line}: paragraph {num} not in sequence "
                  f"(last accepted {last_para}); skipped")
            dropped_candidates.append((num, n_raw_line, "out-of-sequence"))
            continue

        # ---- Non-candidate content line -----------------------------------
        article_lines.append(line)

    # Flush the final article
    flush_article()

    # ---- Summary --------------------------------------------------------
    print(f"\n=== Summary ===")
    print(f"Total paragraphs accepted: {total_paras}")
    print(f"Total articles written: {total_articles}")

    for d in PART_DIRS + [PROLOGUE_DIR]:
        path = os.path.join(OUTPUT_ROOT, d)
        if os.path.exists(path):
            files = [f for f in os.listdir(path) if f.endswith(".txt")]
            print(f"  {d}: {len(files)} file(s)")

    print(f"\nDropped candidates ({len(dropped_candidates)}):")
    for num, n_line, reason in dropped_candidates:
        print(f"  line {n_line}: number {num} ({reason})")
    if gap_logs:
        print(f"\nLogged gaps ({len(gap_logs)}):")
        for num, n_line, missing in gap_logs:
            print(f"  line {n_line}: paragraph {num}; missing: {missing}")


if __name__ == "__main__":
    main()
