#!/usr/bin/env python3
"""
Unit tests for section/chapter/article filtering with apostrophe normalization.

Tests that the search filters handle Unicode apostrophe variants correctly
and are case-insensitive.
"""

import subprocess
import sys
import os

DB_PATH = "catechism.db"
SCRIPT = "search_ccc.py"

def run_search(query, section=None, part=None, limit=3, expect_results=True):
    """Run search and return parsed result count and output."""
    cmd = [sys.executable, SCRIPT, query]
    if section:
        cmd.extend(["--section", section])
    if part:
        cmd.extend(["--part", part])
    cmd.extend(["--limit", str(limit)])
    
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    
    # Parse result count
    output = result.stdout
    count = 0
    for line in output.splitlines():
        if line.startswith("Found ") and "result(s)" in line:
            try:
                count = int(line.split()[1])
            except (ValueError, IndexError):
                pass
            break
    
    return {
        "exit_code": result.returncode,
        "output": output,
        "count": count,
        "expect_results": expect_results
    }

def test_case(section, query, expect_results=True, description=""):
    """Test section filtering."""
    result = run_search(query, section=section, limit=3, expect_results=expect_results)
    
    passed = (result["count"] > 0) if expect_results else (result["count"] == 0)
    status = "PASS" if passed else "FAIL"
    
    print(f"[{status}] {description}")
    if not passed:
        print(f"       Expected {'results' if expect_results else 'no results'}")
        print(f"       Got {result['count']} results")
        if result["count"] > 0 or not expect_results:
            print(f"       Query: {query}, Section: {section}")
    
    return passed

def main():
    print("Testing section/chapter/article filter apostrophe normalization\n")
    
    tests = [
        # Section filter tests with apostrophe variants
        ("MAN'S VOCATION", "virtue", True, "ASCII apostrophe, uppercase section"),
        ("man's vocation", "virtue", True, "ASCII apostrophe, lowercase section"),
        ("MAN'S VOCATION", "virtue", True, "Unicode apostrophe (U+2019), uppercase"),
        ("man's vocation", "virtue", True, "Unicode apostrophe (U+2019), lowercase"),
        ("The Lord's Prayer", "prayer", True, "ASCII apostrophe in Lord's Prayer"),
        ("THE LORD'S PRAYER", "prayer", True, "ASCII apostrophe uppercase Lord's Prayer"),
        ("THE LORD'S PRAYER", "prayer", True, "Unicode apostrophe uppercase Lord's Prayer"),
        
        # No apostrophe - should still work
        ("The Seven Sacraments of the Church", "sacraments", True, "No apostrophe, exact match"),
        ("the seven sacraments of the church", "sacraments", True, "No apostrophe, lowercase"),
        
        # Non-existent section - should return 0
        ("FAKE SECTION NAME", "virtue", False, "Non-existent section"),
        
        # Chapter filter (if it has apostrophes)
        ("", "commandments", True, "Part filter only (no apostrophe issues)"),
    ]
    
    passed = 0
    failed = 0
    
    for section, query, expect_results, description in tests:
        if section:
            result = test_case(section, query, expect_results, description)
        else:
            # Part-only test
            r = run_search(query, part="Three", limit=3, expect_results=True)
            passed_flag = r["count"] > 0
            status = "PASS" if passed_flag else "FAIL"
            print(f"[{status}] {description}")
            result = passed_flag
        
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\n{'=' * 60}")
    print(f"Results: {passed} passed, {failed} failed out of {passed + failed} tests")
    print(f"{'=' * 60}")
    
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
