#!/usr/bin/env python3
"""
Parse the USCCB Catechism of the Catholic Church text file into structured article files.

Input: Original_Texts/catechism_usccb.txt
Output: Part_One/, Part_Two/, Part_Three/, Part_Four/ directories with Article{n}-{range}.txt

Each article file contains embedded metadata headers.
"""

import os
import re
import sys

INPUT_FILE = "Original_Texts/catechism_preprocessed.txt"
OUTPUT_ROOT = "."


def parse_part_number(text):
    """Extract part number from text."""
    text = text.strip().upper()
    if 'ONE' in text: return 1
    if 'TWO' in text: return 2
    if 'THREE' in text: return 3
    if 'FOUR' in text: return 4
    m = re.search(r'\b([0-9])\b', text)
    if m: return int(m.group(1))
    return 0


def parse_roman(text):
    """Convert Roman numeral or word to integer."""
    text = text.strip().upper()
    if 'ONE' in text: return 1
    if 'TWO' in text: return 2
    if 'THREE' in text: return 3
    if 'FOUR' in text: return 4
    if 'FIVE' in text: return 5
    if 'SIX' in text: return 6
    if 'SEVEN' in text: return 7
    if 'EIGHT' in text: return 8
    if 'NINE' in text: return 9
    if 'TEN' in text: return 10
    roman = {'I': 1, 'V': 5, 'X': 10}
    total = 0
    for ch in text:
        total += roman.get(ch, 0)
    return total


def get_paragraph_number(line, current_end=None):
    """
    Extract paragraph number if the line starts with one.
    Paragraphs in the Catechism are 2-4 digit numbers at the start of lines.
    Single-digit numbers are footnote references.
    If current_end is given, only accept numbers greater than it (in-sequence validation).
    """
    m = re.match(r'^(\d{2,4})\s+(.+)$', line.strip())
    if m and m.group(2).startswith('[FOOTNOTE]'):
        return None
    if m:
        num = int(m.group(1))
        text = m.group(2)
        if 1 <= num <= 2865 and len(text) > 50:
            # Filter out footnote/citation lines (short ones)
            if (text.startswith('Cf.') or text.startswith('cf.')) and len(text) < 100:
                return None
            if text.endswith('.') and len(text.split()) < 6:
                return None
            if re.match(r'^[A-Z][a-z]+ .+ DS \d+', text) and len(text) < 100:
                return None
            if current_end is None or num > current_end:
                return num
    return None


def format_part_dir(part_num):
    """Convert part number to directory name."""
    dirs = {1: 'Part_One', 2: 'Part_Two', 3: 'Part_Three', 4: 'Part_Four'}
    return dirs.get(part_num, f'Part_{part_num}')


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: Input file not found: {INPUT_FILE}", file=sys.stderr)
        sys.exit(1)

    print(f"Reading: {INPUT_FILE}")
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    print(f"Total lines: {len(lines)}")

    # State
    current_part = 0
    current_section_num = 0
    current_section_name = ""
    current_chapter_num = 0
    current_chapter_name = ""
    current_article_num = 0
    current_article_name = ""

    # Buffer for current article content
    article_lines = []
    article_start_para = None
    article_end_para = None

    total_paras = 0
    total_articles = 0
    content_started = False

    # Track paragraph numbers to detect duplicates
    seen_paras = set()

    def flush_article():
        """Write current article to file."""
        nonlocal article_lines, article_start_para, article_end_para
        nonlocal current_part, current_section_name, current_chapter_name
        nonlocal current_article_name, total_articles

        if not article_lines:
            return

        # Skip if no actual paragraphs
        if article_start_para is None and article_end_para is None:
            return

        part_dir = format_part_dir(current_part)
        if not os.path.exists(part_dir):
            os.makedirs(part_dir)

        art_num = current_article_num
        if art_num == 0:
            # Section intro - use section number
            art_num = current_section_num * 100

        filename = f"Article{art_num}-{article_start_para}-{article_end_para}.txt"
        filepath = os.path.join(part_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            # Metadata header
            part_word = {1: 'One', 2: 'Two', 3: 'Three', 4: 'Four'}.get(current_part, str(current_part))
            f.write(f"PART: {part_word}\n")
            f.write(f"SECTION: {current_section_name}\n")
            f.write(f"CHAPTER: {current_chapter_name}\n")
            f.write(f"ARTICLE: {current_article_name}\n")
            f.write(f"PARAGRAPH_START: {article_start_para}\n")
            f.write(f"PARAGRAPH_END: {article_end_para}\n")
            f.write("\n")
            f.write("-" * 70 + "\n")
            f.write("\n")
            # Article content
            f.writelines(article_lines)

        total_articles += 1
        print(f"  {filepath} (paras {article_start_para}-{article_end_para})")

        article_lines = []
        article_start_para = None
        article_end_para = None

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Skip front matter
        if not content_started:
            # Detect first paragraph (indicates content start)
            para = get_paragraph_number(stripped)
            if para and para <= 2863:
                content_started = True

        if not content_started:
            continue

        # PART
        if stripped.startswith('PART '):
            flush_article()
            part_num = parse_part_number(stripped)
            if part_num != 0:
                current_part = part_num
                current_section_num = 0
                current_chapter_num = 0
                current_article_num = 0
                # Extract part title from next non-empty line
                part_title = ""
                for j in range(i+1, min(i+5, len(lines))):
                    if lines[j].strip():
                        part_title = lines[j].strip()
                        break
                print(f"PART {current_part}: {part_title}")
            continue

        # SECTION
        if stripped.startswith('SECTION '):
            flush_article()
            section_num = parse_roman(stripped.split(' ', 1)[1].split()[0])
            current_section_num = section_num
            current_chapter_num = 0
            current_article_num = 0
            # Extract section title
            section_title = ""
            for j in range(i+1, min(i+5, len(lines))):
                if lines[j].strip():
                    section_title = lines[j].strip()
                    break
            current_section_name = section_title
            print(f"SECTION {current_section_num}: {section_title}")
            continue

        # CHAPTER
        if stripped.startswith('CHAPTER '):
            flush_article()
            chapter_num = parse_roman(stripped.split(' ', 1)[1].split()[0])
            current_chapter_num = chapter_num
            current_article_num = 0
            # Extract chapter title
            chapter_title = ""
            for j in range(i+1, min(i+5, len(lines))):
                if lines[j].strip():
                    chapter_title = lines[j].strip()
                    break
            current_chapter_name = chapter_title
            print(f"  CHAPTER {current_chapter_num}: {chapter_title}")
            continue

        # ARTICLE - look for "ARTICLE 1" or similar
        if re.match(r'^(ARTICLE|article)\s+[0-9l]', stripped):
            flush_article()
            m = re.match(r'^(?:ARTICLE|article)\s+([0-9l]+)', stripped)
            art_num = m.group(1).replace('l', '1')
            art_num = int(art_num) if art_num.isdigit() else parse_roman(art_num)
            current_article_num = art_num
            # Article title is on the same line after the number
            art_title = m.string[m.end():].strip()
            if not art_title:
                # Title on next line
                for j in range(i+1, min(i+5, len(lines))):
                    if lines[j].strip():
                        art_title = lines[j].strip()
                        break
            current_article_name = art_title
            print(f"    ARTICLE {current_article_num}: {art_title}")
            continue

        # Regular paragraph or content
        if current_part > 0:
            para = get_paragraph_number(stripped, current_end=article_end_para)
            if para and para not in seen_paras:
                # New paragraph
                seen_paras.add(para)
                total_paras += 1
                if article_start_para is None:
                    article_start_para = para
                article_end_para = para
                article_lines.append(line)
            else:
                # Continuation or duplicate footnote reference
                article_lines.append(line)

    # Flush final article
    flush_article()

    print(f"\n=== Summary ===")
    print(f"Total paragraphs: {total_paras}")
    print(f"Total articles written: {total_articles}")
    print(f"Parts processed: {current_part}")

    # Verify output
    for part in [1, 2, 3, 4]:
        part_dir = format_part_dir(part)
        if os.path.exists(part_dir):
            files = os.listdir(part_dir)
            print(f"  {part_dir}: {len(files)} files")


if __name__ == '__main__':
    main()
