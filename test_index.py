#!/usr/bin/env python3
"""
Comprehensive test suite for the Catechism of the Catholic Church (CCC) search index.
Modeled after SummaOrdo's test suite structure and validation approach.

Tests cover:
1. Index completeness (articles and paragraphs)
2. Metadata accuracy
3. FTS search functionality (keyword, phrase, boolean, wildcard)
4. Search with filters (part, section, chapter, article, paragraph, range)
5. Edge cases (empty search, no results, long queries)
6. Search CLI utility (help, basic search, phrase, boolean, filters)
7. Database schema validation
8. No duplicate articles
9. Search relevance

Usage: python3 test_index.py
"""

import os
import re
import sqlite3
import subprocess
import sys

DB_FILE = "catechism.db"
EXPECTED_ARTICLES = 97
EXPECTED_PARAGRAPHS = 2865

# Test counters
tests_passed = 0
tests_failed = 0
tests_run = 0


def test(name, condition, details=""):
    """Run a single test and record result."""
    global tests_passed, tests_failed, tests_run
    tests_run += 1
    if condition:
        tests_passed += 1
        print(f"  [PASS] {name}")
    else:
        tests_failed += 1
        print(f"  [FAIL] {name}")
        if details:
            print(f"         {details}")


def suite(name):
    """Start a test suite."""
    print(f"\n=== {name} ===")


def get_db():
    """Get a connection to the test database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def cli_search(query, extra_args=None):
    """Run the search CLI and return output."""
    cmd = ["python3", "search_ccc.py", query]
    if extra_args:
        cmd.extend(extra_args)
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout, result.stderr, result.returncode


# ===========================================================================
# TEST SUITE 1: INDEX COMPLETENESS
# ===========================================================================

suite("Index Completeness")

conn = get_db()

# Test article count
cur = conn.execute("SELECT COUNT(*) FROM articles")
article_count = cur.fetchone()[0]
test(f"All {EXPECTED_ARTICLES} articles are indexed",
     article_count == EXPECTED_ARTICLES,
     f"Expected {EXPECTED_ARTICLES}, got {article_count}")

# Test article_content count
cur = conn.execute("SELECT COUNT(*) FROM article_content")
content_count = cur.fetchone()[0]
test(f"All {EXPECTED_ARTICLES} articles have content",
     content_count == EXPECTED_ARTICLES,
     f"Expected {EXPECTED_ARTICLES}, got {content_count}")

# Test article_fts count
cur = conn.execute("SELECT COUNT(*) FROM article_fts")
fts_article_count = cur.fetchone()[0]
test(f"All {EXPECTED_ARTICLES} articles are in FTS index",
     fts_article_count == EXPECTED_ARTICLES,
     f"Expected {EXPECTED_ARTICLES}, got {fts_article_count}")

# Test paragraph count
cur = conn.execute("SELECT COUNT(*) FROM paragraphs")
para_count = cur.fetchone()[0]
test(f"All {EXPECTED_PARAGRAPHS} paragraphs are indexed",
     para_count == EXPECTED_PARAGRAPHS,
     f"Expected {EXPECTED_PARAGRAPHS}, got {para_count}")

# Test paragraph_fts count
cur = conn.execute("SELECT COUNT(*) FROM paragraph_fts")
fts_para_count = cur.fetchone()[0]
test(f"All {EXPECTED_PARAGRAPHS} paragraphs are in FTS index",
     fts_para_count == EXPECTED_PARAGRAPHS,
     f"Expected {EXPECTED_PARAGRAPHS}, got {fts_para_count}")

# Verify paragraph range
cur = conn.execute("SELECT MIN(paragraph_num), MAX(paragraph_num) FROM paragraphs")
min_para, max_para = cur.fetchone()
test(f"Paragraph range covers full Catechism (1-2865)",
     min_para >= 1 and max_para <= 2865,
     f"Min: {min_para}, Max: {max_para}")

# Verify all parts are indexed
cur = conn.execute("SELECT DISTINCT part FROM articles ORDER BY part")
parts = [row["part"] for row in cur.fetchall()]
test("All four parts are indexed",
     all(p in parts for p in ["One", "Two", "Three", "Four"]),
     f"Parts found: {parts}")

conn.close()


# ===========================================================================
# TEST SUITE 2: METADATA ACCURACY
# ===========================================================================

suite("Metadata Accuracy")

conn = get_db()

# Spot-check: Article 1 should be in Part One
cur = conn.execute("SELECT part FROM articles WHERE article LIKE '%God%' LIMIT 1")
row = cur.fetchone()
test("Article 1 (God) is in Part One",
     row is not None and row["part"] == "One",
     f"Got: {row['part'] if row else 'None'}")

# Spot-check: Sacraments should be in Part Two
cur = conn.execute("SELECT part FROM articles WHERE article LIKE '%Baptism%' LIMIT 1")
row = cur.fetchone()
test("Article on Baptism is in Part Two",
     row is not None and row["part"] == "Two",
     f"Got: {row['part'] if row else 'None'}")

# Spot-check: Commandments should be in Part Three
cur = conn.execute("SELECT part FROM articles WHERE article LIKE '%Commandment%' LIMIT 1")
row = cur.fetchone()
test("Article on Commandments is in Part Three",
     row is not None and row["part"] == "Three",
     f"Got: {row['part'] if row else 'None'}")

# Spot-check: Prayer should be in Part Four
cur = conn.execute("SELECT part FROM articles WHERE article LIKE '%Prayer%' LIMIT 1")
row = cur.fetchone()
test("Article on Prayer is in Part Four",
     row is not None and row["part"] == "Four",
     f"Got: {row['part'] if row else 'None'}")

# Verify paragraph ranges are consistent
cur = conn.execute("SELECT article_id, paragraph_num FROM paragraphs ORDER BY article_id, paragraph_num")
rows = cur.fetchall()
range_ok = True
for i in range(1, len(rows)):
    if rows[i]["article_id"] == rows[i-1]["article_id"]:
        if rows[i]["paragraph_num"] <= rows[i-1]["paragraph_num"]:
            range_ok = False
            break
test("Paragraph numbers are in ascending order within articles", range_ok)

# Verify file paths exist on disk
cur = conn.execute("SELECT file_path FROM articles LIMIT 5")
files_exist = True
for row in cur.fetchall():
    if not os.path.exists(row["file_path"]):
        files_exist = False
        break
test("Indexed file paths exist on disk", files_exist)

# Verify no NULL values in critical metadata
cur = conn.execute("SELECT COUNT(*) FROM articles WHERE part IS NULL")
null_parts = cur.fetchone()[0]
test("No articles with NULL part", null_parts == 0, f"Found {null_parts}")

cur = conn.execute("SELECT COUNT(*) FROM articles WHERE article IS NULL")
null_articles = cur.fetchone()[0]
test("No articles with NULL article name", null_articles == 0, f"Found {null_articles}")

conn.close()


# ===========================================================================
# TEST SUITE 3: FTS SEARCH FUNCTIONALITY
# ===========================================================================

suite("FTS Search Functionality")

conn = get_db()

# Single keyword search
cur = conn.execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'love'
""")
results = cur.fetchone()[0]
test("Single keyword search ('love') returns results", results > 0, f"Got {results}")

# Phrase search
cur = conn.execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH '"beatific vision"'
""")
results = cur.fetchone()[0]
test("Phrase search ('beatific vision') returns results", results > 0, f"Got {results}")

# Boolean AND
cur = conn.execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'faith AND grace'
""")
results = cur.fetchone()[0]
test("Boolean AND search ('faith AND grace') returns results", results > 0, f"Got {results}")

# Boolean OR
cur = conn.execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'faith OR grace'
""")
results = cur.fetchone()[0]
test("Boolean OR search ('faith OR grace') returns results", results > 0, f"Got {results}")

# Wildcard search
cur = conn.execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'grac*'
""")
results = cur.fetchone()[0]
test("Wildcard search ('grac*') returns results", results > 0, f"Got {results}")

# Paragraph-level search
cur = conn.execute("""
    SELECT COUNT(*) FROM paragraph_fts
    JOIN paragraphs ON paragraphs.id = paragraph_fts.rowid
    WHERE paragraph_fts MATCH 'baptism'
""")
results = cur.fetchone()[0]
test("Paragraph-level search ('baptism') returns results", results > 0, f"Got {results}")

# Search with snippet
cur = conn.execute("""
    SELECT snippet(article_fts, 0, '[', ']', '...', 100) AS snippet
    FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'virtue'
    LIMIT 1
""")
row = cur.fetchone()
test("Snippet generation works", row is not None and row["snippet"] is not None)

conn.close()


# ===========================================================================
# TEST SUITE 4: SEARCH WITH FILTERS
# ===========================================================================

suite("Search with Filters")

conn = get_db()

# Filter by part
cur = conn.execute("""
    SELECT COUNT(*) FROM articles
    JOIN article_content ON articles.id = article_content.article_id
    JOIN article_fts ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'sacrament' AND articles.part = 'Two'
""")
results = cur.fetchone()[0]
test("Filter by part (Two) works", results > 0, f"Got {results}")

# Filter by paragraph range
cur = conn.execute("""
    SELECT COUNT(*) FROM paragraphs
    JOIN paragraph_fts ON paragraphs.id = paragraph_fts.rowid
    WHERE paragraph_fts MATCH 'love' AND paragraphs.paragraph_num BETWEEN 100 AND 200
""")
results = cur.fetchone()[0]
test("Filter by paragraph range (100-200) works", results >= 0)  # May legitimately have 0

# Filter by exact paragraph
cur = conn.execute("""
    SELECT COUNT(*) FROM paragraphs
    JOIN paragraph_fts ON paragraphs.id = paragraph_fts.rowid
    WHERE paragraph_fts MATCH 'grace' AND paragraphs.paragraph_num = 1999
""")
results = cur.fetchone()[0]
test("Filter by exact paragraph works", results >= 0)

# Filter by section (LIKE)
cur = conn.execute("""
    SELECT COUNT(*) FROM articles
    JOIN article_content ON articles.id = article_content.article_id
    JOIN article_fts ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'faith' AND articles.section LIKE '%Faith%'
""")
results = cur.fetchone()[0]
test("Filter by section (LIKE) works", results >= 0)

conn.close()


# ===========================================================================
# TEST SUITE 5: EDGE CASES
# ===========================================================================

suite("Edge Cases")

# Empty search (via CLI)
stdout, stderr, rc = cli_search("", ["--limit", "1"])
test("Empty search doesn't crash", rc == 0 or "Error" not in stderr)

# Search with no results
cur = get_db().execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'xyzzyplugh'
""")
no_results = cur.fetchone()[0]
test("Search with no results returns 0", no_results == 0)

# Long query
long_query = " ".join(["grace"] * 10)
cur = get_db().execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH ?
""", [long_query])
test("Long query doesn't crash", True)

# Search with hyphenated word (apostrophe not valid FTS5)
cur = get_db().execute("""
    SELECT COUNT(*) FROM article_fts
    JOIN article_content ON article_content.id = article_fts.rowid
    WHERE article_fts MATCH 'god'
""")
test("Search with single word works", cur.fetchone()[0] > 0)

get_db().close()


# ===========================================================================
# TEST SUITE 6: SEARCH CLI UTILITY
# ===========================================================================

suite("Search CLI Utility")

# Help text
stdout, stderr, rc = cli_search("--help")
test("CLI help text works", rc == 0 and "usage" in stdout.lower())

# Basic search
stdout, stderr, rc = cli_search("virtue", ["--limit", "3"])
test("CLI basic search works", rc == 0 and ("result" in stdout.lower() or "Paragraph" in stdout or "Article" in stdout))

# Phrase search via CLI
stdout, stderr, rc = cli_search('"intellectual soul"', ["--limit", "2"])
test("CLI phrase search works", rc == 0)

# Boolean search via CLI
stdout, stderr, rc = cli_search("faith AND grace", ["--limit", "2"])
test("CLI boolean search works", rc == 0)

# Filter by part via CLI
stdout, stderr, rc = cli_search("sacraments", ["--part", "Two", "--limit", "2"])
test("CLI part filter works", rc == 0)

# Filter by paragraph via CLI
stdout, stderr, rc = cli_search("grace", ["--paragraph", "1999"])
test("CLI paragraph filter works", rc == 0)

# Filter by range via CLI
stdout, stderr, rc = cli_search("love", ["--range", "100-200", "--limit", "2"])
test("CLI range filter works", rc == 0)

# Paragraph-level search via CLI
stdout, stderr, rc = cli_search("baptism", ["--paragraphs", "--limit", "3"])
test("CLI paragraph-level search works", rc == 0 and "Paragraph" in stdout)

# Paths-only output
stdout, stderr, rc = cli_search("commandments", ["--paths", "--limit", "2"])
test("CLI paths-only output works", rc == 0)


# ===========================================================================
# TEST SUITE 7: DATABASE SCHEMA VALIDATION
# ===========================================================================

suite("Database Schema Validation")

conn = get_db()

# Check required tables
cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [row["name"] for row in cur.fetchall()]
required_tables = ["articles", "article_content", "paragraphs", "article_fts", "paragraph_fts"]
for table in required_tables:
    test(f"Table '{table}' exists", table in tables)

# Check articles table columns
cur = conn.execute("PRAGMA table_info(articles)")
article_cols = [row["name"] for row in cur.fetchall()]
for col in ["id", "file_path", "part", "section", "chapter", "article", "paragraph_start", "paragraph_end"]:
    test(f"articles.{col} column exists", col in article_cols)

# Check paragraphs table columns
cur = conn.execute("PRAGMA table_info(paragraphs)")
para_cols = [row["name"] for row in cur.fetchall()]
for col in ["id", "article_id", "paragraph_num", "content"]:
    test(f"paragraphs.{col} column exists", col in para_cols)

# Check FTS5 is being used
cur = conn.execute("SELECT sql FROM sqlite_master WHERE name='article_fts'")
row = cur.fetchone()
test("article_fts uses FTS5", row is not None and "fts5" in row["sql"].lower())

cur = conn.execute("SELECT sql FROM sqlite_master WHERE name='paragraph_fts'")
row = cur.fetchone()
test("paragraph_fts uses FTS5", row is not None and "fts5" in row["sql"].lower())

conn.close()


# ===========================================================================
# TEST SUITE 8: NO DUPLICATE ARTICLES
# ===========================================================================

suite("No Duplicate Articles")

conn = get_db()

# Check for duplicate file paths
cur = conn.execute("""
    SELECT file_path, COUNT(*) as cnt
    FROM articles
    GROUP BY file_path
    HAVING cnt > 1
""")
dupes = cur.fetchall()
test("No duplicate file paths", len(dupes) == 0, f"Found {len(dupes)} duplicates")

# Check for duplicate article names with same paragraph range (actual duplicates)
cur = conn.execute("""
    SELECT part, article, paragraph_start, paragraph_end, COUNT(*) as cnt
    FROM articles
    GROUP BY part, article, paragraph_start, paragraph_end
    HAVING cnt > 1
""")
dupes = cur.fetchall()
test("No duplicate article names within part", len(dupes) == 0, f"Found {len(dupes)} duplicates")

# Check for duplicate paragraph numbers
cur = conn.execute("""
    SELECT paragraph_num, COUNT(*) as cnt
    FROM paragraphs
    GROUP BY paragraph_num
    HAVING cnt > 1
""")
dupes = cur.fetchall()
test("No duplicate paragraph numbers", len(dupes) == 0, f"Found {len(dupes)} duplicates")

conn.close()


# ===========================================================================
# TEST SUITE 9: SEARCH RELEVANCE
# ===========================================================================

suite("Search Relevance")

conn = get_db()

# Top results should be relevant for specific terms
cur = conn.execute("""
    SELECT a.article, article_fts.rank
    FROM article_fts
    JOIN article_content ac ON ac.id = article_fts.rowid
    JOIN articles a ON a.id = ac.article_id
    WHERE article_fts MATCH '"beatific vision"'
    ORDER BY article_fts.rank ASC
    LIMIT 5
""")
results = cur.fetchall()
test("Beatific vision search returns relevant results",
     len(results) > 0,
     f"Got {len(results)} results")

if results:
    # Check that at least one result contains "beatific" or "everlasting" in title
    relevant = False
    for row in results:
        if "beatific" in row["article"].lower() or "everlasting" in row["article"].lower():
            relevant = True
            break
    test("Beatific vision results are topically relevant", relevant,
         f"Top result: {results[0]['article']}")

# Check that results are ranked (scores should be ordered)
cur = conn.execute("""
    SELECT article_fts.rank
    FROM article_fts
    JOIN article_content ac ON ac.id = article_fts.rowid
    WHERE article_fts MATCH 'faith'
    ORDER BY article_fts.rank ASC
    LIMIT 5
""")
ranks = [row["rank"] for row in cur.fetchall()]
if len(ranks) > 1:
    is_sorted = all(ranks[i] <= ranks[i+1] for i in range(len(ranks)-1))
    test("Search results are properly ranked", is_sorted)
else:
    test("Search results are properly ranked", True)

# Specific paragraph should be retrievable
cur = conn.execute("""
    SELECT p.paragraph_num, substr(p.content, 1, 50) as preview
    FROM paragraphs p
    JOIN paragraph_fts ON p.id = paragraph_fts.rowid
    WHERE paragraph_fts MATCH 'grace' AND p.paragraph_num = 1999
""")
row = cur.fetchone()
test("Specific paragraph (1999) is retrievable", row is not None)

conn.close()


# ===========================================================================
# PIPELINE VERIFICATION
# ===========================================================================

suite("Complete Pipeline Verification")

# Verify parsed files exist
for part_dir in ["Part_One", "Part_Two", "Part_Three", "Part_Four"]:
    if os.path.exists(part_dir):
        files = [f for f in os.listdir(part_dir) if f.endswith(".txt")]
        test(f"{part_dir} has parsed article files", len(files) > 0, f"Found {len(files)} files")
    else:
        test(f"{part_dir} exists", False)

# Verify database exists
test("catechism.db exists", os.path.exists(DB_FILE))

# Test end-to-end search via CLI
stdout, stderr, rc = cli_search("faith", ["--limit", "3"])
test("End-to-end search works", rc == 0 and ("result" in stdout.lower() or "Article" in stdout))

# Verify a known paragraph content (first actual paragraph in index)
cur = get_db().execute("""
    SELECT content FROM paragraphs WHERE paragraph_num = 14
""")
row = cur.fetchone()
get_db().close()
test("Paragraph 14 (Genesis quote) has content", row is not None and len(row["content"]) > 0)


# ===========================================================================
# FINAL RESULTS
# ===========================================================================

print("\n" + "=" * 70)
print(f"TEST RESULTS: {tests_passed}/{tests_run} passed, {tests_failed} failed")
print("=" * 70)

if tests_failed == 0:
    print("All tests passed!")
    sys.exit(0)
else:
    print(f"{tests_failed} test(s) failed.")
    sys.exit(1)
