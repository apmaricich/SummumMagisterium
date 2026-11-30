#!/usr/bin/env python3
"""Unit tests for LIKE wildcard escaping in section/chapter/article filters."""

import sys
import types

from search_ccc import build_filters, escape_like_pattern


def make_args(**kwargs):
    defaults = dict(paragraph=None, para_range=None, part=None, section=None,
                    chapter=None, article=None, limit=20)
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


def test_escape_like_pattern():
    assert escape_like_pattern("100%") == "100\\%"
    assert escape_like_pattern("a_b") == "a\\_b"
    assert escape_like_pattern("a\\b") == "a\\\\b"


def test_build_filters_escapes_and_adds_escape_clause():
    sql, params = build_filters(make_args(section="100%_\\"), "article")
    assert "ESCAPE '\\'" in sql
    assert params == ["%100\\%\\_\\\\%"]

    sql, params = build_filters(make_args(chapter="Ch_apter"), "paragraph")
    assert "ESCAPE '\\'" in sql
    assert params == ["%ch\\_apter%"]

    sql, params = build_filters(make_args(article="Ar%ticle"), "article")
    assert "ESCAPE '\\'" in sql
    assert params == ["%ar\\%ticle%"]


def main():
    test_escape_like_pattern()
    test_build_filters_escapes_and_adds_escape_clause()
    print("test_like_escape.py: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
