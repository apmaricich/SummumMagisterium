#!/usr/bin/env python3
"""
Search the Catechism index using SQLite FTS5.

Interface: python3 search_summum.py <query> [options]

Options:
  -d, --database PATH   Path to SQLite index (default: catechism.db)
  -p, --part N          Filter by part (One, Two, Three, Four or Roman numerals)
  -s, --section NAME    Filter by section name
  -c, --chapter NAME    Filter by chapter name
  -a, --article NAME    Filter by article name
  -q, --paragraph NUM   Exact paragraph number
  -r, --range START-END Paragraph range (e.g., "100-200")
  -l, --limit N         Max results (default: 20)
  --paths               Show file paths instead of scores
  --paragraphs          Search at paragraph level instead of article level
  -h, --help            Show help
"""

import argparse
import os
import re
import sqlite3
import sys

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


def parse_args():
    parser = argparse.ArgumentParser(
        description="Search the Catechism index (SQLite FTS5).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Search logic:
  Single word:      direct term match
  Multiple words:   NEAR(4) proximity search (like SummaOrdo)
  Quoted phrase:    exact phrase match (e.g. "intellectual soul")
  FTS5 operators:   AND, OR, NOT, prefix *

Examples:
  search_summum.py virtue
  search_summum.py "intellectual soul"
  search_summum.py grace AND baptism
  search_summum.py faith --part One
  search_summum.py love --paragraphs --limit 5""",
    )
    parser.add_argument("query", help="Search query")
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
    Multiple terms: NEAR(4) proximity
    Quoted phrases: exact match
    """
    query = query.strip()

    # Check if already has FTS5 operators
    if re.search(r'\b(AND|OR|NOT)\b', query, re.IGNORECASE):
        return query
    # Check for exact phrase (properly quoted with space)
    phrase_match = re.match(r'^"([^"]+)"$', query)
    if phrase_match:
        inner = phrase_match.group(1).strip()
        if inner:
            return inner

    words = query.split()
    if len(words) == 1:
        return words[0]

    # Build AND query for multi-word search
    return " AND ".join(words)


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

    if args.part:
        normalized = normalize_part(args.part)
        if normalized:
            sql += " AND a.part = ?"
            params.append(normalized)

    if args.section:
        sql += " AND a.section LIKE ?"
        params.append(f"%{args.section}%")

    if args.chapter:
        sql += " AND a.chapter LIKE ?"
        params.append(f"%{args.chapter}%")

    if args.article:
        sql += " AND a.article LIKE ?"
        params.append(f"%{args.article}%")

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

    if args.paragraph:
        sql += " AND p.paragraph_num = ?"
        params.append(args.paragraph)

    if args.para_range:
        try:
            start, end = args.para_range.split("-", 1)
            start = int(start.strip())
            end = int(end.strip())
            sql += " AND p.paragraph_num BETWEEN ? AND ?"
            params.extend([start, end])
        except ValueError:
            print(f"Error: invalid range: {args.para_range}")
            return []

    if args.part:
        normalized = normalize_part(args.part)
        if normalized:
            sql += " AND a.part = ?"
            params.append(normalized)

    if args.section:
        sql += " AND a.section LIKE ?"
        params.append(f"%{args.section}%")

    if args.chapter:
        sql += " AND a.chapter LIKE ?"
        params.append(f"%{args.chapter}%")

    if args.article:
        sql += " AND a.article LIKE ?"
        params.append(f"%{args.article}%")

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

    if not args.query:
        print("Error: Query is required")
        return

    conn = connect_db(args.database)

    if args.paragraphs:
        results = search_paragraphs(conn, args.query, args)
    else:
        results = search_articles(conn, args.query, args)

    print_results(results, args.query, args)
    conn.close()


if __name__ == "__main__":
    main()
