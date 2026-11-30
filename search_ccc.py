#!/usr/bin/env python3
"""
Search the Catechism index using SQLite FTS5.

Exit codes:
  0 - success (search ran, or --show found the paragraph)
  1 - operational error: paragraph not found by --show, database not found
  2 - usage error: missing query, invalid --range

Interface: python3 search_ccc.py [query] [options]

Options:
  -d, --database PATH   Path to SQLite index (default: catechism.db)
  -p, --part N          Filter by part (One, Two, Three, Four or Roman numerals)
  -s, --section NAME    Filter by section name
  -c, --chapter NAME    Filter by chapter name
  -a, --article NAME    Filter by article name
  -q, --paragraph NUM   Exact paragraph number
  -r, --range START-END Paragraph range (e.g., "100-200")
  --show NUM            Display full text of a specific paragraph by number
  -l, --limit N         Max results (default: 20)
  --paths               Show file paths instead of scores
  --paragraphs          Search at paragraph level instead of article level
  -h, --help            Show help

Examples:
  search_ccc.py virtue
  search_ccc.py "intellectual soul"
  search_ccc.py --show 1999
  search_ccc.py --show 1
"""

import argparse
import os
import re
import sqlite3
import sys
import unicodedata

DEFAULT_DB = "catechism.db"

PART_MAP = {
    "one": "One",
    "two": "Two",
    "three": "Three",
    "four": "Four",
    "i": "One",
    "ii": "Two",
    "iii": "Three",
    "iv": "Four",
    "1": "One",
    "2": "Two",
    "3": "Three",
    "4": "Four",
    "part one": "One",
    "part two": "Two",
    "part three": "Three",
    "part four": "Four",
}

# Unicode apostrophe/quote variants to normalize
APOSTROPHE_VARIANTS = [
    "\u2018",  # LEFT SINGLE QUOTATION MARK
    "\u2019",  # RIGHT SINGLE QUOTATION MARK
    "\u02BC",  # MODIFIER LETTER APOSTROPHE
    "\uFF07",  # FULLWIDTH APOSTROPHE
    "\u201B",  # SINGLE HIGH-REVERSED-9 QUOTATION MARK
]


def normalize_apostrophes(text):
    """
    Normalize all apostrophe/quote variants to ASCII apostrophe (').
    Enables case-insensitive matching with apostrophe variants.
    """
    if not text:
        return text
    result = text
    for variant in APOSTROPHE_VARIANTS:
        result = result.replace(variant, "'")
    return result


def parse_args():
    parser = argparse.ArgumentParser(
        description="Search the Catechism index (SQLite FTS5).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Search logic:
  Single word:      direct term match
  Multiple words:   AND semantics -- every word must appear (" AND "-joined)
  Quoted phrase:    exact phrase match -- the literal quotes are preserved and
                    the inner text is wrapped in FTS5 double quotes (e.g.
                    '"beatific vision"')
  FTS5 operators:   queries containing AND, OR or NOT pass through to FTS5
                    unchanged; prefix * works (e.g. faith*)

Examples:
  search_ccc.py virtue
  search_ccc.py "intellectual soul"
  search_ccc.py grace AND baptism
  search_ccc.py faith --part One
  search_ccc.py love --paragraphs --limit 5
  search_ccc.py --show 1999""",
    )
    parser.add_argument("query", nargs="?", default=None, help="Search query")
    parser.add_argument("--show", type=int, metavar="NUM", help="Display full text of paragraph NUM (no search query needed)")
    parser.add_argument("-d", "--database", default=DEFAULT_DB, help="Path to SQLite index")
    parser.add_argument("-p", "--part", dest="part", help="Filter by part (One, Two, Three, Four or Roman numerals)")
    parser.add_argument("-s", "--section", help="Filter by section name")
    parser.add_argument("-c", "--chapter", help="Filter by chapter name")
    parser.add_argument("-a", "--article", help="Filter by article name")
    parser.add_argument("-q", "--paragraph", type=int, help="Exact paragraph number")
    parser.add_argument("-r", "--range", dest="para_range", help="Paragraph range START-END")
    parser.add_argument("-l", "--limit", type=int, default=20, help="Max results (default: 20)")
    parser.add_argument("--paths", action="store_true", help="Show file paths instead of scores")
    parser.add_argument("--paragraphs", action="store_true", help="Search at paragraph level instead of article level")
    return parser.parse_args()


def normalize_part(part_name):
    """Map user input to canonical Part name."""
    if not part_name:
        return None
    key = part_name.lower().strip()
    if key in PART_MAP:
        return PART_MAP[key]
    # Try to find a match
    for k, v in PART_MAP.items():
        if k in key or key.startswith(k):
            return v
    return part_name


def build_fts_query(query):
    """
    Build an FTS5 query string from user input.
    Single term: direct match
    Multiple terms: AND semantics (every word must appear)
    Quoted phrases: exact phrase match -- literal double quotes are kept and the inner
        text is wrapped in FTS5 double quotes
    FTS5 operators: queries containing AND, OR or NOT pass through to FTS5 unchanged
    """
    query = query.strip()

    # Check if already has FTS5 operators
    if re.search(r'\b(AND|OR|NOT)\b', query, re.IGNORECASE):
        return query
    # Check for a literal quoted phrase; preserve the quotes and wrap the inner
    # text in FTS5 double quotes so it is matched as an exact phrase
    phrase_match = re.match(r'^"([^"]+)"$', query)
    if phrase_match:
        inner = phrase_match.group(1).strip()
        if inner:
            return '"' + inner + '"'

    words = query.split()
    if len(words) == 1:
        return words[0]

    # Build AND query for multi-word search
    return " AND ".join(words)



def escape_like_pattern(pattern):
    """Escape LIKE wildcards (%, _) and the escape char (backslash) so the pattern matches literally."""
    return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_filters(args, mode):
    """
    Build the shared WHERE/AND filter clauses for article- or paragraph-level search.

    Args:
        args: parsed CLI arguments (paragraph, para_range, part, section, chapter, article)
        mode: "article" for article-level search, "paragraph" for paragraph-level search

    Returns:
        (sql_fragment, params) tuple.

    Raises/exits:
        Exits with code 2 if args.para_range is invalid (error printed to stdout).
    """
    parts = []
    params = []

    if args.paragraph:
        if mode == "article":
            parts.append(" AND a.paragraph_start <= ? AND a.paragraph_end >= ?")
            params.extend([args.paragraph, args.paragraph])
        else:
            parts.append(" AND p.paragraph_num = ?")
            params.append(args.paragraph)

    if args.para_range:
        try:
            start, end = args.para_range.split("-", 1)
            start = int(start.strip())
            end = int(end.strip())
        except ValueError:
            print(f"Error: invalid range: {args.para_range}")
            sys.exit(2)
        if mode == "article":
            parts.append(" AND a.paragraph_start <= ? AND a.paragraph_end >= ?")
            params.extend([end, start])
        else:
            parts.append(" AND p.paragraph_num >= ? AND p.paragraph_num <= ?")
            params.extend([start, end])

    if args.part:
        normalized = normalize_part(args.part)
        if normalized:
            parts.append(" AND a.part = ?")
            params.append(normalized)

    if args.section:
        section_pattern = normalize_apostrophes(args.section).strip()
        # Normalize database values using REPLACE to handle Unicode apostrophes
        parts.append(" AND LOWER(REPLACE(a.section, '\u2019', \"'\")) LIKE ? ESCAPE '\\'")
        params.append(f"%{escape_like_pattern(section_pattern.lower())}%")

    if args.chapter:
        chapter_pattern = normalize_apostrophes(args.chapter).strip()
        parts.append(" AND LOWER(a.chapter) LIKE ? ESCAPE '\\'")
        params.append(f"%{escape_like_pattern(chapter_pattern.lower())}%")

    if args.article:
        article_pattern = normalize_apostrophes(args.article).strip()
        parts.append(" AND LOWER(a.article) LIKE ? ESCAPE '\\'")
        params.append(f"%{escape_like_pattern(article_pattern.lower())}%")

    return "".join(parts), params


def connect_db(db_path):
    if not os.path.exists(db_path):
        print(f"Error: database file not found: {db_path}")
        sys.exit(1)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def search_articles(conn, query, args):
    """Search at article level."""
    fts_query = build_fts_query(query)

    sql = """
        SELECT
            a.id AS article_id,
            a.file_path,
            a.part,
            a.section,
            a.chapter,
            a.article,
            a.paragraph_start,
            a.paragraph_end,
            article_fts.rank AS score,
            snippet(article_fts, 0, '[', ']', '...', 200) AS snippet
        FROM article_fts
        JOIN article_content ac ON ac.id = article_fts.rowid
        JOIN articles a ON a.id = ac.article_id
        WHERE article_fts MATCH ?
    """
    params = [fts_query]

    filters = build_filters(args, "article")
    sql += filters[0]
    params.extend(filters[1])

    sql += " ORDER BY article_fts.rank ASC LIMIT ?"
    params.append(args.limit)

    cur = conn.execute(sql, params)
    results = cur.fetchall()
    return [dict(row) for row in results]


def search_paragraphs(conn, query, args):
    """Search at paragraph level."""
    fts_query = build_fts_query(query)

    sql = """
        SELECT
            p.paragraph_num,
            p.article_id,
            a.part,
            a.section,
            a.chapter,
            a.article,
            a.file_path,
            paragraph_fts.rank AS score,
            snippet(paragraph_fts, 0, '[', ']', '...', 200) AS snippet
        FROM paragraph_fts
        JOIN paragraphs p ON p.id = paragraph_fts.rowid
        JOIN articles a ON a.id = p.article_id
        WHERE paragraph_fts MATCH ?
    """
    params = [fts_query]

    filters = build_filters(args, "paragraph")
    sql += filters[0]
    params.extend(filters[1])

    sql += " ORDER BY paragraph_fts.rank ASC LIMIT ?"
    params.append(args.limit)

    cur = conn.execute(sql, params)
    results = cur.fetchall()
    return [dict(row) for row in results]


def format_article_location(row):
    """Format article location string."""
    parts = []
    if row["part"]:
        parts.append(row["part"])
    if row["section"]:
        parts.append(row["section"])
    if row["chapter"]:
        parts.append(row["chapter"])
    if row["article"]:
        parts.append(row["article"])
    return ", ".join(parts)


def show_paragraph(conn, para_num):
    """Display the full text of a specific paragraph by number."""
    sql = """
        SELECT
            p.paragraph_num,
            p.content,
            p.article_id,
            a.part,
            a.section,
            a.chapter,
            a.article
        FROM paragraphs p
        JOIN articles a ON a.id = p.article_id
        WHERE p.paragraph_num = ?
    """
    cur = conn.execute(sql, [para_num])
    row = cur.fetchone()

    if row is None:
        print(f"Error: Paragraph {para_num} not found in the Catechism.")
        return False

    row = dict(row)

    print(f"Paragraph {row['paragraph_num']}")
    print(f"{format_article_location(row)}")
    print("-" * 60)
    content = row["content"].strip()
    if content:
        print(content)
    print("-" * 60)
    return True


def print_results(results, query, args):
    """Pretty-print search results."""
    total = len(results)
    level = "paragraphs" if args.paragraphs else "articles"
    print(f"Found {total} result(s) for '{query}' in {level}:\n")

    if total == 0:
        print("No results found.")
        return

    for i, row in enumerate(results, 1):
        if args.paragraphs:
            print(f"[{i}] Paragraph {row['paragraph_num']}")
        else:
            print(f"[{i}] {row['article']}")

        if not args.paths:
            print(f"    {format_article_location(row)}")
        else:
            print(f"    {row['file_path']}")

        if args.paragraphs:
            print(f"    Score: {row['score']:.3f}")
        else:
            print(f"    Paragraphs: {row['paragraph_start']}-{row['paragraph_end']}")
            print(f"    Score: {row['score']:.3f}")

        if row.get("snippet"):
            # Format snippet with line wrapping at reasonable length
            snippet = row["snippet"].strip()
            print(f"    {snippet}")
        print("-" * 60)


def main():
    args = parse_args()

    conn = connect_db(args.database)

    if args.show is not None:
        # --show displays a paragraph by number; no query required
        found = show_paragraph(conn, args.show)
        conn.close()
        sys.exit(0 if found else 1)

    if not args.query:
        print("Error: Query is required (use --show NUM to display a specific paragraph)")
        conn.close()
        sys.exit(2)

    if args.paragraph or args.para_range:
        # If paragraph or range is specified, use paragraph-level search
        # even if --paragraphs flag is not set, to properly filter by
        # paragraph number/range
        args.paragraphs = True
        results = search_paragraphs(conn, args.query, args)
    elif args.paragraphs:
        results = search_paragraphs(conn, args.query, args)
    else:
        results = search_articles(conn, args.query, args)

    print_results(results, args.query, args)
    conn.close()


if __name__ == "__main__":
    main()
