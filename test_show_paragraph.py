#!/usr/bin/env python3
"""Unit tests for the --show paragraph functionality of search_ccc.py."""

import sqlite3
import tempfile
import os
import subprocess
import sys

SCRIPT = os.path.join(os.path.dirname(__file__), "search_ccc.py")

def make_db(tmpdir):
    """Create a minimal test database with articles and paragraphs."""
    db_path = os.path.join(tmpdir, "test.db")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("""CREATE TABLE articles (
        id INTEGER PRIMARY KEY,
        file_path TEXT NOT NULL,
        part TEXT,
        section TEXT,
        chapter TEXT,
        article TEXT,
        paragraph_start INTEGER,
        paragraph_end INTEGER
    )""")

    cur.execute("""CREATE TABLE paragraphs (
        id INTEGER PRIMARY KEY,
        article_id INTEGER,
        paragraph_num INTEGER,
        content TEXT
    )""")

    # Article 1: paragraphs 1-5
    cur.execute("INSERT INTO articles VALUES (1, 'test/Article1-1-5.txt', 'One', 'Section 1', 'Chapter 1', 'Article 1', 1, 5)")
    for i in range(1, 6):
        cur.execute("INSERT INTO paragraphs VALUES (?, ?, ?, ?)", (i, 1, i, f"Content of paragraph {i}."))

    # Article 2: paragraphs 100-105
    cur.execute("INSERT INTO articles VALUES (2, 'test/Article2-100-105.txt', 'Two', 'Section 2', 'Chapter 2', 'Article 2', 100, 105)")
    for j, i in enumerate(range(100, 106)):
        cur.execute("INSERT INTO paragraphs VALUES (?, ?, ?, ?)", (j + 6, 2, i, f"Content of paragraph {i}."))

    # Article 3: paragraph 9999
    cur.execute("INSERT INTO articles VALUES (3, 'test/Article3-9999-9999.txt', 'Four', 'Section 4', 'Chapter 4', 'Article 3', 9999, 9999)")
    cur.execute("INSERT INTO paragraphs VALUES (?, ?, ?, ?)", (12, 3, 9999, "Final paragraph content."))

    conn.commit()
    conn.close()
    return db_path


def run_show(para_num, db_path):
    """Run search_ccc.py --show NUM with the given database."""
    result = subprocess.run(
        [sys.executable, SCRIPT, "--show", str(para_num), "-d", db_path],
        capture_output=True,
        text=True
    )
    return result


def test_show_existing_paragraph():
    """Test displaying an existing paragraph."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(1, db_path)
        assert result.returncode == 0, f"Unexpected exit code: {result.returncode}"
        assert "Paragraph 1" in result.stdout
        assert "One, Section 1, Chapter 1, Article 1" in result.stdout
        assert "Content of paragraph 1." in result.stdout


def test_show_middle_paragraph():
    """Test displaying a paragraph in the middle of an article."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(100, db_path)
        assert result.returncode == 0
        assert "Paragraph 100" in result.stdout
        assert "Two, Section 2, Chapter 2, Article 2" in result.stdout
        assert "Content of paragraph 100." in result.stdout


def test_show_last_paragraph():
    """Test displaying the last paragraph in an article."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(105, db_path)
        assert result.returncode == 0
        assert "Paragraph 105" in result.stdout
        assert "Content of paragraph 105." in result.stdout


def test_show_nonexistent_paragraph():
    """Test displaying a paragraph that doesn't exist: error and exit 1."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(999, db_path)
        assert result.returncode == 1
        assert "Paragraph 999 not found" in result.stdout


def run_search(args, db_path):
    """Run search_ccc.py with the given args and database."""
    result = subprocess.run(
        [sys.executable, SCRIPT] + args + ["-d", db_path],
        capture_output=True,
        text=True
    )
    return result


def test_invalid_range_exits_nonzero_without_results_block():
    """Test that an invalid --range exits non-zero and prints no results block."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_search(["grace", "--range", "banana"], db_path)
        assert result.returncode != 0
        assert "Error: invalid range" in result.stdout
        assert "result(s) for" not in result.stdout


def test_missing_query_exits_nonzero():
    """Test that a missing query exits non-zero."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_search([], db_path)
        assert result.returncode != 0
        assert "Error: Query is required" in result.stdout


def test_show_9999():
    """Test displaying paragraph 9999 (explicit test case from task)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(9999, db_path)
        assert result.returncode == 0
        assert "Paragraph 9999" in result.stdout
        assert "Four, Section 4, Chapter 4, Article 3" in result.stdout
        assert "Final paragraph content." in result.stdout


def test_show_1():
    """Test displaying paragraph 1 (explicit test case from task)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(1, db_path)
        assert result.returncode == 0
        assert "Paragraph 1" in result.stdout


def test_show_no_query_required():
    """Verify --show works without a search query."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = make_db(tmpdir)
        result = run_show(1, db_path)
        assert result.returncode == 0
        # The output should not contain "result(s) for" which appears in search results
        assert "result(s) for" not in result.stdout


if __name__ == "__main__":
    tests = [
        ("test_show_existing_paragraph", test_show_existing_paragraph),
        ("test_show_middle_paragraph", test_show_middle_paragraph),
        ("test_show_last_paragraph", test_show_last_paragraph),
        ("test_show_nonexistent_paragraph", test_show_nonexistent_paragraph),
        ("test_show_9999", test_show_9999),
        ("test_show_1", test_show_1),
        ("test_show_no_query_required", test_show_no_query_required),
        ("test_invalid_range_exits_nonzero_without_results_block", test_invalid_range_exits_nonzero_without_results_block),
        ("test_missing_query_exits_nonzero", test_missing_query_exits_nonzero),
    ]

    passed = 0
    failed = 0
    for name, test in tests:
        try:
            test()
            print(f"✓ {name}")
            passed += 1
        except AssertionError as e:
            print(f"✗ {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {name}: Unexpected error: {e}")
            failed += 1

    print(f"\n{passed}/{passed + failed} tests passed")
    if failed > 0:
        sys.exit(1)
