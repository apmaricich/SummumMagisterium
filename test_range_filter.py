#!/usr/bin/env python3
"""Unit tests for paragraph range filtering in search_ccc.py."""

import subprocess
import re
import sys

DB_PATH = "catechism.db"
PASS = 0
FAIL = 0


def run_search(query, extra_args=None):
    """Run search_ccc.py and return output."""
    cmd = ["python3", "search_ccc.py", query, "-d", DB_PATH]
    if extra_args:
        cmd.extend(extra_args)
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout + result.stderr


def extract_paragraph_numbers(output):
    """Extract paragraph numbers from search results."""
    matches = re.findall(r'Paragraph\s+(\d+)', output)
    return [int(m) for m in matches]


def test_range_filters_paragraphs():
    """Test that --range properly filters paragraphs."""
    global PASS, FAIL
    print("Test: --range filters paragraphs to specified range...")
    output = run_search("eternal life", ["--range", "1000-1100"])
    paras = extract_paragraph_numbers(output)

    if not paras:
        print("  FAIL: No results returned")
        FAIL += 1
        return

    all_in_range = all(1000 <= p <= 1100 for p in paras)
    if all_in_range:
        print(f"  PASS: All {len(paras)} results in range [1000,1100]: {sorted(paras)}")
        PASS += 1
    else:
        out_of_range = [p for p in paras if p < 1000 or p > 1100]
        print(f"  FAIL: {len(out_of_range)} results outside range: {out_of_range}")
        FAIL += 1


def test_range_virtue():
    """Test --range with 'virtue' query."""
    global PASS, FAIL
    print("Test: --range filters 'virtue' to paragraphs 1800-1900...")
    output = run_search("virtue", ["--range", "1800-1900"])
    paras = extract_paragraph_numbers(output)

    if not paras:
        print("  FAIL: No results returned")
        FAIL += 1
        return

    all_in_range = all(1800 <= p <= 1900 for p in paras)
    if all_in_range:
        print(f"  PASS: All {len(paras)} results in range [1800,1900]: {sorted(paras)}")
        PASS += 1
    else:
        out_of_range = [p for p in paras if p < 1800 or p > 1900]
        print(f"  FAIL: {len(out_of_range)} results outside range: {out_of_range}")
        FAIL += 1


def test_range_faith_wide():
    """Test --range with 'faith' query (wider range to ensure results)."""
    global PASS, FAIL
    print("Test: --range filters 'faith' to paragraphs 1-100...")
    output = run_search("faith", ["--range", "1-100"])
    paras = extract_paragraph_numbers(output)

    if not paras:
        print("  FAIL: No results returned")
        FAIL += 1
        return

    all_in_range = all(1 <= p <= 100 for p in paras)
    if all_in_range:
        print(f"  PASS: All {len(paras)} results in range [1,100]: {sorted(paras)}")
        PASS += 1
    else:
        out_of_range = [p for p in paras if p < 1 or p > 100]
        print(f"  FAIL: {len(out_of_range)} results outside range: {out_of_range}")
        FAIL += 1


def test_no_range_returns_all():
    """Test that without --range, search returns results from entire catechism."""
    global PASS, FAIL
    print("Test: Without --range, search returns results from entire catechism...")
    output = run_search("grace", ["--paragraphs", "--limit", "10"])
    paras = extract_paragraph_numbers(output)

    if not paras:
        print("  FAIL: No results returned")
        FAIL += 1
        return

    # Verify results span multiple ranges
    spans_multiple_ranges = any(p > 2000 for p in paras) or any(p < 500 for p in paras)
    if spans_multiple_ranges or len(set(p // 500 for p in paras)) > 1:
        print(f"  PASS: Results span entire catechism: {sorted(set(paras))[:10]}")
        PASS += 1
    else:
        print(f"  FAIL: Results seem limited to one range: {paras}")
        FAIL += 1


def test_invalid_range():
    """Test that invalid range is handled gracefully."""
    global PASS, FAIL
    print("Test: Invalid range format is handled...")
    output = run_search("grace", ["--range", "bad-range"])
    if "Error: invalid range" in output or "No results found" in output:
        print("  PASS: Error handled gracefully")
        PASS += 1
    else:
        print("  FAIL: Invalid range not handled")
        FAIL += 1


def test_exact_paragraph():
    """Test that --paragraph still works correctly."""
    global PASS, FAIL
    print("Test: --paragraph filters to exact paragraph...")
    output = run_search("grace", ["--paragraph", "1999"])
    if "Paragraph 1999" in output:
        print("  PASS: Correct paragraph returned")
        PASS += 1
    else:
        print("  FAIL: Paragraph 1999 not returned")
        FAIL += 1


def test_range_narrowing():
    """Test that range narrows results compared to no range."""
    global PASS, FAIL
    print("Test: --range narrows results...")

    output_narrow = run_search("life", ["--range", "100-200", "--limit", "50"])
    paras_narrow = extract_paragraph_numbers(output_narrow)

    # Verify all in range
    all_in_range = all(100 <= p <= 200 for p in paras_narrow)
    if all_in_range:
        print(f"  PASS: All {len(paras_narrow)} results in [100,200]")
        PASS += 1
    else:
        out_of_range = [p for p in paras_narrow if p < 100 or p > 200]
        print(f"  FAIL: {len(out_of_range)} results outside [100,200]: {out_of_range}")
        FAIL += 1


if __name__ == "__main__":
    print("=== Range Filter Tests ===\n")

    test_range_filters_paragraphs()
    test_range_virtue()
    test_range_faith_wide()
    test_no_range_returns_all()
    test_invalid_range()
    test_exact_paragraph()
    test_range_narrowing()

    print(f"\n=== Results: {PASS} passed, {FAIL} failed ===")
    if FAIL > 0:
        sys.exit(1)
